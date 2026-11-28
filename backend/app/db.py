"""Conexión a la base de datos (MongoDB).

PARA PRINCIPIANTES: una base de datos es donde se guarda la información para que no se pierda.
MongoDB guarda "documentos" (parecidos a fichas) dentro de "colecciones" (parecidas a carpetas):
la colección `citas` tiene una ficha por cada cita, `pacientes` una por paciente, etc.
Las funciones de este archivo las usan todos los demás: `get_db()` para leer/escribir datos,
`ahora()` para saber la fecha y hora actual, `iso()` para escribir fechas como texto "2026-12-05T10:30".

¿A qué MongoDB se conecta?
    Por defecto a mongodb://localhost:27017, es decir, al MongoDB instalado en TU computador
    (el puerto 27017 es el que usa MongoDB). La base de datos se llama "blissens_mvp".
    Se puede cambiar con variables de entorno: MONGO_URI (dirección) y MONGO_DB (nombre de la base).
    Las pruebas automáticas usan MONGO_URI=mongomock:// (una base de mentira en memoria) para no tocar tus datos.
"""
import os
import uuid
from datetime import datetime

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("MONGO_DB", "blissens_mvp")

_client = None


def get_client():
    """Devuelve la conexión a MongoDB (se crea una sola vez y se reutiliza en toda la app)."""
    global _client
    if _client is None:
        if MONGO_URI.startswith("mongomock"):  # solo para las pruebas automáticas
            import mongomock

            _client = mongomock.MongoClient()
        else:
            from pymongo import MongoClient

            # si MongoDB no responde en 3 segundos, se avisa con un error
            _client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    return _client


def revisar_conexion():
    """Confirma que MongoDB está encendido. Si no, explica qué hacer en lugar de mostrar un error difícil."""
    try:
        get_client().admin.command("ping")  # "ping" = ¿estás ahí?
    except Exception as e:
        raise RuntimeError(
            f"\n\n[Blissens] No me pude conectar a MongoDB en {MONGO_URI}.\n"
            "  1. Revisa que MongoDB esté instalado y ENCENDIDO (ver COMO_EJECUTAR.md, paso 2).\n"
            "     En Windows: busca 'Servicios', encuentra 'MongoDB Server' y dale Iniciar.\n"
            "  2. Luego vuelve a encender el backend.\n"
        ) from e


def get_db():
    return get_client()[DB_NAME]


def nuevo_id(prefijo: str = "") -> str:
    return f"{prefijo}{uuid.uuid4().hex[:10]}"


def ahora() -> datetime:
    """Hora local del computador (Medellín). Se puede fijar con DEMO_AHORA=2026-12-05T10:30 para pruebas."""
    fijo = os.getenv("DEMO_AHORA")
    if fijo:
        return datetime.fromisoformat(fijo)
    return datetime.now().replace(second=0, microsecond=0)


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M")
