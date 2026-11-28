"""PARA PRINCIPIANTES: aquí están los textos de WhatsApp en español e inglés. Las palabras entre llaves,
como {nombre} o {hora}, son "huecos" que la función `armar` rellena con los datos de cada paciente y cita.
El horario y el celular salen de la sede, por eso los mensajes cambian según la sede.

Banco de mensajes bilingüe (01 Contexto LLM/16 · plan de choque bilingüe), en versión legible.

- El idioma sale de la ficha del paciente: "es" o "en".
- Texto pensado para que lo lea una persona: sin enlaces codificados ni asteriscos, con pocos emojis.
  El paciente responde en el mismo chat de WhatsApp de la clínica; solo se dejan los enlaces cortos de Maps y web.
- {servicio} = tipo de cita + plan del paciente (decisión de Jason: claridad para el paciente).
"""
from datetime import datetime
from typing import Optional

WEB = "blissens.com"

HORARIO = {
    "es": "Atendemos de lunes a viernes de 8:00 a. m. a 5:00 p. m. y sábados de 8:00 a. m. a 12:00 m.",
    "en": "We're open Monday to Friday, 8:00 AM – 5:00 PM, and Saturday, 8:00 AM – 12:00 PM.",
}

# codigo: (nombre corto, {es, en})
BANCO = {
    # ---------------- Grupo A · Blindaje de agenda (Comunicación)
    "A1": ("7 días antes · recordatorio con ubicación", {
        "es": "Hola {nombre} 👋 Te saludamos de Blissens.\n\nTe recordamos que en 7 días tienes tu cita de {servicio} con {especialista}:\n📅 {fecha} a las {hora}\n📍 {sede}, {direccion}\n\n{horario} Si necesitas cambiar la fecha, respóndenos este mensaje o escríbenos al {celular} y te ayudamos.\n\nCómo llegar: {maps}",
        "en": "Hi {nombre} 👋 Greetings from Blissens.\n\nJust a reminder that in 7 days you have your {servicio} appointment with {especialista}:\n📅 {fecha} at {hora}\n📍 {sede}, {direccion}\n\n{horario} If you need to change the date, just reply to this message or text us at {celular} and we'll help you.\n\nDirections: {maps}",
    }),
    "A2": ("1 día antes · confirmación", {
        "es": "Hola {nombre} 👋 Te recordamos tu cita {cuando_fecha} a las {hora} en Blissens para tu {servicio}.\n\nReservamos este espacio especialmente para ti. Por favor respóndenos CONFIRMO para dejarla lista ✅\n\nSi necesitas moverla, cuéntanos por aquí.\nCómo llegar: {maps}",
        "en": "Hi {nombre} 👋 This is a reminder of your appointment {cuando_fecha} at {hora} at Blissens for your {servicio}.\n\nWe've reserved this time just for you. Please reply CONFIRM so we can have everything ready ✅\n\nIf you need to move it, just let us know here.\nDirections: {maps}",
    }),
    "A3": ("1 día antes · continuidad del tratamiento", {
        "es": "Hola {nombre} 👋 {Cuando_fecha} a las {hora} tienes tu sesión de avance de {servicio} con {especialista}.\n\nMantener la fecha evita retrasos en tu resultado. ¿Nos confirmas tu asistencia? ✅\n\nCómo llegar: {maps}",
        "en": "Hi {nombre} 👋 {Cuando_fecha} at {hora} you have your {servicio} progress session with {especialista}.\n\nKeeping this date helps avoid delays in your results. Can you confirm you'll be there? ✅\n\nDirections: {maps}",
    }),
    # ---------------- Grupo B · Reagendación inmediata
    "B1": ("Cancelación · motivo y dos opciones", {
        "es": "Entendido, {nombre}, ya liberamos tu espacio. ¿Nos cuentas brevemente el motivo? (cruce de horarios, viaje o algo personal)\n\nPara que no pierdas el ritmo de tu {servicio}, tengo disponible:\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\n¿Cuál te aparto?",
        "en": "Understood, {nombre}, we've released your slot. Could you briefly tell us why? (schedule conflict, travel or something personal)\n\nSo your {servicio} stays on track, I have:\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\nWhich one should I hold for you?",
    }),
    "B2": ("Cancelación por tiempo o trabajo", {
        "es": "Te entiendo perfectamente, {nombre}. Sabemos que tu agenda es exigente; en Blissens usamos odontología digital para optimizar el tiempo en consulta.\n\nTengo espacio:\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\n¿Cuál te queda mejor?",
        "en": "I completely understand, {nombre}. We know your schedule is busy; at Blissens we use digital dentistry to make the most of your chair time.\n\nI have:\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\nWhich one works best for you?",
    }),
    "B3": ("Inasistencia · reprogramar pronto", {
        "es": "Hola {nombre}, notamos que no alcanzaste a llegar a tu cita del {fecha} a las {hora}. Esperamos que todo esté bien 🙏\n\n{Especialista} tenía tu espacio reservado y queremos reprogramarte pronto para no afectar tu proceso. ¿Te queda bien alguno de estos?\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
        "en": "Hi {nombre}, we noticed you couldn't make it to your appointment on {fecha} at {hora}. We hope everything is okay 🙏\n\n{Especialista} had this time reserved for you, so let's reschedule soon to keep your care on track. Does one of these work?\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
    }),
    # ---------------- Grupo C · No reagendados (días 3, 7 y 15)
    "C1": ("Día 3 · nuevos espacios", {
        "es": "Hola {nombre} 👋 Te escribimos de Blissens. Seguimos pendientes de reprogramar tu {servicio}.\n\nAcabamos de habilitar dos espacios:\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\n¿Te aparto alguno antes de que se ocupen?",
        "en": "Hi {nombre} 👋 This is Blissens following up on rescheduling your {servicio}.\n\nWe just opened two slots:\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\nWould you like me to hold one before they fill up?",
    }),
    "C2": ("Día 7 · continuidad", {
        "es": "Hola {nombre}, recuerda que dejar pasar mucho tiempo entre sesiones de {servicio} puede alargar tu tratamiento.\n\nCuéntanos qué día de la próxima semana te funciona mejor y cuadramos el horario con {especialista} 😊",
        "en": "Hi {nombre}, just a reminder that long gaps between {servicio} visits can extend your treatment.\n\nLet us know which day next week works best and we'll set a time with {especialista} 😊",
    }),
    "C3": ("Día 15 · puerta abierta", {
        "es": "Hola {nombre}, hace dos semanas pausamos tu cita en Blissens. Queremos saber cómo sigues y recordarte que tu historia y tu plan siguen activos con nosotros 💙\n\nCuando quieras retomar, respóndenos este mensaje y te ayudamos.\nMás información: {web}",
        "en": "Hi {nombre}, it's been two weeks since we paused your appointment at Blissens. We wanted to check in and remind you that your chart and plan are still active with us 💙\n\nWhenever you're ready, just reply to this message and we'll help you.\nMore info: {web}",
    }),
    # ---------------- Grupo D · Planes y abonos
    "D1": ("Continuidad del plan y próximo abono", {
        "es": "Hola {nombre} 👋 Te saludamos del equipo de Blissens. Revisando tu proceso de {servicio}, vemos pendiente tu próxima sesión de avance y tu abono.\n\nYa diste el paso más importante al iniciar; retomemos para lograr el resultado que planeamos. ¿Te agendo en alguno de estos espacios?\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
        "en": "Hi {nombre} 👋 Greetings from the Blissens team. Reviewing your {servicio} process, we see your next progress visit and payment are pending.\n\nYou already took the biggest step by starting; let's keep going toward the result we planned. Shall I book one of these?\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
    }),
    "D2": ("Ajuste por motivo económico", {
        "es": "Hola {nombre}, entendemos que a veces los tiempos económicos cambian. Para {especialista} lo más importante es que tu {servicio} no se detenga ni pierdas lo que ya avanzaste.\n\nTe proponemos una cita corta de revisión para ajustar juntos las fechas de tus próximos abonos:\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
        "en": "Hi {nombre}, we understand that financial timing can change. For {especialista}, what matters most is that your {servicio} keeps moving without losing your progress.\n\nWe suggest a short check-in to adjust your upcoming payment dates together:\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
    }),
    "D3": ("Proteger el avance del tratamiento", {
        "es": "Hola {nombre}, te escribimos porque llevar mucho tiempo sin control en tu {servicio} puede afectar el avance que ya lograste.\n\nReservemos una cita de revisión para proteger tu proceso. ¿Puedes en alguno de estos horarios?\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
        "en": "Hi {nombre}, we're reaching out because going too long without a check-up for your {servicio} can affect the progress you've made.\n\nLet's book a review visit to protect your treatment. Can you make one of these?\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
    }),
    # ---------------- Grupo E · Conversión, inactivos y lista de espera
    "E1": ("Después de la valoración · iniciar el plan", {
        "es": "Hola {nombre} 😊 Fue un gusto atenderte en Blissens. {Especialista} dejó listo tu plan recomendado.\n\nIniciar pronto nos permite mantener el cronograma ideal. ¿Agendamos tu primera sesión?\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\nConoce más: {web}",
        "en": "Hi {nombre} 😊 It was a pleasure seeing you at Blissens. {Especialista} has your recommended plan ready.\n\nStarting soon helps keep the ideal timeline. Shall we book your first session?\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\nLearn more: {web}",
    }),
    "E2": ("Inactivo · control preventivo", {
        "es": "Hola {nombre} 👋 Hace un tiempo no te vemos por Blissens. Ya es momento de tu limpieza y control preventivo.\n\n¿Te reservo uno de estos espacios?\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
        "en": "Hi {nombre} 👋 It's been a while since we saw you at Blissens. You're due for your cleaning and preventive check-up.\n\nWould you like me to reserve one of these?\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
    }),
    "E3": ("Lista de espera · se liberó un espacio", {
        "es": "Hola {nombre} ✨ Se acaba de liberar un espacio con {especialista}:\n🗓️ {opcion_1}\n\nComo estabas buscando cita pronto, te lo ofrecemos primero. ¿Lo tomamos para ti?",
        "en": "Hi {nombre} ✨ A spot just opened up with {especialista}:\n🗓️ {opcion_1}\n\nSince you were looking for an appointment soon, we're offering it to you first. Shall we book it for you?",
    }),
    # ---------------- Grupo F · Casos especiales
    "F1": ("Nervios o sensibilidad", {
        "es": "Te entiendo perfectamente, {nombre}. A veces los nervios o la sensibilidad antes de una cita se hacen notar, y aquí lo cuidamos mucho 💙\n\nPodemos agendar un espacio con calma y explicarte paso a paso cómo lo manejamos. ¿Te queda bien alguno de estos?\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
        "en": "I completely understand, {nombre}. Dental nerves or sensitivity can come up before a visit, and we take extra care with that here 💙\n\nWe can book a calm slot and walk you through every step. Does one of these work?\n🗓️ {opcion_1}\n🗓️ {opcion_2}",
    }),
    "F2": ("Decisión compartida (familia o pareja)", {
        "es": "Totalmente válido, {nombre}. Para que revisen juntos con calma el plan que preparó {especialista}, podemos enviarte un resumen o apartar un espacio para resolver dudas contigo y con quien decides:\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\n¿Qué prefieres?",
        "en": "That makes total sense, {nombre}. So you can review the plan from {especialista} together, we can send you a summary or hold a time to answer questions with you and whoever you're deciding with:\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\nWhat would you prefer?",
    }),
    "F3": ("Reagenda seguido · lista prioritaria", {
        "es": "Hola {nombre}, notamos que tu agenda ha estado muy cambiante últimamente. Para que no tengas que mover tu cita otra vez, ¿prefieres que te dejemos en lista prioritaria y te avisemos cuando se abra un espacio, o confirmamos ya este?\n🗓️ {opcion_1}",
        "en": "Hi {nombre}, we've noticed your schedule has been changing a lot lately. So you don't have to move your appointment again, would you rather be on our priority list for open slots, or shall we lock in this one now?\n🗓️ {opcion_1}",
    }),
    "F4": ("Urgencia o molestia", {
        "es": "Gracias por avisarnos de inmediato, {nombre}. Por la molestia que nos comentas, prioricemos tu revisión para evitar que avance.\n\nTenemos atención prioritaria:\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\n¿Cuál puedes tomar?\nCómo llegar: {maps}",
        "en": "Thank you for letting us know right away, {nombre}. Given the discomfort you mentioned, let's prioritize your check-up so it doesn't get worse.\n\nWe have priority openings:\n🗓️ {opcion_1}\n🗓️ {opcion_2}\n\nWhich one can you take?\nDirections: {maps}",
    }),
    "F5": ("Paciente extranjero · fechas de viaje", {
        "es": "Hola {nombre} 👋 Para organizar tus citas en Medellín sin contratiempos, ¿hasta qué fecha estarás en la ciudad y qué días tienes libres? Así agrupamos tus citas de {servicio}.\n\n{horario}\nCómo llegar: {maps}",
        "en": "Hi {nombre} 👋 To plan your visits in Medellín smoothly, what's your departure date and which days are you free? That way we can group your {servicio} appointments.\n\n{horario}\nDirections: {maps}",
    }),
    "F6": ("Aviso con anticipación · confirmar", {
        "es": "Hola {nombre} 👋 Para cuidar la agenda de todos nuestros pacientes, te agradecemos avisarnos con anticipación si necesitas modificar tu cita de {servicio}.\n\n¿Quedamos confirmados para el {fecha} a las {hora}? ✅",
        "en": "Hi {nombre} 👋 To keep schedules running smoothly for everyone, we appreciate a heads-up in advance if you ever need to change your {servicio} appointment.\n\nAre we confirmed for {fecha} at {hora}? ✅",
    }),
}

# Motivos de gestión (Seguimiento) y los mensajes que les corresponden
MOTIVOS = ["Canceló", "No asistió", "Reagendó", "Sin iniciar tratamiento", "Inactivo (+3 meses)",
           "Abono pendiente", "Urgencia", "Lista de espera", "Solicitud del paciente"]
MENSAJES_POR_MOTIVO = {
    "Canceló": ["B1", "B2", "F1", "F2", "C1", "C2", "C3"],
    "No asistió": ["B3", "C1", "C2", "C3"],
    "Reagendó": ["F3", "B2"],
    "Sin iniciar tratamiento": ["E1", "F2"],
    "Inactivo (+3 meses)": ["E2"],
    "Abono pendiente": ["D1", "D2", "D3"],
    "Urgencia": ["F4"],
    "Lista de espera": ["E3"],
    "Solicitud del paciente": ["B1", "B2", "E1", "F2"],
}
# Recordatorios (Comunicación)
MENSAJES_RECORDATORIO = {"recordatorio_7": ["A1", "F6", "F5"], "recordatorio_1": ["A2", "A3", "F6", "F5"]}
NOMBRES_TIPO = {"recordatorio_7": "Recordatorio 7 días", "recordatorio_1": "Recordatorio 1 día", "seguimiento": "Seguimiento"}


def nombre(codigo: str) -> str:
    return f"{codigo} · {BANCO[codigo][0]}"


# ---------------------------------------------------------------- formatos por idioma
DIAS = {"es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
        "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]}
MESES = {"es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
                "noviembre", "diciembre"],
         "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                "November", "December"]}
TIPO_EN = {"Valoración": "evaluation", "Control": "follow-up", "Diagnóstico": "diagnosis"}
PLAN_EN = {"Ortodoncia": "orthodontics", "Rehabilitación oral": "oral rehabilitation", "Fase higiénica": "hygiene phase",
           "Operatoria": "restorative dentistry", "Endodoncia": "root canal", "Cirugía oral": "oral surgery",
           "Implantes": "implants"}


def idioma_de(paciente: dict) -> str:
    return "en" if paciente.get("idioma") == "en" else "es"


def fecha_larga(dt: datetime, idioma: str = "es") -> str:
    if idioma == "en":
        return f"{DIAS['en'][dt.weekday()]}, {MESES['en'][dt.month - 1]} {dt.day}"
    return f"{DIAS['es'][dt.weekday()]} {dt.day} de {MESES['es'][dt.month - 1]}"


def hora_corta(dt: datetime, idioma: str = "es") -> str:
    h = dt.hour % 12 or 12
    if idioma == "en":
        return f"{h}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"
    return f"{h}:{dt.minute:02d} {'a. m.' if dt.hour < 12 else 'p. m.'}"


def opcion(dt: datetime, idioma: str) -> str:
    return f"{fecha_larga(dt, idioma).capitalize() if idioma == 'es' else fecha_larga(dt, idioma)} {'at' if idioma == 'en' else 'a las'} {hora_corta(dt, idioma)}"


def servicio(tipo_cita: str, paciente: dict, idioma: str) -> str:
    plan = (paciente.get("plan") or {}).get("categoria")
    if idioma == "en":
        t = TIPO_EN.get(tipo_cita, (tipo_cita or "").lower())
        return f"{PLAN_EN.get(plan, plan).lower()} {t}" if plan else t
    return f"{tipo_cita.lower()} de {plan.lower()}" if plan else tipo_cita.lower()


def profesional(nombre_esp: str, idioma: str = "es") -> str:
    if idioma == "en":
        return nombre_esp.replace("Dra. ", "Dr. ")
    if nombre_esp.startswith("Dra."):
        return f"la {nombre_esp}"
    if nombre_esp.startswith("Dr."):
        return f"el {nombre_esp}"
    return nombre_esp


def _cap(t: str) -> str:
    return t[:1].upper() + t[1:]


def _hora_txt(h: str, idioma: str) -> str:
    hh, mm = map(int, h.split(":"))
    if idioma == "es" and hh == 12 and mm == 0:
        return "12:00 m."
    return hora_corta(datetime(2000, 1, 1, hh, mm), idioma)


def texto_horario(h: Optional[dict], idioma: str = "es") -> str:
    """Horario de atención de la sede en una frase. Sin horario guardado usa el general."""
    if not h or not h.get("semana"):
        return HORARIO[idioma]
    a, b = (_hora_txt(x, idioma) for x in h["semana"])
    sab = h.get("sabado")
    if idioma == "en":
        t = f"We're open Monday to Friday, {a} – {b}"
        t += f", and Saturday, {_hora_txt(sab[0], 'en')} – {_hora_txt(sab[1], 'en')}" if sab else ""
    else:
        t = f"Atendemos de lunes a viernes de {a} a {b}"
        t += f" y sábados de {_hora_txt(sab[0], 'es')} a {_hora_txt(sab[1], 'es')}" if sab else ""
    return t if t.endswith(".") else t + "."


def armar(codigo: str, paciente: dict, especialista: dict, sede: dict, inicio: datetime, tipo_cita: str,
          hoy=None, opciones=None) -> str:
    idioma = idioma_de(paciente)
    f = fecha_larga(inicio, idioma)
    manana = hoy is None or (inicio.date() - hoy).days <= 1
    if idioma == "en":
        cuando_fecha = f"tomorrow, {f}," if manana else f"on {f},"
        cuando_fecha = cuando_fecha.rstrip(",")
    elif codigo == "A2":
        cuando_fecha = f"de mañana, {f}" if manana else f"del {f}"
    else:
        cuando_fecha = f"mañana {f}" if manana else f"el {f}"
    ops = opciones or []
    sin = "por definir" if idioma == "es" else "to be confirmed"
    esp = profesional(especialista["nombre"], idioma)
    return BANCO[codigo][1][idioma].format(
        nombre=paciente["nombre"].split()[0],
        servicio=servicio(tipo_cita, paciente, idioma),
        especialista=esp, Especialista=_cap(esp),
        fecha=f, hora=hora_corta(inicio, idioma),
        cuando_fecha=cuando_fecha, Cuando_fecha=_cap(cuando_fecha),
        sede=sede["nombre"],
        direccion=sede.get("direccion_en" if idioma == "en" else "direccion", sede["nombre"]),
        maps=sede.get("maps_url", ""), web=WEB, horario=texto_horario(sede.get("horario"), idioma),
        celular=sede.get("celular") or "",
        opcion_1=opcion(ops[0], idioma) if len(ops) > 0 else sin,
        opcion_2=opcion(ops[1], idioma) if len(ops) > 1 else sin,
    )
