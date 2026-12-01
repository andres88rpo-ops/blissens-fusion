"""Servidor unificado Blissens Fusion (FastAPI + React dist/ + Blissens Plus IA & Semáforo).
Listo para ejecutar localmente o en cualquier hosting con:
    python server.py
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("MONGO_URI", "mongomock://")

ROOT_DIR = Path(__file__).parent
BACKEND_DIR = ROOT_DIR / "backend"
DIST_DIR = ROOT_DIR / "dist"

sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(ROOT_DIR))

from fastapi import Depends, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import uvicorn

from app.db import get_db
from app.main import Contexto, app, personal
import blissens_plus


def _validar_rol_plus(ctx: Contexto):
    roles = set(ctx.usuario.get("roles", []))
    if not (roles & {"recepcionista", "admin_sede", "dueno"}):
        raise HTTPException(403, "Solo disponible para Recepción y Administración")


class PreguntaPlus(BaseModel):
    pregunta: str


@app.get("/api/plus/rol")
def plus_rol(ctx: Contexto = Depends(personal)):
    roles = set(ctx.usuario.get("roles", []))
    return {
        "permitido": bool(roles & {"recepcionista", "admin_sede", "dueno"}),
        "roles": list(roles),
    }


@app.get("/api/plus/semaforo")
def plus_semaforo(ctx: Contexto = Depends(personal)):
    _validar_rol_plus(ctx)
    return blissens_plus.calcular_semaforo_y_recuperable(get_db(), ctx.sede["_id"])


@app.post("/api/plus/asistente")
def plus_asistente(body: PreguntaPlus, ctx: Contexto = Depends(personal)):
    _validar_rol_plus(ctx)
    resp = blissens_plus.responder_asistente_plus(
        body.pregunta, get_db(), ctx.sede["_id"], ctx.usuario.get("nombre", "")
    )
    return {"respuesta": resp}


@app.on_event("startup")
def _autopilot_al_iniciar():
    db = get_db()
    for sede_doc in db.sedes.find({}):
        blissens_plus.autopilot_llenar_dia(db, sede_doc["_id"])


@app.get("/api/plus/autopilot")
def plus_autopilot_resumen(ctx: Contexto = Depends(personal)):
    _validar_rol_plus(ctx)
    return blissens_plus.resumen_dia_autopilot(get_db(), ctx.sede["_id"])


@app.post("/api/plus/autopilot/ejecutar")
def plus_autopilot_ejecutar(ctx: Contexto = Depends(personal)):
    _validar_rol_plus(ctx)
    return blissens_plus.autopilot_llenar_dia(get_db(), ctx.sede["_id"])


@app.get("/api/plus/responder")
def plus_responder_paciente(cita_id: str, accion: str = "confirmar", json: int = 0):
    res = blissens_plus.procesar_respuesta_paciente(get_db(), cita_id, accion)
    if json:
        return res
    extra = ""
    if res.get("reasignada"):
        r = res["reasignada"]
        extra = f"<p style='color:#143D2B;font-weight:600;'>⚡ El bot liberó el hueco y lo reasignó automáticamente a <b>{r['paciente']}</b> ({r['hora']}).</p>"
    return HTMLResponse(
        f"<html><body style='font-family:system-ui;background:#FAF8F4;color:#183024;padding:40px;text-align:center;'>"
        f"<div style='max-width:480px;margin:auto;background:#fff;padding:28px;border-radius:16px;border:1px solid #D4DDD6;'>"
        f"<h2>🦷 Blissens Odontología</h2><p>{res['mensaje']}</p>{extra}"
        f"<a href='/' style='display:inline-block;margin-top:12px;padding:10px 18px;background:#143D2B;color:#fff;border-radius:8px;text-decoration:none;'>Volver a Blissens</a>"
        f"</div></body></html>"
    )


@app.get("/api/plus/portal-catalogo")
def plus_portal_catalogo(sede_id: str = "sede_poblado", fecha: str = "", especialista_id: str = ""):
    return blissens_plus.portal_catalogo(get_db(), sede_id, fecha or None, especialista_id or None)


@app.post("/api/plus/portal-agendar")
def plus_portal_agendar(data: dict):
    return blissens_plus.portal_agendar(get_db(), data)


@app.get("/api/plus/exportar-semaforo")
def plus_exportar_semaforo(ctx: Contexto = Depends(personal)):
    _validar_rol_plus(ctx)
    xlsx = blissens_plus.exportar_semaforo_excel(get_db(), ctx.sede["_id"])
    return Response(
        content=xlsx,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=semaforo_{ctx.sede['_id']}.xlsx"},
    )


WIDGET_HTML = """
<style>
:root {
  --verde-900: #5B21B6 !important;
  --verde-800: #6D28D9 !important;
  --verde-700: #7C3AED !important;
  --verde-600: #8B5CF6 !important;
  --verde-100: #F3EBF9 !important;
  --verde-50: #FAF5FF !important;
  --fondo: #FDF8FC !important;
  --tarjeta: #FFFFFF !important;
  --borde: #EBDDF5 !important;
  --borde-fuerte: #D8C2EC !important;
  --texto: #2B2238 !important;
  --texto-2: #6D597A !important;
  --texto-3: #9683A6 !important;
}
body { background: #FDF8FC !important; color: #2B2238 !important; }
.sidebar {
  background: linear-gradient(180deg, #4C1D95 0%, #6D28D9 65%, #7C3AED 100%) !important;
  color: #F5F0FF !important;
}
.sidebar .nav a.activo {
  background: rgba(255, 255, 255, 0.16) !important;
  color: #FFFFFF !important;
}
.sidebar .sede-card {
  background: rgba(255, 255, 255, 0.11) !important;
  border-color: rgba(255, 255, 255, 0.18) !important;
}
.sidebar .logo b {
  background: linear-gradient(135deg, #FDE7F3 0%, #DDD6FE 55%, #BFDBFE 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.topbar { background: rgba(255, 255, 255, 0.88) !important; border-bottom-color: #EBDDF5 !important; backdrop-filter: blur(8px); }
.card, .kpi, .panel { border-color: #EBDDF5 !important; box-shadow: 0 4px 16px rgba(139, 92, 246, 0.06) !important; }
.btn.primario, .fab-nueva, .pildora.activo, .chip.activo {
  background: linear-gradient(135deg, #7C3AED 0%, #EC4899 100%) !important;
  border-color: transparent !important;
  color: #FFFFFF !important;
}
#blissens-plus-fab {
  position: fixed; right: 22px; top: 50%; transform: translateY(-50%);
  width: 56px; height: 56px; border-radius: 50%; z-index: 999999;
  background: linear-gradient(135deg, #8B5CF6 0%, #EC4899 100%);
  color: #FFFFFF; border: 2px solid #F3EBF9; font-size: 24px;
  display: none; align-items: center; justify-content: center;
  cursor: grab; box-shadow: 0 8px 24px rgba(139, 92, 246, 0.35); user-select: none;
}
#blissens-plus-fab:active { cursor: grabbing; }
#blissens-plus-panel {
  position: fixed; right: 88px; top: 50%; transform: translateY(-50%);
  width: 380px; max-width: calc(100vw - 32px); max-height: 78vh;
  background: #FDF8FC; color: #2B2238; border: 1px solid #E4D4F4;
  border-radius: 16px; box-shadow: 0 16px 40px rgba(91, 33, 182, 0.22);
  z-index: 99998; display: none; flex-direction: column; overflow: hidden;
  font-family: system-ui, -apple-system, sans-serif;
}
.bp-head { background: linear-gradient(135deg, #5B21B6 0%, #9D174D 100%); color: #FFFFFF; padding: 12px 14px; display: flex; justify-content: space-between; align-items: center; }
.bp-tabs { display: flex; background: #F3EBF9; border-bottom: 1px solid #E4D4F4; }
.bp-tab { flex: 1; padding: 9px; border: none; background: transparent; cursor: pointer; font-weight: 600; color: #6D597A; font-size: 13px; }
.bp-tab.active { background: #FDF8FC; color: #5B21B6; border-bottom: 2px solid #8B5CF6; }
.bp-body { padding: 12px; overflow-y: auto; flex: 1; font-size: 13px; }
.bp-chip { background: #F3EBF9; color: #5B21B6; border: 1px solid #DFC9F5; border-radius: 999px; padding: 5px 10px; font-size: 12px; cursor: pointer; margin: 2px; }
.bp-msg { background: #FFFFFF; border: 1px solid #EBDDF5; border-radius: 10px; padding: 9px 11px; margin: 8px 0; white-space: pre-line; line-height: 1.4; }
.bp-btn { background: linear-gradient(135deg, #7C3AED 0%, #EC4899 100%); color: #FFFFFF; border: none; border-radius: 8px; padding: 8px 12px; cursor: pointer; font-weight: 600; }
.bp-kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-bottom: 10px; }
.bp-kpi { background: #FFFFFF; border: 1px solid #EBDDF5; border-radius: 10px; padding: 8px; text-align: center; }
#blissens-plus-top-btn {
  display: none; align-items: center; gap: 6px; margin: 0 0 12px 0;
  background: linear-gradient(135deg, #8B5CF6 0%, #EC4899 100%);
  color: #FFFFFF; border: 1px solid #F3EBF9; border-radius: 10px;
  padding: 9px 16px; font-size: 13px; font-weight: 600; cursor: pointer;
  box-shadow: 0 4px 14px rgba(139, 92, 246, 0.24); font-family: system-ui, -apple-system, sans-serif;
}
#blissens-plus-top-btn:hover { filter: brightness(1.06); }
</style>
<button id="blissens-plus-top-btn" title="Organizar y llenar la agenda del día con Piloto Automático">⚡ Organizar agenda del día</button>
<div id="blissens-plus-fab" title="Asistente IA y Semáforo (arrastrable)">🤖</div>
<div id="blissens-plus-panel">
  <div class="bp-head">
    <strong>✨ Blissens Plus · IA & Semáforo</strong>
    <button id="bp-close" style="background:none;border:none;color:#F7F5F0;font-size:18px;cursor:pointer;">✕</button>
  </div>
  <div class="bp-tabs">
    <button class="bp-tab active" data-tab="ia">✨ IA</button>
    <button class="bp-tab" data-tab="auto">🤖 Piloto</button>
    <button class="bp-tab" data-tab="sem">🚦 Semáforo</button>
  </div>
  <div class="bp-body" id="bp-tab-ia">
    <div>
      <button class="bp-chip" data-q="¿Cómo están las citas de hoy?">📅 Citas hoy</button>
      <button class="bp-chip" data-q="¿Quiénes están en rojo?">🔴 Pacientes en rojo</button>
      <button class="bp-chip" data-q="¿Cuánto ingreso podemos recuperar?">💰 Recuperable</button>
      <button class="bp-chip" data-q="Ocupa el primer hueco libre de mañana">⚡ Ocupar 1er hueco</button>
    </div>
    <div id="bp-chat-log"><div class="bp-msg">¡Hola! Pregúntame sobre citas, semáforo de riesgo o ingreso recuperable de esta sede.</div></div>
    <form id="bp-ia-form" style="display:flex;gap:6px;margin-top:8px;">
      <input id="bp-ia-input" type="text" placeholder="Escribe tu pregunta..." style="flex:1;padding:8px;border:1px solid #CBD5CE;border-radius:8px;" />
      <button type="submit" class="bp-btn">Enviar</button>
    </form>
  </div>
  <div class="bp-body" id="bp-tab-auto" style="display:none;">
    <div id="bp-auto-content">Cargando piloto automático...</div>
  </div>
  <div class="bp-body" id="bp-tab-sem" style="display:none;">
    <div id="bp-sem-content">Cargando semáforo...</div>
  </div>
</div>
<script>
(function() {
  const fab = document.getElementById('blissens-plus-fab');
  const topBtn = document.getElementById('blissens-plus-top-btn');
  const panel = document.getElementById('blissens-plus-panel');
  let lastToken = null;
  let allowedForToken = false;

  function getSesion() {
    try { return JSON.parse(localStorage.getItem('blissens_sesion') || 'null'); } catch { return null; }
  }
  async function syncVisibility() {
    const s = getSesion();
    if (!s || !s.token) {
      lastToken = null; allowedForToken = false;
      fab.style.display = 'none';
      if (topBtn) topBtn.style.display = 'none';
      panel.style.display = 'none';
      return;
    }
    if (s.token !== lastToken) {
      lastToken = s.token; allowedForToken = false;
      try {
        const r = await fetch('/api/plus/rol', {
          headers: { Authorization: `Bearer ${s.token}`, 'X-Sede': s.sede || 'sede_poblado' }
        });
        if (r.ok) { const d = await r.json(); allowedForToken = Boolean(d.permitido); }
      } catch {}
    }
    fab.style.display = allowedForToken ? 'flex' : 'none';
    if (topBtn) {
      if (allowedForToken) {
        const cont = document.querySelector('main .contenido, main, .contenido');
        if (cont && topBtn.parentElement !== cont) {
          cont.insertBefore(topBtn, cont.firstChild);
        }
        topBtn.style.display = 'inline-flex';
      } else {
        topBtn.style.display = 'none';
      }
    }
    if (!allowedForToken) panel.style.display = 'none';
  }
  if (topBtn) {
    topBtn.onclick = async () => {
      const s = getSesion();
      if (!s) return;
      topBtn.textContent = '⏳ Organizando agenda...';
      try {
        await fetch('/api/plus/autopilot/ejecutar', { method: 'POST', headers: { Authorization: `Bearer ${s.token}`, 'X-Sede': s.sede || 'sede_poblado' } });
        panel.style.display = 'flex';
        document.querySelectorAll('.bp-tab').forEach(b => b.classList.toggle('active', b.dataset.tab === 'auto'));
        document.getElementById('bp-tab-ia').style.display = 'none';
        document.getElementById('bp-tab-auto').style.display = 'block';
        document.getElementById('bp-tab-sem').style.display = 'none';
        await cargarAutopilot();
      } finally {
        topBtn.textContent = '⚡ Organizar agenda del día';
      }
    };
  }
  const BLISSENS_LOGO_SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="42" height="42" style="flex-shrink:0;filter:drop-shadow(0 3px 8px rgba(139,92,246,0.28));"><defs><linearGradient id="bpRing" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#C4B5FD"/><stop offset="50%" stop-color="#F472B6"/><stop offset="100%" stop-color="#93C5FD"/></linearGradient><linearGradient id="bpLet" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#7C3AED"/><stop offset="50%" stop-color="#DB2777"/><stop offset="100%" stop-color="#2563EB"/></linearGradient></defs><circle cx="100" cy="100" r="94" fill="#FFF9FC" stroke="url(#bpRing)" stroke-width="6"/><circle cx="100" cy="100" r="83" fill="none" stroke="url(#bpRing)" stroke-width="2" stroke-opacity="0.55"/><text x="86" y="102" text-anchor="middle" font-family="Georgia, serif" font-size="78" fill="url(#bpLet)">B</text><text x="112" y="144" text-anchor="middle" font-family="Georgia, serif" font-size="78" fill="url(#bpLet)">S</text></svg>`;
  function inyectarLogo() {
    document.querySelectorAll('.logo, .login-marca').forEach((el) => {
      if (el.querySelector('.bp-svg-logo')) return;
      const wrap = document.createElement('div');
      wrap.className = 'bp-svg-logo';
      wrap.style.cssText = 'display:flex;align-items:center;gap:10px;margin-bottom:6px;';
      wrap.innerHTML = BLISSENS_LOGO_SVG;
      const txtWrap = document.createElement('div');
      txtWrap.style.cssText = 'display:flex;flex-direction:column;line-height:1.15;';
      while (el.firstChild) txtWrap.appendChild(el.firstChild);
      wrap.appendChild(txtWrap);
      el.appendChild(wrap);
    });
  }
  function inyectarContacto() {
    const enPaciente = window.location.pathname.startsWith('/paciente');
    const prev = document.getElementById('bp-contact-card');
    if (!enPaciente) {
      if (prev) prev.remove();
      return;
    }
    const target = document.querySelector('main');
    if (!target || prev) return;
    const card = document.createElement('div');
    card.id = 'bp-contact-card';
    card.style.cssText = 'margin:0 auto 18px;max-width:560px;width:100%;background:#FFFFFF;border:1px solid #EBDDF5;border-radius:14px;padding:14px 16px;box-shadow:0 4px 16px rgba(139,92,246,0.06);font-size:13px;color:#2B2238;';
    card.innerHTML = `
      <div style="font-weight:700;color:#5B21B6;margin-bottom:6px;">📍 Blissens Odontología · Tu futura sonrisa</div>
      <div style="color:#6D597A;margin-bottom:10px;line-height:1.45;">
        <strong>Equipo médico:</strong> Drs. Sara López y Juan M. Olarte<br>
        <strong>Dirección:</strong> Cra. 25 # 1A Sur 45, C.C. El Tesoro, Torre Médica 2, Cons. 1156 · Medellín
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
        <a href="https://maps.google.com/?q=CC+El+Tesoro+Torre+Medica+2+Medellin" target="_blank" rel="noopener" style="background:#F3EBF9;color:#5B21B6;border:1px solid #DFC9F5;border-radius:999px;padding:6px 12px;text-decoration:none;font-weight:600;font-size:12px;">🗺️ Google Maps</a>
        <a href="https://www.instagram.com/blissens.odontologia/" target="_blank" rel="noopener" style="background:#FDF2F8;color:#9D174D;border:1px solid #FBCFE8;border-radius:999px;padding:6px 12px;text-decoration:none;font-weight:600;font-size:12px;">📸 Instagram @blissens.odontologia</a>
        <a href="https://open.spotify.com/show/2zGI75V8Vhor9gle" target="_blank" rel="noopener" style="background:#ECFDF5;color:#065F46;border:1px solid #A7F3D0;border-radius:999px;padding:6px 12px;text-decoration:none;font-weight:600;font-size:12px;">🎧 Podcast B Talks (Spotify)</a>
        <button id="bp-toggle-book" type="button" style="background:linear-gradient(135deg,#7C3AED 0%,#EC4899 100%);color:#fff;border:none;border-radius:999px;padding:7px 14px;font-weight:600;font-size:12px;cursor:pointer;">🗓️ Agendar nueva cita en línea</button>
      </div>
      <div id="bp-book-box" style="display:none;margin-top:12px;padding-top:12px;border-top:1px solid #EBDDF5;">
        <div style="font-weight:700;color:#5B21B6;margin-bottom:8px;">🗓️ Agenda tu cita directo (fecha, servicio y especialista)</div>
        <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-bottom:8px;">
          <select id="bp-b-sede" style="width:100%;min-width:0;box-sizing:border-box;padding:7px;border:1px solid #D8C2EC;border-radius:8px;"></select>
          <select id="bp-b-srv" style="width:100%;min-width:0;box-sizing:border-box;padding:7px;border:1px solid #D8C2EC;border-radius:8px;"></select>
          <select id="bp-b-esp" style="width:100%;min-width:0;box-sizing:border-box;padding:7px;border:1px solid #D8C2EC;border-radius:8px;"></select>
          <input id="bp-b-fecha" type="date" style="width:100%;min-width:0;box-sizing:border-box;padding:7px;border:1px solid #D8C2EC;border-radius:8px;" />
        </div>
        <div id="bp-b-horas" style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px;"></div>
        <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-bottom:8px;">
          <input id="bp-b-ced" placeholder="Cédula" style="width:100%;min-width:0;box-sizing:border-box;padding:7px;border:1px solid #D8C2EC;border-radius:8px;" />
          <input id="bp-b-nom" placeholder="Nombre completo" style="width:100%;min-width:0;box-sizing:border-box;padding:7px;border:1px solid #D8C2EC;border-radius:8px;" />
          <input id="bp-b-tel" placeholder="Celular / WhatsApp" style="width:100%;min-width:0;box-sizing:border-box;padding:7px;border:1px solid #D8C2EC;border-radius:8px;" />
        </div>
        <button id="bp-b-submit" type="button" class="bp-btn" style="width:100%;">✅ Confirmar y agendar cita</button>
        <div id="bp-b-msg" style="margin-top:8px;"></div>
      </div>
    `;
    target.insertBefore(card, target.firstChild);

    let horaSel = '';
    async function cargarCatalogo(keepSel) {
      const sedeEl = document.getElementById('bp-b-sede');
      const espEl = document.getElementById('bp-b-esp');
      const fechaEl = document.getElementById('bp-b-fecha');
      const srvEl = document.getElementById('bp-b-srv');
      const q = new URLSearchParams({
        sede_id: (keepSel && sedeEl.value) || 'sede_poblado',
        fecha: (keepSel && fechaEl.value) || '',
        especialista_id: (keepSel && espEl.value) || '',
      });
      const r = await fetch('/api/plus/portal-catalogo?' + q.toString());
      if (!r.ok) return;
      const d = await r.json();
      if (!keepSel || !sedeEl.options.length) {
        sedeEl.innerHTML = d.sedes.map(s => `<option value="${s.id}">${s.nombre}</option>`).join('');
      }
      sedeEl.value = d.sede_id;
      if (!srvEl.options.length) {
        srvEl.innerHTML = d.servicios.map(s => `<option value="${s}">${s}</option>`).join('');
      }
      espEl.innerHTML = d.especialistas.map(e => `<option value="${e.id}">${e.nombre}</option>`).join('');
      espEl.value = d.especialista_id || '';
      fechaEl.value = d.fecha;
      horaSel = d.horas_libres[0] || '';
      const hBox = document.getElementById('bp-b-horas');
      hBox.innerHTML = d.horas_libres.slice(0, 10).map(h =>
        `<button type="button" class="bp-chip bp-h-btn" data-h="${h}" style="${h === horaSel ? 'background:#7C3AED;color:#fff;' : ''}">${h}</button>`
      ).join('') || '<small>Sin horarios libres este día.</small>';
      hBox.querySelectorAll('.bp-h-btn').forEach(b => {
        b.onclick = () => {
          horaSel = b.dataset.h;
          hBox.querySelectorAll('.bp-h-btn').forEach(x => {
            x.style.background = x === b ? '#7C3AED' : '#F3EBF9';
            x.style.color = x === b ? '#fff' : '#5B21B6';
          });
        };
      });
    }

    document.getElementById('bp-toggle-book').onclick = () => {
      const box = document.getElementById('bp-book-box');
      const open = box.style.display === 'none';
      box.style.display = open ? 'block' : 'none';
      if (open) cargarCatalogo(false);
    };
    ['bp-b-sede', 'bp-b-esp', 'bp-b-fecha'].forEach(id => {
      document.getElementById(id).onchange = () => cargarCatalogo(true);
    });
    document.getElementById('bp-b-submit').onclick = async () => {
      const msgBox = document.getElementById('bp-b-msg');
      const body = {
        sede_id: document.getElementById('bp-b-sede').value,
        servicio: document.getElementById('bp-b-srv').value,
        especialista_id: document.getElementById('bp-b-esp').value,
        fecha: document.getElementById('bp-b-fecha').value,
        hora: horaSel,
        cedula: document.getElementById('bp-b-ced').value,
        nombre: document.getElementById('bp-b-nom').value,
        telefono: document.getElementById('bp-b-tel').value,
      };
      const rr = await fetch('/api/plus/portal-agendar', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const rd = await rr.json();
      msgBox.innerHTML = `<div class="bp-msg" style="background:${rd.ok ? '#F3EBF9' : '#FEE2E2'};">${rd.mensaje}</div>`;
      if (rd.ok) cargarCatalogo(true);
    };
  }
  setInterval(() => { inyectarLogo(); inyectarContacto(); syncVisibility(); }, 600);
  inyectarLogo();
  inyectarContacto();
  syncVisibility();

  function clampPos() {
    if (fab.style.left && fab.style.left !== 'auto') {
      const l = parseFloat(fab.style.left), t = parseFloat(fab.style.top);
      if (Number.isFinite(l) && Number.isFinite(t)) {
        fab.style.left = Math.max(10, Math.min(window.innerWidth - 66, l)) + 'px';
        fab.style.top = Math.max(10, Math.min(window.innerHeight - 66, t)) + 'px';
      }
    }
  }
  try {
    const pos = JSON.parse(localStorage.getItem('blissens_jason_fab_pos') || 'null');
    if (pos && typeof pos.left === 'number' && typeof pos.top === 'number') {
      fab.style.left = Math.max(10, Math.min(window.innerWidth - 66, pos.left)) + 'px';
      fab.style.top = Math.max(10, Math.min(window.innerHeight - 66, pos.top)) + 'px';
      fab.style.right = 'auto'; fab.style.transform = 'none';
    }
  } catch {}
  window.addEventListener('resize', clampPos);
  window.addEventListener('keydown', (e) => {
    if (e.altKey && e.key.toLowerCase() === 'i' && allowedForToken) {
      panel.style.display = panel.style.display === 'flex' ? 'none' : 'flex';
      if (panel.style.display === 'flex') cargarSemaforo();
    }
  });

  let dragging = false, moved = false, sx = 0, sy = 0, ol = 0, ot = 0;
  fab.addEventListener('mousedown', (e) => {
    dragging = true; moved = false;
    const r = fab.getBoundingClientRect();
    sx = e.clientX; sy = e.clientY; ol = r.left; ot = r.top;
  });
  document.addEventListener('mousemove', (e) => {
    if (!dragging) return;
    const dx = e.clientX - sx, dy = e.clientY - sy;
    if (!moved && Math.hypot(dx, dy) > 5) moved = true;
    if (moved) {
      fab.style.left = Math.max(6, Math.min(window.innerWidth - 62, ol + dx)) + 'px';
      fab.style.top = Math.max(6, Math.min(window.innerHeight - 62, ot + dy)) + 'px';
      fab.style.right = 'auto'; fab.style.transform = 'none';
    }
  });
  document.addEventListener('mouseup', () => {
    if (!dragging) return;
    dragging = false;
    if (moved) {
      const r = fab.getBoundingClientRect();
      localStorage.setItem('blissens_jason_fab_pos', JSON.stringify({ left: r.left, top: r.top }));
    } else {
      panel.style.display = panel.style.display === 'flex' ? 'none' : 'flex';
      if (panel.style.display === 'flex') cargarSemaforo();
    }
  });
  document.getElementById('bp-close').onclick = () => { panel.style.display = 'none'; };

  document.querySelectorAll('.bp-tab').forEach(btn => {
    btn.onclick = () => {
      document.querySelectorAll('.bp-tab').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const t = btn.dataset.tab;
      document.getElementById('bp-tab-ia').style.display = t === 'ia' ? 'block' : 'none';
      document.getElementById('bp-tab-auto').style.display = t === 'auto' ? 'block' : 'none';
      document.getElementById('bp-tab-sem').style.display = t === 'sem' ? 'block' : 'none';
      if (t === 'sem') cargarSemaforo();
      if (t === 'auto') cargarAutopilot();
    };
  });

  async function cargarAutopilot() {
    const s = getSesion();
    if (!s) return;
    const r = await fetch('/api/plus/autopilot', { headers: { Authorization: `Bearer ${s.token}`, 'X-Sede': s.sede || 'sede_poblado' } });
    if (!r.ok) return;
    const d = await r.json();
    const box = document.getElementById('bp-auto-content');
    const items = (d.citas_ia || []).slice(0, 6).map(c =>
      `<div style="padding:6px 0;border-bottom:1px solid #EAEAEA;">
        <strong>${c.hora} · ${c.paciente}</strong> (${c.estado})<br>
        <button class="bp-chip bp-resp" data-cid="${c.cita_id}" data-acc="confirmar">✅ Confirmar</button>
        <button class="bp-chip bp-resp" data-cid="${c.cita_id}" data-acc="cancelar">❌ Cancelar y reasignar</button>
      </div>`
    ).join('') || '<div class="bp-msg">Sin citas nuevas de piloto automático aún para hoy.</div>';
    box.innerHTML = `
      <div class="bp-kpis">
        <div class="bp-kpi"><div>Total día</div><strong>${d.total_citas}</strong></div>
        <div class="bp-kpi"><div>✅ Conf.</div><strong>${d.confirmadas}</strong></div>
        <div class="bp-kpi"><div>⏳ Pend.</div><strong>${d.por_confirmar}</strong></div>
      </div>
      <button id="bp-run-auto" class="bp-btn" style="width:100%;margin-bottom:8px;">⚡ Llenar huecos del día (${d.fecha})</button>
      <div id="bp-auto-msg"></div>
      <div><strong>Citas gestionadas por el bot (${(d.citas_ia || []).length}):</strong>${items}</div>
    `;
    document.getElementById('bp-run-auto').onclick = async () => {
      const rr = await fetch('/api/plus/autopilot/ejecutar', { method: 'POST', headers: { Authorization: `Bearer ${s.token}`, 'X-Sede': s.sede || 'sede_poblado' } });
      if (rr.ok) { cargarAutopilot(); }
    };
    box.querySelectorAll('.bp-resp').forEach(b => {
      b.onclick = async () => {
        const rr = await fetch(`/api/plus/responder?cita_id=${b.dataset.cid}&accion=${b.dataset.acc}&json=1`);
        const rd = await rr.json();
        await cargarAutopilot();
        const mbox = document.getElementById('bp-auto-msg');
        if (mbox) {
          let txt = rd.mensaje;
          if (rd.reasignada) txt += `\n⚡ Reasignada automáticamente a ${rd.reasignada.paciente}`;
          mbox.innerHTML = `<div class="bp-msg" style="background:#E6EFE9;">${txt}</div>`;
        }
      };
    });
  }

  async function preguntar(q) {
    const s = getSesion();
    if (!s) return;
    const log = document.getElementById('bp-chat-log');
    log.innerHTML += `<div class="bp-msg" style="background:#E6EFE9;"><strong>Tú:</strong> ${q}</div>`;
    const r = await fetch('/api/plus/asistente', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${s.token}`, 'X-Sede': s.sede || 'sede_poblado' },
      body: JSON.stringify({ pregunta: q })
    });
    const d = await r.json();
    log.innerHTML += `<div class="bp-msg">${d.respuesta || 'Sin respuesta'}</div>`;
    log.scrollTop = log.scrollHeight;
  }
  document.querySelectorAll('.bp-chip').forEach(c => { c.onclick = () => preguntar(c.dataset.q); });
  document.getElementById('bp-ia-form').onsubmit = (e) => {
    e.preventDefault();
    const inp = document.getElementById('bp-ia-input');
    if (inp.value.trim()) { preguntar(inp.value.trim()); inp.value = ''; }
  };

  async function cargarSemaforo() {
    const s = getSesion();
    if (!s) return;
    const r = await fetch('/api/plus/semaforo', { headers: { Authorization: `Bearer ${s.token}`, 'X-Sede': s.sede || 'sede_poblado' } });
    if (!r.ok) return;
    const d = await r.json();
    const box = document.getElementById('bp-sem-content');
    const filas = d.top_riesgo.slice(0, 6).map(p =>
      `<div style="padding:6px 0;border-bottom:1px solid #EAEAEA;"><strong>${p.semaforo} ${p.nombre}</strong> (${p.puntos} pts)<br><small style="color:#52665B;">${p.motivos}</small></div>`
    ).join('');
    box.innerHTML = `
      <div class="bp-kpis">
        <div class="bp-kpi"><div>🔴 Rojo</div><strong>${d.rojos}</strong></div>
        <div class="bp-kpi"><div>🟡 Amarillo</div><strong>${d.amarillos}</strong></div>
        <div class="bp-kpi"><div>🟢 Verde</div><strong>${d.verdes}</strong></div>
      </div>
      <div class="bp-msg">💰 <strong>Ingreso recuperable estimado:</strong> $${Number(d.ingreso_recuperable).toLocaleString('es-CO')} COP (${d.por_recuperar} pacientes)</div>
      <button id="bp-dl-xlsx" class="bp-btn" style="width:100%;margin-bottom:8px;">📥 Descargar Semáforo (.xlsx)</button>
      <div><strong>Top pacientes en riesgo:</strong>${filas}</div>
    `;
    document.getElementById('bp-dl-xlsx').onclick = async () => {
      const resp = await fetch('/api/plus/exportar-semaforo', { headers: { Authorization: `Bearer ${s.token}`, 'X-Sede': s.sede || 'sede_poblado' } });
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a'); a.href = url; a.download = `semaforo_${s.sede || 'blissens'}.xlsx`; a.click();
    };
  }
})();
</script>
"""

assets_dir = DIST_DIR / "assets"
if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")


@app.get("/{full_path:path}")
def servir_spa(full_path: str):
    candidato = DIST_DIR / full_path
    if full_path and candidato.is_file():
        return FileResponse(str(candidato))
    html = (DIST_DIR / "index.html").read_text(encoding="utf-8")
    html = html.replace("</body>", f"{WIDGET_HTML}</body>")
    return HTMLResponse(content=html, headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8503"))
    uvicorn.run(app, host="0.0.0.0", port=port)
