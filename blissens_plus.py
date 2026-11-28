"""Módulo de mejoras Plus (Asistente IA, Semáforo de riesgo y Exportación Excel)
para conectar en vivo con la base de datos de la versión de Jason (03-MVP).
"""
import io
from datetime import datetime, timedelta
from openpyxl import Workbook


def calcular_semaforo_y_recuperable(db, sede_id: str):
    """Calcula el semáforo de riesgo por paciente e ingreso recuperable en la sede."""
    citas = list(db.citas.find({"sede_id": sede_id}))
    pacientes = {p["_id"]: p for p in db.pacientes.find({})}
    segs = {s["paciente_id"]: s for s in db.seguimientos.find({"sede_id": sede_id})}

    ahora_str = datetime.now().strftime("%Y-%m-%dT%H:%M")
    citas_por_pac = {}
    for c in citas:
        citas_por_pac.setdefault(c["paciente_id"], []).append(c)

    evaluados = []
    rojos = amarillos = verdes = 0
    for pid, lista in citas_por_pac.items():
        pac = pacientes.get(pid)
        if not pac:
            continue
        lista_ord = sorted(lista, key=lambda x: x.get("inicio", ""))
        pasadas = [c for c in lista_ord if c.get("inicio", "") <= ahora_str]
        futuras = [c for c in lista_ord if c.get("inicio", "") > ahora_str and c.get("estado") in ("por_confirmar", "confirmada")]

        perdidas = sum(1 for c in pasadas if c.get("estado") in ("cancelada", "no_asistio"))
        atendidas = sum(1 for c in pasadas if c.get("estado") == "atendida")
        ultima = pasadas[-1] if pasadas else None
        proxima = futuras[0] if futuras else None

        puntos = 0
        motivos = []
        if not proxima and ultima and ultima.get("estado") in ("cancelada", "no_asistio"):
            puntos += 3
            motivos.append("Última cita perdida sin reagendar")
        if perdidas >= 2:
            puntos += 2
            motivos.append(f"{perdidas} citas perdidas")
        if pid in segs and segs[pid].get("estado") not in ("Resuelto", "Reagendado"):
            puntos += 2
            motivos.append(f"Seguimiento abierto ({segs[pid].get('estado')})")
        if proxima and proxima.get("estado") == "por_confirmar":
            puntos += 1
            motivos.append("Próxima cita sin confirmar")

        if puntos >= 4:
            nivel = "🔴 Rojo"
            rojos += 1
        elif puntos >= 2:
            nivel = "🟡 Amarillo"
            amarillos += 1
        else:
            nivel = "🟢 Verde"
            verdes += 1

        evaluados.append({
            "paciente_id": pid,
            "nombre": pac.get("nombre", "Paciente"),
            "celular": pac.get("celular", ""),
            "segmento": pac.get("segmento", "General"),
            "semaforo": nivel,
            "puntos": puntos,
            "atendidas": atendidas,
            "perdidas": perdidas,
            "proxima_cita": proxima.get("inicio", "") if proxima else "",
            "motivos": "; ".join(motivos) if motivos else "Sin alertas",
        })

    evaluados.sort(key=lambda x: x["puntos"], reverse=True)
    por_recuperar = sum(1 for e in evaluados if e["semaforo"] in ("🔴 Rojo", "🟡 Amarillo") and not e["proxima_cita"])
    ingreso_recuperable = int(por_recuperar * 0.20 * 300_000)

    return {
        "total_pacientes": len(evaluados),
        "rojos": rojos,
        "amarillos": amarillos,
        "verdes": verdes,
        "por_recuperar": por_recuperar,
        "ingreso_recuperable": ingreso_recuperable,
        "top_riesgo": evaluados[:15],
        "todos": evaluados,
    }


def responder_asistente_plus(pregunta: str, db, sede_id: str, usuario_nombre: str = ""):
    """Responde preguntas en lenguaje natural usando los datos vivos de Jason."""
    q = (pregunta or "").strip().lower()
    sede = db.sedes.find_one({"_id": sede_id}) or {"nombre": sede_id}
    hoy = datetime.now().strftime("%Y-%m-%d")
    manana = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    sem = calcular_semaforo_y_recuperable(db, sede_id)

    if any(w in q for w in ("rojo", "riesgo", "semáforo", "semaforo", "alerta")):
        top = "\n".join(
            f"• {p['nombre']} ({p['puntos']} pts): {p['motivos']}"
            for p in sem["top_riesgo"][:5]
        )
        return (
            f"Semáforo en sede {sede['nombre']}:\n"
            f"🔴 Rojos: {sem['rojos']} | 🟡 Amarillos: {sem['amarillos']} | 🟢 Verdes: {sem['verdes']}\n\n"
            f"Top 5 en riesgo:\n{top}"
        )

    if any(w in q for w in ("recuper", "dinero", "ingreso", "plata")):
        return (
            f"En {sede['nombre']} hay {sem['por_recuperar']} pacientes en riesgo sin próxima cita.\n"
            f"Ingreso recuperable estimado: ${sem['ingreso_recuperable']:,.0f} COP (tasa base 20%).".replace(",", ".")
        )

    if any(w in q for w in ("hoy", "mañana", "cita", "agenda")):
        fecha_obj = manana if "mañana" in q else hoy
        citas_dia = list(db.citas.find({"sede_id": sede_id, "inicio": {"$regex": f"^{fecha_obj}"}}))
        activas = [c for c in citas_dia if c.get("estado") in ("por_confirmar", "confirmada", "en_sala", "atendida")]
        sin_conf = sum(1 for c in activas if c.get("estado") == "por_confirmar")
        etiqueta = "mañana" if "mañana" in q else "hoy"
        return (
            f"Resumen de citas para {etiqueta} ({fecha_obj}) en {sede['nombre']}:\n"
            f"• Citas activas: {len(activas)}\n"
            f"• Por confirmar: {sin_conf}\n"
            f"• Canceladas/perdidas del día: {len(citas_dia) - len(activas)}"
        )

    segs_abiertos = db.seguimientos.count_documents({"sede_id": sede_id, "estado": {"$nin": ["Resuelto", "Reagendado"]}})
    return (
        f"Hola {usuario_nombre or 'equipo'}. Estado actual en {sede['nombre']}:\n"
        f"• Pacientes evaluados: {sem['total_pacientes']}\n"
        f"• Riesgo 🔴 Rojo: {sem['rojos']} · 🟡 Amarillo: {sem['amarillos']}\n"
        f"• Seguimientos abiertos: {segs_abiertos}\n"
        f"• Ingreso recuperable estimado: ${sem['ingreso_recuperable']:,.0f} COP\n\n"
        "Pregúntame por: citas de hoy/mañana, pacientes en rojo o ingreso recuperable."
    )


def exportar_semaforo_excel(db, sede_id: str) -> bytes:
    """Genera un archivo .xlsx en memoria con el resumen y detalle del semáforo."""
    sem = calcular_semaforo_y_recuperable(db, sede_id)
    wb = Workbook()

    ws1 = wb.active
    ws1.title = "Resumen_KPI"
    ws1.append(["Métrica", "Valor"])
    ws1.append(["Sede", sede_id])
    ws1.append(["Total pacientes", sem["total_pacientes"]])
    ws1.append(["Rojos", sem["rojos"]])
    ws1.append(["Amarillos", sem["amarillos"]])
    ws1.append(["Verdes", sem["verdes"]])
    ws1.append(["Por recuperar sin cita", sem["por_recuperar"]])
    ws1.append(["Ingreso recuperable (COP)", sem["ingreso_recuperable"]])

    ws2 = wb.create_sheet("Semaforo_Pacientes")
    ws2.append(["Paciente", "Celular", "Segmento", "Semáforo", "Puntos", "Atendidas", "Perdidas", "Próxima cita", "Motivos"])
    for p in sem["todos"]:
        ws2.append([
            p["nombre"], p["celular"], p["segmento"], p["semaforo"],
            p["puntos"], p["atendidas"], p["perdidas"], p["proxima_cita"], p["motivos"],
        ])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
