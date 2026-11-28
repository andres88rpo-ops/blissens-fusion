/* ==================================================================
 * EL ESQUELETO DE LA APLICACIÓN.
 * - Decide qué mostrar: el portal del paciente, la pantalla de ingreso o la app del personal.
 * - Arma el menú lateral (cambia según el rol: recepción, especialista o administrador),
 *   la barra superior (buscador, avisos y usuario) y las "rutas" (qué página se ve en cada dirección).
 * - Guarda la información compartida (usuario, sede, catálogo) y la reparte a todas las páginas
 *   con <Ctx.Provider>. Cualquier página la lee con useApp().
 *
 * CONCEPTOS DE REACT QUE VERÁS EN TODOS LOS ARCHIVOS:
 * - Un "componente" es una función que devuelve lo que se ve en pantalla (HTML dentro de JavaScript = JSX).
 * - useState: guarda un dato que puede cambiar; cuando cambia, React vuelve a pintar la pantalla.
 *     const [abierto, setAbierto] = useState(false)  ->  abierto es el valor, setAbierto lo cambia.
 * - useEffect: ejecuta algo cuando la pantalla aparece o cuando cambia un dato (por ejemplo, pedir datos al backend).
 * - props: los datos que un componente le pasa a otro, como <Kpi titulo="Citas" valor={30} />.
 * ================================================================== */
import { useCallback, useEffect, useState } from 'react'
import { NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { BarChart3, Bell, Building2, CalendarDays, CalendarPlus, ChevronDown, ClipboardList, KeyRound, LayoutGrid, LogOut, Menu, MessageCircle, Search, ShieldAlert, Users, Clock3, Settings, CalendarRange } from 'lucide-react'
import { api, sesion } from './api'
import { Ctx, esAdmin, esDueno, esEspecialista, rolDe, useApp } from './contexto'
import { iniciales } from './util'
import { Idioma } from './components/Desplegable'
import { Modal, Toasts } from './components/ui'
import CitaModal from './components/CitaModal'
import { FichaContenido } from './pages/Ficha'
import Login from './pages/Login'
import Portal from './pages/Portal'
import Citas from './pages/Citas'
import Rendimiento from './pages/Rendimiento'
import Inicio from './pages/Inicio'
import Agenda from './pages/Agenda'
import Pacientes from './pages/Pacientes'
import Ficha from './pages/Ficha'
import Seguimiento from './pages/Seguimiento'
import Comunicacion from './pages/Comunicacion'
import Oficina from './pages/Oficina'
import CitasAdmin from './pages/CitasAdmin'
import Horario from './pages/Horario'


// Todos los perfiles del consultorio entran a "Citas"
const MENU_RECEPCION = [
  { to: '/citas', label: 'Citas', icon: LayoutGrid },
  { to: '/agenda', label: 'Agenda', icon: CalendarDays },
  { to: '/pacientes', label: 'Pacientes', icon: Users },
  { to: '/seguimiento', label: 'Seguimiento', icon: Clock3, badge: 'seguimientos' },
  { to: '/comunicacion', label: 'Comunicación', icon: MessageCircle, badge: 'mensajes' },
]
// El especialista no ve Inicio, Seguimiento ni Comunicación
const MENU_ESPECIALISTA = [
  { to: '/citas', label: 'Citas', icon: ClipboardList },
  { to: '/agenda', label: 'Agenda', icon: CalendarDays },
  { to: '/horario', label: 'Mi horario', icon: CalendarRange },
  { to: '/pacientes', label: 'Pacientes', icon: Users },
  { to: '/rendimiento', label: 'Rendimiento', icon: BarChart3 },
]
// Administración: Citas con filtro de sedes y especialistas (incluye las suyas) + lo de recepción + rendimiento.
// Usuarios, sedes y tratamientos están en "Oficina", debajo del bloque de la sede.
const MENU_ADMIN = [
  { to: '/citas', label: 'Citas', icon: ClipboardList },
  { to: '/agenda', label: 'Agenda', icon: CalendarDays },
  { to: '/horario', label: 'Mi horario', icon: CalendarRange },
  { to: '/pacientes', label: 'Pacientes', icon: Users },
  { to: '/seguimiento', label: 'Seguimiento', icon: Clock3, badge: 'seguimientos' },
  { to: '/comunicacion', label: 'Comunicación', icon: MessageCircle, badge: 'mensajes' },
  { to: '/rendimiento', label: 'Rendimiento', icon: BarChart3 },
]
const menuDe = (cat) => (esAdmin(cat) ? MENU_ADMIN : esEspecialista(cat) ? MENU_ESPECIALISTA : MENU_RECEPCION)

export default function App() {
  const loc = useLocation()
  const [s, setS] = useState(sesion.leer())
  const [cat, setCat] = useState(null)
  const [toasts, setToasts] = useState([])
  const [version, setVersion] = useState(0) // sube cuando algo cambia, para recargar vistas
  const [badges, setBadges] = useState({})
  const [citaModal, setCitaModal] = useState(null)
  const [ficha, setFicha] = useState(null) // id del paciente abierto en la ventana "Ficha del paciente"
  const [menuMovil, setMenuMovil] = useState(false)

  const toast = useCallback((texto, tipo = 'ok') => {
    const id = Math.random()
    setToasts((t) => [...t, { id, texto, tipo }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4200)
  }, [])
  const refrescar = useCallback(() => setVersion((v) => v + 1), [])

  useEffect(() => {
    if (!s) return
    api('/catalogo').then(setCat).catch(() => { sesion.cerrar(); setS(null) })
  }, [s])

  useEffect(() => {
    if (!s || !cat) return
    if (esEspecialista(cat) && !esAdmin(cat)) return
    api('/inicio').then((d) => setBadges((b) => ({ ...b, seguimientos: d.kpis.seguimientos, mensajes: d.mensajes.pendientes }))).catch(() => {})
  }, [s, cat, version])
  // cuentas bloqueadas por intentos fallidos: aviso a administración hasta que cambie la clave
  const [bloqueos, setBloqueos] = useState([])
  useEffect(() => {
    if (!s || !cat || !esAdmin(cat)) return setBloqueos([])
    api('/avisos/bloqueos').then((b) => { setBloqueos(b); setBadges((x) => ({ ...x, bloqueos: b.length })) }).catch(() => {})
  }, [s, cat, version])

  const entrar = (nueva) => { sesion.guardar(nueva); setCat(null); setS(nueva) }
  const salir = () => { api('/auth/salir', { method: 'POST' }).catch(() => {}); sesion.cerrar(); setS(null); setCat(null) }

  // El portal del paciente no necesita sesión del personal
  // ojo: "/pacientes/..." es la ficha del personal; solo "/paciente" (exacto) es el portal
  if (loc.pathname === '/paciente' || loc.pathname.startsWith('/paciente/')) return <Portal />
  if (!s) return <Login onEntrar={entrar} />
  if (!cat) return <div className="vacio">Cargando…</div>

  // Abre el formulario de cita desde cualquier pantalla. opciones: { cita, inicial, seguimiento }
  const abrirCita = (opciones = {}) => setCitaModal(opciones)

  const abrirFicha = (id) => setFicha(id)
  const valor = { cat, s, toast, version, refrescar, abrirCita, entrar, abrirFicha }
  return (
    <Ctx.Provider value={valor}>
      <div className={`app ${menuMovil ? 'menu-abierto' : ''}`}>
        <Sidebar cat={cat} badges={badges} onNavegar={() => setMenuMovil(false)} />
        <div className="sidebar-velo" onClick={() => setMenuMovil(false)} />
        <div className="main">
          <Topbar cat={cat} s={s} onMenu={() => setMenuMovil(true)} onSalir={salir} onCambiarSede={(sede) => entrar({ ...s, sede })} version={version} />
          {bloqueos.length > 0 && <FranjaBloqueos lista={bloqueos} onListo={(u) => { toast(`Clave de ${u.nombre} actualizada. La cuenta quedó desbloqueada.`); refrescar() }} />}
          <div className="contenido">
            <Routes>
              {esEspecialista(cat) ? (
                <>
                  <Route path="/citas" element={esAdmin(cat) ? <CitasAdmin /> : <Citas />} />
                  <Route path="/rendimiento" element={<Rendimiento />} />
                  <Route path="/horario" element={<Horario />} />
                </>
              ) : (
                <Route path="/citas" element={<Inicio />} />
              )}
              {(!esEspecialista(cat) || esAdmin(cat)) && (
                <>
                  <Route path="/seguimiento" element={<Seguimiento />} />
                  <Route path="/comunicacion" element={<Comunicacion />} />
                </>
              )}
              {esDueno(cat) && <Route path="/oficina" element={<Oficina />} />}
              <Route path="/agenda" element={<Agenda />} />
              <Route path="/pacientes" element={<Pacientes />} />
              <Route path="/pacientes/:id" element={<Ficha />} />
              <Route path="*" element={<Navigate to="/citas" />} />
            </Routes>
          </div>
        </div>
      </div>
      {/* Botón flotante: el foco del sistema es gestionar citas */}
      <button className="fab" onClick={() => abrirCita()} aria-label="Nueva cita"><CalendarPlus size={20} /> <span>Nueva cita</span></button>
      {ficha && (
        <Modal ancho clase="modal-ficha" titulo="Ficha del paciente" onCerrar={() => setFicha(null)}>
          <FichaContenido id={ficha} enModal />
        </Modal>
      )}
      {citaModal && (
        <CitaModal {...citaModal} onCerrar={() => setCitaModal(null)}
          onGuardada={(c) => { setCitaModal(null); refrescar(); citaModal.onGuardada?.(c) }} />
      )}
      <Toasts items={toasts} />
    </Ctx.Provider>
  )
}

function Sidebar({ cat, badges, onNavegar }) {
  return (
    <aside className="sidebar">
      <div className="logo"><b>BLISSENS</b><small>ODONTOLOGÍA</small></div>
      <div className="side-label">Espacio de trabajo</div>
      <nav className="nav">
        {menuDe(cat).map(({ to, label, icon: Icon, badge }) => (
          <NavLink key={to} to={to} onClick={onNavegar} className={({ isActive }) => (isActive ? 'activo' : '')}>
            <Icon size={18} strokeWidth={1.8} /> {label}
            {badge && badges[badge] > 0 && <span className="badge">{badges[badge]}</span>}
          </NavLink>
        ))}
      </nav>
      <div className="sede-card">
        <div className="side-label">Tu sede</div>
        <b>{cat.sede.nombre}</b>
        <small>{cat.sede.ciudad}</small>
        <div className="sede-num"><b>{cat.consultorios.length}</b><span>Consultorios</span></div>
      </div>
      {/* Oficina: solo el administrador de organización */}
      {esDueno(cat) && (
        <nav className="nav nav-config">
          <NavLink to="/oficina" onClick={onNavegar} className={({ isActive }) => (isActive ? 'activo' : '')}>
            <Settings size={18} strokeWidth={1.8} /> Oficina
            {badges.bloqueos > 0 && <span className="badge">{badges.bloqueos}</span>}
          </NavLink>
        </nav>
      )}
      <div className="side-foot">JavaPues · Gestión de citas · MVP</div>
    </aside>
  )
}

function Topbar({ cat, s, onMenu, onSalir, onCambiarSede, version }) {
  const loc = useLocation()
  const nav = useNavigate()
  const { abrirFicha } = useApp()
  const [q, setQ] = useState('')
  const [menu, setMenu] = useState(false)
  const [avisos, setAvisos] = useState(false)
  const [notis, setNotis] = useState([])
  const actual = loc.pathname.startsWith('/oficina') ? 'Oficina' : menuDe(cat).find((m) => loc.pathname.startsWith(m.to))?.label || 'Pacientes'

  useEffect(() => { api('/notificaciones').then(setNotis).catch(() => {}) }, [version])

  const [res, setRes] = useState(null)
  useEffect(() => {
    if (q.trim().length < 2) return setRes(null)
    const t = setTimeout(() => api('/pacientes', { params: { q, limite: 8, campos: 'nombre_correo' } }).then(setRes), 200)
    return () => clearTimeout(t)
  }, [q])
  const ir = (p) => { setQ(''); setRes(null); abrirFicha(p.id) }
  const buscar = (e) => { e.preventDefault(); if (res?.length) ir(res[0]) }
  return (
    <header className="topbar">
      <button className="icon-btn hamburguesa" onClick={onMenu} aria-label="Abrir menú"><Menu size={20} /></button>
      <div className="migas">{rolDe(cat)} <span>/ &nbsp;{actual}</span></div>
      <form className="buscador" onSubmit={buscar}>
        <Search size={16} />
        <input placeholder="Buscar paciente por nombre o correo…" value={q} onChange={(e) => setQ(e.target.value)}
          onBlur={() => setTimeout(() => setRes(null), 150)} />
        {res && (
          <div className="busqueda-res">
            {res.length === 0 && <div className="tenue" style={{ padding: 12 }}>Sin pacientes con “{q}”.</div>}
            {res.map((p) => (
              <button type="button" key={p.id} onMouseDown={() => ir(p)} className="br-item">
                <span className="br-izq"><b>{p.nombre} <Idioma idioma={p.idioma} /></b><b className="br-correo">{p.correo}</b></span>
                <b className="br-tel">{p.telefono}</b>
              </button>
            ))}
          </div>
        )}
      </form>
      <div className="menu-wrap">
        <button className="icon-btn campana" title="Avisos" onClick={() => setAvisos(!avisos)}>
          <Bell size={18} />
          {notis.some((n) => n.tipo === 'bloqueo') && <span className="campana-punto" />}
        </button>
        {avisos && (
          <div className="menu" style={{ width: 340, padding: 0 }}>
            <div style={{ padding: '12px 14px', fontWeight: 600 }}>Avisos</div>
            {notis.length === 0 && <div className="tenue" style={{ padding: '0 14px 14px' }}>Todavía no hay avisos.</div>}
            {notis.map((n) => (
              <div key={n.id} className={n.tipo === 'bloqueo' ? 'aviso-bloqueo' : ''} style={{ padding: '10px 14px', borderTop: '1px solid var(--borde)', fontSize: 13 }}>
                {n.tipo === 'bloqueo' && <ShieldAlert size={14} />} {n.texto}
                <div className="tenue">{n.tipo === 'bloqueo' ? 'Cuenta bloqueada' : `Enviado a ${n.especialista}`} · {n.fecha.slice(11)}</div>
              </div>
            ))}
          </div>
        )}
      </div>
      <div className="usuario menu-wrap">
        <div>
          <b>{cat.usuario.nombre}</b>
          <small>{rolDe(cat)} · {cat.sede.nombre}</small>
        </div>
        <button className="icon-btn" onClick={() => setMenu(!menu)} aria-label="Menú de usuario"><ChevronDown size={18} /></button>
        <div className="avatar" onClick={() => setMenu(!menu)}>{iniciales(cat.usuario.nombre)}</div>
        {menu && (
          <div className="menu" style={{ top: 44 }} onMouseLeave={() => setMenu(false)}>
            {s.sedes?.length > 1 && <div className="tenue" style={{ padding: '6px 10px' }}>Cambiar de sede</div>}
            {s.sedes?.length > 1 && s.sedes.map((sd) => (
              <button key={sd.id} disabled={sd.id === s.sede} onClick={() => { setMenu(false); onCambiarSede(sd.id); nav('/citas') }}>
                <Building2 size={15} /> {sd.nombre}
              </button>
            ))}
            <button className="rojo" onClick={onSalir}><LogOut size={15} /> Cerrar sesión</button>
          </div>
        )}
      </div>
    </header>
  )
}


/** Franja bajo la barra superior: una cuenta se bloqueó por intentos fallidos. Se mantiene hasta cambiar la clave. */
function FranjaBloqueos({ lista, onListo }) {
  const [u, setU] = useState(null)
  return (
    <>
      <div className="franja-bloqueo">
        <ShieldAlert size={18} />
        <span>
          {lista.length === 1
            ? <>La cuenta de <b>{lista[0].nombre}</b> ({lista[0].correo}) se bloqueó por superar los intentos de ingreso.</>
            : <>{lista.length} cuentas se bloquearon por superar los intentos de ingreso: {lista.map((x) => x.nombre).join(', ')}.</>}
        </span>
        <div className="fb-acc">
          {lista.map((x) => (
            <button key={x.id} className="btn chico" onClick={() => setU(x)}>
              <KeyRound size={14} /> Cambiar clave de usuario{lista.length > 1 ? ` · ${x.nombre.split(' ')[0]}` : ''}
            </button>
          ))}
        </div>
      </div>
      {u && <CambiarClave usuario={u} onCerrar={() => setU(null)} onListo={(r) => { setU(null); onListo(r) }} />}
    </>
  )
}

export function CambiarClave({ usuario, onCerrar, onListo }) {
  const [clave, setClave] = useState('')
  const [error, setError] = useState(null)
  const guardar = async () => {
    setError(null)
    try { onListo(await api(`/usuarios/${usuario.id}/clave`, { method: 'POST', body: { clave } })) } catch (e) { setError(e.problemas[0]) }
  }
  return (
    <Modal titulo="Cambiar clave de usuario" subtitulo={`${usuario.nombre} · ${usuario.correo}`} onCerrar={onCerrar}
      pie={<><button className="btn fantasma" onClick={onCerrar}>Cancelar</button>
        <button className="btn primario" disabled={clave.length < 6} onClick={guardar}><KeyRound size={15} /> Guardar clave nueva</button></>}>
      <p className="muted" style={{ marginTop: 0 }}>La cuenta se desbloquea y la persona entra con esta clave. Compártela por un canal seguro.</p>
      <div className="campo"><label>Clave nueva (mínimo 6 caracteres)</label>
        <input className="input" type="text" autoComplete="off" value={clave} onChange={(e) => setClave(e.target.value)} autoFocus /></div>
      {error && <div className="problemas">{error}</div>}
    </Modal>
  )
}
