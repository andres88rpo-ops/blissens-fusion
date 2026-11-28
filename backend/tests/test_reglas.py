"""Pruebas de las reglas de negocio con base en memoria.

Ejecutar:  .venv\\Scripts\\python -m pytest -q
"""
import os
from datetime import datetime

os.environ["MONGO_URI"] = "mongomock://"
os.environ["DEMO_AHORA"] = "2026-12-02T10:15"  # miércoles
os.environ["PERMITIR_X_USUARIO"] = "1"

import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.seed import cargar

H = {"X-Usuario": "u_penelope", "X-Sede": "sede_poblado"}


@pytest.fixture(autouse=True)
def datos():
    cargar(get_db())
    yield


@pytest.fixture
def cli():
    return TestClient(app)


def libre(cli, especialista="u_laura", fecha="2026-12-03"):
    slots = cli.get("/api/disponibilidad", params={"fecha": fecha, "especialista": especialista}, headers=H).json()
    assert slots, "debería haber espacios libres"
    return slots[0]


def nueva(cli, slot, especialista="u_laura", paciente="p_001", **kw):
    body = {"paciente_id": paciente, "especialista_id": especialista,
            "consultorio_id": slot["consultorios"][0]["id"], "inicio": slot["inicio"], "duracion": 30, "tipo": "Control"}
    body.update(kw)
    return cli.post("/api/citas", json=body, headers=H)


def test_sin_sesion_no_hay_acceso(cli):
    assert cli.get("/api/inicio").status_code == 422
    assert cli.get("/api/inicio", headers={"X-Usuario": "u_andrea", "X-Sede": "sede_poblado"}).status_code == 403


def test_especialista_no_usa_funciones_de_recepcion(cli):
    r = cli.get("/api/inicio", headers={"X-Usuario": "u_laura", "X-Sede": "sede_poblado"})
    assert r.status_code == 403


def test_crear_cita_en_espacio_libre(cli):
    r = nueva(cli, libre(cli))
    assert r.status_code == 201, r.text
    assert r.json()["estado"] == "por_confirmar"


def test_no_se_agenda_en_el_pasado(cli):
    r = cli.post("/api/citas", json={"paciente_id": "p_001", "especialista_id": "u_laura",
                                     "consultorio_id": "sede_poblado_c1", "inicio": "2026-12-01T09:00", "duracion": 30}, headers=H)
    assert r.status_code == 409
    assert "pasadas" in r.text


def test_cruce_de_especialista_y_consultorio(cli):
    s = libre(cli)
    assert nueva(cli, s).status_code == 201
    r = nueva(cli, s, paciente="p_002")
    assert r.status_code == 409
    assert "especialista ya tiene" in r.text
    assert "consultorio ya está ocupado" in r.text


def test_consultorio_ocupado_por_otro_especialista(cli):
    s = libre(cli, "u_sara", "2026-12-03")
    assert nueva(cli, s, especialista="u_sara").status_code == 201
    slots_santi = cli.get("/api/disponibilidad", params={"fecha": "2026-12-03", "especialista": "u_santiago"}, headers=H).json()
    mismo = next((x for x in slots_santi if x["inicio"] == s["inicio"]), None)
    if mismo:  # el consultorio que tomó Sara ya no se ofrece
        assert s["consultorios"][0]["id"] not in [c["id"] for c in mismo["consultorios"]]
    r = cli.post("/api/citas", json={"paciente_id": "p_005", "especialista_id": "u_santiago",
                                     "consultorio_id": s["consultorios"][0]["id"], "inicio": s["inicio"], "duracion": 30}, headers=H)
    assert r.status_code == 409


def test_fuera_de_horario_y_rotacion_de_sede(cli):
    # Juan Vélez atiende en Laureles los martes/jueves, no en El Poblado
    r = cli.post("/api/citas", json={"paciente_id": "p_001", "especialista_id": "u_juan",
                                     "consultorio_id": "sede_poblado_c1", "inicio": "2026-12-03T09:00", "duracion": 30}, headers=H)
    assert r.status_code == 409
    assert "no atiende en esta sede" in r.text


def test_acciones_de_la_cita(cli):
    db = get_db()
    hoy = db.citas.find_one({"sede_id": "sede_poblado", "inicio": {"$gte": "2026-12-02T10:30", "$lt": "2026-12-02T18:00"}, "estado": {"$in": ["por_confirmar", "confirmada"]}})
    r = cli.post(f"/api/citas/{hoy['_id']}/accion", json={"accion": "llega"}, headers=H)
    assert r.json()["estado"] == "en_sala"
    assert db.notificaciones.count_documents({"cita_id": hoy["_id"]}) == 1

    futura = db.citas.find_one({"sede_id": "sede_poblado", "inicio": {"$gte": "2026-12-04"}, "estado": "por_confirmar"})
    # no asiste antes de la hora: no
    assert cli.post(f"/api/citas/{futura['_id']}/accion", json={"accion": "no_asiste"}, headers=H).status_code == 409
    # cancelar sin motivo: no
    assert cli.post(f"/api/citas/{futura['_id']}/accion", json={"accion": "cancelar"}, headers=H).status_code == 409
    r = cli.post(f"/api/citas/{futura['_id']}/accion", json={"accion": "cancelar", "motivo": "Viaje"}, headers=H)
    assert r.json()["estado"] == "cancelada"
    assert db.seguimientos.count_documents({"cita_origen_id": futura["_id"], "motivo": "Canceló"}) == 1


def test_no_se_modifica_cita_pasada(cli):
    c = get_db().citas.find_one({"sede_id": "sede_poblado", "inicio": {"$lt": "2026-12-02T08:00"}})
    body = {"paciente_id": c["paciente_id"], "especialista_id": c["especialista_id"], "consultorio_id": c["consultorio_id"],
            "inicio": "2026-12-10T09:00", "duracion": 30}
    r = cli.patch(f"/api/citas/{c['_id']}", json=body, headers=H)
    assert r.status_code == 409


def test_recepcion_no_recibe_informacion_clinica(cli):
    db = get_db()
    c = db.citas.find_one({"estado": "atendida", "sede_id": "sede_poblado"})
    assert "nota_clinica" in c
    r = cli.get(f"/api/citas/{c['_id']}", headers=H).json()
    assert "nota_clinica" not in r
    ficha = cli.get(f"/api/pacientes/{c['paciente_id']}", headers=H).json()
    assert "nota_clinica" not in str(ficha)


def test_pacientes_crear_editar_nunca_eliminar(cli):
    p = {"nombre": "Paciente Prueba", "documento": "123456789", "telefono": "+57 300 000 0000"}
    r = cli.post("/api/pacientes", json=p, headers=H)
    assert r.status_code == 201
    pid = r.json()["id"]
    assert cli.post("/api/pacientes", json=p, headers=H).status_code == 409  # documento repetido
    p["correo"] = "nuevo@correo-demo.co"
    assert cli.put(f"/api/pacientes/{pid}", json=p, headers=H).json()["correo"] == "nuevo@correo-demo.co"
    assert cli.delete(f"/api/pacientes/{pid}", headers=H).status_code == 405


def test_recordatorios_7_y_1_dia_sin_info_clinica(cli):
    msjs = cli.get("/api/comunicacion", headers=H).json()
    tipos = {m["tipo"] for m in msjs}
    assert tipos == {"recordatorio_7", "recordatorio_1"}
    for m in msjs:
        dias = (int(m["cita_inicio"][8:10]) - 2) % 31
        assert (m["tipo"] == "recordatorio_1") == (m["cita_inicio"].startswith("2026-12-03"))
        # idioma según la ficha; plantillas A1/A2/A3 del archivo 16
        assert m["texto"].startswith("Hi " if m["idioma"] == "en" else "Hola ")
        assert m["plantilla"] in ("A1", "A2", "A3")
    # idempotente: no duplica
    assert len(cli.get("/api/comunicacion", headers=H).json()) == len(msjs)
    mid = msjs[0]["id"]
    assert cli.post(f"/api/mensajes/{mid}/estado", json={"estado": "enviado"}, headers=H).json()["estado"] == "enviado"
    # enviar no confirma la cita
    assert get_db().citas.find_one({"_id": msjs[0]["cita_id"]})["estado"] != "confirmada" or msjs[0]["cita"]["estado"] == "confirmada"


def test_seguimiento_y_reprogramacion(cli):
    segs = cli.get("/api/seguimientos", headers=H).json()
    assert segs
    s = segs[0]
    r = cli.post(f"/api/seguimientos/{s['id']}/gestion", json={"estado": "Quiere reagendar", "nota": "Pide la tarde"}, headers=H)
    assert r.json()["estado"] == "Quiere reagendar"
    slot = libre(cli, s["especialista"]["id"] if s["especialista"]["id"] in ("u_laura", "u_sara", "u_santiago") else "u_laura")
    body = {"paciente_id": s["paciente"]["id"], "especialista_id": "u_laura",
            "consultorio_id": slot["consultorios"][0]["id"], "inicio": slot["inicio"], "duracion": 30}
    slot = libre(cli, "u_laura")
    body.update(consultorio_id=slot["consultorios"][0]["id"], inicio=slot["inicio"])
    r = cli.post(f"/api/seguimientos/{s['id']}/reprogramar", json=body, headers=H)
    assert r.status_code == 200, r.text
    seg = get_db().seguimientos.find_one({"_id": s["id"]})
    assert seg["estado"] == "Reagendado" and seg["cita_nueva_id"] == r.json()["id"]


def test_linea_tiempo(cli):
    db = get_db()
    p = db.pacientes.find_one({"_id": {"$lt": "p_180"}})
    r = cli.get(f"/api/pacientes/{p['_id']}/linea-tiempo", headers=H).json()
    assert sum(r["resumen"]["porcentajes"].values()) in (0, 100)
    assert r["plan"]["cumplidas"] == r["resumen"]["conteos"]["asistio"]
    assert r["plan"]["cumplidas"] <= r["plan"]["total_citas"]
    texto = str(r)
    assert p["plan"]["categoria"] not in texto  # la categoría del tratamiento no llega a recepción
    assert "nota_clinica" not in texto
    fechas = [x["fecha"] for x in r["puntos"]]
    assert fechas == sorted(fechas)


def test_porcentajes_suman_100():
    from app.main import _porcentajes
    assert sum(_porcentajes({"a": 1, "b": 1, "c": 1}).values()) == 100
    assert _porcentajes({"a": 0, "b": 0}) == {"a": 0, "b": 0}


def test_mensajes_en_ingles_y_opciones(cli):
    db = get_db()
    seg = db.seguimientos.find_one({"sede_id": "sede_poblado", "motivo": {"$in": ["Canceló", "No asistió"]}})
    db.pacientes.update_one({"_id": seg["paciente_id"]}, {"$set": {"idioma": "en"}})
    m = cli.get(f"/api/seguimientos/{seg['_id']}/mensajes", headers=H).json()
    textos = [x for c in m["categorias"] for x in c["mensajes"]]
    assert m["idioma"] == "en" and all(x["texto"].startswith(("Hi", "Understood", "I completely", "That makes", "Thank")) for x in textos)
    assert any(x["codigo"] == "F5" for x in textos)  # extranjero: fechas de viaje
    assert len(m["opciones"]) == 2
    # legible: sin enlaces codificados ni asteriscos
    assert all("%20" not in x["texto"] and "*" not in x["texto"] and "wa.me" not in x["texto"] for x in textos)
    db.pacientes.update_one({"_id": seg["paciente_id"]}, {"$set": {"idioma": "es"}})
    m = cli.get(f"/api/seguimientos/{seg['_id']}/mensajes", headers=H).json()
    assert {c["motivo"] for c in m["categorias"]} >= {"Canceló", "Abono pendiente", "Urgencia"}


def test_motivos_y_estados_de_gestion(cli):
    r = cli.post("/api/pacientes/p_010/motivos", json={"motivo": "Urgencia", "nota": "Dolor"}, headers=H)
    assert r.status_code == 201 and r.json()["estado"] == "Por contactar"
    r2 = cli.post("/api/pacientes/p_010/motivos", json={"motivo": "Abono pendiente"}, headers=H)
    assert r2.json()["id"] != r.json()["id"]  # puede tener dos motivos a la vez
    again = cli.post("/api/pacientes/p_010/motivos", json={"motivo": "Urgencia"}, headers=H)
    assert again.json()["id"] == r.json()["id"]  # no duplica el mismo motivo abierto
    assert cli.post(f"/api/seguimientos/{r.json()['id']}/gestion", json={"nota": "sin estado"}, headers=H).status_code == 422
    res = cli.get("/api/seguimientos/resumen", headers=H).json()
    assert sum(m["pct"] for m in res["motivos"]) == 100
    pac = cli.get("/api/pacientes", params={"q": get_db().pacientes.find_one({"_id": "p_010"})["nombre"]}, headers=H).json()[0]
    assert set(pac["motivos"]) >= {"Urgencia", "Abono pendiente"}


def test_reagendar_rapido(cli):
    futura = get_db().citas.find_one({"sede_id": "sede_poblado", "inicio": {"$gte": "2026-12-04"}, "estado": "por_confirmar"})
    r = cli.post(f"/api/citas/{futura['_id']}/accion", json={"accion": "cancelar", "motivo": "Viaje"}, headers=H).json()
    sid = r["seguimiento_id"]
    m = cli.get(f"/api/seguimientos/{sid}/mensajes", headers=H).json()
    nueva = cli.post(f"/api/seguimientos/{sid}/reagendar-rapido", json={"inicio": m["opciones"][0]}, headers=H)
    assert nueva.status_code == 200, nueva.text
    assert get_db().seguimientos.find_one({"_id": sid})["estado"] == "Reagendado"
    # el mismo horario ya no está libre
    otra = cli.post(f"/api/citas/{futura['_id']}/accion", json={"accion": "cancelar", "motivo": "x"}, headers=H)
    assert otra.status_code == 409


def test_casos_automaticos(cli):
    motivos = {s["motivo"] for s in cli.get("/api/seguimientos", headers=H).json()}
    assert "Inactivo (+3 meses)" in motivos or "Sin iniciar tratamiento" in motivos


def test_nota_de_hoy_en_linea_de_tiempo(cli):
    db = get_db()
    con_cita = db.citas.find_one({"sede_id": "sede_poblado", "estado": {"$ne": "cancelada"},
                                  "inicio": {"$gte": "2026-12-02", "$lt": "2026-12-02T23:59"}})["paciente_id"]
    assert cli.post(f"/api/pacientes/{con_cita}/notas", json={"texto": "Llamó para confirmar dirección"}, headers=H).status_code == 200
    r = cli.get(f"/api/pacientes/{con_cita}/linea-tiempo", headers=H).json()
    hoy = r["puntos"][r["hoy_index"]]
    assert hoy["editable"] and any("dirección" in n["texto"] for n in hoy["notas"])
    assert sum(p["editable"] for p in r["puntos"]) == 1
    # sin cita hoy: la línea abre en hoy pero no acepta comentarios
    hoy_ids = {c["paciente_id"] for c in db.citas.find({"inicio": {"$gte": "2026-12-02", "$lt": "2026-12-02T23:59"}})}
    sin_cita = next(p["_id"] for p in db.pacientes.find() if p["_id"] not in hoy_ids)
    r = cli.get(f"/api/pacientes/{sin_cita}/linea-tiempo", headers=H).json()
    assert not any(p["editable"] for p in r["puntos"])
    assert cli.post(f"/api/pacientes/{sin_cita}/notas", json={"texto": "x x"}, headers=H).status_code == 409


def test_buscar_por_nombre_o_correo(cli):
    r = cli.get("/api/pacientes", params={"q": "correo-demo", "campos": "nombre_correo"}, headers=H).json()
    assert r
    r = cli.get("/api/pacientes", params={"q": "+57", "campos": "nombre_correo"}, headers=H).json()
    assert r == []


def test_login_con_correo_y_clave():
    os.environ.pop("PERMITIR_X_USUARIO", None)
    try:
        cli = TestClient(app)
        assert cli.post("/api/auth/login", json={"correo": "recepcionista@blissens.com", "clave": "mala"}).status_code == 401
        r = cli.post("/api/auth/login", json={"correo": "recepcionista@blissens.com", "clave": "123456"}).json()
        assert r["habilitado"] and r["sedes"]
        assert cli.get("/api/inicio", headers={"Authorization": f"Bearer {r['token']}", "X-Sede": "sede_poblado"}).status_code == 200
        # sin token no hay acceso, ni siquiera con X-Usuario
        assert cli.get("/api/inicio", headers={"X-Usuario": "u_penelope", "X-Sede": "sede_poblado"}).status_code == 401
        esp = cli.post("/api/auth/login", json={"correo": "especialista@blissens.com", "clave": "123456"}).json()
        assert esp["habilitado"] is True
        adm = cli.post("/api/auth/login", json={"correo": "administrador@blissens.com", "clave": "123456"}).json()
        assert adm["habilitado"] is True and adm["usuario"]["rol"] == "Administrador de organización"
        assert "123456" not in get_db().usuarios.find_one({"_id": "u_penelope"})["clave"]  # guardada cifrada
    finally:
        os.environ["PERMITIR_X_USUARIO"] = "1"


def test_portal_del_paciente(cli):
    assert cli.post("/api/portal/ingresar", json={"cedula": "89456123", "ultimos4": "0000"}).status_code == 401
    r = cli.post("/api/portal/ingresar", json={"cedula": "89456123", "ultimos4": "1515"}).json()
    P = {"X-Paciente": r["token"]}
    assert len(r["citas"]) == 2
    cita = r["citas"][0]
    assert cli.post(f"/api/portal/citas/{cita['id']}/confirmar", headers=P).json()["citas"][0]["estado"] == "confirmada"
    horas = cli.get(f"/api/portal/citas/{cita['id']}/horarios", headers=P).json()
    nueva = horas[-1]["horas"][0]
    r2 = cli.post(f"/api/portal/citas/{cita['id']}/reagendar", json={"inicio": nueva}, headers=P).json()
    assert any(c["inicio"] == nueva for c in r2["citas"])
    # cancelar: no cancela sola; abre WhatsApp y deja la solicitud para recepción
    r3 = cli.post(f"/api/portal/citas/{cita['id']}/solicitar-cancelacion", json={"motivo": "Viaje"}, headers=P).json()
    assert r3["whatsapp"].startswith("https://wa.me/573053069616")
    assert get_db().citas.find_one({"_id": cita["id"]})["estado"] != "cancelada"
    assert get_db().seguimientos.find_one({"paciente_id": "p_cliente", "motivo": "Solicitud del paciente"})
    # sin su token no se puede tocar la cita
    assert cli.post(f"/api/portal/citas/{cita['id']}/confirmar", headers={"X-Paciente": "x"}).status_code == 401


def test_registro_y_diagnostico(cli):
    datos = {"cedula": "70111222", "nombre": "Persona Nueva", "correo": "nueva@correo-demo.co", "telefono": "+57 300 111 2233"}
    r = cli.post("/api/portal/registro", json=datos)
    assert r.status_code == 201 and r.json()["whatsapp"].startswith("https://wa.me/")
    assert cli.post("/api/portal/registro", json=datos).status_code == 409
    assert cli.post("/api/portal/ingresar", json={"cedula": "70111222", "ultimos4": "2233"}).status_code == 200


E = {"X-Usuario": "u_laura", "X-Sede": "sede_poblado"}


def test_especialista_citas_historia_y_terminar(cli):
    db = get_db()
    # sin Seguimiento ni Comunicación ni Inicio
    for ruta in ["/api/inicio", "/api/seguimientos", "/api/comunicacion"]:
        assert cli.get(ruta, headers=E).status_code == 403
    r = cli.get("/api/especialista/citas", params={"fecha": "2026-12-02"}, headers=E).json()
    assert r["citas"] and all(c["especialista"]["id"] == "u_laura" for c in r["citas"])
    c = next(x for x in r["citas"] if x["estado"] in ("por_confirmar", "confirmada") and x["inicio"] > "2026-12-02T10:15")
    # no se termina sin que el paciente haya llegado
    assert cli.post(f"/api/citas/{c['id']}/terminar", json={"comentario": "Control sin novedad"}, headers=E).status_code == 409
    cli.post(f"/api/citas/{c['id']}/accion", json={"accion": "llega"}, headers=E)
    # comentario obligatorio
    assert cli.post(f"/api/citas/{c['id']}/terminar", json={"comentario": ""}, headers=E).status_code == 422
    # sin procedimiento no se puede terminar
    assert cli.post(f"/api/citas/{c['id']}/terminar", json={"comentario": "Se ajustó el aparato"}, headers=E).status_code == 409
    t = cli.post(f"/api/citas/{c['id']}/terminar", json={"comentario": "Se ajustó el aparato; próximo control en 4 semanas",
                                                         "procedimiento": "Control de ortodoncia"}, headers=E)
    assert t.status_code == 200 and t.json()["estado"] == "atendida"
    pid = c["paciente"]["id"]
    h = cli.post(f"/api/pacientes/{pid}/notas-clinicas", json={"texto": "Paciente refiere sensibilidad leve"}, headers=E).json()
    assert len(h) == 2 and all(n["propia"] for n in h)
    # recepción no ve nada clínico
    assert cli.get(f"/api/pacientes/{pid}/historia-clinica", headers=H).status_code == 403
    ficha = cli.get(f"/api/pacientes/{pid}", headers=H).json()
    assert "sensibilidad" not in str(ficha) and "aparato" not in str(ficha)
    # otro especialista lee pero no edita
    O = {"X-Usuario": "u_sara", "X-Sede": "sede_poblado"}
    otra = cli.get(f"/api/pacientes/{pid}/historia-clinica", headers=O).json()
    assert otra and not any(n["propia"] for n in otra)
    assert cli.put(f"/api/pacientes/{pid}/notas-clinicas/{otra[0]['id']}", json={"texto": "cambio"}, headers=O).status_code == 403


def test_rendimiento_especialista(cli):
    r = cli.get("/api/especialista/rendimiento", params={"mes": "2026-11"}, headers=E).json()
    assert [s["id"] for s in r["sedes"]] == ["sede_poblado"]
    m = r["sedes"][0]["actual"]
    assert m["atendidos"] > 0 and 0 <= m["ocupacion"] <= 100
    assert sum(m["asistencia"]["porcentajes"].values()) in (0, 100)
    multi = cli.get("/api/especialista/rendimiento", headers={"X-Usuario": "u_sara", "X-Sede": "sede_poblado"}).json()
    assert len(multi["sedes"]) == 2  # trabaja en dos sedes: métricas por sede


def test_especialista_solo_pacientes_de_su_sede(cli):
    L = {"X-Usuario": "u_camila", "X-Sede": "sede_laureles"}
    lista = cli.get("/api/pacientes", params={"limite": 500}, headers=L).json()
    ids = {p["id"] for p in lista}
    en_sede = set(get_db().citas.distinct("paciente_id", {"sede_id": "sede_laureles"}))
    assert ids and ids <= en_sede



def test_especialista_agenda_propia_e_historia_medica(cli):
    citas = cli.get("/api/citas", params={"desde": "2026-11-01", "hasta": "2026-12-31"}, headers=E).json()
    assert citas and all(c["especialista"]["id"] == "u_laura" for c in citas)
    cat = cli.get("/api/catalogo", headers=E).json()
    assert [e["id"] for e in cat["especialistas"]] == ["u_laura"] and cat["servicios"]
    # no agenda con otro especialista
    r = cli.post("/api/citas", json={"paciente_id": "p_001", "especialista_id": "u_sara", "consultorio_id": "sede_poblado_c1",
                                     "inicio": "2026-12-03T09:00", "duracion": 30}, headers=E)
    assert r.status_code == 403
    # historia médica: URL asignada por el especialista, recepción no la ve
    assert cli.put("/api/pacientes/p_001/historia-medica", json={"url": "javascript:alert(1)"}, headers=E).status_code == 422
    assert cli.put("/api/pacientes/p_001/historia-medica", json={"url": "https://crm.ejemplo.co/historia/p001"}, headers=E).status_code == 200
    assert cli.get("/api/pacientes/p_001/atencion", headers=E).json()["historia_url"].startswith("https://")
    assert "crm.ejemplo" not in str(cli.get("/api/pacientes/p_001", headers=H).json())
    assert cli.put("/api/pacientes/p_001/historia-medica", json={"url": "https://x.co/a"}, headers=H).status_code == 403
    # rendimiento con tratamientos
    rend = cli.get("/api/especialista/rendimiento", params={"mes": "2026-11"}, headers=E).json()["sedes"][0]["actual"]
    assert rend["tratamientos"] and sum(t["pct"] for t in rend["tratamientos"]) == 100


ADM = {"X-Usuario": "u_juan", "X-Sede": "sede_poblado"}      # administrador de organización (y especialista)
LIDER = {"X-Usuario": "u_santiago", "X-Sede": "sede_poblado"}  # administrador de sede (y especialista)


def test_bloqueo_por_intentos_y_cambio_de_clave(cli):
    os.environ.pop("PERMITIR_X_USUARIO", None)
    try:
        c = TestClient(app)
        malo = {"correo": "recepcionista@blissens.com", "clave": "mala"}
        inexistente = {"correo": "nadie@blissens.com", "clave": "mala"}
        # el mensaje no revela si el correo existe
        assert c.post("/api/auth/login", json=malo).json()["detail"] == c.post("/api/auth/login", json=inexistente).json()["detail"]
        for _ in range(3):
            assert c.post("/api/auth/login", json=malo).status_code == 401
        assert c.post("/api/auth/login", json=malo).status_code == 423  # 5.º intento: bloqueo
        assert get_db().usuarios.find_one({"_id": "u_penelope"})["bloqueado"]
        # ni con la clave correcta entra
        assert c.post("/api/auth/login", json={**malo, "clave": "123456"}).status_code == 423
    finally:
        os.environ["PERMITIR_X_USUARIO"] = "1"
    # avisos a los administradores (campana y franja)
    assert any(n.get("tipo") == "bloqueo" for n in cli.get("/api/notificaciones", headers=ADM).json())
    assert [u["id"] for u in cli.get("/api/avisos/bloqueos", headers=LIDER).json()] == ["u_penelope"]
    assert cli.get("/api/avisos/bloqueos", headers=H).json() == []
    assert cli.post("/api/usuarios/u_penelope/clave", json={"clave": "nueva123"}, headers=H).status_code == 403
    assert cli.post("/api/usuarios/u_penelope/clave", json={"clave": "nueva123"}, headers=LIDER).status_code == 200
    assert cli.get("/api/avisos/bloqueos", headers=ADM).json() == []
    assert cli.post("/api/auth/login", json={"correo": "recepcionista@blissens.com", "clave": "nueva123"}).status_code == 200


def test_administradores_trabajan_como_especialistas(cli):
    assert cli.get("/api/especialista/citas", headers=LIDER).status_code == 200
    assert cli.get("/api/especialista/rendimiento", params={"periodo": "semana"}, headers=ADM).status_code == 200
    # rendimiento de la sede: solo administración
    assert cli.get("/api/sede/rendimiento", headers=H).status_code == 403
    assert cli.get("/api/sede/rendimiento", params={"periodo": "dia"}, headers={**H, "X-Usuario": "u_laura"}).status_code == 403
    r = cli.get("/api/sede/rendimiento", params={"periodo": "mes"}, headers=LIDER).json()
    assert r["especialistas"] and "total_tratamientos" in r["general"]["actual"]
    assert r["general"]["actual"]["atendidos"] == sum(e["actual"]["atendidos"] for e in r["especialistas"])


def test_usuarios_se_desactivan_no_se_eliminan(cli):
    # Oficina es solo del administrador de organización
    assert cli.get("/api/usuarios", headers=LIDER).status_code == 403
    assert "celular" in cli.get("/api/usuarios", headers=ADM).json()[0]
    base = {"nombre": "Marta Gómez", "correo": "marta@blissens.com", "roles": ["recepcionista"], "sedes": ["sede_laureles"]}
    nuevo = cli.post("/api/usuarios", json={**base, "clave": "123456"}, headers=ADM)
    assert nuevo.status_code == 201
    uid = nuevo.json()["id"]
    assert cli.post("/api/usuarios", json={**base, "nombre": "Otra", "clave": "123456"}, headers=ADM).status_code == 409
    # asigna sedes a un administrador de sede
    r = cli.put("/api/usuarios/u_santiago", json={"nombre": "Dr. Santiago Gil", "correo": "liderdesede@blissens.com",
                                                  "roles": ["admin_sede"], "sedes": ["sede_poblado", "sede_laureles"]}, headers=ADM).json()
    assert r["sedes"] == ["sede_poblado", "sede_laureles"] and "especialista" in r["roles"]
    d = cli.put(f"/api/usuarios/{uid}", json={**base, "activo": False}, headers=ADM).json()
    assert d["activo"] is False
    assert get_db().usuarios.find_one({"_id": uid})  # sigue en el registro


def test_configuracion_sedes_y_tratamientos(cli):
    assert cli.get("/api/config", headers=LIDER).status_code == 403
    assert cli.post("/api/config/tratamientos", json={"nombre": "X tratamiento", "precio": 1}, headers=LIDER).status_code == 403
    c = cli.get("/api/config", headers=ADM).json()
    assert len(c["sedes"]) == 2 and c["sedes"][0]["consultorios"] == 4 and c["tratamientos"][0]["precio"] > 0
    c = cli.post("/api/config/tratamientos", json={"nombre": "Blanqueamiento", "precio": 450000}, headers=ADM).json()
    t = next(t for t in c["tratamientos"] if t["nombre"] == "Blanqueamiento")
    c = cli.put(f"/api/config/tratamientos/{t['id']}", json={"nombre": "Blanqueamiento", "precio": 500000}, headers=ADM).json()
    assert next(t for t in c["tratamientos"] if t["nombre"] == "Blanqueamiento")["precio"] == 500000
    c = cli.put("/api/config/sedes/sede_laureles", json={"nombre": "Laureles", "direccion": "Cra. 76 #33-10", "consultorios": 3}, headers=ADM).json()
    assert next(s for s in c["sedes"] if s["id"] == "sede_laureles")["consultorios"] == 3
    c = cli.post("/api/config/sedes", json={"nombre": "Envigado", "direccion": "Cl. 38 Sur #43-20", "consultorios": 2}, headers=ADM).json()
    assert len(c["sedes"]) == 3


def test_crear_organizacion(cli):
    body = {"organizacion": "Sonrisas SAS", "sede": "Centro", "direccion": "Cl. 50 #45-10", "consultorios": 2,
            "nombre": "Dra. Ana Ruiz", "correo": "ana@sonrisas.co", "clave": "clave123"}
    r = cli.post("/api/organizaciones", json=body)
    assert r.status_code == 201
    d = r.json()
    assert d["usuario"]["rol"] == "Administrador de organización" and len(d["sedes"]) == 1
    hs = {"Authorization": f"Bearer {d['token']}", "X-Sede": d["sedes"][0]["id"]}
    os.environ.pop("PERMITIR_X_USUARIO", None)
    try:
        c = TestClient(app)
        assert c.get("/api/pacientes", headers=hs).json() == []  # no ve pacientes de Blissens
        assert len(c.get("/api/config", headers=hs).json()["tratamientos"]) == 9
    finally:
        os.environ["PERMITIR_X_USUARIO"] = "1"
    assert cli.post("/api/organizaciones", json={**body, "organizacion": "Otra"}).status_code == 409


def test_notas_de_la_cita_entre_recepcion_y_especialista(cli):
    db = get_db()
    c = db.citas.find_one({"sede_id": "sede_poblado", "inicio": {"$gte": "2026-12-02", "$lt": "2026-12-02T23:59"},
                           "estado": {"$ne": "cancelada"}})
    pid, esp_id = c["paciente_id"], c["especialista_id"]
    esp = db.usuarios.find_one({"_id": esp_id})
    n = cli.post(f"/api/pacientes/{pid}/notas", json={"texto": "Llega con dolor"}, headers=H).json()
    assert n["autor"] == "Penélope Díaz" and n["para"] == esp["nombre"]
    n2 = cli.post(f"/api/pacientes/{pid}/notas", json={"texto": "Gracias, ya lo reviso"}, headers={**H, "X-Usuario": esp_id}).json()
    assert n2["autor"] == esp["nombre"] and n2["para"] == "Recepción"


def test_historia_medica_se_puede_quitar(cli):
    E = {"X-Usuario": "u_laura", "X-Sede": "sede_poblado"}
    assert cli.put("/api/pacientes/p_001/historia-medica", json={"url": "https://crm.demo/p1"}, headers=E).status_code == 200
    assert cli.delete("/api/pacientes/p_001/historia-medica", headers=E).json()["historia_url"] is None
    assert "historia_url" not in get_db().pacientes.find_one({"_id": "p_001"})


def test_citas_de_varias_sedes_para_administracion(cli):
    assert cli.get("/api/admin/citas", headers=H).status_code == 403
    r = cli.get("/api/admin/citas", params={"fecha": "2026-12-02", "sedes": "sede_poblado,sede_laureles"}, headers=ADM).json()
    assert {s["id"] for s in r["sedes"]} == {"sede_poblado", "sede_laureles"}
    assert {c["sede_id"] for c in r["citas"]} == {"sede_poblado", "sede_laureles"} and all(c["sede"] for c in r["citas"])
    # un especialista en una sede
    solo = cli.get("/api/admin/citas", params={"fecha": "2026-12-02", "pares": "u_sara@sede_poblado"}, headers=ADM).json()
    assert solo["citas"] and {(c["especialista_id"], c["sede_id"]) for c in solo["citas"]} == {("u_sara", "sede_poblado")}
    assert cli.get("/api/admin/citas", params={"fecha": "2026-12-02"}, headers=ADM).json()["citas"] == []
    # acción sobre una cita de otra sede (Laureles) entrando por El Poblado
    db = get_db()
    c = db.citas.find_one({"sede_id": "sede_laureles", "estado": "por_confirmar", "inicio": {"$gt": "2026-12-03"}})
    assert cli.post(f"/api/citas/{c['_id']}/accion", json={"accion": "confirmar"}, headers=ADM).json()["estado"] == "confirmada"
    # recepción de El Poblado no puede tocar citas de otra sede
    c2 = db.citas.find_one({"sede_id": "sede_laureles", "estado": "por_confirmar", "inicio": {"$gt": "2026-12-03"}})
    assert cli.post(f"/api/citas/{c2['_id']}/accion", json={"accion": "confirmar"}, headers=H).status_code == 404


def test_rendimiento_combinado(cli):
    q = {"periodo": "mes", "fecha": "2026-11-15"}
    una = cli.get("/api/admin/rendimiento", params={**q, "sedes": "sede_poblado"}, headers=LIDER).json()
    dos = cli.get("/api/admin/rendimiento", params={**q, "sedes": "sede_poblado,sede_laureles"}, headers=LIDER).json()
    assert una["actual"]["atendidos"] == una["por_sede"]["sede_poblado"]["atendidos"]
    assert dos["actual"]["atendidos"] == sum(v["atendidos"] for v in dos["por_sede"].values())
    e1 = cli.get("/api/admin/rendimiento", params={**q, "pares": "u_laura@sede_poblado"}, headers=LIDER).json()["actual"]["atendidos"]
    e2 = cli.get("/api/admin/rendimiento", params={**q, "pares": "u_sara@sede_poblado"}, headers=LIDER).json()["actual"]["atendidos"]
    ambos = cli.get("/api/admin/rendimiento", params={**q, "pares": "u_laura@sede_poblado,u_sara@sede_poblado"}, headers=LIDER).json()
    assert ambos["actual"]["atendidos"] == e1 + e2
    assert all(s["horario_texto"] for s in ambos["sedes"])


def test_oficina_celular_horario_y_ganancia(cli):
    c = cli.get("/api/config", headers=ADM).json()
    pob = next(s for s in c["sedes"] if s["id"] == "sede_poblado")
    lau = next(s for s in c["sedes"] if s["id"] == "sede_laureles")
    assert pob["celular"] == c["organizacion"]["celular"] and lau["celular"] == "+57 301 555 0202"
    t = c["tratamientos"][0]
    assert t["costo"] < t["precio"] and t["descripcion"]
    # la plantilla de 7 días lleva el número y el horario de la sede
    from app import plantillas
    sede = get_db().sedes.find_one({"_id": "sede_laureles"})
    txt = plantillas.armar("A1", {"nombre": "Ana Ruiz"}, {"nombre": "Dra. Sara Ríos"}, sede,
                           __import__("datetime").datetime(2026, 12, 9, 10, 0), "Control")
    assert "+57 301 555 0202" in txt and "8:00 a. m. a 6:00 p. m." in txt and "sábados" not in txt
    # cambiar el número de la organización cambia el de las sedes que lo usan
    c = cli.put("/api/config/organizacion", json={"nombre": "Blissens Odontología", "celular": "+57 300 999 0000"}, headers=ADM).json()
    assert next(s for s in c["sedes"] if s["id"] == "sede_poblado")["celular"] == "+57 300 999 0000"
    assert next(s for s in c["sedes"] if s["id"] == "sede_laureles")["celular"] == "+57 301 555 0202"
    body = {"nombre": "Laureles", "direccion": "Cra. 76 #33-10", "consultorios": 4, "usa_celular_org": True,
            "maps_url": "https://maps.app.goo.gl/demo", "horario": {"semana": ["07:00", "19:00"], "sabado": ["08:00", "12:00"]}}
    c = cli.put("/api/config/sedes/sede_laureles", json=body, headers=ADM).json()
    lau = next(s for s in c["sedes"] if s["id"] == "sede_laureles")
    assert lau["celular"] == "+57 300 999 0000" and lau["maps_url"] == "https://maps.app.goo.gl/demo" and "sábados" in lau["horario_texto"]
    mal = {**body, "horario": {"semana": ["19:00", "07:00"], "sabado": None}}
    assert cli.put("/api/config/sedes/sede_laureles", json=mal, headers=ADM).status_code == 409


def test_agenda_dentro_del_horario_de_la_sede():
    from app.main import _bloques_dia
    camila = get_db().usuarios.find_one({"_id": "u_camila"})
    # Laureles no abre los sábados: aunque su horario lo tenga, ese día no hay agenda
    assert any(h["dia"] == 5 for h in camila["horarios"])
    assert _bloques_dia(camila, "sede_laureles", 5) == []
    assert _bloques_dia(camila, "sede_laureles", 0)


def test_mi_horario_bloqueos_y_dias_disponibles(cli):
    E = {"X-Usuario": "u_laura", "X-Sede": "sede_poblado"}
    dias = cli.get("/api/disponibilidad/dias", params={"especialista": "u_laura"}, headers=H).json()
    assert dias and all(d["libres"] > 0 for d in dias)
    dia = dias[-1]["fecha"]
    agenda = cli.get("/api/disponibilidad/agenda", params={"fecha": dia, "especialista": "u_laura"}, headers=H).json()
    assert {"libre"} <= {f["estado"] for f in agenda}
    # bloquear una tarde sin citas: esas horas dejan de ofrecerse
    db = get_db()
    tarde = [f for f in agenda if f["inicio"][11:] >= "13:00"]
    hay = db.citas.find_one({"especialista_id": "u_laura", "inicio": {"$gte": dia + "T13:00", "$lt": dia + "T23:59"},
                             "estado": {"$in": ["por_confirmar", "confirmada"]}})
    body = {"fecha": dia, "todo_el_dia": False, "desde": "13:00", "hasta": "17:00", "motivo": "Diligencia"}
    r = cli.post("/api/horario/u_laura/bloqueos", json=body, headers=E)
    if hay:
        assert r.status_code == 409 and "Reagéndala" in r.json()["detail"]["problemas"][0]
        return
    assert r.status_code == 201 and tarde
    libres = cli.get("/api/disponibilidad", params={"fecha": dia, "especialista": "u_laura"}, headers=H).json()
    assert not any(x["inicio"][11:] >= "13:00" for x in libres)
    bid = r.json()["bloqueos"][-1]["id"]
    assert cli.delete(f"/api/horario/u_laura/bloqueos/{bid}", headers=E).status_code == 200


def test_no_se_bloquea_donde_hay_cita(cli):
    E = {"X-Usuario": "u_laura", "X-Sede": "sede_poblado"}
    c = get_db().citas.find_one({"especialista_id": "u_laura", "estado": "por_confirmar", "inicio": {"$gt": "2026-12-01"}})
    r = cli.post("/api/horario/u_laura/bloqueos", json={"fecha": c["inicio"][:10], "motivo": "Día libre"}, headers=E)
    assert r.status_code == 409
    # tampoco puede quitar del horario semanal el día de esa cita
    dia = datetime.fromisoformat(c["inicio"]).weekday()
    actual = get_db().usuarios.find_one({"_id": "u_laura"})["horarios"]
    sin_dia = [{k: h[k] for k in ("dia", "inicio", "fin")} for h in actual if h["sede_id"] == "sede_poblado" and h["dia"] != dia]
    assert cli.put("/api/horario/u_laura/semana", json={"sede_id": "sede_poblado", "bloques": sin_dia}, headers=E).status_code == 409
    # ni salirse del horario de la sede
    fuera = [{"dia": 0, "inicio": "06:00", "fin": "12:00"}]
    assert cli.put("/api/horario/u_laura/semana", json={"sede_id": "sede_poblado", "bloques": fuera}, headers=E).status_code == 409
    # otro especialista no puede tocar su horario; la administración sí
    assert cli.post("/api/horario/u_laura/bloqueos", json={"fecha": "2027-01-15"}, headers={**E, "X-Usuario": "u_sara"}).status_code == 403
    assert cli.post("/api/horario/u_laura/bloqueos", json={"fecha": "2027-01-15"}, headers=LIDER).status_code == 201


def test_exportar_base_de_datos(cli):
    import io
    import zipfile
    from openpyxl import load_workbook
    assert cli.get("/api/exportar", headers=LIDER).status_code == 403
    r = cli.get("/api/exportar", params={"formato": "xlsx"}, headers=ADM)
    assert r.status_code == 200
    libro = load_workbook(io.BytesIO(r.content))
    assert {"citas", "pacientes", "usuarios", "sedes", "bloqueos"} <= set(libro.sheetnames)
    cab = [c.value for c in libro["usuarios"][1]]
    assert "correo" in cab and "clave" not in cab  # nunca se exportan claves
    assert libro["pacientes"].max_row > 200
    z = zipfile.ZipFile(io.BytesIO(cli.get("/api/exportar", params={"formato": "csv"}, headers=ADM).content))
    assert "citas.csv" in z.namelist() and "clave" not in z.read("usuarios.csv").decode("utf-8-sig").splitlines()[0]
