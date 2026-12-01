from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import DuplicateKeyError, OperationFailure, PyMongoError, WriteError

from backend.config import get_settings
from backend.controllers import consultas, eventos, kpis, ordenes, resenas, usuarios
from backend.utils.exceptions import Conflicto, DatosInvalidos, RecursoNoEncontrado

settings = get_settings()

etiquetas = [
    {"name": "General", "description": "Estado general de la API"},
    {"name": "Usuarios", "description": "CRUD de usuarios"},
    {"name": "Eventos", "description": "CRUD de eventos"},
    {"name": "Órdenes de compra", "description": "CRUD de órdenes de compra"},
    {"name": "Reseñas", "description": "CRUD de reseñas y evaluaciones"},
    {"name": "Consultas analíticas", "description": "Pipelines de agregación de Eventify"},
    {"name": "KPIs", "description": "Indicadores clave de negocio"},
]

app = FastAPI(
    title="Eventify Analytics API",
    description=(
        "API REST para la plataforma Eventify. Expone operaciones CRUD, "
        "las consultas analíticas de la Evaluación 2 y los KPIs de negocio."
    ),
    version="1.0.0",
    openapi_tags=etiquetas,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RecursoNoEncontrado)
async def manejar_recurso_no_encontrado(request: Request, exc: RecursoNoEncontrado):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(Conflicto)
async def manejar_conflicto(request: Request, exc: Conflicto):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(DatosInvalidos)
async def manejar_datos_invalidos(request: Request, exc: DatosInvalidos):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(RequestValidationError)
async def manejar_validacion_request(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": exc.errors()})


def _es_error_validacion_documento(exc: Exception) -> bool:
    codigo = getattr(exc, "code", None)
    if codigo == 121:
        return True
    mensaje = str(exc).lower()
    return "document failed validation" in mensaje or "schema" in mensaje and "valid" in mensaje


@app.exception_handler(WriteError)
async def manejar_error_escritura(request: Request, exc: WriteError):
    if _es_error_validacion_documento(exc):
        return JSONResponse(
            status_code=422,
            content={"detail": "El documento no cumple el $jsonSchema de MongoDB"},
        )
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(OperationFailure)
async def manejar_error_operacion(request: Request, exc: OperationFailure):
    if _es_error_validacion_documento(exc):
        return JSONResponse(
            status_code=422,
            content={"detail": "El documento no cumple el $jsonSchema de MongoDB"},
        )
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(DuplicateKeyError)
async def manejar_duplicado(request: Request, exc: DuplicateKeyError):
    return JSONResponse(
        status_code=409,
        content={"detail": "El registro ya existe o infringe un índice único"},
    )


@app.exception_handler(PyMongoError)
async def manejar_error_mongo(request: Request, exc: PyMongoError):
    return JSONResponse(
        status_code=503,
        content={"detail": "No fue posible comunicarse con MongoDB"},
    )


@app.get("/", tags=["General"])
def inicio():
    return {
        "mensaje": "API Eventify funcionando correctamente",
        "documentacion": "/docs",
        "version": "1.0.0",
    }


@app.get("/api/v1/health", tags=["General"])
def health():
    return {"estado": "ok"}


app.include_router(usuarios.router)
app.include_router(eventos.router)
app.include_router(ordenes.router)
app.include_router(resenas.router)
app.include_router(consultas.router)
app.include_router(kpis.router)
