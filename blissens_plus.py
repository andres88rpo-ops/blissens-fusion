"""Módulo de mejoras Plus (Asistente IA con acciones reales, Semáforo de riesgo y Exportación Excel)
para conectar en vivo con la base de datos de la versión de Jason (03-MVP).
"""
import io
import re
import uuid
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
            "celular": pac.get("telefono", pac.get("celular", "")),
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


def _buscar_primer_hueco(db, sede_id: str, dia_dt: datetime, duracion_min: int = 30):
    """Busca el primer espacio libre en la sede para la fecha dada."""
    especialistas = list(db.usuarios.find({"activo": True, "sedes": sede_id, "horarios": {"$exists": True}}))
    consultorios = [f"{sede_id}_c{i}" for i in range(1, 5)]
    for esp in especialistas:
        bloques = [h for h in esp.get("horarios", []) if h.get("sede_id") == sede_id and h.get("dia") == dia_dt.weekday()]
        for b in bloques:
            t = datetime.fromisoformat(f"{dia_dt.strftime('%Y-%m-%d')}T{b['inicio']}")
            fin_b = datetime.fromisoformat(f"{dia_dt.strftime('%Y-%m-%d')}T{b['fin']}")
            while t + timedelta(minutes=duracion_min) <= fin_b:
                t_fin = t + timedelta(minutes=duracion_min)
                if t <= datetime.now():
                    t += timedelta(minutes=30)
                    continue
                for cons in consultorios:
                    cruce = db.citas.find_one({
                        "estado": {"$in": ["por_confirmar", "confirmada", "en_sala", "atendida"]},
                        "inicio": {"$lt": t_fin.strftime("%Y-%m-%dT%H:%M")},
                        "fin": {"$gt": t.strftime("%Y-%m-%dT%H:%M")},
                        "$or": [{"especialista_id": esp["_id"]}, {"consultorio_id": cons}],
                    })
                    if not cruce:
                        return esp, cons, t, t_fin
                t += timedelta(minutes=30)
    return None, None, None, None


def _insertar_cita_mongo(db, sede_id: str, paciente_id: str, esp: dict, cons: str, ini: datetime, fin: datetime, tipo: str, autor: str):
    cid = f"c_ia_{uuid.uuid4().hex[:8]}"
    db.citas.insert_one({
        "_id": cid,
        "sede_id": sede_id,
        "paciente_id": paciente_id,
        "especialista_id": esp["_id"],
        "consultorio_id": cons,
        "inicio": ini.strftime("%Y-%m-%dT%H:%M"),
        "fin": fin.strftime("%Y-%m-%dT%H:%M"),
        "duracion": int((fin - ini).total_seconds() // 60),
        "tipo": tipo,
        "estado": "confirmada",
        "nota": f"Agendada automáticamente por Asistente IA ({autor})",
        "creada_por": autor or "Asistente IA",
        "creada": datetime.now().strftime("%Y-%m-%dT%H:%M"),
    })
    return cid


def responder_asistente_plus(pregunta: str, db, sede_id: str, usuario_nombre: str = ""):
    """Responde preguntas y ejecuta tareas reales en la agenda (ocupar hueco, agendar, confirmar/cancelar)."""
    q_orig = (pregunta or "").strip()
    q = q_orig.lower()
    sede = db.sedes.find_one({"_id": sede_id}) or {"nombre": sede_id}
    hoy_dt = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    hoy = hoy_dt.strftime("%Y-%m-%d")
    manana_dt = hoy_dt + timedelta(days=1)
    manana = manana_dt.strftime("%Y-%m-%d")

    # --- ACCIÓN 1: Confirmar o cancelar cita por ID ---
    m_est = re.search(r"\b(confirma|confirmar|cancela|cancelar|anula|anular)\b.*?\b(c_[a-z0-9_]+)\b", q)
    if m_est:
        verbo, cid = m_est.group(1), m_est.group(2)
        nuevo_est = "confirmada" if verbo.startswith("confirm") else "cancelada"
        res = db.citas.update_one({"_id": cid, "sede_id": sede_id}, {"$set": {"estado": nuevo_est}})
        if res.matched_count:
            return f"✅ Cita {cid} actualizada a '{nuevo_est}' en {sede['nombre']}."
        return f"⚠️ No encontré la cita {cid} en {sede['nombre']}."

    # --- ACCIÓN 2: Ocupar el primer hueco libre con el paciente de mayor prioridad ---
    if any(w in q for w in ("ocupa", "llena", "asigna")) and any(w in q for w in ("hueco", "espacio", "cupo")):
        dia_dt = manana_dt if "mañana" in q else hoy_dt
        m_fecha = re.search(r"(\d{4}-\d{2}-\d{2})", q)
        if m_fecha:
            dia_dt = datetime.fromisoformat(m_fecha.group(1))
        while dia_dt.weekday() >= 5:
            dia_dt += timedelta(days=1)

        sem = calcular_semaforo_y_recuperable(db, sede_id)
        candidatos = [p for p in sem["todos"] if not p["proxima_cita"]]
        if not candidatos:
            return f"⚠️ No hay pacientes sin cita futura para asignar en {sede['nombre']}."

        esp, cons, ini, fin = _buscar_primer_hueco(db, sede_id, dia_dt, 30)
        if not esp:
            return f"⚠️ No encontré huecos libres el {dia_dt.strftime('%Y-%m-%d')} en {sede['nombre']}."

        cand = candidatos[0]
        cid = _insertar_cita_mongo(db, sede_id, cand["paciente_id"], esp, cons, ini, fin, "Control", usuario_nombre)
        db.seguimientos.update_one(
            {"paciente_id": cand["paciente_id"], "sede_id": sede_id},
            {"$set": {"estado": "Reagendado", "cita_nueva_id": cid}},
        )
        return (
            f"✅ ¡Hueco ocupado en {sede['nombre']}!\n"
            f"• Cita: {cid} ({ini.strftime('%Y-%m-%d %H:%M')}–{fin.strftime('%H:%M')})\n"
            f"• Paciente: {cand['nombre']} ({cand['semaforo']}, {cand['puntos']} pts)\n"
            f"• Especialista: {esp['nombre']} · {cons}"
        )

    # --- ACCIÓN 3: Agendar cita por comando natural ("Agenda a Nombre cel 300... mañana 09:00") ---
    if any(w in q for w in ("agenda", "agendar", "reserva", "reservar")) and re.search(r"\b3\d{9}\b", q):
        celular = re.search(r"\b(3\d{9})\b", q).group(1)
        m_nom = re.search(r"(?:agenda(?:r)?|reserva(?:r)?)\s+(?:a\s+)?([A-Za-zÁÉÍÓÚáéíóúÑñ ]{3,40}?)(?=\s+(?:cel|tel|3\d{9}|para|el|hoy|mañana|a las|\d{1,2}:))", q_orig, re.IGNORECASE)
        nombre = m_nom.group(1).strip().title() if m_nom else "Paciente Nuevo"

        dia_dt = manana_dt if "mañana" in q else hoy_dt
        m_fecha = re.search(r"(\d{4}-\d{2}-\d{2})", q)
        if m_fecha:
            dia_dt = datetime.fromisoformat(m_fecha.group(1))

        q_sin_nums = re.sub(r"\d{4}-\d{2}-\d{2}", " ", q)
        q_sin_nums = re.sub(r"\b3\d{9}\b", " ", q_sin_nums)
        m_hora = re.search(r"(?:a\s+las\s+)?\b(\d{1,2})(?::(\d{2}))\s*(am|pm)?\b|\b(\d{1,2})\s*(am|pm)\b", q_sin_nums)
        h_val, m_val = 9, 0
        if m_hora:
            if m_hora.group(1):
                h_val = int(m_hora.group(1))
                m_val = int(m_hora.group(2) or 0)
                ampm = m_hora.group(3)
            else:
                h_val = int(m_hora.group(4))
                m_val = 0
                ampm = m_hora.group(5)
            if ampm == "pm" and h_val < 12:
                h_val += 12
            elif ampm == "am" and h_val == 12:
                h_val = 0

        ini = dia_dt.replace(hour=h_val, minute=m_val)
        fin = ini + timedelta(minutes=30)

        esp = db.usuarios.find_one({"activo": True, "sedes": sede_id, "horarios": {"$exists": True}})
        if not esp:
            return f"⚠️ No hay especialistas disponibles en {sede['nombre']}."
        cons = f"{sede_id}_c1"
        cruce = db.citas.find_one({
            "estado": {"$in": ["por_confirmar", "confirmada", "en_sala", "atendida"]},
            "inicio": {"$lt": fin.strftime("%Y-%m-%dT%H:%M")},
            "fin": {"$gt": ini.strftime("%Y-%m-%dT%H:%M")},
            "$or": [{"especialista_id": esp["_id"]}, {"consultorio_id": cons}],
        })
        if cruce:
            return f"⚠️ Ese horario ({ini.strftime('%Y-%m-%d %H:%M')}) ya está ocupado en {cons}."

        pid = f"p_ia_{uuid.uuid4().hex[:6]}"
        db.pacientes.insert_one({
            "_id": pid, "nombre": nombre, "tipo_documento": "CC", "documento": celular,
            "telefono": f"+57 {celular}", "correo": "", "idioma": "es", "activo": True,
            "notas_admin": [], "plan": {"categoria": "General", "total_citas": 1}, "org_id": "org_blissens",
        })
        cid = _insertar_cita_mongo(db, sede_id, pid, esp, cons, ini, fin, "Valoración", usuario_nombre)
        return f"✅ Cita {cid} agendada para {nombre} el {ini.strftime('%Y-%m-%d %H:%M')} con {esp['nombre']} en {sede['nombre']}."

    # --- CONSULTAS ---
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
        "También puedo ejecutar tareas: escribe 'Ocupa el primer hueco libre de mañana' o 'Agenda a Ana 3001234567 mañana 09:00'."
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


def autopilot_llenar_dia(db, sede_id: str, fecha_str: str = None, base_url: str = ""):
    """Piloto automático: llena los huecos libres del día con pacientes prioritarios,
    genera los mensajes con enlaces de confirmar/cancelar y guarda el resumen del día.
    """
    hoy_dt = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    dia_dt = datetime.fromisoformat(fecha_str) if fecha_str else hoy_dt
    while dia_dt.weekday() >= 5:
        dia_dt += timedelta(days=1)
    dia_iso = dia_dt.strftime("%Y-%m-%d")

    sem = calcular_semaforo_y_recuperable(db, sede_id)
    ya_agendados = {
        c["paciente_id"]
        for c in db.citas.find({"sede_id": sede_id, "inicio": {"$regex": f"^{dia_iso}"}})
    }
    candidatos = [
        p for p in sem["todos"]
        if not p["proxima_cita"] and p["paciente_id"] not in ya_agendados
    ]

    creadas = []
    for cand in candidatos:
        esp, cons, ini, fin = _buscar_primer_hueco(db, sede_id, dia_dt, 30)
        if not esp:
            break
        cid = _insertar_cita_mongo(db, sede_id, cand["paciente_id"], esp, cons, ini, fin, "Control", "Piloto Automático IA")
        db.seguimientos.update_one(
            {"paciente_id": cand["paciente_id"], "sede_id": sede_id},
            {"$set": {"estado": "Reagendado", "cita_nueva_id": cid}},
        )
        link_conf = f"{base_url}/api/plus/responder?cita_id={cid}&accion=confirmar"
        link_canc = f"{base_url}/api/plus/responder?cita_id={cid}&accion=cancelar"
        msg_texto = (
            f"Hola {cand['nombre'].split(' ')[0]}, te asignamos cita el {ini.strftime('%d/%m %H:%M')} "
            f"con {esp['nombre']}. Confirma aquí: {link_conf} | Cancela aquí: {link_canc}"
        )
        db.mensajes.insert_one({
            "_id": f"m_ia_{uuid.uuid4().hex[:8]}",
            "sede_id": sede_id,
            "paciente_id": cand["paciente_id"],
            "cita_id": cid,
            "canal": "WhatsApp / Correo (Auto)",
            "estado": "Enviado automático",
            "texto": msg_texto,
            "link_confirmar": link_conf,
            "link_cancelar": link_canc,
            "fecha": datetime.now().strftime("%Y-%m-%dT%H:%M"),
        })
        creadas.append({
            "cita_id": cid,
            "paciente": cand["nombre"],
            "celular": cand["celular"],
            "semaforo": cand["semaforo"],
            "hora": f"{ini.strftime('%H:%M')}–{fin.strftime('%H:%M')}",
            "especialista": esp["nombre"],
            "consultorio": cons,
            "estado": "por_confirmar",
            "link_confirmar": link_conf,
            "link_cancelar": link_canc,
        })
        # Dejarla en por_confirmar para que el paciente confirme o cancele con su enlace
        db.citas.update_one({"_id": cid}, {"$set": {"estado": "por_confirmar"}})

    resumen = resumen_dia_autopilot(db, sede_id, dia_iso)
    resumen["nuevas_asignadas"] = len(creadas)
    resumen["detalle_nuevas"] = creadas
    return resumen


def resumen_dia_autopilot(db, sede_id: str, fecha_str: str = None):
    """Devuelve el estado completo del día para la empresa y los últimos envíos automáticos."""
    hoy_dt = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    dia_dt = datetime.fromisoformat(fecha_str) if fecha_str else hoy_dt
    while dia_dt.weekday() >= 5:
        dia_dt += timedelta(days=1)
    dia_iso = dia_dt.strftime("%Y-%m-%d")

    citas_dia = list(db.citas.find({"sede_id": sede_id, "inicio": {"$regex": f"^{dia_iso}"}}))
    pacientes = {p["_id"]: p for p in db.pacientes.find({})}
    total = len(citas_dia)
    confirmadas = sum(1 for c in citas_dia if c.get("estado") in ("confirmada", "atendida", "en_sala"))
    por_confirmar = sum(1 for c in citas_dia if c.get("estado") == "por_confirmar")
    canceladas = sum(1 for c in citas_dia if c.get("estado") in ("cancelada", "no_asistio"))
    agendadas_ia = [
        {
            "cita_id": c["_id"],
            "paciente": (pacientes.get(c["paciente_id"]) or {}).get("nombre", c["paciente_id"]),
            "hora": c.get("inicio", "")[11:16],
            "estado": c.get("estado", ""),
            "link_confirmar": f"/api/plus/responder?cita_id={c['_id']}&accion=confirmar",
            "link_cancelar": f"/api/plus/responder?cita_id={c['_id']}&accion=cancelar",
        }
        for c in citas_dia if str(c["_id"]).startswith("c_ia_")
    ]
    return {
        "fecha": dia_iso,
        "sede_id": sede_id,
        "total_citas": total,
        "confirmadas": confirmadas,
        "por_confirmar": por_confirmar,
        "canceladas": canceladas,
        "citas_ia": agendadas_ia,
    }


def procesar_respuesta_paciente(db, cita_id: str, accion: str):
    """Procesa la respuesta automática del paciente (confirmar o cancelar).
    Si cancela, libera el hueco y reasigna automáticamente al siguiente paciente en espera.
    """
    cita = db.citas.find_one({"_id": cita_id})
    if not cita:
        return {"ok": False, "mensaje": f"No se encontró la cita {cita_id}.", "reasignada": None}

    pac = db.pacientes.find_one({"_id": cita["paciente_id"]}) or {"nombre": "Paciente"}
    sede_id = cita["sede_id"]

    if accion == "confirmar":
        db.citas.update_one({"_id": cita_id}, {"$set": {"estado": "confirmada"}})
        return {
            "ok": True,
            "estado": "confirmada",
            "mensaje": f"¡Gracias {pac['nombre']}! Tu cita del {cita['inicio'].replace('T', ' ')} quedó CONFIRMADA.",
            "reasignada": None,
        }

    # Si cancela: anular cita, liberar espacio y reasignar automáticamente
    db.citas.update_one({"_id": cita_id}, {"$set": {"estado": "cancelada", "nota": "Cancelada por enlace automático del paciente"}})
    sem = calcular_semaforo_y_recuperable(db, sede_id)
    dia_iso = cita["inicio"][:10]
    ya_agendados = {
        c["paciente_id"]
        for c in db.citas.find({"sede_id": sede_id, "inicio": {"$regex": f"^{dia_iso}"}})
    }
    siguiente = next(
        (p for p in sem["todos"] if not p["proxima_cita"] and p["paciente_id"] not in ya_agendados and p["paciente_id"] != cita["paciente_id"]),
        None,
    )
    reasignada = None
    if siguiente:
        ini = datetime.fromisoformat(cita["inicio"])
        fin = datetime.fromisoformat(cita["fin"])
        esp = db.usuarios.find_one({"_id": cita["especialista_id"]}) or {"_id": cita["especialista_id"], "nombre": "Especialista"}
        nuevo_id = _insertar_cita_mongo(db, sede_id, siguiente["paciente_id"], esp, cita["consultorio_id"], ini, fin, cita.get("tipo", "Control"), "Reasignación Automática")
        db.citas.update_one({"_id": nuevo_id}, {"$set": {"estado": "por_confirmar"}})
        reasignada = {
            "cita_id": nuevo_id,
            "paciente": siguiente["nombre"],
            "hora": cita["inicio"].replace("T", " "),
        }

    return {
        "ok": True,
        "estado": "cancelada",
        "mensaje": f"Cita {cita_id} de {pac['nombre']} cancelada.",
        "reasignada": reasignada,
    }


def portal_catalogo(db, sede_id: str = "sede_poblado", fecha_str: str = None, especialista_id: str = None):
    """Devuelve sedes, especialistas, servicios y horas disponibles para el agendamiento en línea del paciente."""
    hoy_dt = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    dia_dt = datetime.fromisoformat(fecha_str) if fecha_str else hoy_dt
    while dia_dt.weekday() >= 5:
        dia_dt += timedelta(days=1)
    dia_iso = dia_dt.strftime("%Y-%m-%d")

    sedes = [{"id": s["_id"], "nombre": s["nombre"]} for s in db.sedes.find({})]
    if not any(s["id"] == sede_id for s in sedes) and sedes:
        sede_id = sedes[0]["id"]

    especialistas = [
        {"id": u["_id"], "nombre": u["nombre"]}
        for u in db.usuarios.find({"sedes": sede_id, "roles": "especialista", "activo": True})
    ]
    if not especialista_id and especialistas:
        especialista_id = especialistas[0]["id"]

    servicios = [t["nombre"] for t in db.tratamientos.find({"activo": True}).sort("orden", 1)]
    if not servicios:
        servicios = [
            "Valoración / revisión inicial",
            "Higiene oral / limpieza (profilaxis)",
            "Control de ortodoncia",
            "Blanqueamiento dental",
        ]

    ocupadas = {
        c["inicio"][11:16]
        for c in db.citas.find({
            "sede_id": sede_id,
            "especialista_id": especialista_id,
            "inicio": {"$regex": f"^{dia_iso}"},
            "estado": {"$nin": ["cancelada", "no_asistio"]},
        })
    }
    horas_libres = []
    for h in range(8, 17):
        for m in (0, 30):
            if h == 12:
                continue
            hhmm = f"{h:02d}:{m:02d}"
            if hhmm not in ocupadas:
                horas_libres.append(hhmm)

    return {
        "sede_id": sede_id,
        "fecha": dia_iso,
        "especialista_id": especialista_id,
        "sedes": sedes,
        "especialistas": especialistas,
        "servicios": servicios,
        "horas_libres": horas_libres,
    }


def portal_agendar(db, data: dict):
    """Registra una cita en línea directamente desde el portal del paciente."""
    cedula = str(data.get("cedula", "")).strip()
    nombre = str(data.get("nombre", "")).strip()
    telefono = str(data.get("telefono", "")).strip()
    correo = str(data.get("correo", "")).strip()
    sede_id = str(data.get("sede_id", "sede_poblado")).strip() or "sede_poblado"
    servicio = str(data.get("servicio", "Valoración")).strip() or "Valoración"
    especialista_id = str(data.get("especialista_id", "")).strip()
    fecha = str(data.get("fecha", "")).strip()
    hora = str(data.get("hora", "")).strip()

    if not cedula or not nombre or not telefono or not fecha or not hora:
        return {"ok": False, "mensaje": "Completa cédula, nombre, celular, fecha y hora."}

    pac = db.pacientes.find_one({"documento": cedula})
    if not pac:
        pid = f"p_{uuid.uuid4().hex[:8]}"
        pac = {
            "_id": pid,
            "sede_id": sede_id,
            "documento": cedula,
            "nombre": nombre,
            "telefono": telefono,
            "correo": correo,
            "idioma": "es",
            "creado": datetime.now().strftime("%Y-%m-%dT%H:%M"),
        }
        db.pacientes.insert_one(pac)
    else:
        pid = pac["_id"]

    esp = db.usuarios.find_one({"_id": especialista_id}) or db.usuarios.find_one({"sedes": sede_id, "roles": "especialista"})
    if not esp:
        return {"ok": False, "mensaje": "No hay especialistas disponibles en esta sede."}

    ini = datetime.fromisoformat(f"{fecha}T{hora}")
    fin = ini + timedelta(minutes=30)

    cons_docs = list(db.consultorios.find({"sede_id": sede_id})) or [{"_id": "cons_1"}]
    cons_id = cons_docs[0]["_id"]
    for c_doc in cons_docs:
        choque = db.citas.find_one({
            "sede_id": sede_id,
            "consultorio_id": c_doc["_id"],
            "inicio": ini.strftime("%Y-%m-%dT%H:%M"),
            "estado": {"$nin": ["cancelada", "no_asistio"]},
        })
        if not choque:
            cons_id = c_doc["_id"]
            break

    cid = _insertar_cita_mongo(db, sede_id, pid, esp, cons_id, ini, fin, servicio, "Agendada en línea por el paciente")
    db.citas.update_one({"_id": cid}, {"$set": {"estado": "por_confirmar"}})
    return {
        "ok": True,
        "cita_id": cid,
        "hora": hora,
        "fecha": fecha,
        "especialista": esp["nombre"],
        "consultorio": cons_id,
        "mensaje": f"¡Cita #{cid} agendada para el {fecha} a las {hora} con {esp['nombre']}! Puedes consultarla ya mismo con tu cédula ({cedula}) y los últimos 4 dígitos de tu celular.",
    }
