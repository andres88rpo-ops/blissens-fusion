"""API del MVP Blissens: el "cerebro" del sistema de citas.

GUÍA PARA PRINCIPIANTES
=======================
¿Qué es este archivo?
    Es el BACKEND: un programa en Python que recibe preguntas de la pantalla (el FRONTEND, hecho en React)
    y responde con datos. Por ejemplo, la pantalla pregunta "¿qué citas hay hoy en El Poblado?" y este
    archivo busca la respuesta en la base de datos y la devuelve.

¿Cómo se comunican la pantalla y este archivo?
    Por medio de una API: una lista de "direcciones" (rutas) a las que la pantalla puede llamar.
    Cada ruta se escribe así:

        @app.get("/api/citas")          <- "cuando alguien PIDA (GET) la dirección /api/citas…"
        def listar_citas(...):           <- "…ejecuta esta función y devuelve lo que ella retorne"

    - GET    = pedir información (leer).
    - POST   = crear algo nuevo (una cita, una nota…).
    - PUT / PATCH = modificar algo que ya existe.
    - DELETE = quitar algo.

¿Qué es `Depends(...)`?
    Es una revisión que FastAPI hace ANTES de ejecutar la función. Por ejemplo `Depends(personal)` revisa
    que quien llama haya iniciado sesión y sea parte del personal. Si no cumple, responde con un error
    y la función nunca se ejecuta. Así se protegen los permisos de cada rol.

¿Qué es `BaseModel`?
    Es un "molde" que dice qué datos debe traer una petición (por ejemplo, una cita nueva debe traer
    paciente, especialista, consultorio e inicio). Si falta algo o viene mal escrito, FastAPI lo rechaza solo.

¿Qué es `HTTPException`?
    Es la forma de responder "no se puede". El número indica el tipo de error:
    401 = no has iniciado sesión · 403 = no tienes permiso · 404 = no existe · 409 = choca con una regla.

Regla de oro del sistema:
    Toda regla (permisos, cruces de horario, separación de datos clínicos) se valida AQUÍ, en el backend,
    aunque la pantalla también la muestre. Así nadie puede saltársela.

El archivo está ordenado por secciones (busca las líneas con ---- o ====):
    sesión y permisos → catálogo → citas → disponibilidad → inicio → pacientes → seguimiento →
    comunicación → ingreso → portal del paciente → especialista → Mi horario → administración → Oficina.
"""
import threading
from datetime import datetime, timedelta
from typing import Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import os

from . import plantillas, seguridad
from .db import ahora, get_db, iso, nuevo_id

app = FastAPI(title="Blissens · Gestión de citas (MVP)")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

TIPOS_CITA = ["Valoración", "Control", "Diagnóstico"]
ESTADOS_ACTIVOS = ["por_confirmar", "confirmada", "en_sala", "atendida"]
# Estado de avance de un caso de seguimiento (obligatorio al registrar cada gestión)
ABIERTOS = ["Por contactar", "Contactado", "Sin respuesta", "Quiere reagendar"]
CERRADOS = ["No desea continuar", "Resuelto"]
ESTADOS_SEGUIMIENTO = ABIERTOS + ["Reagendado"] + CERRADOS
SERVICIOS = [
    "Valoración / revisión inicial", "Higiene oral / limpieza (profilaxis)", "Control de ortodoncia",
    "Control posoperatorio / revisión", "Abono de plan / fase higiénica", "Operatoria dental (resinas / restauraciones)",
    "Endodoncia (conductos)", "Rehabilitación oral (coronas / prótesis / implantes)", "Cirugía oral (exodoncias / biopsias)",
]
# Precios de demostración (COP); el administrador de organización los cambia en Configuración
TRATAMIENTOS_BASE = list(zip(SERVICIOS, [80000, 150000, 120000, 60000, 200000, 180000, 650000, 1200000, 350000]))
# Costo de demostración (materiales, laboratorio, insumos) para calcular la ganancia de cada tratamiento
COSTOS_BASE = [15000, 45000, 30000, 10000, 70000, 60000, 210000, 540000, 120000]
DESCRIPCIONES = dict(zip(SERVICIOS, [
    "Primera revisión: examen oral, diagnóstico y plan de tratamiento.",
    "Limpieza profesional: retiro de placa y sarro, pulido y flúor.",
    "Revisión mensual de brackets o alineadores y ajustes.",
    "Control después de una cirugía o tratamiento para revisar la cicatrización.",
    "Abono a un plan en curso o fase higiénica previa al tratamiento.",
    "Resinas y restauraciones para caries o fracturas pequeñas.",
    "Tratamiento de conductos para salvar un diente con la pulpa afectada.",
    "Coronas, prótesis o implantes para recuperar dientes perdidos o muy dañados.",
    "Extracciones, cordales y biopsias.",
]))
# Horario de atención por defecto de una sede (lunes a viernes y sábado)
HORARIO_SEDE = {"semana": ["08:00", "17:00"], "sabado": ["08:00", "12:00"]}


def servicios_org(org_id: str) -> list:
    nombres = [t["nombre"] for t in get_db().tratamientos.find({"org_id": org_id, "activo": True}).sort("orden")]
    return nombres or SERVICIOS


SERVICIO_POR_PLAN = {
    "Ortodoncia": "Control de ortodoncia", "Rehabilitación oral": "Rehabilitación oral (coronas / prótesis / implantes)",
    "Implantes": "Rehabilitación oral (coronas / prótesis / implantes)", "Fase higiénica": "Abono de plan / fase higiénica",
    "Operatoria": "Operatoria dental (resinas / restauraciones)", "Endodoncia": "Endodoncia (conductos)",
    "Cirugía oral": "Cirugía oral (exodoncias / biopsias)",
}


def servicio_sugerido(tipo_cita: str, paciente: dict) -> str:
    if tipo_cita == "Valoración":
        return SERVICIOS[0]
    return SERVICIO_POR_PLAN.get((paciente.get("plan") or {}).get("categoria"), "Control posoperatorio / revisión")


MOTIVOS_MANUALES = ["Reagendó", "Abono pendiente", "Urgencia", "Lista de espera"]
# Campos que recepción nunca recibe (separación clínica en el backend)
CAMPOS_CLINICOS = {"nota_clinica", "diagnostico", "tratamiento", "plan", "notas_clinicas", "procedimiento", "historia_url"}


# ---------------------------------------------------------------- sesión
# QUÉ HACE ESTA SECCIÓN: averigua QUIÉN está usando la app y en qué SEDE.
# Cada petición de la pantalla trae un "token" (una contraseña temporal que se crea al iniciar sesión)
# y la sede elegida. Con eso armamos un "Contexto": el usuario y su sede. Las funciones de abajo
# (personal, solo_especialista, solo_admin…) son los "porteros" que deciden quién puede entrar a cada ruta.
class Contexto:
    def __init__(self, usuario: dict, sede: dict):
        self.usuario = usuario
        self.sede = sede

    @property
    def es_recepcion(self):
        return "recepcionista" in self.usuario["roles"]


def contexto(
    x_sede: str = Header(...), authorization: Optional[str] = Header(None), x_usuario: Optional[str] = Header(None),
) -> Contexto:
    """Sesión del personal: token del ingreso con correo y clave.
    X-Usuario solo se acepta en pruebas automáticas (PERMITIR_X_USUARIO=1)."""
    db = get_db()
    uid = None
    if authorization and authorization.startswith("Bearer "):
        ses = db.sesiones.find_one({"_id": authorization[7:]})
        uid = ses and ses["usuario_id"]
    elif x_usuario and os.getenv("PERMITIR_X_USUARIO") == "1":
        uid = x_usuario
    u = db.usuarios.find_one({"_id": uid, "activo": True}) if uid else None
    if not u:
        raise HTTPException(401, "Tu sesión terminó. Ingresa de nuevo.")
    if x_sede not in u["sedes"]:
        raise HTTPException(403, "No tienes acceso a esta sede")
    sede = db.sedes.find_one({"_id": x_sede})
    return Contexto(u, sede)


def personal(ctx: Contexto = Depends(contexto)) -> Contexto:
    """Recepción, administradores y especialistas (agenda, citas y pacientes)."""
    if not set(ctx.usuario["roles"]) & {"recepcionista", "admin_sede", "dueno", "especialista"}:
        raise HTTPException(403, "Sin acceso")
    return ctx


def solo_especialista(ctx: Contexto = Depends(contexto)) -> Contexto:
    """Funciones clínicas: especialistas y administradores (que también atienden)."""
    if not set(ctx.usuario["roles"]) & {"especialista", "admin_sede", "dueno"}:
        raise HTTPException(403, "Esta función es del especialista")
    return ctx


def es_admin(ctx: Contexto) -> bool:
    return bool(set(ctx.usuario["roles"]) & {"admin_sede", "dueno"})


def solo_admin(ctx: Contexto = Depends(contexto)) -> Contexto:
    if not es_admin(ctx):
        raise HTTPException(403, "Esta función es de administración")
    return ctx


def solo_dueno(ctx: Contexto = Depends(contexto)) -> Contexto:
    if "dueno" not in ctx.usuario["roles"]:
        raise HTTPException(403, "Esta función es del administrador de la organización")
    return ctx


def es_solo_especialista(ctx: Contexto) -> bool:
    """Especialista sin rol de administración ni de recepción: solo ve lo suyo."""
    return "especialista" in ctx.usuario["roles"] and not ctx.es_recepcion and not es_admin(ctx)


def solo_recepcion(ctx: Contexto = Depends(contexto)) -> Contexto:
    roles = set(ctx.usuario["roles"])
    if not roles & {"recepcionista", "admin_sede", "dueno"}:
        raise HTTPException(403, "Esta función es de recepción")
    return ctx


def sedes_permitidas(ctx: Contexto) -> list:
    """Sedes que se pueden ver a la vez: organización = todas las de la organización; sede = las suyas; resto = la sede de ingreso."""
    if "dueno" in ctx.usuario["roles"]:
        return list(get_db().sedes.distinct("_id", {"org_id": ctx.usuario.get("org_id")}))
    if es_admin(ctx):
        return list(ctx.usuario["sedes"])
    return [ctx.sede["_id"]]


def limpiar(doc: dict, ctx: Optional[Contexto] = None) -> dict:
    d = {k: v for k, v in doc.items() if k != "_id"}
    d["id"] = doc["_id"]
    if ctx is None or ctx.es_recepcion:
        for c in CAMPOS_CLINICOS:
            d.pop(c, None)
    return d


def dt(s: str) -> datetime:
    return datetime.fromisoformat(s)


# ---------------------------------------------------------------- sesión / catálogo
# QUÉ HACE ESTA SECCIÓN: el "catálogo" es la información básica que la pantalla necesita al empezar:
# la sede, el usuario, los consultorios y los especialistas. Se pide una sola vez al entrar.
@app.get("/api/catalogo")
def catalogo(ctx: Contexto = Depends(contexto)):
    db = get_db()
    sede_id = ctx.sede["_id"]
    especialistas = []
    filtro_esp = {"roles": "especialista", "activo": True, "sedes": sede_id}
    if es_solo_especialista(ctx):
        filtro_esp["_id"] = ctx.usuario["_id"]
    for u in db.usuarios.find(filtro_esp).sort("nombre"):
        e = limpiar(u)
        e["horarios"] = [h for h in u.get("horarios", []) if h["sede_id"] == sede_id]
        especialistas.append(e)
    return {
        "sede": limpiar(ctx.sede),
        "usuario": limpiar(ctx.usuario),
        "consultorios": [limpiar(c) for c in db.consultorios.find({"sede_id": sede_id, "activo": {"$ne": False}}).sort("orden")],
        "especialistas": especialistas,
        "tipos_cita": TIPOS_CITA,
        "servicios": SERVICIOS,
        "estados_seguimiento": ESTADOS_SEGUIMIENTO,
        "motivos": plantillas.MOTIVOS,
        "motivos_manuales": MOTIVOS_MANUALES,
        "ahora": iso(ahora()),
    }


# ---------------------------------------------------------------- citas
# QUÉ HACE ESTA SECCIÓN: todo sobre las citas: listarlas, crearlas, moverlas y sus acciones
# (llega a la cita, confirmar, no asiste, cancelar). La función más importante es `validar_cita`:
# revisa que la cita no sea en el pasado, que el especialista atienda a esa hora, que no se cruce
# con otra cita del especialista, del consultorio o del paciente, y que no esté en un horario bloqueado.
def enriquecer_citas(citas: list, ctx: Contexto) -> list:
    db = get_db()
    pids = {c["paciente_id"] for c in citas}
    eids = {c["especialista_id"] for c in citas}
    cids = {c["consultorio_id"] for c in citas}
    pac = {p["_id"]: p for p in db.pacientes.find({"_id": {"$in": list(pids)}})}
    esp = {e["_id"]: e for e in db.usuarios.find({"_id": {"$in": list(eids)}})}
    con = {c["_id"]: c for c in db.consultorios.find({"_id": {"$in": list(cids)}})}
    sedes = {s["_id"]: s["nombre"] for s in db.sedes.find({"_id": {"$in": list({c["sede_id"] for c in citas})}})}
    out = []
    for c in citas:
        d = limpiar(c, ctx)
        p = pac.get(c["paciente_id"], {})
        e = esp.get(c["especialista_id"], {})
        d["paciente"] = {"id": p.get("_id"), "nombre": p.get("nombre"), "telefono": p.get("telefono"),
                         "correo": p.get("correo"), "idioma": p.get("idioma", "es")}
        d["especialista"] = {
            "id": e.get("_id"), "nombre": e.get("nombre"),
            "color": e.get("color"), "especialidad": e.get("especialidad"),
        }
        d["consultorio"] = con.get(c["consultorio_id"], {}).get("nombre")
        d["sede"] = sedes.get(c["sede_id"])
        out.append(d)
    return out


@app.get("/api/citas")
def listar_citas(
    desde: str, hasta: str, especialista: Optional[str] = None,
    ctx: Contexto = Depends(personal),
):
    q = {"sede_id": ctx.sede["_id"], "inicio": {"$gte": desde, "$lt": hasta}}
    if especialista:
        q["especialista_id"] = especialista
    if es_solo_especialista(ctx):
        q["especialista_id"] = ctx.usuario["_id"]  # no tiene permiso para ver citas de otros especialistas
    citas = list(get_db().citas.find(q).sort("inicio"))
    return enriquecer_citas(citas, ctx)


@app.get("/api/citas/{cita_id}")
def ver_cita(cita_id: str, ctx: Contexto = Depends(personal)):
    c = get_db().citas.find_one({"_id": cita_id, "sede_id": {"$in": sedes_permitidas(ctx)}})
    if not c:
        raise HTTPException(404, "Cita no encontrada")
    return enriquecer_citas([c], ctx)[0]


class CitaIn(BaseModel):
    paciente_id: str
    especialista_id: str
    consultorio_id: str
    inicio: str  # YYYY-MM-DDTHH:MM
    duracion: int = Field(30, ge=15, le=240)
    tipo: Literal["Valoración", "Control", "Diagnóstico"] = "Valoración"
    nota_admin: str = ""


def validar_cita(sede_id, data: CitaIn, excluir_id: Optional[str] = None):
    """Devuelve la lista de problemas; vacía si la cita se puede guardar."""
    db = get_db()
    problemas = []
    ini = dt(data.inicio)
    fin = ini + timedelta(minutes=data.duracion)

    if ini <= ahora():
        problemas.append("No se pueden agendar citas en fechas u horas pasadas.")

    esp = db.usuarios.find_one({"_id": data.especialista_id, "roles": "especialista", "activo": True})
    if not esp or sede_id not in esp["sedes"]:
        problemas.append("El especialista no trabaja en esta sede.")
    else:
        bloques = _bloques_dia(esp, sede_id, ini.weekday())
        hi, hf = ini.strftime("%H:%M"), fin.strftime("%H:%M")
        bq = _bloqueos_en(esp["_id"], sede_id, iso(ini), iso(fin))
        if bq:
            problemas.append(f"{esp['nombre']} bloqueó ese horario en su agenda ({bq[0].get('motivo') or 'no disponible'}).")
        if not any(b["inicio"] <= hi and hf <= b["fin"] and fin.date() == ini.date() for b in bloques):
            if bloques:
                rangos = ", ".join(f"{b['inicio']}–{b['fin']}" for b in bloques)
                problemas.append(f"Fuera del horario de {esp['nombre']} en esta sede ese día ({rangos}).")
            else:
                problemas.append(f"{esp['nombre']} no atiende en esta sede ese día.")

    if not db.consultorios.find_one({"_id": data.consultorio_id, "sede_id": sede_id}):
        problemas.append("El consultorio no pertenece a esta sede.")
    if not db.pacientes.find_one({"_id": data.paciente_id}):
        problemas.append("Paciente no encontrado.")

    q = {
        "estado": {"$in": ESTADOS_ACTIVOS},
        "inicio": {"$lt": iso(fin)},
        "fin": {"$gt": iso(ini)},
    }
    if excluir_id:
        q["_id"] = {"$ne": excluir_id}
    for c in db.citas.find(q):
        hora = f"{c['inicio'][11:]}–{c['fin'][11:]}"
        if c["especialista_id"] == data.especialista_id:
            problemas.append(f"El especialista ya tiene una cita de {hora}.")
        if c["consultorio_id"] == data.consultorio_id:
            problemas.append(f"El consultorio ya está ocupado de {hora}.")
        if c["paciente_id"] == data.paciente_id:
            problemas.append(f"El paciente ya tiene otra cita de {hora}.")
    return list(dict.fromkeys(problemas))


def evento(usuario: dict, accion: str, detalle: str = "") -> dict:
    return {"fecha": iso(ahora()), "usuario": usuario["nombre"], "accion": accion, "detalle": detalle}


@app.post("/api/citas/validar")
def validar(data: CitaIn, excluir: Optional[str] = None, ctx: Contexto = Depends(personal)):
    if es_solo_especialista(ctx) and data.especialista_id != ctx.usuario["_id"]:
        raise HTTPException(403, {"problemas": ["Solo puedes agendar citas contigo mismo."]})
    return {"problemas": validar_cita(ctx.sede["_id"], data, excluir)}


@app.post("/api/citas", status_code=201)
def crear_cita(data: CitaIn, ctx: Contexto = Depends(personal)):
    if es_solo_especialista(ctx) and data.especialista_id != ctx.usuario["_id"]:
        raise HTTPException(403, {"problemas": ["Solo puedes agendar citas contigo mismo."]})
    problemas = validar_cita(ctx.sede["_id"], data)
    if problemas:
        raise HTTPException(409, {"problemas": problemas})
    ini = dt(data.inicio)
    cita = {
        "_id": nuevo_id("c_"),
        "sede_id": ctx.sede["_id"],
        "paciente_id": data.paciente_id,
        "especialista_id": data.especialista_id,
        "consultorio_id": data.consultorio_id,
        "inicio": data.inicio,
        "fin": iso(ini + timedelta(minutes=data.duracion)),
        "duracion": data.duracion,
        "tipo": data.tipo,
        "estado": "por_confirmar",
        "nota_admin": data.nota_admin,
        "creada_por": ctx.usuario["_id"],
        "historial": [evento(ctx.usuario, "Creada", f"{data.tipo} · {data.inicio.replace('T', ' ')}")],
    }
    get_db().citas.insert_one(cita)
    return enriquecer_citas([cita], ctx)[0]


@app.patch("/api/citas/{cita_id}")
def mover_cita(cita_id: str, data: CitaIn, ctx: Contexto = Depends(personal)):
    if es_solo_especialista(ctx) and data.especialista_id != ctx.usuario["_id"]:
        raise HTTPException(403, {"problemas": ["Solo puedes agendar citas contigo mismo."]})
    db = get_db()
    c = db.citas.find_one({"_id": cita_id, "sede_id": {"$in": sedes_permitidas(ctx)}})
    if not c:
        raise HTTPException(404, "Cita no encontrada")
    if dt(c["inicio"]) <= ahora():
        raise HTTPException(409, {"problemas": ["La cita ya pasó o está en curso: no se puede modificar."]})
    if c["estado"] not in ("por_confirmar", "confirmada"):
        raise HTTPException(409, {"problemas": ["Solo se modifican citas por confirmar o confirmadas."]})
    if data.paciente_id != c["paciente_id"]:
        raise HTTPException(409, {"problemas": ["No se puede cambiar el paciente de una cita."]})
    problemas = validar_cita(c["sede_id"], data, excluir_id=cita_id)
    if problemas:
        raise HTTPException(409, {"problemas": problemas})
    cambio_hora = data.inicio != c["inicio"] or data.especialista_id != c["especialista_id"]
    cambios = {
        "especialista_id": data.especialista_id,
        "consultorio_id": data.consultorio_id,
        "inicio": data.inicio,
        "fin": iso(dt(data.inicio) + timedelta(minutes=data.duracion)),
        "duracion": data.duracion,
        "tipo": data.tipo,
        "nota_admin": data.nota_admin,
    }
    detalle = f"{c['inicio'].replace('T', ' ')} → {data.inicio.replace('T', ' ')}" if cambio_hora else "Datos actualizados"
    if cambio_hora:
        cambios["estado"] = "por_confirmar"  # la confirmación anterior ya no aplica
        db.mensajes.delete_many({"cita_id": cita_id, "estado": "pendiente"})
    db.citas.update_one(
        {"_id": cita_id},
        {"$set": cambios, "$push": {"historial": evento(ctx.usuario, "Reprogramada" if cambio_hora else "Editada", detalle)}},
    )
    if cambio_hora:
        veces = sum(1 for x in db.citas.find({"paciente_id": c["paciente_id"]}) for h in x.get("historial", []) if h["accion"] == "Reprogramada")
        if veces >= 2:
            nuevo_caso(c["sede_id"], c["paciente_id"], "Reagendó", data.especialista_id, cita_origen_id=cita_id,
                       fecha_origen=data.inicio, detalle=f"{veces} reagendamientos", usuario=ctx.usuario["nombre"])
    return ver_cita(cita_id, ctx)


class AccionIn(BaseModel):
    accion: Literal["llega", "confirmar", "no_asiste", "cancelar"]
    motivo: str = ""


@app.post("/api/citas/{cita_id}/accion")
def accion_cita(cita_id: str, data: AccionIn, ctx: Contexto = Depends(personal)):
    db = get_db()
    c = db.citas.find_one({"_id": cita_id, "sede_id": {"$in": sedes_permitidas(ctx)}})
    if not c:
        raise HTTPException(404, "Cita no encontrada")
    ini, now = dt(c["inicio"]), ahora()
    seguimiento_id = None
    abierta = c["estado"] in ("por_confirmar", "confirmada")

    def error(msg):
        raise HTTPException(409, {"problemas": [msg]})

    if data.accion == "llega":
        if not abierta:
            error("Solo se registra la llegada de citas por confirmar o confirmadas.")
        if ini.date() != now.date():
            error("La llegada solo se registra el día de la cita.")
        db.citas.update_one({"_id": cita_id}, {
            "$set": {"estado": "en_sala", "llegada": iso(now)},
            "$push": {"historial": evento(ctx.usuario, "Llegó a la cita")},
        })
        pac = db.pacientes.find_one({"_id": c["paciente_id"]})
        con = db.consultorios.find_one({"_id": c["consultorio_id"]})
        db.notificaciones.insert_one({
            "_id": nuevo_id("n_"), "usuario_id": c["especialista_id"], "cita_id": cita_id,
            "fecha": iso(now), "leida": False,
            "texto": f"{pac['nombre']} llegó a la cita · cita de las {c['inicio'][11:]} · {con['nombre']}",
        })
    elif data.accion == "confirmar":
        if c["estado"] != "por_confirmar":
            error("La cita no está pendiente de confirmación.")
        if ini <= now:
            error("La cita ya pasó.")
        db.citas.update_one({"_id": cita_id}, {
            "$set": {"estado": "confirmada"},
            "$push": {"historial": evento(ctx.usuario, "Confirmada por el paciente", data.motivo)},
        })
    elif data.accion in ("no_asiste", "cancelar"):
        if not abierta:
            error("Esta cita ya no está abierta.")
        if data.accion == "no_asiste" and ini > now:
            error("Solo se marca 'No asiste' cuando ya pasó la hora de la cita.")
        if data.accion == "cancelar" and ini <= now:
            error("La cita ya empezó: márcala como 'No asiste'.")
        if data.accion == "cancelar" and not data.motivo.strip():
            error("Escribe el motivo de la cancelación.")
        estado = "no_asistio" if data.accion == "no_asiste" else "cancelada"
        db.citas.update_one({"_id": cita_id}, {
            "$set": {"estado": estado, "motivo": data.motivo},
            "$push": {"historial": evento(ctx.usuario, "No asistió" if estado == "no_asistio" else "Cancelada", data.motivo)},
        })
        db.mensajes.delete_many({"cita_id": cita_id, "estado": "pendiente"})
        seguimiento_id = nuevo_caso(
            c["sede_id"], c["paciente_id"], "No asistió" if estado == "no_asistio" else "Canceló",
            c["especialista_id"], cita_origen_id=cita_id, fecha_origen=c["inicio"], detalle=data.motivo,
            usuario=ctx.usuario["nombre"])
    out = ver_cita(cita_id, ctx)
    out["seguimiento_id"] = seguimiento_id
    return out


def _ver_disponibilidad(ctx: Contexto, especialista: str):
    if es_solo_especialista(ctx) and especialista != ctx.usuario["_id"]:
        raise HTTPException(403, "Solo puedes ver tu propia disponibilidad")
    if not get_db().usuarios.find_one({"_id": especialista}):
        raise HTTPException(404, "Especialista no encontrado")


@app.get("/api/disponibilidad")
def disponibilidad(
    fecha: str, especialista: str, duracion: int = 30, excluir: Optional[str] = None, ctx: Contexto = Depends(personal)
):
    """Horas libres de un especialista en un día (pasos de 30 min) y consultorios libres en cada una."""
    _ver_disponibilidad(ctx, especialista)
    return _libres(fecha, especialista, duracion, ctx.sede["_id"], excluir)


@app.get("/api/disponibilidad/agenda")
def disponibilidad_agenda(fecha: str, especialista: str, duracion: int = 30, excluir: Optional[str] = None,
                          ctx: Contexto = Depends(personal)):
    """Agenda del día del especialista para poner la cita: cada franja libre, ocupada, bloqueada o pasada."""
    _ver_disponibilidad(ctx, especialista)
    return _agenda_dia(fecha, especialista, duracion, ctx.sede["_id"], excluir)


@app.get("/api/disponibilidad/dias")
def disponibilidad_dias(especialista: str, duracion: int = 30, dias: int = Query(30, ge=1, le=60), excluir: Optional[str] = None,
                        ctx: Contexto = Depends(personal)):
    """Próximos días (30 por defecto) en que el especialista atiende en esta sede y tiene horas libres."""
    _ver_disponibilidad(ctx, especialista)
    hoy = ahora().date()
    out = []
    for i in range(dias):
        f = (hoy + timedelta(days=i)).isoformat()
        n = len(_libres(f, especialista, duracion, ctx.sede["_id"], excluir))
        if n:
            out.append({"fecha": f, "libres": n})
    return out


def _franja_sede(sede: dict, dia_semana: int):
    """Horario de atención de la sede ese día de la semana (None = cerrada)."""
    h = (sede or {}).get("horario") or HORARIO_SEDE
    return h.get("semana") if dia_semana < 5 else h.get("sabado") if dia_semana == 5 else None


def _bloques_dia(esp: dict, sede_id: str, dia_semana: int) -> list:
    """Franjas del especialista ese día, recortadas al horario de la sede: fuera de él, la agenda está cerrada."""
    f = _franja_sede(get_db().sedes.find_one({"_id": sede_id}), dia_semana)
    if not f:
        return []
    out = []
    for h in esp.get("horarios", []):
        if h["sede_id"] == sede_id and h["dia"] == dia_semana:
            a, b = max(h["inicio"], f[0]), min(h["fin"], f[1])
            if a < b:
                out.append({**h, "inicio": a, "fin": b})
    return sorted(out, key=lambda h: h["inicio"])


def _bloqueos_en(esp_id: str, sede_id: str, desde: str, hasta: str) -> list:
    """Horas que el especialista quitó de su agenda (en esa sede o en todas) que se cruzan con el rango."""
    return list(get_db().bloqueos.find({"especialista_id": esp_id, "sede_id": {"$in": [sede_id, None]},
                                        "inicio": {"$lt": hasta}, "fin": {"$gt": desde}}))


def _agenda_dia(fecha: str, especialista: str, duracion: int, sede_id: str, excluir: Optional[str] = None) -> list:
    """Arma la agenda de UN día de un especialista, en pasos de 30 minutos.

    Para cada espacio dice su estado:
      - "libre": se puede agendar (y trae los consultorios libres a esa hora)
      - "ocupada": el especialista ya tiene una cita
      - "bloqueada": el especialista quitó esa hora de su agenda
      - "sin_consultorio": el especialista está libre pero todos los consultorios están ocupados
      - "pasada": la hora ya pasó
    `excluir` sirve al reagendar: no cuenta la propia cita que se está moviendo.
    """
    db = get_db()
    esp = db.usuarios.find_one({"_id": especialista}) or {}
    dia = datetime.fromisoformat(fecha + "T00:00")
    bloques = _bloques_dia(esp, sede_id, dia.weekday())
    consultorios = list(db.consultorios.find({"sede_id": sede_id, "activo": {"$ne": False}}).sort("orden"))
    q = {"estado": {"$in": ESTADOS_ACTIVOS}, "inicio": {"$lt": fecha + "T23:59"}, "fin": {"$gt": fecha + "T00:00"}}
    if excluir:
        q["_id"] = {"$ne": excluir}
    ocupadas = list(db.citas.find(q))
    bloqueos = _bloqueos_en(especialista, sede_id, fecha + "T00:00", fecha + "T23:59")
    out = []
    for b in bloques:
        t = datetime.fromisoformat(f"{fecha}T{b['inicio']}")
        fin_b = datetime.fromisoformat(f"{fecha}T{b['fin']}")
        while t + timedelta(minutes=duracion) <= fin_b:
            ti, tf = iso(t), iso(t + timedelta(minutes=duracion))
            cruzan = [c for c in ocupadas if c["inicio"] < tf and c["fin"] > ti]
            bq = next((x for x in bloqueos if x["inicio"] < tf and x["fin"] > ti), None)
            franja = {"inicio": ti, "fin": tf, "consultorios": []}
            if t <= ahora():
                franja["estado"] = "pasada"
            elif bq:
                franja.update(estado="bloqueada", motivo=bq.get("motivo") or "No disponible")
            elif any(c["especialista_id"] == especialista for c in cruzan):
                franja["estado"] = "ocupada"
            else:
                usados = {c["consultorio_id"] for c in cruzan}
                franja["consultorios"] = [{"id": c["_id"], "nombre": c["nombre"]} for c in consultorios if c["_id"] not in usados]
                franja["estado"] = "libre" if franja["consultorios"] else "sin_consultorio"
            out.append(franja)
            t += timedelta(minutes=30)
    return out


def _libres(fecha: str, especialista: str, duracion: int, sede_id: str, excluir: Optional[str] = None) -> list:
    return [{"inicio": x["inicio"], "consultorios": x["consultorios"]}
            for x in _agenda_dia(fecha, especialista, duracion, sede_id, excluir) if x["estado"] == "libre"]


def proximas_opciones(especialista: str, sede_id: str, duracion: int = 30, n: int = 2) -> list:
    """Las n próximas horas libres del especialista en la sede (a partir de mañana), en días distintos."""
    out = []
    d = ahora().date()
    for _ in range(21):
        d += timedelta(days=1)
        libres = _libres(d.isoformat(), especialista, duracion, sede_id)
        if libres:
            out.append(datetime.fromisoformat(libres[0]["inicio"]))
            if len(out) == n:
                break
    return out


# ---------------------------------------------------------------- inicio
# QUÉ HACE ESTA SECCIÓN: los números del tablero de recepción ("Citas del día"): citas de hoy,
# cuántas están confirmadas, cuántos pacientes llegaron, seguimientos y mensajes pendientes.
@app.get("/api/inicio")
def inicio(ctx: Contexto = Depends(solo_recepcion)):
    db = get_db()
    now = ahora()
    hoy = now.strftime("%Y-%m-%d")
    manana = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    pasado = (now + timedelta(days=2)).strftime("%Y-%m-%d")
    sede = ctx.sede["_id"]
    citas_hoy = enriquecer_citas(list(db.citas.find({"sede_id": sede, "inicio": {"$gte": hoy, "$lt": manana}}).sort("inicio")), ctx)
    por_confirmar = db.citas.count_documents({"sede_id": sede, "estado": "por_confirmar", "inicio": {"$gte": iso(now), "$lt": pasado}})
    segs = list(db.seguimientos.find({"sede_id": sede, "estado": {"$in": ABIERTOS}}).sort("fecha_origen", -1))
    pendientes_msj = len(_recordatorios(ctx, generar=True, solo_pendientes=True))
    enviados_hoy = db.mensajes.count_documents({"sede_id": sede, "estado": "enviado", "enviado": {"$gte": hoy}})
    activas = [c for c in citas_hoy if c["estado"] not in ("cancelada",)]
    return {
        "ahora": iso(now),
        "citas_hoy": citas_hoy,
        "kpis": {
            "citas_hoy": len(activas),
            "confirmadas_hoy": sum(c["estado"] == "confirmada" for c in activas),
            "por_confirmar_hoy": sum(c["estado"] == "por_confirmar" for c in activas),
            "atendidos": sum(c["estado"] in ("en_sala", "atendida") for c in activas),
            "por_confirmar": por_confirmar,
            "seguimientos": len(segs),
            "seguimientos_nuevos": sum(s["estado"] == "Por contactar" for s in segs),
        },
        "seguimientos": _enriquecer_seg(segs),
        "mensajes": {"pendientes": pendientes_msj, "enviados_hoy": enviados_hoy},
    }


# ---------------------------------------------------------------- pacientes
# QUÉ HACE ESTA SECCIÓN: buscar, crear y editar pacientes (nunca se eliminan, por historial),
# su línea de tiempo (citas pasadas y futuras) y las notas entre recepción y el especialista.
class PacienteIn(BaseModel):
    nombre: str = Field(min_length=3)
    tipo_documento: Literal["CC", "TI", "CE", "PA", "RC"] = "CC"
    documento: str = Field(min_length=4)
    telefono: str = Field(min_length=7)
    correo: str = ""
    fecha_nacimiento: str = ""
    contacto_emergencia: str = ""
    autoriza_whatsapp: bool = True
    idioma: Literal["es", "en"] = "es"


@app.get("/api/pacientes")
def buscar_pacientes(q: str = "", limite: int = 50, campos: str = "todos", ctx: Contexto = Depends(personal)):
    db = get_db()
    filtro = {}
    if q.strip():
        import re
        patron = re.compile(re.escape(q.strip()), re.IGNORECASE)
        if campos == "nombre_correo":
            filtro = {"$or": [{"nombre": patron}, {"correo": patron}]}
        else:
            filtro = {"$or": [{"nombre": patron}, {"documento": patron}, {"telefono": patron}, {"correo": patron}]}
    filtro = {"$and": [filtro, {"org_id": ctx.sede.get("org_id", "org_blissens")}]}
    if es_solo_especialista(ctx):
        filtro = {"$and": [filtro, {"_id": {"$in": db.citas.distinct("paciente_id", {"sede_id": ctx.sede["_id"]})}}]}
    pacientes = list(db.pacientes.find(filtro).sort("nombre").limit(limite))
    now = iso(ahora())
    hoy = now[:10]
    ids = [p["_id"] for p in pacientes]
    motivos = {}
    for sg in db.seguimientos.find({"paciente_id": {"$in": ids}, "estado": {"$in": ABIERTOS}}, {"paciente_id": 1, "motivo": 1}):
        if sg["motivo"] not in motivos.setdefault(sg["paciente_id"], []):
            motivos[sg["paciente_id"]].append(sg["motivo"])
    out = []
    for p in pacientes:
        d = limpiar(p, ctx)
        # cita del día o próxima cita abierta
        actual = db.citas.find_one(
            {"paciente_id": p["_id"], "$or": [
                {"inicio": {"$gte": hoy, "$lt": hoy + "T23:59"}, "estado": {"$in": ["por_confirmar", "confirmada", "en_sala"]}},
                {"inicio": {"$gte": now}, "estado": {"$in": ["por_confirmar", "confirmada"]}}]},
            sort=[("inicio", 1)])
        ult = db.citas.find_one({"paciente_id": p["_id"], "inicio": {"$lt": now}}, sort=[("inicio", -1)])
        d["proxima_cita"] = actual["inicio"] if actual else None
        d["ultima_cita"] = ult["inicio"] if ult else None
        d["estado_cita"] = estado_cita_paciente(actual, ult, now)
        d["motivos"] = motivos.get(p["_id"], [])
        d["cita"] = enriquecer_citas([actual], ctx)[0] if actual else None
        d.pop("notas_admin", None)
        out.append(d)
    return out


def estado_cita_paciente(actual, ultima, now):
    """Estado del día: Llegó a la cita, Por confirmar, Confirmada, Reagendó, No asistió, Canceló."""
    if actual:
        if actual["estado"] == "en_sala":
            return "Llegó a la cita"
        if any(h["accion"] == "Reprogramada" for h in actual.get("historial", [])):
            return "Reagendó"
        return "Por confirmar" if actual["estado"] == "por_confirmar" else "Confirmada"
    if ultima and ultima["inicio"] >= iso(ahora() - timedelta(days=15)):
        return {"no_asistio": "No asistió", "cancelada": "Canceló"}.get(ultima["estado"])
    return None


@app.get("/api/pacientes/{pid}")
def ficha_paciente(pid: str, ctx: Contexto = Depends(personal)):
    db = get_db()
    p = db.pacientes.find_one({"_id": pid})
    if not p:
        raise HTTPException(404, "Paciente no encontrado")
    citas = list(db.citas.find({"paciente_id": pid}).sort("inicio", -1))
    sedes = {s["_id"]: s["nombre"] for s in db.sedes.find()}
    citas_e = enriquecer_citas(citas, ctx)
    for c in citas_e:
        c["sede"] = sedes.get(c["sede_id"])
    return {
        "paciente": limpiar(p, ctx),
        "citas": citas_e,
        "mensajes": [limpiar(m) for m in db.mensajes.find({"paciente_id": pid}).sort("creado", -1)],
        "seguimientos": _enriquecer_seg(list(db.seguimientos.find({"paciente_id": pid}).sort("creado", -1))),
    }


def _validar_doc_unico(data: PacienteIn, excluir: Optional[str] = None):
    q = {"tipo_documento": data.tipo_documento, "documento": data.documento.strip()}
    if excluir:
        q["_id"] = {"$ne": excluir}
    if get_db().pacientes.find_one(q):
        raise HTTPException(409, {"problemas": ["Ya existe un paciente con ese documento."]})


@app.post("/api/pacientes", status_code=201)
def crear_paciente(data: PacienteIn, ctx: Contexto = Depends(personal)):
    _validar_doc_unico(data)
    p = data.model_dump()
    p.update({
        "_id": nuevo_id("p_"), "creado": iso(ahora()), "creado_por": ctx.usuario["nombre"],
        "org_id": ctx.sede.get("org_id", "org_blissens"),
        "notas_admin": [], "activo": True,
    })
    get_db().pacientes.insert_one(p)
    return limpiar(p, ctx)


@app.put("/api/pacientes/{pid}")
def editar_paciente(pid: str, data: PacienteIn, ctx: Contexto = Depends(personal)):
    db = get_db()
    if not db.pacientes.find_one({"_id": pid}):
        raise HTTPException(404, "Paciente no encontrado")
    _validar_doc_unico(data, excluir=pid)
    db.pacientes.update_one({"_id": pid}, {"$set": data.model_dump()})
    return limpiar(db.pacientes.find_one({"_id": pid}), ctx)


@app.delete("/api/pacientes/{pid}")
def eliminar_paciente(pid: str):
    raise HTTPException(405, "Los pacientes no se eliminan: se conservan para su historial.")


class NotaIn(BaseModel):
    texto: str = Field(min_length=2)


def _porcentajes(conteos: dict) -> dict:
    """Porcentajes enteros que suman exactamente 100 (método del mayor residuo)."""
    total = sum(conteos.values())
    if not total:
        return {k: 0 for k in conteos}
    exactos = {k: v * 100 / total for k, v in conteos.items()}
    base = {k: int(x) for k, x in exactos.items()}
    faltan = 100 - sum(base.values())
    for k in sorted(exactos, key=lambda k: exactos[k] - base[k], reverse=True)[:faltan]:
        base[k] += 1
    return base


@app.get("/api/pacientes/{pid}/linea-tiempo")
def linea_tiempo(pid: str, ctx: Contexto = Depends(personal)):
    """Historial del paciente como línea de tiempo para recepción.

    Puntos: asistió (verde), no asistió (amarillo), canceló (rojo), reagendó (azul) y próximas (gris).
    Cada punto lleva solo notas administrativas de recepción. El avance del plan se entrega
    como números; la categoría del tratamiento (dato clínico) no sale del backend.
    """
    db = get_db()
    p = db.pacientes.find_one({"_id": pid})
    if not p:
        raise HTTPException(404, "Paciente no encontrado")
    citas = list(db.citas.find({"paciente_id": pid}).sort("inicio", 1))
    esp = {u["_id"]: u["nombre"] for u in db.usuarios.find({"roles": "especialista"})}
    sedes = {s["_id"]: s["nombre"] for s in db.sedes.find()}
    segs = {}
    for sg in db.seguimientos.find({"paciente_id": pid}):
        segs.setdefault(sg["cita_origen_id"], []).append(sg)
    tipo_por_estado = {"atendida": "asistio", "en_sala": "asistio", "no_asistio": "no_asistio",
                       "cancelada": "cancelo", "por_confirmar": "proxima", "confirmada": "proxima"}
    puntos = []
    for c in citas:
        base = {"cita_id": c["_id"], "especialista": esp.get(c["especialista_id"]), "sede": sedes.get(c["sede_id"]),
                "tipo_cita": c["tipo"]}
        for h in c.get("historial", []):
            if h["accion"] == "Reprogramada" and "→" in h.get("detalle", ""):
                original, nueva = [x.strip() for x in h["detalle"].split("→")]
                nd = datetime.fromisoformat(nueva.replace(" ", "T"))
                nueva_txt = f"{plantillas.fecha_larga(nd)} a las {plantillas.hora_corta(nd)}"
                notas = [{"fecha": h["fecha"], "autor": h["usuario"], "texto": f"Se movió para el {nueva_txt}." + (f" Motivo: {h['motivo']}." if h.get("motivo") else "")}]
                puntos.append({**base, "tipo": "reagendo", "fecha": original.replace(" ", "T"), "notas": notas})
        notas = []
        if c.get("nota_admin"):
            notas.append({"fecha": c["historial"][0]["fecha"] if c.get("historial") else c["inicio"],
                          "autor": (c.get("historial") or [{}])[0].get("usuario", "Recepción"), "rol": "recepcion", "texto": c["nota_admin"]})
        for h in c.get("historial", []):
            if h["accion"] in ("Cancelada", "No asistió", "Llegó a sala", "Llegó a la cita", "Confirmada por el paciente", "Recordatorio enviado"):
                texto = h["accion"] + (f": {h['detalle']}" if h.get("detalle") else "")
                notas.append({"fecha": h["fecha"], "autor": h["usuario"], "texto": texto})
        for sg in (segs.get(c["_id"], []) if ctx.es_recepcion or es_admin(ctx) else []):
            for g in sg["gestiones"]:
                notas.append({"fecha": g["fecha"], "autor": g["usuario"],
                              "texto": f"Seguimiento · {g['resultado']} ({g['canal']})" + (f": {g['nota']}" if g.get("nota") else "")})
        notas.sort(key=lambda n: n["fecha"])
        puntos.append({**base, "tipo": tipo_por_estado.get(c["estado"], "proxima"), "fecha": c["inicio"],
                       "estado": c["estado"], "notas": notas})
    puntos.sort(key=lambda x: x["fecha"])

    # Punto de hoy: la cita de hoy si existe; si no, un marcador "Hoy". Solo ahí se escriben notas nuevas.
    hoy = ahora().strftime("%Y-%m-%d")
    hoy_pt = next((x for x in puntos if x["fecha"][:10] == hoy and x["tipo"] != "reagendo"), None)
    if not hoy_pt:
        hoy_pt = {"tipo": "hoy", "fecha": iso(ahora()), "cita_id": None, "notas": [], "especialista": None,
                  "sede": ctx.sede["nombre"], "tipo_cita": None}
        puntos.append(hoy_pt)
        puntos.sort(key=lambda x: x["fecha"])
    for x in puntos:
        x["editable"] = x is hoy_pt and hoy_pt["tipo"] != "hoy"  # comentario solo si hoy hay cita
    # Notas administrativas del paciente: se ubican en el punto de su mismo día
    generales = []
    por_dia = {}
    for x in puntos:
        if x["tipo"] != "reagendo":
            por_dia.setdefault(x["fecha"][:10], x)
    for n in p.get("notas_admin", []):
        destino = por_dia.get(n["fecha"][:10])
        if destino:
            destino["notas"].append(n)
            destino["notas"].sort(key=lambda z: z["fecha"])
        else:
            generales.append(n)

    if not ctx.es_recepcion:
        por_cita = {x["cita_id"]: x for x in puntos if x.get("cita_id") and x["tipo"] != "reagendo"}
        for n in p.get("notas_clinicas", []):
            destino = por_cita.get(n.get("cita_id")) or por_dia.get(n["fecha"][:10])
            if destino:
                destino["notas"].append({"fecha": n["fecha"], "autor": n["autor"], "texto": n["texto"], "clinica": True,
                                         "titulo": "Comentario de cita" if n.get("tipo") == "cierre" else "Comentario de especialista"})
                destino["notas"].sort(key=lambda z: z["fecha"])

    pasados = [x for x in puntos if x["tipo"] not in ("proxima", "hoy")]
    conteos = {k: sum(x["tipo"] == k for x in pasados) for k in ("asistio", "no_asistio", "cancelo", "reagendo")}
    cumplidas = conteos["asistio"]
    total_plan = max((p.get("plan") or {}).get("total_citas", 0), cumplidas)
    return {
        "paciente": {"id": p["_id"], "nombre": p["nombre"], "telefono": p["telefono"], "correo": p.get("correo"),
                     "idioma": p.get("idioma", "es"), "documento": f"{p['tipo_documento']} {p['documento']}"},
        "puntos": puntos,
        "hoy_index": puntos.index(hoy_pt),
        "notas_generales": generales,
        "resumen": {
            "total_registros": len(pasados),
            "proximas": len(puntos) - len(pasados),
            "conteos": conteos,
            "porcentajes": _porcentajes(conteos),
        },
        "plan": {
            "total_citas": total_plan,
            "cumplidas": cumplidas,
            "porcentaje": round(cumplidas * 100 / total_plan) if total_plan else 0,
        },
    }


@app.post("/api/pacientes/{pid}/notas")
def agregar_nota(pid: str, data: NotaIn, ctx: Contexto = Depends(personal)):
    """Notas de la cita: el canal donde recepción y especialista se hablan de la cita de hoy.
    Recepción escribe "para el especialista" de la cita; el especialista o administrador, "para recepción"."""
    db = get_db()
    hoy = ahora().strftime("%Y-%m-%d")
    cita = db.citas.find_one({"paciente_id": pid, "inicio": {"$gte": hoy, "$lt": hoy + "T23:59"}, "estado": {"$ne": "cancelada"}})
    if not cita:
        raise HTTPException(409, {"problemas": ["Las notas de la cita se escriben el día de la cita del paciente."]})
    if ctx.es_recepcion:
        esp = db.usuarios.find_one({"_id": cita["especialista_id"]}) or {}
        rol, para = "recepcion", esp.get("nombre", "Especialista")
    else:
        rol, para = "especialista", "Recepción"
    nota = {"fecha": iso(ahora()), "autor": ctx.usuario["nombre"], "autor_id": ctx.usuario["_id"], "rol": rol,
            "para": para, "cita_id": cita["_id"], "texto": data.texto}
    r = db.pacientes.update_one({"_id": pid}, {"$push": {"notas_admin": nota}})
    if not r.matched_count:
        raise HTTPException(404, "Paciente no encontrado")
    return nota


# ---------------------------------------------------------------- seguimiento
# QUÉ HACE ESTA SECCIÓN: los "casos de seguimiento". Cuando un paciente no asiste, cancela o
# reagenda varias veces, se abre un caso para que recepción lo contacte y lo ayude a volver.
def _enriquecer_seg(segs: list) -> list:
    db = get_db()
    pac = {p["_id"]: p for p in db.pacientes.find({"_id": {"$in": [s["paciente_id"] for s in segs]}})}
    esp = {e["_id"]: e for e in db.usuarios.find({"_id": {"$in": [s["especialista_id"] for s in segs]}})}
    nuevas = {c["_id"]: c["inicio"] for c in db.citas.find({"_id": {"$in": [s.get("cita_nueva_id") for s in segs if s.get("cita_nueva_id")]}})}
    out = []
    for s in segs:
        d = limpiar(s)
        p = pac.get(s["paciente_id"], {})
        d["paciente"] = {"id": p.get("_id"), "nombre": p.get("nombre"), "telefono": p.get("telefono"),
                         "correo": p.get("correo"), "idioma": p.get("idioma", "es")}
        d["especialista"] = {"id": s["especialista_id"], "nombre": esp.get(s["especialista_id"], {}).get("nombre")}
        d["ultimo_contacto"] = s["gestiones"][-1]["fecha"] if s["gestiones"] else None
        d["cita_nueva_inicio"] = nuevas.get(s.get("cita_nueva_id"))
        out.append(d)
    return out


PROXIMA_ACCION = {
    "Por contactar": "Enviar el primer mensaje",
    "Contactado": "Esperar respuesta (revisar en 2 días)",
    "Sin respuesta": "Enviar el siguiente mensaje (día 3 → 7 → 15)",
    "Quiere reagendar": "Agendar la nueva cita",
    "Reagendado": "Caso resuelto con nueva cita",
    "No desea continuar": "Caso cerrado",
    "Resuelto": "Caso cerrado",
}


_candado_casos = threading.RLock()  # las consultas corren en paralelo: evita abrir el mismo caso dos veces


def nuevo_caso(sede_id, paciente_id, motivo, especialista_id, cita_origen_id=None, fecha_origen=None,
               detalle="", usuario="Sistema", estado="Por contactar"):
    """Abre un caso de seguimiento. Un paciente puede tener varios motivos a la vez, pero no el mismo dos veces abierto."""
    with _candado_casos:
        return _nuevo_caso(sede_id, paciente_id, motivo, especialista_id, cita_origen_id, fecha_origen, detalle, usuario, estado)


def _nuevo_caso(sede_id, paciente_id, motivo, especialista_id, cita_origen_id, fecha_origen, detalle, usuario, estado):
    db = get_db()
    abierto = db.seguimientos.find_one({"paciente_id": paciente_id, "motivo": motivo, "estado": {"$in": ABIERTOS}})
    if abierto:
        return abierto["_id"]
    sid = nuevo_id("s_")
    now = iso(ahora())
    db.seguimientos.insert_one({
        "_id": sid, "sede_id": sede_id, "paciente_id": paciente_id, "cita_origen_id": cita_origen_id,
        "especialista_id": especialista_id, "motivo": motivo, "detalle": detalle,
        "fecha_origen": fecha_origen or now, "creado": now, "estado": estado, "responsable": usuario,
        "proxima_accion": PROXIMA_ACCION[estado], "gestiones": [], "cita_nueva_id": None,
    })
    return sid


def sincronizar_automaticos(sede_id: str):
    """Abre los casos automáticos: Inactivo (+3 meses) y Sin iniciar tratamiento (valoración sin volver en 30 días)."""
    with _candado_casos:
        _sincronizar(sede_id)


def _sincronizar(sede_id: str):
    db = get_db()
    now = ahora()
    hace90, hace30, hoy = iso(now - timedelta(days=90)), iso(now - timedelta(days=30)), iso(now)[:10]
    por_pac = {}
    for c in db.citas.find({}, {"historial": 0, "nota_clinica": 0}).sort("inicio", 1):
        por_pac.setdefault(c["paciente_id"], []).append(c)
    for pid, citas in por_pac.items():
        if citas[-1]["sede_id"] != sede_id:
            continue
        if any(c["estado"] in ("por_confirmar", "confirmada", "en_sala") and c["inicio"] >= hoy for c in citas):
            continue  # ya tiene cita
        atendidas = [c for c in citas if c["estado"] == "atendida"]
        if not atendidas:
            continue
        ultima = atendidas[-1]
        motivo = None
        if ultima["inicio"] < hace90 and citas[-1]["inicio"] < hace90:
            motivo = "Inactivo (+3 meses)"
        elif all(c["tipo"] == "Valoración" for c in atendidas) and ultima["inicio"] < hace30:
            motivo = "Sin iniciar tratamiento"
        if motivo and not db.seguimientos.find_one({"paciente_id": pid, "motivo": motivo, "cita_origen_id": ultima["_id"]}):
            nuevo_caso(sede_id, pid, motivo, ultima["especialista_id"], cita_origen_id=ultima["_id"], fecha_origen=ultima["inicio"])


@app.get("/api/seguimientos")
def listar_seguimientos(vista: str = "abiertos", motivo: str = "", ctx: Contexto = Depends(solo_recepcion)):
    sincronizar_automaticos(ctx.sede["_id"])
    q = {"sede_id": ctx.sede["_id"]}
    if vista == "abiertos":
        q["estado"] = {"$in": ABIERTOS}
    elif vista == "reagendados":
        q["estado"] = "Reagendado"
    else:
        q["estado"] = {"$in": CERRADOS}
    if motivo:
        q["motivo"] = motivo
    segs = list(get_db().seguimientos.find(q).sort("fecha_origen", -1))
    return _enriquecer_seg(segs)


@app.get("/api/seguimientos/resumen")
def resumen_seguimientos(ctx: Contexto = Depends(solo_recepcion)):
    """Casos abiertos por motivo, con porcentaje sobre el total (las tarjetas de Seguimiento)."""
    sincronizar_automaticos(ctx.sede["_id"])
    db = get_db()
    abiertos = list(db.seguimientos.find({"sede_id": ctx.sede["_id"], "estado": {"$in": ABIERTOS}}, {"motivo": 1, "estado": 1}))
    conteo = {m: sum(s["motivo"] == m for s in abiertos) for m in plantillas.MOTIVOS}
    pct = _porcentajes(conteo)
    return {
        "total": len(abiertos),
        "por_contactar": sum(s["estado"] == "Por contactar" for s in abiertos),
        "reagendados": db.seguimientos.count_documents({"sede_id": ctx.sede["_id"], "estado": "Reagendado"}),
        "motivos": [{"motivo": m, "n": conteo[m], "pct": pct[m]} for m in plantillas.MOTIVOS],
        "estados": {e: sum(s["estado"] == e for s in abiertos) for e in ABIERTOS},
    }


class GestionIn(BaseModel):
    estado: Literal["Por contactar", "Contactado", "Sin respuesta", "Quiere reagendar", "No desea continuar", "Resuelto"]
    canal: Literal["WhatsApp", "Llamada", "Presencial"] = "WhatsApp"
    nota: str = ""
    mensaje: str = ""  # código del mensaje enviado, si aplica


@app.post("/api/seguimientos/{sid}/gestion")
def registrar_gestion(sid: str, data: GestionIn, ctx: Contexto = Depends(solo_recepcion)):
    db = get_db()
    s = db.seguimientos.find_one({"_id": sid, "sede_id": ctx.sede["_id"]})
    if not s:
        raise HTTPException(404, "Seguimiento no encontrado")
    g = {"fecha": iso(ahora()), "usuario": ctx.usuario["nombre"], "resultado": data.estado,
         "canal": data.canal, "nota": data.nota, "mensaje": data.mensaje}
    db.seguimientos.update_one({"_id": sid}, {
        "$set": {"estado": data.estado, "proxima_accion": PROXIMA_ACCION[data.estado], "responsable": ctx.usuario["nombre"]},
        "$push": {"gestiones": g},
    })
    return _enriquecer_seg([db.seguimientos.find_one({"_id": sid})])[0]


@app.post("/api/seguimientos/{sid}/reprogramar")
def reprogramar_desde_seguimiento(sid: str, data: CitaIn, ctx: Contexto = Depends(solo_recepcion)):
    db = get_db()
    s = db.seguimientos.find_one({"_id": sid, "sede_id": ctx.sede["_id"]})
    if not s:
        raise HTTPException(404, "Seguimiento no encontrado")
    if data.paciente_id != s["paciente_id"]:
        raise HTTPException(409, {"problemas": ["La nueva cita debe ser del mismo paciente."]})
    cita = crear_cita(data, ctx)
    db.citas.update_one({"_id": cita["id"]}, {"$set": {"reprogramada_desde": s.get("cita_origen_id")}})
    g = {"fecha": iso(ahora()), "usuario": ctx.usuario["nombre"], "resultado": "Reagendado",
         "canal": "—", "nota": f"Nueva cita: {data.inicio.replace('T', ' ')}"}
    db.seguimientos.update_one({"_id": sid}, {
        "$set": {"estado": "Reagendado", "cita_nueva_id": cita["id"], "proxima_accion": PROXIMA_ACCION["Reagendado"]},
        "$push": {"gestiones": g},
    })
    return cita


class RapidoIn(BaseModel):
    inicio: str  # uno de los horarios sugeridos


@app.post("/api/seguimientos/{sid}/reagendar-rapido")
def reagendar_rapido(sid: str, data: RapidoIn, ctx: Contexto = Depends(solo_recepcion)):
    """Reagenda en un toque en un horario sugerido: mismo especialista, tipo y duración; el consultorio se elige solo."""
    db = get_db()
    s = db.seguimientos.find_one({"_id": sid, "sede_id": ctx.sede["_id"]})
    if not s:
        raise HTTPException(404, "Seguimiento no encontrado")
    origen = db.citas.find_one({"_id": s.get("cita_origen_id")}) or {"tipo": "Control", "duracion": 30}
    dur = origen.get("duracion", 30)
    libre = next((x for x in _libres(data.inicio[:10], s["especialista_id"], dur, ctx.sede["_id"]) if x["inicio"] == data.inicio), None)
    if not libre:
        raise HTTPException(409, {"problemas": ["Ese horario ya no está libre. Elige otro."]})
    body = CitaIn(paciente_id=s["paciente_id"], especialista_id=s["especialista_id"], consultorio_id=libre["consultorios"][0]["id"],
                  inicio=data.inicio, duracion=dur, tipo=origen.get("tipo", "Control"))
    return reprogramar_desde_seguimiento(sid, body, ctx)


class MotivoIn(BaseModel):
    motivo: Literal["Reagendó", "Abono pendiente", "Urgencia", "Lista de espera"]
    nota: str = ""


@app.post("/api/pacientes/{pid}/motivos", status_code=201)
def marcar_motivo(pid: str, data: MotivoIn, ctx: Contexto = Depends(solo_recepcion)):
    """Recepción marca a mano un motivo de gestión: abre el caso en Seguimiento."""
    db = get_db()
    if not db.pacientes.find_one({"_id": pid}):
        raise HTTPException(404, "Paciente no encontrado")
    ult = db.citas.find_one({"paciente_id": pid}, sort=[("inicio", -1)])
    esp = ult["especialista_id"] if ult else db.usuarios.find_one({"roles": "especialista", "sedes": ctx.sede["_id"]})["_id"]
    sid = nuevo_caso(ctx.sede["_id"], pid, data.motivo, esp, cita_origen_id=ult["_id"] if ult else None,
                     detalle=data.nota, usuario=ctx.usuario["nombre"])
    return _enriquecer_seg([db.seguimientos.find_one({"_id": sid})])[0]


def codigo_sugerido(motivo: str, dias: int) -> str:
    """Mensaje sugerido. Canceló / No asistió: B al inicio, luego C1 día 3, C2 día 7, C3 día 15."""
    if motivo in ("Canceló", "No asistió"):
        if dias >= 15:
            return "C3"
        if dias >= 7:
            return "C2"
        if dias >= 3:
            return "C1"
        return "B3" if motivo == "No asistió" else "B1"
    return plantillas.MENSAJES_POR_MOTIVO[motivo][0]


@app.get("/api/seguimientos/{sid}/mensajes")
def mensajes_seguimiento(sid: str, ctx: Contexto = Depends(solo_recepcion)):
    """Mensajes por categoría (motivo), ya escritos en el idioma del paciente y con dos horarios libres sugeridos."""
    db = get_db()
    s = db.seguimientos.find_one({"_id": sid, "sede_id": ctx.sede["_id"]})
    if not s:
        raise HTTPException(404, "Seguimiento no encontrado")
    pac = db.pacientes.find_one({"_id": s["paciente_id"]})
    esp = db.usuarios.find_one({"_id": s["especialista_id"]})
    cita = db.citas.find_one({"_id": s.get("cita_origen_id")}) or {"tipo": "Control"}
    origen = dt(s["fecha_origen"])
    dias = (ahora().date() - origen.date()).days
    opciones = proximas_opciones(s["especialista_id"], ctx.sede["_id"], duracion=cita.get("duracion", 30))
    idioma = plantillas.idioma_de(pac)

    def msj(codigo):
        return {"codigo": codigo, "nombre": plantillas.nombre(codigo),
                "texto": plantillas.armar(codigo, pac, esp, ctx.sede, origen, cita["tipo"], opciones=opciones)}

    categorias = []
    for m in plantillas.MOTIVOS:
        codigos = list(plantillas.MENSAJES_POR_MOTIVO[m])
        if idioma == "en":
            codigos.append("F5")
        categorias.append({"motivo": m, "mensajes": [msj(c) for c in codigos]})
    return {
        "telefono": pac["telefono"], "idioma": idioma, "dias": dias, "motivo": s["motivo"],
        "sugerido": codigo_sugerido(s["motivo"], dias),
        "opciones": [iso(o) for o in opciones], "categorias": categorias,
    }


# ---------------------------------------------------------------- comunicación
# QUÉ HACE ESTA SECCIÓN: los recordatorios por WhatsApp (7 días y 1 día antes de la cita).
# El sistema escribe el mensaje con las plantillas (plantillas.py) y recepción solo lo envía.
def codigo_recordatorio(tipo: str, tipo_cita: str) -> str:
    """7 días: A1. 1 día: A3 si es un control (continuidad del tratamiento), si no A2."""
    if tipo == "recordatorio_7":
        return "A1"
    return "A3" if tipo_cita == "Control" else "A2"


def _proximo_habil(d):
    d = d + timedelta(days=1)
    while d.weekday() == 6:  # domingo no se atiende
        d += timedelta(days=1)
    return d


def _recordatorios(ctx: Contexto, generar: bool = True, solo_pendientes: bool = False) -> list:
    """Crea (si faltan) los recordatorios que tocan hoy:
    - 7 días: citas que son exactamente dentro de 7 días
    - 1 día: citas del siguiente día hábil (el sábado prepara los del lunes)
    Los pendientes de citas que ya pasaron dejan de mostrarse.
    """
    db = get_db()
    now = ahora()
    sede = ctx.sede
    hoy = now.date()
    if generar:
        with _candado_casos:  # Inicio y Comunicación piden a la vez: no duplicar recordatorios
            _generar_recordatorios(db, sede, now, hoy)
    q = {"sede_id": sede["_id"], "tipo": {"$in": ["recordatorio_7", "recordatorio_1"]}}
    if solo_pendientes:
        q["estado"] = "pendiente"
    mensajes = list(db.mensajes.find(q).sort("cita_inicio", 1))
    return [m for m in mensajes if m["estado"] != "pendiente" or m["cita_inicio"] > iso(now)]


def _generar_recordatorios(db, sede, now, hoy):
    if True:
        objetivos = {
            "recordatorio_1": _proximo_habil(hoy),
            "recordatorio_7": hoy + timedelta(days=7),
        }
        for tipo, dia in objetivos.items():
            citas = db.citas.find({
                "sede_id": sede["_id"], "estado": {"$in": ["por_confirmar", "confirmada"]},
                "inicio": {"$gte": dia.isoformat(), "$lt": (dia + timedelta(days=1)).isoformat()},
            })
            for c in citas:
                if db.mensajes.find_one({"cita_id": c["_id"], "tipo": tipo}):
                    continue
                pac = db.pacientes.find_one({"_id": c["paciente_id"]})
                if not pac.get("autoriza_whatsapp", True):
                    continue
                esp = db.usuarios.find_one({"_id": c["especialista_id"]})
                ini = dt(c["inicio"])
                db.mensajes.insert_one({
                    "_id": nuevo_id("m_"), "sede_id": sede["_id"], "cita_id": c["_id"],
                    "paciente_id": pac["_id"], "tipo": tipo, "telefono": pac["telefono"],
                    "plantilla": codigo_recordatorio(tipo, c["tipo"]), "idioma": plantillas.idioma_de(pac),
                    "texto": plantillas.armar(codigo_recordatorio(tipo, c["tipo"]), pac, esp, sede, ini, c["tipo"], hoy),
                    "estado": "pendiente", "creado": iso(now), "cita_inicio": c["inicio"],
                })


@app.get("/api/comunicacion")
def comunicacion(ctx: Contexto = Depends(solo_recepcion)):
    db = get_db()
    mensajes = _recordatorios(ctx, generar=True)
    citas = {c["_id"]: c for c in db.citas.find({"_id": {"$in": [m["cita_id"] for m in mensajes]}})}
    enr = {c["id"]: c for c in enriquecer_citas(list(citas.values()), ctx)}
    pacs = {p["_id"]: p for p in db.pacientes.find({"_id": {"$in": [c["paciente_id"] for c in citas.values()]}})}
    esps = {u["_id"]: u for u in db.usuarios.find({"roles": "especialista"})}
    out = []
    for m in mensajes:
        d = limpiar(m)
        d["tipo_nombre"] = plantillas.NOMBRES_TIPO[m["tipo"]]
        d["plantilla_nombre"] = plantillas.nombre(m["plantilla"]) if m.get("plantilla") in plantillas.BANCO else ""
        c = citas.get(m["cita_id"])
        if c:
            pac, esp_u = pacs.get(c["paciente_id"]), esps.get(c["especialista_id"])
            d["opciones_mensaje"] = [
                {"codigo": k, "nombre": plantillas.nombre(k),
                 "texto": plantillas.armar(k, pac, esp_u, ctx.sede, dt(c["inicio"]), c["tipo"], ahora().date())}
                for k in plantillas.MENSAJES_RECORDATORIO[m["tipo"]]]
        d["cita"] = enr.get(m["cita_id"])
        out.append(d)
    return out


class MensajeIn(BaseModel):
    texto: str = Field(min_length=5)


@app.put("/api/mensajes/{mid}")
def editar_mensaje(mid: str, data: MensajeIn, ctx: Contexto = Depends(solo_recepcion)):
    db = get_db()
    r = db.mensajes.update_one(
        {"_id": mid, "sede_id": ctx.sede["_id"], "estado": "pendiente"},
        {"$set": {"texto": data.texto, "editado_por": ctx.usuario["nombre"]}},
    )
    if not r.matched_count:
        raise HTTPException(409, {"problemas": ["Solo se editan mensajes pendientes."]})
    return limpiar(db.mensajes.find_one({"_id": mid}))


class EstadoMensajeIn(BaseModel):
    estado: Literal["enviado", "omitido", "pendiente"]


@app.post("/api/mensajes/{mid}/estado")
def estado_mensaje(mid: str, data: EstadoMensajeIn, ctx: Contexto = Depends(solo_recepcion)):
    db = get_db()
    m = db.mensajes.find_one({"_id": mid, "sede_id": ctx.sede["_id"]})
    if not m:
        raise HTTPException(404, "Mensaje no encontrado")
    cambios = {"estado": data.estado}
    if data.estado == "enviado":
        cambios.update({"enviado": iso(ahora()), "enviado_por": ctx.usuario["nombre"]})
        db.citas.update_one({"_id": m["cita_id"]}, {"$push": {"historial": evento(
            ctx.usuario, "Recordatorio enviado", plantillas.NOMBRES_TIPO[m["tipo"]])}})
    db.mensajes.update_one({"_id": mid}, {"$set": cambios})
    return limpiar(db.mensajes.find_one({"_id": mid}))


# ---------------------------------------------------------------- avisos al especialista
@app.get("/api/notificaciones")
def notificaciones(ctx: Contexto = Depends(contexto)):
    """Avisos de llegada. Recepción ve los que generó su sede hoy; el especialista, los suyos."""
    db = get_db()
    hoy = ahora().strftime("%Y-%m-%d")
    if "especialista" in ctx.usuario["roles"] and not ctx.es_recepcion:
        q = {"usuario_id": ctx.usuario["_id"], "resuelta": {"$ne": True}}
    else:
        citas = [c["_id"] for c in db.citas.find({"sede_id": ctx.sede["_id"], "inicio": {"$gte": hoy}})]
        q = {"cita_id": {"$in": citas}, "fecha": {"$gte": hoy}}
    esp = {u["_id"]: u["nombre"] for u in db.usuarios.find({"roles": "especialista"})}
    out = []
    for n in db.notificaciones.find(q).sort("fecha", -1).limit(20):
        d = limpiar(n)
        d["especialista"] = esp.get(n["usuario_id"])
        out.append(d)
    return out


# ---------------------------------------------------------------- demo
@app.on_event("startup")
def datos_iniciales():
    """Al encender el backend: revisa que MongoDB esté encendido y, si la base de datos está vacía
    (la primera vez), carga los datos de demostración: sedes, usuarios, pacientes y citas."""
    from .db import revisar_conexion
    revisar_conexion()
    if not get_db().usuarios.find_one():
        from .seed import cargar
        print("[Blissens] Base de datos vacía: cargando datos de demostración…")
        cargar(get_db())


@app.post("/api/demo/reiniciar")
def reiniciar_demo():
    from .seed import cargar
    return cargar(get_db())


@app.get("/api/salud")
def salud():
    get_db().command("ping")
    return {"ok": True, "ahora": iso(ahora())}


# ================================================================ ingreso del personal (correo + clave)
# QUÉ HACE ESTA SECCIÓN: el inicio de sesión del personal con correo y clave.
# - El mensaje de error es siempre el mismo ("Correo o clave incorrectos") para no revelar qué correos existen.
# - Después de 4 intentos fallidos, el 5.º bloquea la cuenta y avisa a los administradores.
class LoginIn(BaseModel):
    correo: str
    clave: str


ROL_NOMBRE = {"dueno": "Administrador de organización", "admin_sede": "Administrador de sede",
              "especialista": "Especialista", "recepcionista": "Recepcionista"}


def rol_principal(roles: list) -> str:
    for r in ("dueno", "admin_sede", "especialista", "recepcionista"):
        if r in roles:
            return ROL_NOMBRE[r]
    return roles[0] if roles else ""


MAX_INTENTOS = 4
MSG_BLOQUEO = ("Superaste los intentos permitidos. Si la cuenta existe, ya avisamos al administrador "
               "para que te asigne una clave nueva.")


def _avisar_bloqueo(u: dict):
    """Avisa a los administradores (de la organización y de las sedes del usuario) para que cambien la clave."""
    db = get_db()
    admins = db.usuarios.find({"activo": True, "org_id": u.get("org_id"), "$or": [
        {"roles": "dueno"}, {"roles": "admin_sede", "sedes": {"$in": u["sedes"]}}]})
    for a in admins:
        db.notificaciones.insert_one({
            "_id": nuevo_id("n_"), "usuario_id": a["_id"], "tipo": "bloqueo", "usuario_bloqueado_id": u["_id"],
            "texto": f"La cuenta de {u['nombre']} ({u['correo']}) se bloqueó por intentos fallidos. Asígnale una clave nueva en Usuarios.",
            "fecha": iso(ahora()), "leida": False, "resuelta": False,
        })


@app.post("/api/auth/login")
def login(data: LoginIn):
    """Correo + clave. Mensaje genérico (no revela si el correo existe). Al 5.º intento fallido la cuenta
    se bloquea y se avisa a los administradores para que cambien la clave."""
    db = get_db()
    correo = data.correo.strip().lower()
    reg = db.intentos.find_one({"_id": correo}) or {"n": 0}
    u = db.usuarios.find_one({"correo": correo, "activo": True})
    if (u and u.get("bloqueado")) or reg["n"] >= MAX_INTENTOS + 1:
        raise HTTPException(423, {"problemas": [MSG_BLOQUEO]})
    if not u or not seguridad.verificar_clave(data.clave, u.get("clave", "")):
        n = reg["n"] + 1
        db.intentos.update_one({"_id": correo}, {"$set": {"n": n, "ultimo": iso(ahora())}}, upsert=True)
        if n > MAX_INTENTOS:
            if u:
                db.usuarios.update_one({"_id": u["_id"]}, {"$set": {"bloqueado": True}})
                _avisar_bloqueo(u)
            raise HTTPException(423, {"problemas": [MSG_BLOQUEO]})
        quedan = MAX_INTENTOS - n
        msg = "Correo o clave incorrectos."
        msg += f" Te {'quedan' if quedan > 1 else 'queda'} {quedan} intento{'s' if quedan > 1 else ''}." if quedan > 0 else " Te queda un último intento antes del bloqueo."
        raise HTTPException(401, {"problemas": [msg]})
    db.intentos.delete_one({"_id": correo})
    token = seguridad.nuevo_token()
    db.sesiones.insert_one({"_id": token, "usuario_id": u["_id"], "creado": iso(ahora())})
    sedes = sorted((limpiar(s) for s in db.sedes.find({"_id": {"$in": u["sedes"]}})), key=lambda s: u["sedes"].index(s["id"]))
    return {
        "token": token,
        "usuario": {"id": u["_id"], "nombre": u["nombre"], "roles": u["roles"], "rol": rol_principal(u["roles"])},
        "sedes": sedes,
        "habilitado": True,
    }


@app.post("/api/auth/salir")
def salir(authorization: Optional[str] = Header(None)):
    if authorization and authorization.startswith("Bearer "):
        get_db().sesiones.delete_one({"_id": authorization[7:]})
    return {"ok": True}


# ================================================================ portal del paciente (cédula + últimos 4 del celular)
# QUÉ HACE ESTA SECCIÓN: el portal donde el PACIENTE entra con su cédula y los 4 últimos números
# de su celular para ver, confirmar, reagendar o pedir cancelar sus citas.
WA_CLINICA = "573053069616"


class PortalIngresoIn(BaseModel):
    cedula: str = Field(min_length=4)
    ultimos4: str = Field(min_length=4, max_length=4)


def paciente_portal(x_paciente: Optional[str] = Header(None)) -> dict:
    db = get_db()
    s = db.sesiones_paciente.find_one({"_id": x_paciente or ""})
    p = db.pacientes.find_one({"_id": s["paciente_id"]}) if s else None
    if not p:
        raise HTTPException(401, {"problemas": ["Tu sesión terminó. Ingresa de nuevo."]})
    return p


def _cita_portal(c: dict) -> dict:
    db = get_db()
    esp = db.usuarios.find_one({"_id": c["especialista_id"]}) or {}
    sede = db.sedes.find_one({"_id": c["sede_id"]}) or {}
    con = db.consultorios.find_one({"_id": c["consultorio_id"]}) or {}
    return {"id": c["_id"], "inicio": c["inicio"], "fin": c["fin"], "tipo": c["tipo"], "estado": c["estado"],
            "especialista": esp.get("nombre"), "sede": sede.get("nombre"), "direccion": sede.get("direccion"),
            "maps_url": sede.get("maps_url"), "consultorio": con.get("nombre")}


def _datos_portal(p: dict) -> dict:
    db = get_db()
    now = iso(ahora())
    citas = db.citas.find({"paciente_id": p["_id"], "fin": {"$gte": now}, "estado": {"$in": ["por_confirmar", "confirmada", "en_sala"]}}).sort("inicio", 1)
    solicitudes = db.seguimientos.find({"paciente_id": p["_id"], "motivo": "Solicitud del paciente", "estado": {"$in": ABIERTOS}})
    return {
        "paciente": {"nombre": p["nombre"], "idioma": p.get("idioma", "es"), "correo": p.get("correo"),
                     "telefono_final": seguridad.solo_digitos(p["telefono"])[-4:]},
        "citas": [_cita_portal(c) for c in citas],
        "solicitudes": [{"detalle": s["detalle"], "creado": s["creado"]} for s in solicitudes],
    }


@app.post("/api/portal/ingresar")
def portal_ingresar(data: PortalIngresoIn):
    db = get_db()
    ced = seguridad.solo_digitos(data.cedula) or data.cedula.strip()
    p = next((x for x in db.pacientes.find({"documento": {"$in": [ced, data.cedula.strip()]}})
              if seguridad.solo_digitos(x["telefono"]).endswith(seguridad.solo_digitos(data.ultimos4))), None)
    if not p:
        raise HTTPException(401, {"problemas": ["No encontramos un paciente con esa cédula y esos dígitos del celular."]})
    token = seguridad.nuevo_token()
    db.sesiones_paciente.insert_one({"_id": token, "paciente_id": p["_id"], "creado": iso(ahora())})
    return {"token": token, **_datos_portal(p)}


@app.get("/api/portal/mis-citas")
def portal_mis_citas(p: dict = Depends(paciente_portal)):
    return _datos_portal(p)


def _cita_del_paciente(p: dict, cita_id: str) -> dict:
    c = get_db().citas.find_one({"_id": cita_id, "paciente_id": p["_id"]})
    if not c:
        raise HTTPException(404, {"problemas": ["Cita no encontrada."]})
    if c["estado"] not in ("por_confirmar", "confirmada") or dt(c["inicio"]) <= ahora():
        raise HTTPException(409, {"problemas": ["Esta cita ya no se puede modificar desde aquí."]})
    return c


PACIENTE = {"nombre": "Paciente (portal)"}


@app.post("/api/portal/citas/{cita_id}/confirmar")
def portal_confirmar(cita_id: str, p: dict = Depends(paciente_portal)):
    c = _cita_del_paciente(p, cita_id)
    get_db().citas.update_one({"_id": cita_id}, {"$set": {"estado": "confirmada"},
                                                 "$push": {"historial": evento(PACIENTE, "Confirmada por el paciente", "Desde el portal")}})
    return _datos_portal(p)


@app.get("/api/portal/citas/{cita_id}/horarios")
def portal_horarios(cita_id: str, p: dict = Depends(paciente_portal)):
    """Horarios libres del mismo especialista y sede en las próximas 3 semanas (para reagendar)."""
    c = _cita_del_paciente(p, cita_id)
    dias = []
    d = ahora().date()
    for _ in range(21):
        d += timedelta(days=1)
        libres = [x["inicio"] for x in _libres(d.isoformat(), c["especialista_id"], c.get("duracion", 30), c["sede_id"])]
        if libres:
            dias.append({"fecha": d.isoformat(), "horas": libres})
    return dias


class PortalReagendarIn(BaseModel):
    inicio: str


@app.post("/api/portal/citas/{cita_id}/reagendar")
def portal_reagendar(cita_id: str, data: PortalReagendarIn, p: dict = Depends(paciente_portal)):
    db = get_db()
    c = _cita_del_paciente(p, cita_id)
    libre = next((x for x in _libres(data.inicio[:10], c["especialista_id"], c.get("duracion", 30), c["sede_id"])
                  if x["inicio"] == data.inicio), None)
    if not libre:
        raise HTTPException(409, {"problemas": ["Ese horario ya no está libre. Elige otro."]})
    body = CitaIn(paciente_id=p["_id"], especialista_id=c["especialista_id"], consultorio_id=libre["consultorios"][0]["id"],
                  inicio=data.inicio, duracion=c.get("duracion", 30), tipo=c["tipo"], nota_admin=c.get("nota_admin", ""))
    problemas = validar_cita(c["sede_id"], body, excluir_id=cita_id)
    if problemas:
        raise HTTPException(409, {"problemas": problemas})
    detalle = f"{c['inicio'].replace('T', ' ')} → {data.inicio.replace('T', ' ')} (por el paciente, desde el portal)"
    db.citas.update_one({"_id": cita_id}, {
        "$set": {"inicio": data.inicio, "fin": iso(dt(data.inicio) + timedelta(minutes=body.duracion)),
                 "consultorio_id": body.consultorio_id, "estado": "confirmada"},
        "$push": {"historial": evento(PACIENTE, "Reprogramada", detalle)},
    })
    db.mensajes.delete_many({"cita_id": cita_id, "estado": "pendiente"})
    veces = sum(1 for x in db.citas.find({"paciente_id": p["_id"]}) for h in x.get("historial", []) if h["accion"] == "Reprogramada")
    if veces >= 2:
        nuevo_caso(c["sede_id"], p["_id"], "Reagendó", c["especialista_id"], cita_origen_id=cita_id,
                   fecha_origen=data.inicio, detalle=f"{veces} reagendamientos", usuario="Portal del paciente")
    return _datos_portal(db.pacientes.find_one({"_id": p["_id"]}))


def _link_whatsapp(texto: str) -> str:
    from urllib.parse import quote
    return f"https://wa.me/{WA_CLINICA}?text={quote(texto)}"


class PortalCancelarIn(BaseModel):
    motivo: str = ""


@app.post("/api/portal/citas/{cita_id}/solicitar-cancelacion")
def portal_cancelar(cita_id: str, data: PortalCancelarIn, p: dict = Depends(paciente_portal)):
    """No cancela sola: anota la solicitud para recepción y arma el WhatsApp para hablar con la recepcionista."""
    c = _cita_del_paciente(p, cita_id)
    en = p.get("idioma") == "en"
    ini = dt(c["inicio"])
    esp = (get_db().usuarios.find_one({"_id": c["especialista_id"]}) or {}).get("nombre", "")
    fecha = f"{plantillas.fecha_larga(ini, 'en' if en else 'es')} {'at' if en else 'a las'} {plantillas.hora_corta(ini, 'en' if en else 'es')}"
    detalle = f"Pide cancelar la cita del {plantillas.fecha_larga(ini)} {plantillas.hora_corta(ini)}" + (f" · Motivo: {data.motivo}" if data.motivo else "")
    nuevo_caso(c["sede_id"], p["_id"], "Solicitud del paciente", c["especialista_id"], cita_origen_id=cita_id,
               fecha_origen=iso(ahora()), detalle=detalle, usuario="Portal del paciente")
    if en:
        texto = f"Hi, I'm {p['nombre']} (ID {p['documento']}). I need to cancel my appointment on {fecha} with {esp}." + (f" Reason: {data.motivo}." if data.motivo else "")
    else:
        texto = f"Hola, soy {p['nombre']} (CC {p['documento']}). Necesito cancelar mi cita del {fecha} con {esp}." + (f" Motivo: {data.motivo}." if data.motivo else "")
    return {"whatsapp": _link_whatsapp(texto), **_datos_portal(p)}


def _solicitud_diagnostico(p: dict, sede_id: str) -> dict:
    db = get_db()
    esp = db.usuarios.find_one({"roles": "especialista", "sedes": sede_id, "activo": True})
    nuevo_caso(sede_id, p["_id"], "Solicitud del paciente", esp["_id"], fecha_origen=iso(ahora()),
               detalle="Pide cita de diagnóstico", usuario="Portal del paciente")
    if p.get("idioma") == "en":
        texto = f"Hi, I'm {p['nombre']} (ID {p['documento']}). I'd like to book a diagnosis appointment. My email is {p.get('correo', '')}."
    else:
        texto = f"Hola, soy {p['nombre']} (CC {p['documento']}). Quiero pedir una cita de diagnóstico. Mi correo es {p.get('correo', '')}."
    return {"whatsapp": _link_whatsapp(texto)}


class PortalSedeIn(BaseModel):
    sede_id: str = "sede_poblado"


@app.post("/api/portal/diagnostico")
def portal_diagnostico(data: PortalSedeIn, p: dict = Depends(paciente_portal)):
    return {**_solicitud_diagnostico(p, data.sede_id), **_datos_portal(p)}


class PortalRegistroIn(BaseModel):
    cedula: str = Field(min_length=4)
    nombre: str = Field(min_length=3)
    correo: str = Field(min_length=5)
    telefono: str = Field(min_length=7)
    idioma: Literal["es", "en"] = "es"
    sede_id: str = "sede_poblado"


@app.post("/api/portal/registro", status_code=201)
def portal_registro(data: PortalRegistroIn):
    """Persona nueva: se inscribe con lo básico y pide la cita de diagnóstico (la agenda la recepcionista)."""
    db = get_db()
    if db.pacientes.find_one({"documento": data.cedula.strip()}):
        raise HTTPException(409, {"problemas": ["Ya estás registrado. Ingresa con tu cédula y los últimos 4 dígitos de tu celular."]})
    if not db.sedes.find_one({"_id": data.sede_id}):
        raise HTTPException(404, {"problemas": ["Sede no encontrada."]})
    p = {"_id": nuevo_id("p_"), "nombre": data.nombre.strip(), "tipo_documento": "CC", "documento": data.cedula.strip(),
         "telefono": data.telefono.strip(), "correo": data.correo.strip().lower(), "idioma": data.idioma,
         "fecha_nacimiento": "", "contacto_emergencia": "", "autoriza_whatsapp": True,
         "creado": iso(ahora()), "creado_por": "Portal del paciente", "activo": True, "notas_admin": [],
         "org_id": (db.sedes.find_one({"_id": data.sede_id}) or {}).get("org_id", "org_blissens")}
    db.pacientes.insert_one(p)
    token = seguridad.nuevo_token()
    db.sesiones_paciente.insert_one({"_id": token, "paciente_id": p["_id"], "creado": iso(ahora())})
    return {"token": token, **_solicitud_diagnostico(p, data.sede_id), **_datos_portal(p)}


@app.get("/api/portal/sedes")
def portal_sedes():
    return [{"id": s["_id"], "nombre": s["nombre"], "direccion": s.get("direccion")} for s in get_db().sedes.find()]


# ================================================================ perfil Especialista
# QUÉ HACE ESTA SECCIÓN: lo que usa el especialista: sus citas del día, la historia clínica
# (que recepción nunca ve), terminar una cita con su comentario y su rendimiento.
@app.get("/api/especialista/citas")
def citas_especialista(fecha: Optional[str] = None, ctx: Contexto = Depends(solo_especialista)):
    """Sus citas del día en la sede donde entró (con datos clínicos: solo el especialista los ve)."""
    db = get_db()
    dia = fecha or ahora().strftime("%Y-%m-%d")
    citas = list(db.citas.find({"sede_id": ctx.sede["_id"], "especialista_id": ctx.usuario["_id"],
                                "inicio": {"$gte": dia, "$lt": dia + "T23:59"}}).sort("inicio"))
    return {"fecha": dia, "ahora": iso(ahora()), "citas": enriquecer_citas(citas, ctx)}


def _historia(pid: str, ctx: Contexto) -> list:
    p = get_db().pacientes.find_one({"_id": pid}) or {}
    out = []
    for n in sorted(p.get("notas_clinicas", []), key=lambda n: n["fecha"], reverse=True):
        out.append({**n, "propia": n["autor_id"] == ctx.usuario["_id"]})
    return out


@app.get("/api/pacientes/{pid}/historia-clinica")
def historia_clinica(pid: str, ctx: Contexto = Depends(solo_especialista)):
    """Ficha médica: comentarios de cita y de especialista de todos los especialistas. Recepción nunca la ve."""
    if not get_db().pacientes.find_one({"_id": pid}):
        raise HTTPException(404, "Paciente no encontrado")
    return _historia(pid, ctx)


class NotaClinicaIn(BaseModel):
    texto: str = Field(min_length=3)


def _cita_hoy(pid: str, ctx: Contexto):
    hoy = ahora().strftime("%Y-%m-%d")
    return get_db().citas.find_one({"paciente_id": pid, "sede_id": ctx.sede["_id"], "inicio": {"$gte": hoy, "$lt": hoy + "T23:59"},
                                    "estado": {"$nin": ["cancelada"]}})


@app.post("/api/pacientes/{pid}/notas-clinicas")
def agregar_nota_clinica(pid: str, data: NotaClinicaIn, ctx: Contexto = Depends(solo_especialista)):
    """Comentario de especialista: se escribe el día de la cita del paciente."""
    cita = _cita_hoy(pid, ctx)
    if not cita:
        raise HTTPException(409, {"problemas": ["Los comentarios de especialista se escriben el día de la cita del paciente."]})
    nota = {"id": nuevo_id("nc_"), "fecha": iso(ahora()), "autor_id": ctx.usuario["_id"], "autor": ctx.usuario["nombre"],
            "texto": data.texto, "tipo": "comentario", "cita_id": cita["_id"]}
    get_db().pacientes.update_one({"_id": pid}, {"$push": {"notas_clinicas": nota}})
    return _historia(pid, ctx)


@app.put("/api/pacientes/{pid}/notas-clinicas/{nid}")
def editar_nota_clinica(pid: str, nid: str, data: NotaClinicaIn, ctx: Contexto = Depends(solo_especialista)):
    """Cada especialista lee las notas de todos, pero solo edita las suyas."""
    db = get_db()
    p = db.pacientes.find_one({"_id": pid}) or {}
    nota = next((n for n in p.get("notas_clinicas", []) if n["id"] == nid), None)
    if not nota:
        raise HTTPException(404, "Nota no encontrada")
    if nota["autor_id"] != ctx.usuario["_id"]:
        raise HTTPException(403, {"problemas": ["Solo puedes editar tus propias notas."]})
    db.pacientes.update_one({"_id": pid, "notas_clinicas.id": nid},
                            {"$set": {"notas_clinicas.$.texto": data.texto, "notas_clinicas.$.editada": iso(ahora())}})
    return _historia(pid, ctx)


class TerminarIn(BaseModel):
    comentario: str = Field(min_length=3)
    procedimiento: Optional[str] = None


@app.post("/api/citas/{cita_id}/terminar")
def terminar_cita(cita_id: str, data: TerminarIn, ctx: Contexto = Depends(solo_especialista)):
    """El especialista cierra la cita (queda Atendida) dejando un comentario de cita obligatorio."""
    db = get_db()
    c = db.citas.find_one({"_id": cita_id, "sede_id": {"$in": sedes_permitidas(ctx)}})
    if not c:
        raise HTTPException(404, "Cita no encontrada")
    if c["especialista_id"] != ctx.usuario["_id"]:
        raise HTTPException(403, {"problemas": ["Solo el especialista de la cita puede terminarla."]})
    if c["estado"] != "en_sala":
        raise HTTPException(409, {"problemas": ["Solo se termina una cita con el paciente en sala (marcada como 'Llega a la cita')."]})
    procedimiento = data.procedimiento or c.get("procedimiento")
    if procedimiento not in servicios_org(ctx.sede.get("org_id")):
        raise HTTPException(409, {"problemas": ["Elige el procedimiento que se realizó."]})
    now = iso(ahora())
    db.citas.update_one({"_id": cita_id}, {
        "$set": {"estado": "atendida", "nota_clinica": data.comentario, "terminada": now, "procedimiento": procedimiento},
        "$push": {"historial": evento(ctx.usuario, "Atendida", "Cita terminada por el especialista")},
    })
    db.pacientes.update_one({"_id": c["paciente_id"]}, {"$push": {"notas_clinicas": {
        "id": nuevo_id("nc_"), "fecha": now, "autor_id": ctx.usuario["_id"], "autor": ctx.usuario["nombre"],
        "texto": data.comentario, "tipo": "cierre", "cita_id": cita_id}}})
    return ver_cita(cita_id, ctx)


# ---------------- rendimiento del especialista (mes, por sede)
def _minutos_disponibles(esp: dict, sede_id: str, desde: datetime, hasta: datetime) -> int:
    total, d = 0, desde
    while d < hasta:
        for h in esp.get("horarios", []):
            if h["sede_id"] == sede_id and h["dia"] == d.weekday():
                hi, mi = map(int, h["inicio"].split(":"))
                hf, mf = map(int, h["fin"].split(":"))
                total += (hf * 60 + mf) - (hi * 60 + mi)
        d += timedelta(days=1)
    return total


def _metricas(esp, sede_id: str, desde: datetime, hasta: datetime) -> dict:
    """Métricas de uno o varios especialistas (lista = toda la sede) entre dos fechas."""
    esps = esp if isinstance(esp, list) else [esp]
    return _metricas_sel([{"especialista_id": {"$in": [e["_id"] for e in esps]}, "sede_id": sede_id}],
                         [(e, sede_id) for e in esps], desde, hasta)


def _metricas_sel(clausulas: list, disp: list, desde: datetime, hasta: datetime) -> dict:
    """Métricas de una selección: cláusulas de citas (sede entera o especialista en una sede)
    y los pares (especialista, sede) cuyas horas disponibles cuentan para la ocupación."""
    db = get_db()
    now = ahora()
    filtro = {"$or": clausulas} if clausulas else {"_id": "__ninguna__"}
    citas = list(db.citas.find({**filtro, "inicio": {"$gte": iso(desde), "$lt": iso(hasta)}}))
    pasadas = [c for c in citas if c["inicio"] < iso(now)]
    reag = sum(1 for c in citas for h in c.get("historial", []) if h["accion"] == "Reprogramada")
    conteo = {"asistio": sum(c["estado"] in ("atendida", "en_sala") for c in pasadas),
              "no_asistio": sum(c["estado"] == "no_asistio" for c in pasadas),
              "cancelo": sum(c["estado"] == "cancelada" for c in pasadas),
              "reagendo": reag}
    ocupadas = sum(c.get("duracion", 30) for c in citas if c["estado"] in ESTADOS_ACTIVOS)
    disponibles = sum(_minutos_disponibles(e, s, desde, hasta) for e, s in disp)
    atendidas = [c for c in citas if c["estado"] == "atendida"]
    # tramos del periodo: horas (día), días (semana) o semanas (mes)
    dias = (hasta - desde).days
    paso = timedelta(hours=1) if dias <= 1 else timedelta(days=1) if dias <= 7 else timedelta(days=7)
    semanas = []
    w = desde + (timedelta(hours=8) if dias <= 1 else timedelta(0))
    fin_periodo = desde + timedelta(hours=18) if dias <= 1 else hasta
    while w < fin_periodo:
        fin = min(w + paso, fin_periodo)
        semanas.append({"desde": iso(w), "atendidos": sum(iso(w) <= c["inicio"] < iso(fin) for c in atendidas)})
        w = fin
    # avance promedio del plan de sus pacientes
    pids = {c["paciente_id"] for c in citas}
    avances = []
    # una sola consulta para las citas atendidas de todos los pacientes del periodo
    hechas = {x["_id"]: x["n"] for x in db.citas.aggregate([
        {"$match": {"paciente_id": {"$in": list(pids)}, "estado": "atendida"}}, {"$group": {"_id": "$paciente_id", "n": {"$sum": 1}}}])}
    for p in db.pacientes.find({"_id": {"$in": list(pids)}, "plan": {"$exists": True}}, {"plan": 1}):
        cumplidas = hechas.get(p["_id"], 0)
        total = max(p["plan"].get("total_citas", 0), cumplidas)
        if total:
            avances.append(cumplidas * 100 / total)
    conteo_proc = {}
    for c in atendidas:
        nombre = c.get("procedimiento") or "Sin registrar"
        conteo_proc[nombre] = conteo_proc.get(nombre, 0) + 1
    pct_proc = _porcentajes(conteo_proc) if conteo_proc else {}
    tratamientos = sorted(({"nombre": k, "n": v, "pct": pct_proc[k]} for k, v in conteo_proc.items()), key=lambda x: -x["n"])
    return {
        "tratamientos": tratamientos,
        "total_tratamientos": len(atendidas),
        "atendidos": len(atendidas),
        "programadas": sum(c["estado"] != "cancelada" for c in citas),
        "restantes": sum(c["estado"] in ("por_confirmar", "confirmada") and c["inicio"] >= iso(now) for c in citas),
        "asistencia": {"conteos": conteo, "porcentajes": _porcentajes(conteo)},
        "ocupacion": round(ocupadas * 100 / disponibles) if disponibles else 0,
        "nuevos": sum(c["tipo"] == "Valoración" for c in atendidas),
        "avance_promedio": round(sum(avances) / len(avances)) if avances else 0,
        "seguimientos_abiertos": db.seguimientos.count_documents({**filtro, "estado": {"$in": ABIERTOS}}),
        "semanas": semanas,
    }


def _periodo(periodo: str, fecha: Optional[str]):
    """Rango del periodo (día, semana o mes) que contiene la fecha, y el rango anterior para comparar."""
    f = datetime.fromisoformat((fecha or ahora().strftime("%Y-%m-%d"))[:10] + "T00:00")
    if periodo == "dia":
        return f, f + timedelta(days=1), f - timedelta(days=1)
    if periodo == "semana":
        lunes = f - timedelta(days=f.weekday())
        return lunes, lunes + timedelta(days=7), lunes - timedelta(days=7)
    desde = f.replace(day=1)
    hasta = (desde + timedelta(days=32)).replace(day=1)
    return desde, hasta, (desde - timedelta(days=1)).replace(day=1)


@app.get("/api/especialista/rendimiento")
def rendimiento(periodo: Literal["dia", "semana", "mes"] = "mes", fecha: Optional[str] = None, mes: Optional[str] = None,
                ctx: Contexto = Depends(solo_especialista)):
    """Métricas propias (día, semana o mes) comparadas con el periodo anterior, por cada sede donde trabaja."""
    db = get_db()
    esp = db.usuarios.find_one({"_id": ctx.usuario["_id"]})
    if mes and not fecha:
        fecha = mes + "-01"
    desde, hasta, antes = _periodo(periodo, fecha)
    sedes = {s["_id"]: s["nombre"] for s in db.sedes.find({"_id": {"$in": esp["sedes"]}})}
    return {
        "periodo": periodo, "desde": iso(desde)[:10], "hasta": iso(hasta)[:10],
        "sedes": [{"id": sid, "nombre": sedes.get(sid, sid), "actual": _metricas(esp, sid, desde, hasta),
                   "anterior": _metricas(esp, sid, antes, desde)} for sid in esp["sedes"]],
    }


@app.get("/api/sede/rendimiento")
def rendimiento_sede(periodo: Literal["dia", "semana", "mes"] = "mes", fecha: Optional[str] = None, ctx: Contexto = Depends(solo_admin)):
    """Administración: la sede en general y cada especialista, en el periodo elegido."""
    db = get_db()
    desde, hasta, antes = _periodo(periodo, fecha)
    sid = ctx.sede["_id"]
    esps = list(db.usuarios.find({"roles": "especialista", "activo": True, "sedes": sid}).sort("nombre"))
    return {
        "periodo": periodo, "desde": iso(desde)[:10], "hasta": iso(hasta)[:10], "sede": ctx.sede["nombre"],
        "general": {"actual": _metricas(esps, sid, desde, hasta), "anterior": _metricas(esps, sid, antes, desde)},
        "especialistas": [{"id": e["_id"], "nombre": e["nombre"], "color": e.get("color"),
                           "actual": _metricas(e, sid, desde, hasta), "anterior": _metricas(e, sid, antes, desde)} for e in esps],
    }


# ---------------- Mi horario: el especialista organiza su agenda dentro del horario de la sede
# CÓMO FUNCIONA EL HORARIO (explicado fácil):
#   1. Cada sede tiene un horario de atención (ej.: lunes a viernes 8:00–17:00). Fuera de eso, todo cerrado.
#   2. Cada especialista dice qué días y franjas atiende en cada sede (siempre dentro del horario de la sede).
#   3. Además puede "quitar" horas o días (bloqueos), como en un calendario: vacaciones, diligencias…
#   4. No puede quitar un horario donde ya hay una cita: primero hay que reagendarla.
#   Lo que queda libre es lo que se ofrece al agendar (ver `_agenda_dia` en la sección de citas).
DIAS_NOMBRE = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def _esp_editable(ctx: Contexto, eid: str) -> dict:
    """Cada especialista maneja su horario; la administración también el de los especialistas de sus sedes."""
    db = get_db()
    e = db.usuarios.find_one({"_id": eid, "roles": "especialista", "activo": True})
    if not e:
        raise HTTPException(404, "Especialista no encontrado")
    if eid == ctx.usuario["_id"]:
        return e
    if "dueno" in ctx.usuario["roles"] and e.get("org_id") == ctx.usuario.get("org_id"):
        return e
    if "admin_sede" in ctx.usuario["roles"] and set(e["sedes"]) & set(ctx.usuario["sedes"]):
        return e
    raise HTTPException(403, "Solo puedes cambiar tu propio horario")


def _citas_futuras(eid: str, sede_id: Optional[str] = None) -> list:
    q = {"especialista_id": eid, "estado": {"$in": ["por_confirmar", "confirmada"]}, "inicio": {"$gt": iso(ahora())}}
    if sede_id:
        q["sede_id"] = sede_id
    return list(get_db().citas.find(q).sort("inicio"))


def _horario_publico(e: dict, ctx: Contexto) -> dict:
    db = get_db()
    sedes = [s for s in db.sedes.find({"_id": {"$in": e["sedes"]}}).sort("nombre")]
    nombres = {s["_id"]: s["nombre"] for s in sedes}
    bloqueos = db.bloqueos.find({"especialista_id": e["_id"], "fin": {"$gt": iso(ahora())}}).sort("inicio")
    return {
        "especialista": {"id": e["_id"], "nombre": e["nombre"], "color": e.get("color")},
        "sedes": [{"id": s["_id"], "nombre": s["nombre"], "horario": s.get("horario") or HORARIO_SEDE,
                   "horario_texto": plantillas.texto_horario(s.get("horario")),
                   "bloques": sorted([h for h in e.get("horarios", []) if h["sede_id"] == s["_id"]], key=lambda h: (h["dia"], h["inicio"]))}
                  for s in sedes],
        "bloqueos": [{"id": b["_id"], "inicio": b["inicio"], "fin": b["fin"], "motivo": b.get("motivo", ""),
                      "sede_id": b.get("sede_id"), "sede": nombres.get(b.get("sede_id"), "Todas sus sedes"),
                      "creado_por": b.get("creado_por")} for b in bloqueos],
    }


@app.get("/api/horario")
def ver_horario(especialista: Optional[str] = None, ctx: Contexto = Depends(solo_especialista)):
    e = _esp_editable(ctx, especialista or ctx.usuario["_id"])
    out = _horario_publico(e, ctx)
    if es_admin(ctx):  # puede elegir a otros especialistas de sus sedes
        perm = sedes_permitidas(ctx)
        out["especialistas"] = [{"id": u["_id"], "nombre": u["nombre"]} for u in
                                get_db().usuarios.find({"roles": "especialista", "activo": True, "sedes": {"$in": perm}}).sort("nombre")]
    return out


class BloqueSemanaIn(BaseModel):
    dia: int = Field(ge=0, le=6)
    inicio: str = Field(min_length=5, max_length=5)
    fin: str = Field(min_length=5, max_length=5)


class SemanaIn(BaseModel):
    sede_id: str
    bloques: list[BloqueSemanaIn]


def _problema_cita(c: dict, texto: str) -> str:
    p = get_db().pacientes.find_one({"_id": c["paciente_id"]}) or {}
    cuando = plantillas.fecha_larga(dt(c["inicio"]), "es")
    return f"{texto}: {p.get('nombre', 'paciente')}, {cuando} a las {c['inicio'][11:]}. Reagéndala primero."


@app.put("/api/horario/{eid}/semana")
def guardar_semana(eid: str, data: SemanaIn, ctx: Contexto = Depends(solo_especialista)):
    """Horario semanal en una sede. Solo dentro del horario de la sede y sin dejar por fuera citas ya agendadas."""
    db = get_db()
    e = _esp_editable(ctx, eid)
    if data.sede_id not in e["sedes"]:
        raise HTTPException(409, {"problemas": ["El especialista no trabaja en esa sede."]})
    sede = db.sedes.find_one({"_id": data.sede_id})
    problemas = []
    for b in data.bloques:
        f = _franja_sede(sede, b.dia)
        if not b.inicio < b.fin:
            problemas.append(f"El {DIAS_NOMBRE[b.dia]}: la hora final debe ser después de la inicial.")
        elif not f:
            problemas.append(f"La sede {sede['nombre']} no abre los {DIAS_NOMBRE[b.dia]}.")
        elif b.inicio < f[0] or b.fin > f[1]:
            problemas.append(f"El {DIAS_NOMBRE[b.dia]} la sede atiende de {f[0]} a {f[1]}: el horario debe quedar dentro.")
    nuevos = [{"sede_id": data.sede_id, "dia": b.dia, "inicio": b.inicio, "fin": b.fin} for b in data.bloques]
    for c in _citas_futuras(eid, data.sede_id):
        ini, fin = dt(c["inicio"]), dt(c["fin"])
        if not any(h["dia"] == ini.weekday() and h["inicio"] <= ini.strftime("%H:%M") and fin.strftime("%H:%M") <= h["fin"] for h in nuevos):
            problemas.append(_problema_cita(c, "Ese cambio deja por fuera una cita agendada"))
            break
    if problemas:
        raise HTTPException(409, {"problemas": list(dict.fromkeys(problemas))})
    otros = [h for h in e.get("horarios", []) if h["sede_id"] != data.sede_id]
    db.usuarios.update_one({"_id": eid}, {"$set": {"horarios": otros + nuevos}})
    return _horario_publico(db.usuarios.find_one({"_id": eid}), ctx)


class BloqueoIn(BaseModel):
    fecha: str = Field(min_length=10, max_length=10)
    hasta_fecha: Optional[str] = None  # varios días seguidos (vacaciones)
    todo_el_dia: bool = True
    desde: str = "00:00"
    hasta: str = "23:59"
    motivo: str = ""
    sede_id: Optional[str] = None  # None = en todas sus sedes


@app.post("/api/horario/{eid}/bloqueos", status_code=201)
def crear_bloqueo(eid: str, data: BloqueoIn, ctx: Contexto = Depends(solo_especialista)):
    """Quita horas o días de la agenda (como en un calendario). No se puede donde ya hay una cita: primero se reagenda."""
    db = get_db()
    e = _esp_editable(ctx, eid)
    fin_fecha = data.hasta_fecha or data.fecha
    inicio = data.fecha + "T" + ("00:00" if data.todo_el_dia else data.desde)
    fin = fin_fecha + "T" + ("23:59" if data.todo_el_dia else data.hasta)
    if fin <= inicio:
        raise HTTPException(409, {"problemas": ["El final debe ser después del inicio."]})
    if fin <= iso(ahora()):
        raise HTTPException(409, {"problemas": ["Ese horario ya pasó."]})
    if data.sede_id and data.sede_id not in e["sedes"]:
        raise HTTPException(409, {"problemas": ["El especialista no trabaja en esa sede."]})
    q = {"especialista_id": eid, "estado": {"$in": ["por_confirmar", "confirmada", "en_sala"]}, "inicio": {"$lt": fin}, "fin": {"$gt": inicio}}
    if data.sede_id:
        q["sede_id"] = data.sede_id
    citas = list(db.citas.find(q).sort("inicio"))
    if citas:
        extra = f" (y {len(citas) - 1} más)" if len(citas) > 1 else ""
        raise HTTPException(409, {"problemas": [_problema_cita(citas[0], "En ese horario hay una cita") + extra]})
    db.bloqueos.insert_one({"_id": nuevo_id("b_"), "especialista_id": eid, "sede_id": data.sede_id, "inicio": inicio, "fin": fin,
                            "motivo": data.motivo.strip(), "creado_por": ctx.usuario["nombre"], "creado": iso(ahora())})
    return _horario_publico(db.usuarios.find_one({"_id": eid}), ctx)


@app.delete("/api/horario/{eid}/bloqueos/{bid}")
def quitar_bloqueo(eid: str, bid: str, ctx: Contexto = Depends(solo_especialista)):
    """Devuelve esas horas a la agenda."""
    db = get_db()
    e = _esp_editable(ctx, eid)
    if not db.bloqueos.delete_one({"_id": bid, "especialista_id": eid}).deleted_count:
        raise HTTPException(404, "Bloqueo no encontrado")
    return _horario_publico(e, ctx)


# ---------------- administración: varias sedes y especialistas a la vez (Citas y Rendimiento)
# QUÉ HACE ESTA SECCIÓN: los administradores pueden ver varias sedes y especialistas al mismo tiempo.
# La pantalla manda lo que está "encendido" (sedes enteras y pares especialista@sede) y aquí se suman.
def _opciones_admin(ctx: Contexto):
    """Sedes visibles y especialistas activos en ellas (con las sedes donde atiende cada uno)."""
    db = get_db()
    perm = sedes_permitidas(ctx)
    sedes = [sede_publica(s) for s in db.sedes.find({"_id": {"$in": perm}}).sort("nombre")]
    esps = [{"id": u["_id"], "nombre": u["nombre"], "color": u.get("color"), "especialidad": u.get("especialidad"),
             "sedes": [x for x in u["sedes"] if x in perm], "yo": u["_id"] == ctx.usuario["_id"]}
            for u in db.usuarios.find({"roles": "especialista", "activo": True, "sedes": {"$in": perm}}).sort("nombre")]
    return perm, sedes, esps


def _seleccion(sedes: str, pares: str, perm: list):
    """sedes = "a,b" (sedes enteras) · pares = "especialista@sede,…" (un especialista en una sede)."""
    sel = [x for x in (sedes or "").split(",") if x in perm]
    prs = []
    for p in (pares or "").split(","):
        if "@" in p:
            e, sd = p.split("@", 1)
            if sd in perm and sd not in sel and (e, sd) not in prs:
                prs.append((e, sd))
    clausulas = [{"sede_id": x} for x in sel] + [{"especialista_id": e, "sede_id": sd} for e, sd in prs]
    return sel, prs, clausulas


@app.get("/api/admin/citas")
def citas_admin(fecha: Optional[str] = None, sedes: str = "", pares: str = "", ctx: Contexto = Depends(solo_admin)):
    """Citas del día de las sedes y especialistas elegidos (cada administración solo ve sus sedes)."""
    db = get_db()
    perm, op_sedes, op_esps = _opciones_admin(ctx)
    dia = fecha or ahora().strftime("%Y-%m-%d")
    _, _, clausulas = _seleccion(sedes, pares, perm)
    citas = list(db.citas.find({"$or": clausulas, "inicio": {"$gte": dia, "$lt": dia + "T23:59"}}).sort("inicio")) if clausulas else []
    return {"fecha": dia, "ahora": iso(ahora()), "citas": enriquecer_citas(citas, ctx), "sedes": op_sedes, "especialistas": op_esps}


@app.get("/api/admin/rendimiento")
def rendimiento_admin(periodo: Literal["dia", "semana", "mes"] = "mes", fecha: Optional[str] = None, sedes: str = "", pares: str = "",
                      ctx: Contexto = Depends(solo_admin)):
    """Rendimiento sumado de lo que esté activo: sedes enteras y/o especialistas en una sede."""
    db = get_db()
    perm, op_sedes, op_esps = _opciones_admin(ctx)
    desde, hasta, antes = _periodo(periodo, fecha)
    sel, prs, clausulas = _seleccion(sedes, pares, perm)
    docs = {u["_id"]: u for u in db.usuarios.find({"roles": "especialista", "sedes": {"$in": perm}})}
    disp = [(u, x) for x in sel for u in docs.values() if x in u["sedes"] and u.get("activo", True)]
    disp += [(docs[e], x) for e, x in prs if e in docs]

    def de_sede(x):
        return [{"sede_id": x}], [(u, x) for u in docs.values() if x in u["sedes"] and u.get("activo", True)]

    por_sede = {}
    for sd in op_sedes:
        m = _metricas_sel(*de_sede(sd["id"]), desde, hasta)
        por_sede[sd["id"]] = {"atendidos": m["atendidos"], "programadas": m["programadas"], "ocupacion": m["ocupacion"],
                              "asistencia": m["asistencia"]["porcentajes"]["asistio"]}
    return {
        "periodo": periodo, "desde": iso(desde)[:10], "hasta": iso(hasta)[:10],
        "actual": _metricas_sel(clausulas, disp, desde, hasta), "anterior": _metricas_sel(clausulas, disp, antes, desde),
        "sedes": op_sedes, "especialistas": op_esps, "por_sede": por_sede,
    }


# ---------------- historia médica (enlace al CRM odontológico) y procedimiento de la cita
class HistoriaUrlIn(BaseModel):
    url: str = Field(min_length=8, max_length=500)


@app.put("/api/pacientes/{pid}/historia-medica")
def asignar_historia_medica(pid: str, data: HistoriaUrlIn, ctx: Contexto = Depends(solo_especialista)):
    """El especialista asigna el enlace a la historia clínica del paciente en el CRM del consultorio."""
    url = data.url.strip()
    if not (url.startswith("https://") or url.startswith("http://")):
        raise HTTPException(422, {"problemas": ["El enlace debe empezar por https://"]})
    r = get_db().pacientes.update_one({"_id": pid}, {"$set": {"historia_url": url, "historia_url_por": ctx.usuario["nombre"]}})
    if not r.matched_count:
        raise HTTPException(404, "Paciente no encontrado")
    return {"historia_url": url}


class ProcedimientoIn(BaseModel):
    procedimiento: str


@app.put("/api/citas/{cita_id}/procedimiento")
def guardar_procedimiento(cita_id: str, data: ProcedimientoIn, ctx: Contexto = Depends(solo_especialista)):
    if data.procedimiento not in servicios_org(ctx.sede.get("org_id")):
        raise HTTPException(422, {"problemas": ["Procedimiento no válido."]})
    db = get_db()
    c = db.citas.find_one({"_id": cita_id, "sede_id": ctx.sede["_id"], "especialista_id": ctx.usuario["_id"]})
    if not c:
        raise HTTPException(404, "Cita no encontrada")
    db.citas.update_one({"_id": cita_id}, {"$set": {"procedimiento": data.procedimiento}})
    return {"procedimiento": data.procedimiento}


@app.get("/api/pacientes/{pid}/atencion")
def atencion_especialista(pid: str, ctx: Contexto = Depends(solo_especialista)):
    """Datos de la sección del especialista en la ficha: su cita de hoy, procedimiento sugerido y enlace de historia médica."""
    db = get_db()
    p = db.pacientes.find_one({"_id": pid})
    if not p:
        raise HTTPException(404, "Paciente no encontrado")
    hoy = ahora().strftime("%Y-%m-%d")
    cita = db.citas.find_one({"paciente_id": pid, "sede_id": {"$in": sedes_permitidas(ctx)}, "especialista_id": ctx.usuario["_id"],
                              "inicio": {"$gte": hoy, "$lt": hoy + "T23:59"}, "estado": {"$ne": "cancelada"}})
    hay_cita_hoy = bool(db.citas.find_one({"paciente_id": pid, "sede_id": ctx.sede["_id"], "inicio": {"$gte": hoy, "$lt": hoy + "T23:59"},
                                           "estado": {"$ne": "cancelada"}}))
    return {
        "historia_url": p.get("historia_url"),
        "cita": enriquecer_citas([cita], ctx)[0] if cita else None,
        "procedimiento_sugerido": servicio_sugerido(cita["tipo"], p) if cita else None,
        "puede_comentar": hay_cita_hoy,
        "servicios": servicios_org(ctx.sede.get("org_id")),
    }


@app.delete("/api/pacientes/{pid}/historia-medica")
def quitar_historia_medica(pid: str, ctx: Contexto = Depends(solo_especialista)):
    """Quita el enlace de la historia clínica (se borra definitivamente)."""
    r = get_db().pacientes.update_one({"_id": pid}, {"$unset": {"historia_url": "", "historia_url_por": ""}})
    if not r.matched_count:
        raise HTTPException(404, "Paciente no encontrado")
    return {"historia_url": None}


# ================================================================ administración
# QUÉ HACE ESTA SECCIÓN: Oficina (solo el administrador de organización): usuarios, sedes y
# tratamientos. Los usuarios nunca se borran: se desactivan, para conservar quién trabajó.
def _org(ctx: Contexto) -> str:
    return ctx.sede.get("org_id", "org_blissens")


def _usuario_publico(u: dict) -> dict:
    return {"id": u["_id"], "nombre": u["nombre"], "correo": u.get("correo"), "roles": u["roles"],
            "rol": rol_principal(u["roles"]), "sedes": u["sedes"], "activo": u.get("activo", True),
            "bloqueado": bool(u.get("bloqueado")), "especialidad": u.get("especialidad"), "color": u.get("color"),
            "celular": u.get("celular", "")}


@app.get("/api/avisos/bloqueos")
def avisos_bloqueos(ctx: Contexto = Depends(contexto)):
    """Franja bajo la barra: cuentas bloqueadas que este administrador debe gestionar (cambiar clave)."""
    if not es_admin(ctx):
        return []
    db = get_db()
    q = {"activo": True, "bloqueado": True, "org_id": ctx.usuario.get("org_id")}
    if "dueno" not in ctx.usuario["roles"]:
        q["sedes"] = {"$in": ctx.usuario["sedes"]}
    return [_usuario_publico(u) for u in db.usuarios.find(q).sort("nombre")]


@app.get("/api/usuarios")
def listar_usuarios(ctx: Contexto = Depends(solo_dueno)):
    """Oficina: todo el equipo de la organización (solo el administrador de organización)."""
    db = get_db()
    q = {"org_id": ctx.usuario.get("org_id")}
    if "dueno" not in ctx.usuario["roles"]:
        q["sedes"] = {"$in": ctx.usuario["sedes"]}
    return [_usuario_publico(u) for u in db.usuarios.find(q).sort([("activo", -1), ("nombre", 1)])]


ROLES_VALIDOS = {"recepcionista", "especialista", "admin_sede", "dueno"}


class UsuarioIn(BaseModel):
    nombre: str = Field(min_length=3)
    correo: str = Field(min_length=5)
    roles: list[str] = Field(min_length=1)
    sedes: list[str] = Field(min_length=1)
    especialidad: str = ""
    celular: str = ""
    clave: Optional[str] = None
    activo: bool = True


def _validar_usuario(data: UsuarioIn, ctx: Contexto, excluir: Optional[str] = None):
    db = get_db()
    problemas = []
    roles = set(data.roles)
    if not roles <= ROLES_VALIDOS:
        problemas.append("Rol no válido.")
    if "recepcionista" in roles and len(roles) > 1:
        problemas.append("La recepcionista no combina otros roles.")
    if roles & {"admin_sede", "dueno"} and "especialista" not in roles:
        roles.add("especialista")  # los administradores también atienden
    org_sedes = set(db.sedes.distinct("_id", {"org_id": ctx.usuario.get("org_id")}))
    if not set(data.sedes) <= org_sedes:
        problemas.append("Alguna sede no es de la organización.")
    correo = data.correo.strip().lower()
    if "@" not in correo:
        problemas.append("El correo no es válido.")
    if db.usuarios.find_one({"correo": correo, "_id": {"$ne": excluir}}):
        problemas.append("Ese correo ya está en uso.")
    if problemas:
        raise HTTPException(409, {"problemas": problemas})
    orden = [r for r in ("dueno", "admin_sede", "especialista", "recepcionista") if r in roles]
    return correo, orden


def _horario_base(sedes: list) -> list:
    return [{"sede_id": s, "dia": d, "inicio": a, "fin": b} for s in sedes for d in range(5)
            for a, b in (("08:00", "12:00"), ("13:00", "17:00"))]


@app.post("/api/usuarios", status_code=201)
def crear_usuario(data: UsuarioIn, ctx: Contexto = Depends(solo_dueno)):
    correo, roles = _validar_usuario(data, ctx)
    if not data.clave or len(data.clave) < 6:
        raise HTTPException(409, {"problemas": ["La clave debe tener al menos 6 caracteres."]})
    u = {"_id": nuevo_id("u_"), "nombre": data.nombre.strip(), "correo": correo, "roles": roles, "sedes": data.sedes,
         "celular": data.celular.strip(),
         "org_id": ctx.usuario.get("org_id"), "activo": True, "clave": seguridad.cifrar_clave(data.clave),
         "creado": iso(ahora()), "creado_por": ctx.usuario["nombre"]}
    if "especialista" in roles:
        u.update({"especialidad": data.especialidad or "Odontología general", "color": "#4C7A64",
                  "horarios": _horario_base(data.sedes)})
    get_db().usuarios.insert_one(u)
    return _usuario_publico(u)


@app.put("/api/usuarios/{uid}")
def editar_usuario(uid: str, data: UsuarioIn, ctx: Contexto = Depends(solo_dueno)):
    """Modifica o desactiva (nunca elimina: queda el registro de quienes trabajaron en la organización)."""
    db = get_db()
    u = db.usuarios.find_one({"_id": uid, "org_id": ctx.usuario.get("org_id")})
    if not u:
        raise HTTPException(404, "Usuario no encontrado")
    if uid == ctx.usuario["_id"] and (not data.activo or "dueno" not in data.roles):
        raise HTTPException(409, {"problemas": ["No puedes quitarte tu propio acceso de administración."]})
    correo, roles = _validar_usuario(data, ctx, excluir=uid)
    cambios = {"nombre": data.nombre.strip(), "correo": correo, "roles": roles, "sedes": data.sedes, "activo": data.activo,
               "celular": data.celular.strip()}
    if "especialista" in roles:
        cambios["especialidad"] = data.especialidad or u.get("especialidad") or "Odontología general"
        horarios = [h for h in u.get("horarios", []) if h["sede_id"] in data.sedes]
        nuevas = [s for s in data.sedes if s not in {h["sede_id"] for h in horarios}]
        cambios["horarios"] = horarios + _horario_base(nuevas)
        cambios.setdefault("color", u.get("color") or "#4C7A64")
    db.usuarios.update_one({"_id": uid}, {"$set": cambios})
    if not data.activo:
        db.sesiones.delete_many({"usuario_id": uid})
    return _usuario_publico(db.usuarios.find_one({"_id": uid}))


class ClaveIn(BaseModel):
    clave: str = Field(min_length=6)


@app.post("/api/usuarios/{uid}/clave")
def cambiar_clave_usuario(uid: str, data: ClaveIn, ctx: Contexto = Depends(solo_admin)):
    """Cambiar clave de usuario: desbloquea la cuenta y cierra el aviso para todos los administradores."""
    db = get_db()
    q = {"_id": uid, "org_id": ctx.usuario.get("org_id")}
    if "dueno" not in ctx.usuario["roles"]:
        q["sedes"] = {"$in": ctx.usuario["sedes"]}
    u = db.usuarios.find_one(q)
    if not u:
        raise HTTPException(404, "Usuario no encontrado")
    db.usuarios.update_one({"_id": uid}, {"$set": {"clave": seguridad.cifrar_clave(data.clave), "bloqueado": False}})
    db.intentos.delete_one({"_id": u.get("correo")})
    db.sesiones.delete_many({"usuario_id": uid})
    db.notificaciones.update_many({"tipo": "bloqueo", "usuario_bloqueado_id": uid}, {"$set": {"resuelta": True, "leida": True}})
    return _usuario_publico(db.usuarios.find_one({"_id": uid}))


# ---------------- configuración de la organización: sedes y tratamientos
def sede_publica(s: dict) -> dict:
    db = get_db()
    d = limpiar(s)
    d["consultorios"] = db.consultorios.count_documents({"sede_id": s["_id"], "activo": {"$ne": False}})
    d["horario"] = s.get("horario") or HORARIO_SEDE
    d["horario_texto"] = plantillas.texto_horario(d["horario"])
    d["usa_celular_org"] = s.get("usa_celular_org", True)
    d["especialistas"] = db.usuarios.count_documents({"roles": "especialista", "activo": True, "sedes": s["_id"]})
    return d


@app.get("/api/config")
def configuracion(ctx: Contexto = Depends(solo_dueno)):
    """Oficina: sedes y tratamientos de la organización (solo el administrador de organización)."""
    db = get_db()
    org = ctx.usuario.get("org_id")
    q = {"org_id": org}
    if "dueno" not in ctx.usuario["roles"]:
        q["_id"] = {"$in": ctx.usuario["sedes"]}
    sedes = [sede_publica(s) for s in db.sedes.find(q).sort("nombre")]
    return {"organizacion": limpiar(db.organizaciones.find_one({"_id": org}) or {"_id": org, "nombre": ""}),
            "sedes": sedes, "puede_editar": "dueno" in ctx.usuario["roles"],
            "tratamientos": [limpiar(t) for t in db.tratamientos.find({"org_id": org}).sort("orden")]}


def _celular_sedes(org: str):
    """Cada sede usa el WhatsApp de la organización o uno propio. Los recordatorios pendientes se rehacen con el número nuevo."""
    db = get_db()
    o = db.organizaciones.find_one({"_id": org}) or {}
    for s in db.sedes.find({"org_id": org}):
        celular = o.get("celular", "") if s.get("usa_celular_org", True) else s.get("celular_propio", "")
        db.sedes.update_one({"_id": s["_id"]}, {"$set": {"celular": celular}})
        db.mensajes.delete_many({"sede_id": s["_id"], "estado": "pendiente", "tipo": {"$in": ["recordatorio_7", "recordatorio_1"]}})


class OrganizacionDatosIn(BaseModel):
    nombre: str = Field(min_length=3)
    celular: str = ""


@app.put("/api/config/organizacion")
def editar_organizacion(data: OrganizacionDatosIn, ctx: Contexto = Depends(solo_dueno)):
    db = get_db()
    org = ctx.usuario.get("org_id")
    db.organizaciones.update_one({"_id": org}, {"$set": {"nombre": data.nombre.strip(), "celular": data.celular.strip()}}, upsert=True)
    _celular_sedes(org)
    return configuracion(ctx)


class HorarioSedeIn(BaseModel):
    semana: list[str] = Field(default_factory=lambda: ["08:00", "17:00"], min_length=2, max_length=2)
    sabado: Optional[list[str]] = Field(default_factory=lambda: ["08:00", "12:00"])


class SedeIn(BaseModel):
    nombre: str = Field(min_length=2)
    direccion: str = Field(min_length=5)
    ciudad: str = "Medellín, Colombia"
    consultorios: int = Field(ge=1, le=30)
    maps_url: str = ""
    usa_celular_org: bool = True
    celular_propio: str = ""
    horario: HorarioSedeIn = Field(default_factory=HorarioSedeIn)


def _datos_sede(data: SedeIn) -> dict:
    h = data.horario
    for a, b in [h.semana] + ([h.sabado] if h.sabado else []):
        if not (len(a) == 5 and len(b) == 5 and a < b):
            raise HTTPException(409, {"problemas": ["Revisa el horario: la hora de cierre debe ser después de la de apertura."]})
    if not data.usa_celular_org and len(data.celular_propio.strip()) < 7:
        raise HTTPException(409, {"problemas": ["Escribe el número de WhatsApp de la sede o usa el de la organización."]})
    maps = data.maps_url.strip() or "https://maps.google.com/?q=" + data.direccion.strip().replace(" ", "+")
    if not maps.startswith("http"):
        raise HTTPException(409, {"problemas": ["El enlace de Maps debe empezar por https://"]})
    return {"nombre": data.nombre.strip(), "direccion": data.direccion.strip(), "ciudad": data.ciudad, "maps_url": maps,
            "usa_celular_org": data.usa_celular_org, "celular_propio": data.celular_propio.strip(),
            "horario": {"semana": h.semana, "sabado": h.sabado or None}}


def _ajustar_consultorios(sede_id: str, n: int):
    db = get_db()
    todos = list(db.consultorios.find({"sede_id": sede_id}).sort("orden"))
    for i in range(len(todos) + 1, n + 1):
        db.consultorios.insert_one({"_id": f"{sede_id}_c{i}", "sede_id": sede_id, "nombre": f"Consultorio {i}", "orden": i})
    for c in db.consultorios.find({"sede_id": sede_id}):
        db.consultorios.update_one({"_id": c["_id"]}, {"$set": {"activo": c["orden"] <= n}})


@app.post("/api/config/sedes", status_code=201)
def crear_sede(data: SedeIn, ctx: Contexto = Depends(solo_dueno)):
    db = get_db()
    sid = nuevo_id("sede_")
    db.sedes.insert_one({"_id": sid, "org_id": ctx.usuario.get("org_id"), **_datos_sede(data)})
    _ajustar_consultorios(sid, data.consultorios)
    _celular_sedes(ctx.usuario.get("org_id"))
    # quien la crea queda con acceso a la nueva sede
    db.usuarios.update_one({"_id": ctx.usuario["_id"]}, {"$addToSet": {"sedes": sid}, "$push": {"horarios": {"$each": _horario_base([sid])}}})
    return configuracion(ctx)


@app.put("/api/config/sedes/{sid}")
def editar_sede(sid: str, data: SedeIn, ctx: Contexto = Depends(solo_dueno)):
    db = get_db()
    r = db.sedes.update_one({"_id": sid, "org_id": ctx.usuario.get("org_id")}, {"$set": _datos_sede(data)})
    if not r.matched_count:
        raise HTTPException(404, "Sede no encontrada")
    _ajustar_consultorios(sid, data.consultorios)
    _celular_sedes(ctx.usuario.get("org_id"))
    return configuracion(ctx)


class TratamientoIn(BaseModel):
    nombre: str = Field(min_length=3)
    descripcion: str = ""
    precio: int = Field(ge=0)
    costo: int = Field(0, ge=0)  # materiales, laboratorio e insumos: precio − costo = ganancia
    activo: bool = True


@app.post("/api/config/tratamientos", status_code=201)
def crear_tratamiento(data: TratamientoIn, ctx: Contexto = Depends(solo_dueno)):
    db = get_db()
    org = ctx.usuario.get("org_id")
    if db.tratamientos.find_one({"org_id": org, "nombre": data.nombre.strip()}):
        raise HTTPException(409, {"problemas": ["Ya existe un tratamiento con ese nombre."]})
    db.tratamientos.insert_one({"_id": nuevo_id("t_"), "org_id": org, "nombre": data.nombre.strip(), "precio": data.precio,
                                "descripcion": data.descripcion.strip(), "costo": data.costo,
                                "activo": data.activo, "orden": db.tratamientos.count_documents({"org_id": org}) + 1})
    return configuracion(ctx)


@app.put("/api/config/tratamientos/{tid}")
def editar_tratamiento(tid: str, data: TratamientoIn, ctx: Contexto = Depends(solo_dueno)):
    db = get_db()
    org = ctx.usuario.get("org_id")
    if db.tratamientos.find_one({"org_id": org, "nombre": data.nombre.strip(), "_id": {"$ne": tid}}):
        raise HTTPException(409, {"problemas": ["Ya existe un tratamiento con ese nombre."]})
    r = db.tratamientos.update_one({"_id": tid, "org_id": org},
                                   {"$set": {"nombre": data.nombre.strip(), "precio": data.precio, "activo": data.activo,
                                             "descripcion": data.descripcion.strip(), "costo": data.costo}})
    if not r.matched_count:
        raise HTTPException(404, "Tratamiento no encontrado")
    return configuracion(ctx)


# ---------------- descargar la base de datos (Oficina, solo administrador de organización)
# PARA PRINCIPIANTES: junta todas las colecciones de MongoDB de la organización y las convierte en un archivo.
# - Excel (.xlsx): un archivo con una HOJA por colección (citas, pacientes, usuarios…).
# - CSV: como CSV es una sola tabla por archivo, se entrega un .zip con un CSV por colección.
# Nunca se exportan las claves cifradas ni los tokens de sesión.
COLECCIONES_EXPORTAR = ["organizaciones", "sedes", "consultorios", "usuarios", "pacientes", "citas", "seguimientos",
                        "mensajes", "notificaciones", "tratamientos", "bloqueos"]
CAMPOS_SECRETOS = {"clave"}


def _datos_organizacion(org: str) -> dict:
    """Documentos de cada colección que pertenecen a la organización."""
    db = get_db()
    sedes = db.sedes.distinct("_id", {"org_id": org})
    usuarios = db.usuarios.distinct("_id", {"org_id": org})
    citas = db.citas.distinct("_id", {"sede_id": {"$in": sedes}})
    filtros = {
        "organizaciones": {"_id": org}, "sedes": {"org_id": org}, "consultorios": {"sede_id": {"$in": sedes}},
        "usuarios": {"org_id": org}, "pacientes": {"org_id": org}, "citas": {"sede_id": {"$in": sedes}},
        "seguimientos": {"sede_id": {"$in": sedes}}, "mensajes": {"sede_id": {"$in": sedes}},
        "notificaciones": {"$or": [{"usuario_id": {"$in": usuarios}}, {"cita_id": {"$in": citas}}]},
        "tratamientos": {"org_id": org}, "bloqueos": {"especialista_id": {"$in": usuarios}},
    }
    return {c: list(db[c].find(filtros[c])) for c in COLECCIONES_EXPORTAR}


def _tabla(docs: list) -> tuple:
    """Convierte documentos en filas: las listas y sub-documentos se escriben como texto JSON."""
    import json
    columnas = []
    for d in docs:
        for k in d:
            if k not in CAMPOS_SECRETOS and k not in columnas:
                columnas.append(k)
    if "_id" in columnas:
        columnas.remove("_id")
        columnas.insert(0, "_id")

    def celda(v):
        if v is None:
            return ""
        if isinstance(v, (dict, list)):
            return json.dumps(v, ensure_ascii=False, default=str)
        if isinstance(v, (str, int, float, bool)):
            return v
        return str(v)
    return columnas, [[celda(d.get(c)) for c in columnas] for d in docs]


@app.get("/api/exportar")
def exportar(formato: Literal["xlsx", "csv"] = "xlsx", ctx: Contexto = Depends(solo_dueno)):
    import csv
    import io
    import zipfile
    org = ctx.usuario.get("org_id")
    datos = _datos_organizacion(org)
    fecha = ahora().strftime("%Y-%m-%d")
    if formato == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        libro = Workbook()
        libro.remove(libro.active)
        for nombre, docs in datos.items():
            hoja = libro.create_sheet(nombre[:31])
            columnas, filas = _tabla(docs)
            hoja.append(columnas or ["(sin datos)"])
            for c in hoja[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", fgColor="133B30")
            for f in filas:
                hoja.append(f)
            hoja.freeze_panes = "A2"
            for i, col in enumerate(columnas, 1):  # ancho de columna aproximado
                largo = max([len(str(col))] + [len(str(f[i - 1])) for f in filas[:200]])
                hoja.column_dimensions[hoja.cell(1, i).column_letter].width = min(60, max(10, largo + 2))
        salida = io.BytesIO()
        libro.save(salida)
        return Response(salida.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="blissens_base_de_datos_{fecha}.xlsx"'})
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, docs in datos.items():
            texto = io.StringIO()
            columnas, filas = _tabla(docs)
            w = csv.writer(texto)
            w.writerow(columnas)
            w.writerows(filas)
            z.writestr(f"{nombre}.csv", "\ufeff" + texto.getvalue())  # \ufeff: Excel reconoce tildes y ñ
    return Response(salida.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="blissens_base_de_datos_{fecha}_csv.zip"'})


# ---------------- crear organización (desde el ingreso)
class OrganizacionIn(BaseModel):
    organizacion: str = Field(min_length=3)
    sede: str = Field(min_length=2)
    direccion: str = Field(min_length=5)
    consultorios: int = Field(ge=1, le=30)
    nombre: str = Field(min_length=3)
    correo: str = Field(min_length=5)
    clave: str = Field(min_length=6)


@app.post("/api/organizaciones", status_code=201)
def crear_organizacion(data: OrganizacionIn):
    """Nueva organización con su primera sede. Quien la crea es el administrador de organización (y especialista)."""
    db = get_db()
    correo = data.correo.strip().lower()
    if "@" not in correo:
        raise HTTPException(409, {"problemas": ["El correo no es válido."]})
    if db.usuarios.find_one({"correo": correo}):
        # mensaje neutro: no confirma qué correos están registrados
        raise HTTPException(409, {"problemas": ["No pudimos crear la organización con ese correo. Usa otro correo."]})
    org = nuevo_id("org_")
    sid = nuevo_id("sede_")
    db.organizaciones.insert_one({"_id": org, "nombre": data.organizacion.strip(), "creado": iso(ahora())})
    db.sedes.insert_one({"_id": sid, "nombre": data.sede.strip(), "direccion": data.direccion.strip(), "ciudad": "",
                         "org_id": org, "maps_url": "https://maps.google.com/?q=" + data.direccion.strip().replace(" ", "+"),
                         "horario": HORARIO_SEDE, "usa_celular_org": True, "celular": ""})
    _ajustar_consultorios(sid, data.consultorios)
    for i, (nombre, precio) in enumerate(TRATAMIENTOS_BASE, 1):
        db.tratamientos.insert_one({"_id": nuevo_id("t_"), "org_id": org, "nombre": nombre, "precio": precio, "activo": True, "orden": i,
                                    "descripcion": DESCRIPCIONES.get(nombre, ""), "costo": round(precio * 0.35)})
    db.usuarios.insert_one({"_id": nuevo_id("u_"), "nombre": data.nombre.strip(), "correo": correo,
                            "clave": seguridad.cifrar_clave(data.clave), "roles": ["dueno", "especialista"], "sedes": [sid],
                            "org_id": org, "activo": True, "especialidad": "Odontología general", "color": "#2F6B4F",
                            "horarios": _horario_base([sid]), "creado": iso(ahora())})
    return login(LoginIn(correo=correo, clave=data.clave))
