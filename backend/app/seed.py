"""Datos sintéticos para la demo. Nada aquí corresponde a pacientes reales.

PARA PRINCIPIANTES: "seed" significa "semilla". Este archivo llena la base de datos con información
inventada (sedes, especialistas, 220 pacientes, citas…) para poder probar la app. Cada vez que se
ejecuta BORRA todo y vuelve a crear los datos. Usa un número fijo de "azar" (semilla) para que
siempre salgan los mismos datos.

Las fechas se generan alrededor del día en que se carga, para que siempre haya
citas "hoy", recordatorios por enviar y seguimientos abiertos.

Uso:  python -m app.seed
"""
import random
from datetime import datetime, timedelta

from .db import ahora, get_db, iso
from .seguridad import cifrar_clave

SEDES = [
    # Dirección real de la clínica (01 Contexto LLM/16)
    {"_id": "sede_poblado", "nombre": "El Poblado", "ciudad": "Medellín, Colombia", "consultorios": 4,
     "direccion": "Torre Médica 2, Cra. 25A #1A Sur - 45, Cons. 1156 y 1157",
     "direccion_en": "Medical Tower 2, Cra. 25A #1A Sur - 45, Suites 1156 & 1157",
     "maps_url": "https://maps.app.goo.gl/VB3QMEt1d2hAimXP7",
     "horario": {"semana": ["08:00", "17:00"], "sabado": ["08:00", "12:00"]}, "usa_celular_org": True},
    # Sede ficticia para mostrar varias sedes
    {"_id": "sede_laureles", "nombre": "Laureles", "ciudad": "Medellín, Colombia", "consultorios": 4,
     "direccion": "Cra. 76 #33-10, Laureles (dirección de demostración)",
     "direccion_en": "Cra. 76 #33-10, Laureles (demo address)",
     "maps_url": "https://maps.google.com/?q=Laureles+Medellin",
     # número de demostración propio de la sede: sus plantillas salen con este número
     "horario": {"semana": ["08:00", "18:00"], "sabado": None}, "usa_celular_org": False, "celular_propio": "+57 301 555 0202"},
]

MANANA = ("08:00", "12:00")
TARDE = ("13:00", "17:00")   # horario real: L–V 8:00 a.m. – 5:00 p.m.
SABADO = ("08:00", "12:00")  # sábados 8:00 a.m. – 12:00 m.


def _horario(sede, dias, bloques=(MANANA, TARDE), sabado=True):
    h = [{"sede_id": sede, "dia": d, "inicio": b[0], "fin": b[1]} for d in dias for b in bloques]
    if sabado:
        h.append({"sede_id": sede, "dia": 5, "inicio": SABADO[0], "fin": SABADO[1]})
    return h


ESPECIALISTAS = [
    {"_id": "u_laura", "nombre": "Dra. Laura Mejía", "especialidad": "Rehabilitación oral", "color": "#2F6B4F",
     "sedes": ["sede_poblado"], "horarios": _horario("sede_poblado", [0, 1, 2, 3, 4])},
    # Rota: Poblado lunes, miércoles y viernes; Laureles martes y jueves
    {"_id": "u_juan", "nombre": "Dr. Juan Vélez", "especialidad": "Odontología general", "color": "#2D5DA8",
     "sedes": ["sede_poblado", "sede_laureles"],
     "horarios": _horario("sede_poblado", [0, 2, 4]) + _horario("sede_laureles", [1, 3], sabado=False)},
    {"_id": "u_sara", "nombre": "Dra. Sara Ríos", "especialidad": "Diseño digital", "color": "#7E57C2",
     "sedes": ["sede_poblado", "sede_laureles"],
     "horarios": _horario("sede_poblado", [1, 2, 3, 4]) + _horario("sede_laureles", [0], sabado=False)},
    # Administrador de sede: El Poblado (lun, mar, jue, vie) y Laureles (miércoles)
    {"_id": "u_santiago", "nombre": "Dr. Santiago Gil", "especialidad": "Implantología", "color": "#B4652A",
     "sedes": ["sede_poblado", "sede_laureles"],
     "horarios": _horario("sede_poblado", [0, 1, 3, 4], bloques=(("09:00", "13:00"), ("14:00", "17:00")))
     + _horario("sede_laureles", [2], sabado=False)},
    {"_id": "u_camila", "nombre": "Dra. Camila Restrepo", "especialidad": "Ortodoncia", "color": "#C2477D",
     "sedes": ["sede_laureles"], "horarios": _horario("sede_laureles", [0, 1, 2, 3, 4])},
]

RECEPCION = [
    {"_id": "u_penelope", "nombre": "Penélope Díaz", "sedes": ["sede_poblado", "sede_laureles"]},
    {"_id": "u_andrea", "nombre": "Andrea Castaño", "sedes": ["sede_laureles"]},
]

NOMBRES = ["Valentina", "Carlos Andrés", "Mariana", "Daniel", "Isabella", "Andrés Felipe", "Sofía", "Camilo",
           "Luciana", "Sebastián", "Juliana", "Mateo", "Paula", "Santiago", "Manuela", "Alejandro", "Laura",
           "Tomás", "Gabriela", "Esteban", "Natalia", "Felipe", "Daniela", "Simón", "Catalina", "Julián",
           "Antonia", "Emilio", "Verónica", "Martín", "Ana María", "Juan José", "Salomé", "David", "Mónica",
           "Ricardo", "Elena", "Jorge", "Lina", "Óscar"]
APELLIDOS = ["Restrepo", "Ruiz", "López", "Moreno", "Gómez", "Torres", "Martínez", "Duque", "Sánchez",
             "Herrera", "Ochoa", "Cardona", "Zapata", "Arango", "Montoya", "Jaramillo", "Uribe", "Álvarez",
             "Vásquez", "Henao", "Osorio", "Giraldo", "Mejía", "Castro", "Ramírez", "Salazar", "Quintero"]

# Pacientes extranjeros (turismo dental): ficha en inglés
NOMBRES_EN = ["Michael", "Emily", "James", "Sarah", "David", "Jessica", "Daniel", "Ashley", "Robert", "Olivia",
              "William", "Hannah", "Thomas", "Megan", "Chris", "Lauren"]
APELLIDOS_EN = ["Johnson", "Smith", "Williams", "Brown", "Miller", "Davis", "Wilson", "Anderson", "Taylor",
                "Moore", "Clark", "Lewis", "Walker", "Young"]

TIPOS = [("Control", 30, 0.5), ("Valoración", 30, 0.3), ("Diagnóstico", 60, 0.2)]
MOTIVOS_CANCELA = ["Viaje de trabajo", "Enfermedad", "Cruce con otra cita", "Motivos personales", "Transporte"]
NOTAS_RECEPCION = [
    "Confirmó por WhatsApp el día anterior.", "Llegó 15 minutos tarde; se le recordó llegar antes.",
    "Pidió factura a nombre de la empresa.", "Viene acompañado por un familiar.",
    "Prefiere que le escriban, no llamar.", "Pagó abono en efectivo.", "Pidió cambiar el celular de contacto.",
    "Llamó para preguntar por parqueadero.", "Se le explicó cómo llegar a la sede.",
]
MOTIVOS_REPROGRAMA = ["El paciente pidió otro horario", "Cruce con su trabajo", "Ajuste de agenda del especialista"]
# Citas estimadas por plan, a partir de las frecuencias de 01 Contexto LLM/14 (por validar con la clínica)
PLANES = [("Ortodoncia", 24), ("Rehabilitación oral", 10), ("Fase higiénica", 6), ("Operatoria", 4),
          ("Endodoncia", 3), ("Cirugía oral", 3), ("Implantes", 8)]


def cargar(db=None, semilla: int = 7):
    db = db or get_db()
    rnd = random.Random(semilla)
    for col in ["organizaciones", "sedes", "consultorios", "usuarios", "pacientes", "citas",
                "mensajes", "seguimientos", "notificaciones", "sesiones", "sesiones_paciente", "intentos", "tratamientos", "bloqueos"]:
        db[col].delete_many({})

    # número de demostración (no es el real de la clínica)
    db.organizaciones.insert_one({"_id": "org_blissens", "nombre": "Blissens Odontología", "celular": "+57 300 555 0101"})
    for s in SEDES:
        db.sedes.insert_one({k: v for k, v in s.items() if k != "consultorios"} | {"org_id": "org_blissens"})
        for i in range(1, s["consultorios"] + 1):
            db.consultorios.insert_one({"_id": f"{s['_id']}_c{i}", "sede_id": s["_id"], "nombre": f"Consultorio {i}", "orden": i})

    for e in ESPECIALISTAS:
        db.usuarios.insert_one({**e, "roles": ["especialista"], "activo": True})
    for r in RECEPCION:
        db.usuarios.insert_one({**r, "roles": ["recepcionista"], "activo": True})
    # Usuarios de demostración (clave 123456, guardada cifrada). Los administradores también atienden.
    clave = cifrar_clave("123456")
    db.usuarios.update_many({}, {"$set": {"org_id": "org_blissens"}})
    db.usuarios.update_one({"_id": "u_juan"}, {"$set": {"roles": ["dueno", "especialista"]}})
    db.usuarios.update_one({"_id": "u_santiago"}, {"$set": {"roles": ["admin_sede", "especialista"]}})
    for uid, correo in [("u_juan", "administrador@blissens.com"), ("u_santiago", "liderdesede@blissens.com"),
                        ("u_laura", "especialista@blissens.com"), ("u_penelope", "recepcionista@blissens.com")]:
        db.usuarios.update_one({"_id": uid}, {"$set": {"correo": correo, "clave": clave}})
    from .main import COSTOS_BASE, DESCRIPCIONES, TRATAMIENTOS_BASE, _celular_sedes
    for i, ((nombre, precio), costo) in enumerate(zip(TRATAMIENTOS_BASE, COSTOS_BASE), 1):
        db.tratamientos.insert_one({"_id": f"t_{i:02d}", "org_id": "org_blissens", "nombre": nombre, "precio": precio,
                                    "costo": costo, "descripcion": DESCRIPCIONES[nombre], "activo": True, "orden": i})
    _celular_sedes("org_blissens")
    # celulares de demostración del equipo
    for k, uid in enumerate(["u_laura", "u_juan", "u_sara", "u_santiago", "u_camila", "u_penelope", "u_andrea"]):
        db.usuarios.update_one({"_id": uid}, {"$set": {"celular": f"+57 310 555 {1001 + k * 111}"}})

    # Pacientes
    pacientes = []
    usados = set()
    while len(pacientes) < 220:
        ingles = rnd.random() < 0.2
        if ingles:
            n = f"{rnd.choice(NOMBRES_EN)} {rnd.choice(APELLIDOS_EN)}"
        else:
            n = f"{rnd.choice(NOMBRES)} {rnd.choice(APELLIDOS)}"
            if rnd.random() < 0.5:
                n += f" {rnd.choice(APELLIDOS)}"
        if n in usados:
            continue
        usados.add(n)
        i = len(pacientes)
        primer = n.split()[0].lower().replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u")
        p = {
            "_id": f"p_{i:03d}", "nombre": n, "tipo_documento": "PA" if ingles else "CC",
            "documento": (f"X{rnd.randint(10000000, 99999999)}" if ingles else str(1000000000 + rnd.randint(0, 99999999))),
            "telefono": (f"+1 {rnd.randint(201, 989)} {rnd.randint(200, 999)} {rnd.randint(1000, 9999)}" if ingles
                         else f"+57 3{rnd.randint(0, 2)}{rnd.randint(0, 9)} {rnd.randint(100, 999)} {rnd.randint(1000, 9999)}"),
            "idioma": "en" if ingles else "es",
            "correo": f"{primer}{i}@correo-demo.co",
            "fecha_nacimiento": f"{rnd.randint(1960, 2008)}-{rnd.randint(1, 12):02d}-{rnd.randint(1, 28):02d}",
            "contacto_emergencia": "", "autoriza_whatsapp": True,
            "creado": "2026-06-01T09:00", "creado_por": "Carga inicial", "activo": True,
            "notas_admin": [],
        }
        if rnd.random() < 0.15:
            p["notas_admin"].append({"fecha": "2026-10-10T10:00", "autor": "Penélope Díaz",
                                     "texto": rnd.choice(["Prefiere citas en la mañana.", "Pide que le escriban, no llamar.",
                                                          "Viene desde Rionegro; confirmar con 2 días."])})
        cat, total = rnd.choice(PLANES)
        p["plan"] = {"categoria": cat, "total_citas": total}  # categoría: dato clínico, no se entrega a recepción
        pacientes.append(p)
    db.pacientes.insert_many(pacientes)

    # Citas: 30 días atrás a 14 adelante
    now = ahora()
    hoy = now.replace(hour=0, minute=0)
    consultorios = {s["_id"]: [f"{s['_id']}_c{i}" for i in range(1, s["consultorios"] + 1)] for s in SEDES}
    citas = []
    ocupado_pac = {}

    for delta in range(-30, 15):
        dia = hoy + timedelta(days=delta)
        for sede in SEDES:
            # consultorio fijo por especialista ese día (sin cruces)
            presentes = [e for e in ESPECIALISTAS if any(h["sede_id"] == sede["_id"] and h["dia"] == dia.weekday() for h in e["horarios"])]
            for idx, e in enumerate(presentes):
                cons = consultorios[sede["_id"]][idx % len(consultorios[sede["_id"]])]
                ocupacion = 0.55 if delta < 0 else (0.7 if delta <= 7 else 0.4)
                for b in [h for h in e["horarios"] if h["sede_id"] == sede["_id"] and h["dia"] == dia.weekday()]:
                    t = datetime.fromisoformat(f"{dia.date()}T{b['inicio']}")
                    fin_b = datetime.fromisoformat(f"{dia.date()}T{b['fin']}")
                    while t < fin_b:
                        tipo, dur = _tipo(rnd)
                        if t + timedelta(minutes=dur) > fin_b:
                            dur, tipo = 30, "Control"
                        if rnd.random() < ocupacion:
                            # los últimos 18 pacientes no tienen citas futuras (alimentan Seguimiento)
                            p = rnd.choice(pacientes[:180] if t > now else pacientes)
                            clave = (p["_id"], dia.date())
                            if clave not in ocupado_pac:
                                ocupado_pac[clave] = True
                                citas.append(_cita(rnd, len(citas), sede["_id"], p["_id"], e["_id"], cons, t, dur, tipo, now, p["_id"] >= "p_180"))
                            t += timedelta(minutes=dur)
                        else:
                            t += timedelta(minutes=30)
    # El plan de cada paciente cuenta sus citas atendidas; se ajusta para que el avance sea creíble
    atendidas = {}
    for c in citas:
        if c["estado"] == "atendida":
            atendidas[c["paciente_id"]] = atendidas.get(c["paciente_id"], 0) + 1
    for p in pacientes:
        n = atendidas.get(p["_id"], 0)
        if p["plan"]["total_citas"] < n + 1:
            p["plan"]["total_citas"] = n + rnd.randint(0, 3)
        db.pacientes.update_one({"_id": p["_id"]}, {"$set": {"plan": p["plan"]}})
    db.citas.insert_many(citas)

    # Seguimientos de los últimos 15 días (no asistió / canceló), sin cita futura
    seguimientos = []
    futuras = {c["paciente_id"] for c in citas if c["inicio"] > iso(now) and c["estado"] in ("por_confirmar", "confirmada")}
    for c in citas:
        if c["estado"] not in ("no_asistio", "cancelada"):
            continue
        dias = (now - datetime.fromisoformat(c["inicio"])).days
        if dias > 15 or c["paciente_id"] in futuras:
            continue
        gestiones, estado = [], "Por contactar"
        if dias > 3:
            r = rnd.random()
            f = iso(datetime.fromisoformat(c["inicio"]) + timedelta(days=1, hours=2))
            if r < 0.45:
                estado = "Sin respuesta"
                gestiones.append({"fecha": f, "usuario": "Penélope Díaz", "resultado": "Sin respuesta", "canal": "WhatsApp", "nota": "Mensaje enviado, sin leer."})
            elif r < 0.7:
                estado = "Contactado"
                gestiones.append({"fecha": f, "usuario": "Penélope Díaz", "resultado": "Contactado", "canal": "Llamada", "nota": "Dice que revisa su agenda y escribe."})
        seguimientos.append({
            "_id": f"s_{len(seguimientos):03d}", "sede_id": c["sede_id"], "paciente_id": c["paciente_id"],
            "cita_origen_id": c["_id"], "especialista_id": c["especialista_id"],
            "motivo": "No asistió" if c["estado"] == "no_asistio" else "Canceló",
            "detalle": c.get("motivo", ""), "fecha_origen": c["inicio"], "creado": c["inicio"],
            "estado": estado, "responsable": "Penélope Díaz",
            "proxima_accion": {"Por contactar": "Enviar el primer mensaje", "Contactado": "Esperar respuesta (revisar en 2 días)",
                               "Sin respuesta": "Enviar el siguiente mensaje (día 3 → 7 → 15)"}[estado],
            "gestiones": gestiones, "cita_nueva_id": None,
        })
        futuras.add(c["paciente_id"])  # un seguimiento abierto por paciente
    # Casos marcados a mano por recepción (Abono pendiente, Urgencia, Lista de espera, Reagendó)
    manuales = [("Abono pendiente", 5, "Quedó debiendo el abono de noviembre."), ("Urgencia", 2, "Llamó por dolor en una muela."),
                ("Lista de espera", 3, "Quiere cita antes del viernes si se libera un espacio."),
                ("Reagendó", 2, "Ha movido su cita 3 veces este mes.")]
    con_cita = [p for p in pacientes[:180] if any(c["paciente_id"] == p["_id"] and c["sede_id"] == "sede_poblado" for c in citas)]
    rnd.shuffle(con_cita)
    k = 0
    for motivo, n, nota in manuales:
        for _ in range(n):
            p = con_cita[k]; k += 1
            ult = max((c for c in citas if c["paciente_id"] == p["_id"]), key=lambda c: c["inicio"])
            f = iso(now - timedelta(days=rnd.randint(1, 6), hours=rnd.randint(0, 5)))
            seguimientos.append({
                "_id": f"s_{len(seguimientos):03d}", "sede_id": "sede_poblado", "paciente_id": p["_id"],
                "cita_origen_id": ult["_id"], "especialista_id": ult["especialista_id"], "motivo": motivo, "detalle": nota,
                "fecha_origen": f, "creado": f, "estado": "Por contactar", "responsable": "Penélope Díaz",
                "proxima_accion": "Enviar el primer mensaje", "gestiones": [], "cita_nueva_id": None,
            })
    if seguimientos:
        db.seguimientos.insert_many(seguimientos)

    # Historia antigua: pacientes inactivos (+3 meses) y valoraciones sin iniciar tratamiento.
    # Usa pacientes sin citas futuras (p_180 en adelante) para que el caso tenga sentido.
    antiguos = []
    con_caso = {sg["paciente_id"] for sg in seguimientos}
    sin_futuras = [p for p in pacientes[180:] if p["_id"] not in con_caso
                   and not any(c["paciente_id"] == p["_id"] and c["inicio"] > iso(now) for c in citas)]
    for j, p in enumerate(sin_futuras[:16]):
        e = ESPECIALISTAS[j % 4]
        sede = e["sedes"][0]
        if j < 9:   # inactivo: atendido hace 4 a 7 meses
            dias = [rnd.randint(120, 210), rnd.randint(95, 115)]
            tipos = ["Control", "Control"]
        else:       # sin iniciar: solo una valoración hace 35 a 80 días
            dias = [rnd.randint(35, 80)]
            tipos = ["Valoración"]
        for d, t in zip(dias, tipos):
            ini = (hoy - timedelta(days=d)).replace(hour=rnd.choice([8, 9, 10, 14, 15]))
            if ini.weekday() == 6:
                ini -= timedelta(days=1)
            c = _cita(rnd, len(citas) + len(antiguos), sede, p["_id"], e["_id"], f"{sede}_c{1 + j % 4}", ini, 30, t, now)
            c["estado"] = "atendida"
            antiguos.append(c)
        # que su última cita reciente (si la hubo) no sea más nueva que la historia antigua
        db.citas.delete_many({"paciente_id": p["_id"]})
    if antiguos:
        db.citas.insert_many(antiguos)

    _cliente_demo(db, now)
    _procedimientos(db)
    db.pacientes.update_many({}, {"$set": {"org_id": "org_blissens"}})
    # ejemplo de agenda bloqueada: la Dra. Laura Mejía toma un día libre en el que no tiene citas
    for k in range(20, 40):
        dia = (now + timedelta(days=k)).date()
        if dia.weekday() < 5 and not db.citas.find_one({"especialista_id": "u_laura", "inicio": {"$gte": dia.isoformat(), "$lt": dia.isoformat() + "T23:59"}}):
            db.bloqueos.insert_one({"_id": "b_demo", "especialista_id": "u_laura", "sede_id": None, "inicio": dia.isoformat() + "T00:00",
                                    "fin": dia.isoformat() + "T23:59", "motivo": "Congreso de rehabilitación oral", "creado_por": "Dra. Laura Mejía"})
            break
    return {"pacientes": len(pacientes), "citas": len(citas), "seguimientos": len(seguimientos), "ahora": iso(now)}


def _cliente_demo(db, now):
    """Paciente de prueba para el portal: cédula 89456123 · celular +1 300 300 1515 (dígitos 1515)."""
    db.pacientes.insert_one({
        "_id": "p_cliente", "nombre": "Cliente de Prueba", "tipo_documento": "CC", "documento": "89456123",
        "telefono": "+1 300 300 1515", "correo": "cliente@blissens.com", "idioma": "es",
        "fecha_nacimiento": "1990-05-12", "contacto_emergencia": "", "autoriza_whatsapp": True,
        "creado": "2026-09-01T09:00", "creado_por": "Carga inicial", "activo": True, "notas_admin": [],
        "plan": {"categoria": "Ortodoncia", "total_citas": 12},
    })
    laura = next(e for e in ESPECIALISTAS if e["_id"] == "u_laura")
    hoy = now.replace(hour=0, minute=0, second=0, microsecond=0)

    def libre(ini, fin, cons):
        return not db.citas.find_one({"estado": {"$in": ["por_confirmar", "confirmada", "en_sala", "atendida"]},
                                      "inicio": {"$lt": iso(fin)}, "fin": {"$gt": iso(ini)},
                                      "$or": [{"especialista_id": "u_laura"}, {"consultorio_id": cons}]})

    # dos atendidas en el pasado y dos citas próximas (mañana hábil y en 7 días)
    objetivos = [(-21, "atendida"), (-7, "atendida"), (1, "por_confirmar"), (7, "por_confirmar")]
    for k, (delta, estado) in enumerate(objetivos):
        d = hoy + timedelta(days=delta)
        while not any(h["dia"] == d.weekday() and h["sede_id"] == "sede_poblado" for h in laura["horarios"]):
            d += timedelta(days=1)
        puesto = False
        for h in [h for h in laura["horarios"] if h["dia"] == d.weekday() and h["sede_id"] == "sede_poblado"]:
            t = datetime.fromisoformat(f"{d.date()}T{h['inicio']}")
            while not puesto and t + timedelta(minutes=30) <= datetime.fromisoformat(f"{d.date()}T{h['fin']}"):
                for cons in [f"sede_poblado_c{i}" for i in range(1, 5)]:
                    if (estado != "atendida" and t <= now) or not libre(t, t + timedelta(minutes=30), cons):
                        continue
                    db.citas.insert_one({
                        "_id": f"c_cliente_{k}", "sede_id": "sede_poblado", "paciente_id": "p_cliente",
                        "especialista_id": "u_laura", "consultorio_id": cons, "inicio": iso(t),
                        "fin": iso(t + timedelta(minutes=30)), "duracion": 30, "tipo": "Control", "estado": estado,
                        "nota_admin": "", "creada_por": "u_penelope",
                        "historial": [{"fecha": iso(t - timedelta(days=10)), "usuario": "Penélope Díaz", "accion": "Creada", "detalle": "Control"}],
                    })
                    puesto = True
                    break
                t += timedelta(minutes=30)
            if puesto:
                break


def _tipo(rnd):
    r, acum = rnd.random(), 0
    for t, d, p in TIPOS:
        acum += p
        if r <= acum:
            return t, d
    return TIPOS[0][:2]


def _cita(rnd, i, sede, pid, eid, cons, ini, dur, tipo, now, en_riesgo=False):
    fin = ini + timedelta(minutes=dur)
    if fin <= now:
        r = rnd.random() * (0.6 if en_riesgo else 1) + (0.4 if en_riesgo else 0)
        estado = "atendida" if r < 0.78 else ("no_asistio" if r < 0.88 else "cancelada")
    elif ini <= now:
        estado = "en_sala"
    else:
        dias = (ini.date() - now.date()).days
        estado = "confirmada" if (dias == 0 and rnd.random() < 0.7) or (dias in (1, 2) and rnd.random() < 0.35) else "por_confirmar"
    c = {
        "_id": f"c_{i:04d}", "sede_id": sede, "paciente_id": pid, "especialista_id": eid, "consultorio_id": cons,
        "inicio": iso(ini), "fin": iso(fin), "duracion": dur, "tipo": tipo, "estado": estado,
        "nota_admin": "", "creada_por": "u_penelope",
        "historial": [{"fecha": iso(ini - timedelta(days=rnd.randint(8, 25))), "usuario": "Penélope Díaz", "accion": "Creada", "detalle": tipo}],
    }
    if estado == "cancelada":
        c["motivo"] = rnd.choice(MOTIVOS_CANCELA)
        c["historial"].append({"fecha": iso(ini - timedelta(hours=20)), "usuario": "Penélope Díaz", "accion": "Cancelada", "detalle": c["motivo"]})
    if estado == "no_asistio":
        c["historial"].append({"fecha": iso(ini + timedelta(minutes=20)), "usuario": "Penélope Díaz", "accion": "No asistió", "detalle": ""})
    if rnd.random() < 0.3:
        c["nota_admin"] = rnd.choice(NOTAS_RECEPCION)
    if rnd.random() < 0.12:
        original = ini - timedelta(days=rnd.randint(2, 9))
        c["historial"].insert(1, {"fecha": iso(original - timedelta(days=1)), "usuario": "Penélope Díaz", "accion": "Reprogramada",
                                  "detalle": f"{iso(original).replace('T', ' ')} → {iso(ini).replace('T', ' ')}",
                                  "motivo": rnd.choice(MOTIVOS_REPROGRAMA)})
    if estado == "atendida":
        c["_proc"] = True  # se completa con el plan del paciente al final de la carga
        # Dato clínico de ejemplo: existe en la base, pero la API nunca lo entrega a recepción.
        c["nota_clinica"] = "Nota clínica de ejemplo (solo especialista)."
    return c




def _procedimientos(db):
    """Procedimiento realizado en cada cita atendida (según el tipo de cita y el plan del paciente)."""
    from .main import servicio_sugerido
    planes = {p["_id"]: p for p in db.pacientes.find({}, {"plan": 1})}
    for c in db.citas.find({"estado": "atendida"}, {"tipo": 1, "paciente_id": 1}):
        db.citas.update_one({"_id": c["_id"]}, {"$set": {"procedimiento": servicio_sugerido(c["tipo"], planes.get(c["paciente_id"], {}))},
                                                "$unset": {"_proc": ""}})


if __name__ == "__main__":
    print(cargar())
