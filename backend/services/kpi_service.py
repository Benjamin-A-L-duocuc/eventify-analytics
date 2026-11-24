from backend.database import db
from backend.utils.helpers import ahora_utc

class KPIService:
    """Consolida los indicadores clave de negocio de Eventify."""

    @staticmethod
    def _unico(pipeline: list[dict], coleccion: str = "ordenes_compra") -> dict:
        resultado = list(db[coleccion].aggregate(pipeline))
        return resultado[0] if resultado else {}

    @staticmethod
    def get_kpis() -> dict:
        stock = KPIService._unico(
            [
                {
                    "$project": {
                        "stock_inicial": {"$sum": "$tickets_disponibles.stock_inicial"}
                    }
                },
                {"$group": {"_id": None, "stock_inicial_total": {"$sum": "$stock_inicial"}}},
            ],
            "eventos",
        )
        stock_inicial_total = int(stock.get("stock_inicial_total", 0))

        ventas_eventos = KPIService._unico(
            [
                {"$match": {"estado": "confirmada", "confirmado": True}},
                {"$unwind": "$items"},
                {
                    "$group": {
                        "_id": "$evento_id",
                        "tickets_vendidos": {"$sum": "$items.cantidad"},
                    }
                },
                {
                    "$lookup": {
                        "from": "eventos",
                        "localField": "_id",
                        "foreignField": "_id",
                        "as": "evento",
                    }
                },
                {"$unwind": "$evento"},
                {"$group": {"_id": None, "tickets_vendidos": {"$sum": "$tickets_vendidos"}}},
            ]
        )
        tickets_vendidos = int(ventas_eventos.get("tickets_vendidos", 0))

        recaudacion = KPIService._unico(
            [
                {"$match": {"estado": "confirmada", "confirmado": True}},
                {
                    "$group": {
                        "_id": None,
                        "total_recaudado": {"$sum": "$total"},
                        "total_ordenes": {"$sum": 1},
                    }
                },
            ]
        )
        total_recaudado = float(recaudacion.get("total_recaudado", 0))
        total_ordenes = int(recaudacion.get("total_ordenes", 0))

        satisfaccion = list(
            db["resenas_evaluaciones"].aggregate(
                [
                    {
                        "$group": {
                            "_id": None,
                            "satisfaccion_promedio": {"$avg": "$puntuacion"},
                        }
                    }
                ]
            )
        )
        satisfaccion_promedio = (
            float(satisfaccion[0]["satisfaccion_promedio"]) if satisfaccion else 0.0
        )


        ahora = ahora_utc()

        resumen_eventos = KPIService._unico(
            [
                {
                    "$lookup": {
                        "from": "ordenes_compra",
                        "let": {"id_evento": "$_id"},
                        "pipeline": [
                            {
                                "$match": {
                                    "$expr": {
                                        "$and": [
                                            {"$eq": ["$evento_id", "$$id_evento"]},
                                            {"$eq": ["$estado", "confirmada"]},
                                            {"$eq": ["$confirmado", True]},
                                        ]
                                    }
                                }
                            },
                            {"$unwind": "$items"},
                            {
                                "$group": {
                                    "_id": None,
                                    "tickets_vendidos": {
                                        "$sum": "$items.cantidad"
                                    },
                                }
                            },
                        ],
                        "as": "ventas",
                    }
                },
                {
                    "$addFields": {
                        "tickets_vendidos": {
                            "$ifNull": [
                                {"$arrayElemAt": ["$ventas.tickets_vendidos", 0]},
                                0,
                            ]
                        },
                        "stock_inicial": {
                            "$sum": "$tickets_disponibles.stock_inicial"
                        },
                    }
                },
                {
                    "$addFields": {
                        "porcentaje_venta": {
                            "$cond": [
                                {"$gt": ["$stock_inicial", 0]},
                                {
                                    "$multiply": [
                                        {
                                            "$divide": [
                                                "$tickets_vendidos",
                                                "$stock_inicial",
                                            ]
                                        },
                                        100,
                                    ]
                                },
                                0,
                            ]
                        }
                    }
                },
                {
                    "$addFields": {
                        "exitoso": {"$gte": ["$porcentaje_venta", 70]}
                    }
                },
                {
                    "$facet": {
                        "general": [
                            {
                                "$group": {
                                    "_id": None,
                                    "total": {"$sum": 1},
                                    "exitosos": {
                                        "$sum": {
                                            "$cond": ["$exitoso", 1, 0]
                                        }
                                    },
                                }
                            }
                        ],
                        "finalizados": [
                            {"$match": {"fecha_evento": {"$lte": ahora}}},
                            {
                                "$group": {
                                    "_id": None,
                                    "total": {"$sum": 1},
                                    "exitosos": {
                                        "$sum": {
                                            "$cond": ["$exitoso", 1, 0]
                                        }
                                    },
                                }
                            },
                        ],
                        "proximos": [
                            {"$match": {"fecha_evento": {"$gt": ahora}}},
                            {
                                "$group": {
                                    "_id": None,
                                    "total": {"$sum": 1},
                                    "exitosos": {
                                        "$sum": {
                                            "$cond": ["$exitoso", 1, 0]
                                        }
                                    },
                                }
                            },
                        ],
                    }
                },
            ],
            "eventos",
        )

        def calcular_porcentaje(datos: list) -> tuple[int, int, float]:
            registro = datos[0] if datos else {}
            total = int(registro.get("total", 0))
            exitosos = int(registro.get("exitosos", 0))

            porcentaje = (
                round((exitosos / total) * 100, 2)
                if total > 0
                else 0.0
            )

            return total, exitosos, porcentaje

        total_eventos, eventos_exitosos, porcentaje_general = (
            calcular_porcentaje(resumen_eventos.get("general", []))
        )

        total_finalizados, finalizados_exitosos, porcentaje_finalizados = (
            calcular_porcentaje(resumen_eventos.get("finalizados", []))
        )

        total_proximos, proximos_exitosos, porcentaje_proximos = (
            calcular_porcentaje(resumen_eventos.get("proximos", []))
        )

        total_eventos_activos = db["eventos"].count_documents({"activo": True})
        tasa_ocupacion = (
            round((tickets_vendidos / stock_inicial_total) * 100, 2)
            if stock_inicial_total > 0
            else 0.0
        )

        ticket_promedio = (
            round(total_recaudado / total_ordenes, 2)
            if total_ordenes > 0
            else 0.0
        )


        return {
            "tasa_ocupacion": tasa_ocupacion,
            "ticket_promedio": ticket_promedio,
            "satisfaccion_promedio": round(satisfaccion_promedio, 2),
            "total_recaudado": round(total_recaudado, 2),
            "total_ordenes_confirmadas": total_ordenes,
            "tickets_vendidos": tickets_vendidos,
            "stock_inicial_total": stock_inicial_total,
            "total_eventos_activos": total_eventos_activos,

            "total_eventos": total_eventos,
            "eventos_exitosos": eventos_exitosos,
            "porcentaje_exitosos_general": porcentaje_general,

            "total_eventos_finalizados": total_finalizados,
            "eventos_finalizados_exitosos": finalizados_exitosos,
            "porcentaje_exitosos_finalizados": porcentaje_finalizados,

            "total_eventos_proximos": total_proximos,
            "eventos_proximos_exitosos": proximos_exitosos,
            "porcentaje_exitosos_proximos": porcentaje_proximos,
        }
