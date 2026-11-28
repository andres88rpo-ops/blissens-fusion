/* ==================================================================
 * PANTALLA DE INGRESO.
 * Desde aquí se elige: entrar como personal (correo, clave y sede), entrar como paciente (portal)
 * o crear una organización nueva. Si la persona trabaja en una sola sede, entra directo.
 * ================================================================== */
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Briefcase, Building2, Check, Lock, Mail, User } from 'lucide-react'
import { api } from '../api'

/**
 * Ingreso: tres caminos.
 * 1) Soy paciente → portal (cédula + últimos 4 del celular)
 * 2) Trabajo en el consultorio → correo, clave y sede (si tiene una sola sede entra directo)
 * 3) Crear organización → organización, primera sede y su administrador
 */
export default function Login({ onEntrar }) {
  const nav = useNavigate()
  const [camino, setCamino] = useState(null) // 'personal' | 'organizacion'

  return (
    <div className="login">
      <div className="marca">
        <div className="logo" style={{ border: 0 }}><b>BLISSENS</b><small>ODONTOLOGÍA</small></div>
        <div>
          <h1>Cada cita, una sonrisa.</h1>
          <p style={{ color: '#B8CEC3', maxWidth: 420, lineHeight: 1.6 }}>
            Gestión de citas, recordatorios y seguimiento de pacientes en un solo lugar.
          </p>
        </div>
        <small style={{ color: '#7E9A8D' }}>MVP · Hackatón EstudIA · Equipo JavaPues · datos de demostración</small>
      </div>
      <div className="form">
        {!camino && (
          <>
            <div className="eyebrow">Bienvenido</div>
            <h2 className="login-t">¿Cómo quieres entrar?</h2>
            <button className="opcion camino" onClick={() => nav('/paciente')}>
              <span className="camino-ico"><User size={20} /></span>
              <div><b>Soy paciente</b><div className="tenue">Consulta tu cita, confírmala, reagenda o pide una cita de diagnóstico.</div></div>
              <ArrowRight size={18} className="camino-ir" />
            </button>
            <button className="opcion camino" onClick={() => setCamino('personal')}>
              <span className="camino-ico"><Briefcase size={20} /></span>
              <div><b>Trabajo en el consultorio</b><div className="tenue">Recepción, especialistas y administradores. Entra con tu correo y clave.</div></div>
              <ArrowRight size={18} className="camino-ir" />
            </button>
            <button className="opcion camino" onClick={() => setCamino('organizacion')}>
              <span className="camino-ico"><Building2 size={20} /></span>
              <div><b>Crear una organización</b><div className="tenue">Registra tu consultorio y su primera sede.</div></div>
              <ArrowRight size={18} className="camino-ir" />
            </button>
          </>
        )}
        {camino === 'personal' && <IngresoPersonal onEntrar={onEntrar} onVolver={() => setCamino(null)} />}
        {camino === 'organizacion' && <CrearOrganizacion onEntrar={onEntrar} onVolver={() => setCamino(null)} />}
      </div>
    </div>
  )
}

function IngresoPersonal({ onEntrar, onVolver }) {
  const [correo, setCorreo] = useState('')
  const [clave, setClave] = useState('')
  const [error, setError] = useState(null)
  const [cuenta, setCuenta] = useState(null) // respuesta del login
  const [sede, setSede] = useState(null)
  const [cargando, setCargando] = useState(false)

  const entrar = (r, sedeId) => onEntrar({ token: r.token, usuario: r.usuario.id, nombre: r.usuario.nombre, sede: sedeId, sedes: r.sedes })
  const ingresar = async (e) => {
    e.preventDefault()
    setError(null); setCargando(true)
    try {
      const r = await api('/auth/login', { method: 'POST', body: { correo, clave } })
      if (r.sedes.length === 1) return entrar(r, r.sedes[0].id) // una sola sede: entra directo
      setCuenta(r); setSede(r.sedes[0]?.id)
    } catch (err) {
      setError(err.status === undefined || err.status >= 500 ? 'No hay conexión con el servidor.' : err.problemas[0])
    } finally { setCargando(false) }
  }

  if (cuenta) {
    return (
      <>
        <button className="btn fantasma volver" onClick={() => setCuenta(null)}><ArrowLeft size={16} /> Volver</button>
        <h2 className="login-t">Hola, {cuenta.usuario.nombre}</h2>
        <div className="eyebrow">¿En qué sede trabajas hoy?</div>
        <div className="sedes-login">
          {cuenta.sedes.map((s) => (
            <button key={s.id} className={`opcion sede-op ${sede === s.id ? 'on' : ''}`} onClick={() => setSede(s.id)} aria-pressed={sede === s.id}>
              <Building2 size={18} /> <div><b>{s.nombre}</b><div className="tenue">{s.ciudad}</div></div>
              {sede === s.id && <Check size={18} className="sede-check" />}
            </button>
          ))}
        </div>
        <button className="btn primario grande" disabled={!sede} style={{ justifyContent: 'center' }}
          onClick={() => entrar(cuenta, sede)}>
          Entrar <ArrowRight size={16} />
        </button>
      </>
    )
  }

  return (
    <form onSubmit={ingresar} className="login-form">
      <button type="button" className="btn fantasma volver" onClick={onVolver}><ArrowLeft size={16} /> Volver</button>
      <h2 className="login-t">Trabajo en el consultorio</h2>
      <div className="campo"><label>Correo</label>
        <div className="input-ico"><Mail size={16} /><input className="input" type="email" autoComplete="username" value={correo} onChange={(e) => setCorreo(e.target.value)} placeholder="tu@blissens.com" autoFocus /></div>
      </div>
      <div className="campo"><label>Clave</label>
        <div className="input-ico"><Lock size={16} /><input className="input" type="password" autoComplete="current-password" value={clave} onChange={(e) => setClave(e.target.value)} /></div>
      </div>
      {error && <div className="problemas">{error}</div>}
      <button className="btn primario grande" disabled={!correo || !clave || cargando} style={{ justifyContent: 'center' }}>
        {cargando ? 'Ingresando…' : 'Ingresar'}
      </button>
      <div className="tenue">Los usuarios y sus roles los crea el administrador de la organización.</div>
    </form>
  )
}


function CrearOrganizacion({ onEntrar, onVolver }) {
  const [f, setF] = useState({ organizacion: '', sede: '', direccion: '', consultorios: 2, nombre: '', correo: '', clave: '' })
  const [error, setError] = useState(null)
  const [cargando, setCargando] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: k === 'consultorios' ? Number(e.target.value) : e.target.value })
  const crear = async (e) => {
    e.preventDefault(); setError(null); setCargando(true)
    try {
      const r = await api('/organizaciones', { method: 'POST', body: f })
      onEntrar({ token: r.token, usuario: r.usuario.id, nombre: r.usuario.nombre, sede: r.sedes[0].id, sedes: r.sedes })
    } catch (err) { setError(err.problemas.join(' ')) } finally { setCargando(false) }
  }
  const listo = f.organizacion.length >= 3 && f.sede.length >= 2 && f.direccion.length >= 5 && f.nombre.length >= 3 && f.correo.includes('@') && f.clave.length >= 6
  return (
    <form onSubmit={crear} className="login-form">
      <button type="button" className="btn fantasma volver" onClick={onVolver}><ArrowLeft size={16} /> Volver</button>
      <h2 className="login-t">Crear una organización</h2>
      <div className="eyebrow">Tu consultorio</div>
      <div className="campo"><label>Nombre de la organización</label><input className="input" value={f.organizacion} onChange={set('organizacion')} placeholder="Ej.: Sonrisas Odontología" autoFocus /></div>
      <div className="fila">
        <div className="campo"><label>Primera sede</label><input className="input" value={f.sede} onChange={set('sede')} placeholder="Ej.: Centro" /></div>
        <div className="campo" style={{ maxWidth: 130 }}><label>Consultorios</label><input className="input" type="number" min={1} max={30} value={f.consultorios} onChange={set('consultorios')} /></div>
      </div>
      <div className="campo"><label>Dirección de la sede</label><input className="input" value={f.direccion} onChange={set('direccion')} /></div>
      <div className="eyebrow">Administrador de la organización</div>
      <div className="campo"><label>Tu nombre</label><input className="input" value={f.nombre} onChange={set('nombre')} placeholder="Ej.: Dra. Ana Ruiz" /></div>
      <div className="fila">
        <div className="campo"><label>Correo</label><input className="input" type="email" value={f.correo} onChange={set('correo')} /></div>
        <div className="campo"><label>Clave (mínimo 6)</label><input className="input" type="password" autoComplete="new-password" value={f.clave} onChange={set('clave')} /></div>
      </div>
      {error && <div className="problemas">{error}</div>}
      <button className="btn primario grande" disabled={!listo || cargando} style={{ justifyContent: 'center' }}>
        {cargando ? 'Creando…' : 'Crear organización y entrar'}
      </button>
      <div className="tenue">Después, en Configuración, agregas más sedes y los tratamientos con sus precios; en Usuarios, a tu equipo.</div>
    </form>
  )
}
