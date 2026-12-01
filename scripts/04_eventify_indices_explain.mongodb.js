// Evidencia de índices estratégicos - Examen Transversal Eventify
// Ejecutar después de scripts/01 y 02 sobre eventify_db.
// Capturar salida de este script para el informe (antes/después).

use('eventify_db');

function imprimirExplain(titulo, coleccion, pipeline, indice) {
  print("\n=== " + titulo + " ===");
  const stages = indice ? [{ $hint: indice }].concat(pipeline) : pipeline;
  const stats = db[coleccion].explain("executionStats").aggregate(stages);
  const sp = stats.stages ? stats.stages[0].$cursor.queryPlanner : stats.queryPlanner;
  const es = stats.stages ? stats.stages[0].$cursor.executionStats : stats.executionStats;
  print("winningPlan.stage: " + (sp.winningPlan.stage || (sp.winningPlan.inputStage && sp.winningPlan.inputStage.stage)));
  print("nReturned: " + es.nReturned);
  print("totalDocsExamined: " + es.totalDocsExamined);
  print("totalKeysExamined: " + es.totalKeysExamined);
  print("executionTimeMillis: " + es.executionTimeMillis);
}

// Q3 crítica: eventos futuros por ciudad y precio bajo (Cyber Days / búsqueda)
const q3 = [
  { $match: { activo: true, fecha_evento: { $gt: new Date() }, "recinto.ciudad": "Santiago" } },
  { $project: { nombre: 1, fecha_evento: 1, "recinto.ciudad": 1 } }
];
imprimirExplain("Q3 SIN índice estratégico (hint etapa natural)", "eventos", q3, { $natural: 1 });
imprimirExplain("Q3 CON índice estratégico", "eventos", q3, { activo: 1, "recinto.ciudad": 1, fecha_evento: 1 });

// Q2/KPI crítica: ventas confirmadas por evento
const qVentas = [
  { $match: { estado: "confirmada", confirmado: true } },
  { $group: { _id: "$evento_id", tickets: { $sum: 1 } } }
];
imprimirExplain("Ventas confirmadas SIN índice estratégico", "ordenes_compra", qVentas, { $natural: 1 });
imprimirExplain("Ventas confirmadas CON índice estratégico", "ordenes_compra", qVentas, { estado: 1, confirmado: 1, evento_id: 1 });

// Q1 crítica: historial por usuario
const usuario = db.usuarios.findOne({ email: "juanin@eventify.cl" });
if (usuario) {
  const q1 = [
    { $match: { usuario_id: usuario._id } },
    { $sort: { fecha_compra: -1 } }
  ];
  imprimirExplain("Historial usuario SIN índice estratégico", "ordenes_compra", q1, { $natural: 1 });
  imprimirExplain("Historial usuario CON índice estratégico", "ordenes_compra", q1, { usuario_id: 1, fecha_compra: -1 });
}
