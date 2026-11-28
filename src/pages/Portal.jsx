/* ==================================================================
 * PORTAL DEL PACIENTE.
 * El paciente entra con su cédula y los 4 últimos números de su celular. Ve sus citas y puede
 * confirmar, reagendar, pedir cancelar o pedir una cita de diagnóstico si es nuevo.
 * ================================================================== */
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, CalendarCheck, CalendarClock, CheckCheck, LogOut, MapPin, MessageCircle, Stethoscope, XCircle } from 'lucide-react'
import { api, sesionPaciente } from '../api'
import { capital, fechaCorta, fechaLarga, hora } from '../util'

/**
 * Portal del paciente: entra con su cédula y los últimos 4 dígitos de su celular.
 * Puede confirmar, reagendar (eligiendo un horario libre), pedir cancelar (WhatsApp con la recepcionista)
 * y pedir una cita de diagnóstico (también por WhatsApp). La cancelación no es automática: la hace recepción.
 */
export default function Portal() {
  const nav = useNavigate()
  const [datos, setDatos] = useState(null)
  const [vista, setVista] = useState('ingreso') // ingreso | registro | panel
  const [aviso, setAviso] = useState(null)

  useEffect(() => {
    if (sesionPaciente.leer()) {
      api('/portal/mis-citas', { paciente: true }).then((d) => { setDatos(d); setVista('panel') }).catch(() => sesionPaciente.cerrar())
    }
  }, [])

  const salir = () => { sesionPaciente.cerrar(); setDatos(null); setVista('ingreso') }

  return (
    <div className="portal">
      <header className="portal-top">
        <div className="logo" style={{ border: 0, padding: 0, margin: 0 }}><b>BLISSENS</b><small>ODONTOLOGÍA</small></div>
        {vista === 'panel'
          ? <button className="btn chico portal-salir" onClick={salir}><LogOut size={15} /> Salir</button>
          : <button className="btn chico portal-salir" onClick={() => nav('/')}><ArrowLeft size={15} /> Inicio</button>}
      </header>
      <main className="portal-main">
        {aviso && <div className="aviso portal-aviso">{aviso}</div>}
        {vista === 'ingreso' && <Ingreso onListo={(d) => { setDatos(d); setVista('panel') }} onRegistro={() => setVista('registro')} />}
        {vista === 'registro' && <Registro onVolver={() => setVista('ingreso')}
          onListo={(d) => { setDatos(d); setVista('panel'); setAviso('¡Listo! Quedaste registrado. Te abrimos WhatsApp para pedir tu cita de diagnóstico; la recepcionista te responderá por ahí.') }} />}
        {vista === 'panel' && datos && <Panel datos={datos} setDatos={setDatos} setAviso={setAviso}
          onTerminar={() => { sesionPaciente.cerrar(); setAviso(null); setVista('gracias') }} />}
        {vista === 'gracias' && (
          <div className="card portal-card portal-gracias">
            <span className="pg-ico">💚</span>
            <h1 className="portal-t">¡Gracias por visitarnos!</h1>
            <p className="portal-intro">Tu información quedó al día. Si necesitas algo más, escríbenos por WhatsApp. ¡Te esperamos en Blissens!</p>
            <button className="btn primario grande" style={{ justifyContent: 'center' }} onClick={() => nav('/')}>Ir al inicio</button>
          </div>
        )}
      </main>
      <footer className="portal-pie">Cada cita, una sonrisa. · Atendemos de lunes a viernes de 8:00 a. m. a 5:00 p. m. y sábados de 8:00 a. m. a 12:00 m.</footer>
    </div>
  )
}

function Ingreso({ onListo, onRegistro }) {
  const [cedula, setCedula] = useState('')
  const [ultimos4, setUltimos4] = useState('')
  const [error, setError] = useState(null)
  const entrar = async (e) => {
    e.preventDefault(); setError(null)
    try {
      const r = await api('/portal/ingresar', { method: 'POST', body: { cedula, ultimos4 } })
      sesionPaciente.guardar(r.token); onListo(r)
    } catch (err) { setError(err.problemas[0]) }
  }
  return (
    <div className="card portal-card">
      <h1 className="portal-t">Consulta tu cita</h1>
      <p className="portal-intro">Si ya eres nuestro paciente, ¡bienvenido! Ingresa tu <b>cédula</b> y los últimos 4 dígitos del celular que registraste en Blissens.</p>
      <form onSubmit={entrar} className="portal-form">
        <div className="campo"><label>Cédula</label><input className="input" inputMode="numeric" value={cedula} onChange={(e) => setCedula(e.target.value)} autoFocus /></div>
        <div className="campo"><label>Últimos 4 dígitos de tu celular</label>
          <input className="input" inputMode="numeric" maxLength={4} value={ultimos4} onChange={(e) => setUltimos4(e.target.value.replace(/\D/g, ''))} placeholder="••••" />
        </div>
        {error && <div className="problemas">{error}</div>}
        <button className="btn primario grande" disabled={cedula.length < 4 || ultimos4.length !== 4} style={{ justifyContent: 'center' }}>Ver mi cita</button>
      </form>
      <div className="portal-sep"><span>¿Es tu primera vez?</span></div>
      <button className="btn grande portal-nuevo" onClick={onRegistro}><Stethoscope size={18} /> Pedir una cita de diagnóstico</button>
    </div>
  )
}

function Registro({ onVolver, onListo }) {
  const [f, setF] = useState({ cedula: '', nombre: '', correo: '', telefono: '+57 ', idioma: 'es', sede_id: 'sede_poblado' })
  const [sedes, setSedes] = useState([])
  const [error, setError] = useState(null)
  useEffect(() => { api('/portal/sedes').then(setSedes) }, [])
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const enviar = async (e) => {
    e.preventDefault(); setError(null)
    const w = window.open('', '_blank') // se abre en el clic para que el navegador no lo bloquee
    try {
      const r = await api('/portal/registro', { method: 'POST', body: f })
      sesionPaciente.guardar(r.token)
      if (w) w.location = r.whatsapp; else window.location.href = r.whatsapp
      onListo(r)
    } catch (err) { w?.close(); setError(err.problemas[0]) }
  }
  return (
    <div className="card portal-card">
      <button className="btn fantasma volver" onClick={onVolver}><ArrowLeft size={16} /> Volver</button>
      <h1 className="portal-t">Pide tu cita de diagnóstico</h1>
      <p className="muted">Déjanos tus datos básicos. Al enviar se abre WhatsApp para que la recepcionista te asigne el horario.</p>
      <form onSubmit={enviar} className="portal-form">
        <div className="campo"><label>Cédula</label><input className="input" inputMode="numeric" value={f.cedula} onChange={set('cedula')} /></div>
        <div className="campo"><label>Nombre completo</label><input className="input" value={f.nombre} onChange={set('nombre')} /></div>
        <div className="campo"><label>Correo electrónico</label><input className="input" type="email" value={f.correo} onChange={set('correo')} /></div>
        <div className="campo"><label>Celular / WhatsApp</label><input className="input" value={f.telefono} onChange={set('telefono')} /></div>
        <div className="fila">
          <div className="campo"><label>Idioma</label>
            <select className="input" value={f.idioma} onChange={set('idioma')}><option value="es">Español</option><option value="en">English</option></select>
          </div>
          <div className="campo"><label>Sede</label>
            <select className="input" value={f.sede_id} onChange={set('sede_id')}>{sedes.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}</select>
          </div>
        </div>
        {error && <div className="problemas">{error}</div>}
        <button className="btn whatsapp grande" disabled={!f.cedula || f.nombre.length < 3 || !f.correo || f.telefono.length < 8} style={{ justifyContent: 'center' }}>
          <MessageCircle size={18} /> Enviar y abrir WhatsApp
        </button>
      </form>
    </div>
  )
}

function Panel({ datos, setDatos, setAviso, onTerminar }) {
  const p = datos.paciente
  const pedirDiagnostico = async () => {
    const w = window.open('', '_blank')
    try {
      const r = await api('/portal/diagnostico', { method: 'POST', body: {}, paciente: true })
      if (w) w.location = r.whatsapp; else window.location.href = r.whatsapp
      setDatos(r); setAviso('Te abrimos WhatsApp para pedir tu cita de diagnóstico. La recepcionista te responderá por ahí.')
    } catch (err) { w?.close(); setAviso(err.problemas[0]) }
  }
  return (
    <>
      <div className="portal-hola">
        <h1 className="portal-t">Hola, {p.nombre.split(' ')[0]} 👋</h1>
        <p className="muted">Estas son tus próximas citas en Blissens.</p>
      </div>
      {datos.citas.length === 0 && (
        <div className="card portal-card"><p style={{ margin: 0 }}>No tienes citas agendadas en este momento.</p></div>
      )}
      {datos.citas.map((c) => <CitaPortal key={c.id} c={c} setDatos={setDatos} setAviso={setAviso} />)}
      {datos.solicitudes.length > 0 && (
        <div className="card portal-card">
          <h3 style={{ fontSize: 15 }}>Tus solicitudes en curso</h3>
          {datos.solicitudes.map((s, i) => <div key={i} className="tenue">• {s.detalle} · {fechaCorta(s.creado)}</div>)}
          <div className="tenue">La recepcionista te responderá por WhatsApp.</div>
        </div>
      )}
      {datos.citas.length > 0
        ? <button className="btn grande portal-nuevo" onClick={onTerminar}><ArrowLeft size={18} /> Volver al inicio</button>
        : <button className="btn grande portal-nuevo" onClick={pedirDiagnostico}><Stethoscope size={18} /> Pedir una cita de diagnóstico</button>}
    </>
  )
}

const ESTADO_TXT = { por_confirmar: 'Por confirmar', confirmada: 'Confirmada', en_sala: 'En cita' }

function CitaPortal({ c, setDatos, setAviso }) {
  const [modo, setModo] = useState(null) // reagendar | cancelar
  const [dias, setDias] = useState(null)
  const [dia, setDia] = useState(null)
  const [motivo, setMotivo] = useState('')
  const [error, setError] = useState(null)
  const accion = async (f, ok) => {
    setError(null)
    try { const r = await f(); setDatos(r); setModo(null); if (ok) setAviso(ok) } catch (err) { setError(err.problemas[0]) }
  }
  const abrirReagendar = async () => {
    setModo('reagendar'); setDias(null)
    const d = await api(`/portal/citas/${c.id}/horarios`, { paciente: true })
    setDias(d); setDia(d[0]?.fecha)
  }
  const cancelar = async () => {
    const w = window.open('', '_blank')
    try {
      const r = await api(`/portal/citas/${c.id}/solicitar-cancelacion`, { method: 'POST', body: { motivo }, paciente: true })
      if (w) w.location = r.whatsapp; else window.location.href = r.whatsapp
      setDatos(r); setModo(null)
      setAviso('Te abrimos WhatsApp con el mensaje para la recepcionista. Tu cita sigue activa hasta que ella la cancele contigo.')
    } catch (err) { w?.close(); setError(err.problemas[0]) }
  }
  const editable = c.estado !== 'en_sala'
  return (
    <div className="card portal-cita">
      <div className="pc-cab">
        <div>
          <div className="pc-fecha">{capital(fechaLarga(c.inicio))}</div>
          <div className="pc-hora">{hora(c.inicio)} – {hora(c.fin)}</div>
        </div>
        <span className={`chip ${c.estado}`}>{ESTADO_TXT[c.estado] || c.estado}</span>
      </div>
      <div className="pc-datos">
        <span>{c.tipo} con {c.especialista}</span>
        <span><MapPin size={14} /> {c.sede}{c.direccion ? ` · ${c.direccion}` : ''} {c.maps_url && <a href={c.maps_url} target="_blank" rel="noreferrer">Ver mapa</a>}</span>
      </div>
      {editable && !modo && (
        <div className="pc-acciones">
          {c.estado === 'por_confirmar' && (
            <button className="btn primario" onClick={() => accion(() => api(`/portal/citas/${c.id}/confirmar`, { method: 'POST', paciente: true }), '¡Gracias! Tu asistencia quedó confirmada.')}>
              <CheckCheck size={16} /> Confirmar asistencia
            </button>
          )}
          <button className="btn" onClick={abrirReagendar}><CalendarClock size={16} /> Reagendar</button>
          <button className="btn peligro" onClick={() => setModo('cancelar')}><XCircle size={16} /> Cancelar</button>
        </div>
      )}
      {modo === 'reagendar' && (
        <div className="pc-panel">
          <b>Elige un nuevo horario con {c.especialista}</b>
          {dias === null && <span className="tenue">Buscando horarios libres…</span>}
          {dias?.length === 0 && <span className="tenue">No hay horarios libres en las próximas semanas. Escríbenos por WhatsApp.</span>}
          {dias?.length > 0 && (
            <>
              <div className="pc-dias">
                {dias.map((d) => <button key={d.fecha} className={`chip-filtro ${dia === d.fecha ? 'on' : ''}`} onClick={() => setDia(d.fecha)}>{fechaCorta(d.fecha)}</button>)}
              </div>
              <div className="pc-horas">
                {dias.find((d) => d.fecha === dia)?.horas.map((h) => (
                  <button key={h} className="slot" onClick={() => accion(() => api(`/portal/citas/${c.id}/reagendar`, { method: 'POST', body: { inicio: h }, paciente: true }),
                    `Listo: tu cita quedó para el ${fechaLarga(h)} a las ${hora(h)}.`)}>{hora(h)}</button>
                ))}
              </div>
            </>
          )}
          <button className="btn fantasma" onClick={() => setModo(null)}>Volver</button>
        </div>
      )}
      {modo === 'cancelar' && (
        <div className="pc-panel">
          <b>¿Necesitas cancelar?</b>
          <span className="muted">Te abriremos WhatsApp con un mensaje para la recepcionista; ella te ayuda a cancelar o a buscar otra fecha.</span>
          <input className="input" value={motivo} onChange={(e) => setMotivo(e.target.value)} placeholder="Motivo (opcional)" />
          <div className="pc-acciones">
            <button className="btn whatsapp" onClick={cancelar}><MessageCircle size={16} /> Escribir a la recepcionista</button>
            <button className="btn fantasma" onClick={() => setModo(null)}>Volver</button>
          </div>
        </div>
      )}
      {error && <div className="problemas">{error}</div>}
      {c.estado === 'confirmada' && !modo && <div className="pc-ok"><CalendarCheck size={15} /> Te esperamos. Recuerda llegar 10 minutos antes.</div>}
    </div>
  )
}
