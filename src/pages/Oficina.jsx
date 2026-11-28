/* ==================================================================
 * OFICINA (solo administrador de organización).
 * Tres bloques que se abren con la flecha: Usuarios (crear, modificar, desactivar), Sedes (dirección,
 * WhatsApp, Maps, horario, consultorios) y Tratamientos (precio, costo y ganancia).
 * ================================================================== */
import { useCallback, useState } from 'react'
import { Building2, Download, ExternalLink, FileSpreadsheet, FileText, KeyRound, MessageCircle, Pencil, Plus, ShieldAlert, Stethoscope, UserPlus, Users } from 'lucide-react'
import { api, descargar } from '../api'
import { useApp } from '../contexto'
import { Modal, TituloPagina, useCargar, useClickFuera } from '../components/ui'
import { BloqueAbrible, Datos, FilaAbrible, useAbierta } from '../components/Abrible'
import { CambiarClave } from '../App'

const pesos = (n) => '$ ' + Number(n || 0).toLocaleString('es-CO')

const ROLES = [
  ['recepcionista', 'Recepcionista'],
  ['especialista', 'Especialista'],
  ['admin_sede', 'Administrador de sede'],
  ['dueno', 'Administrador de organización'],
]
// un solo rol principal; los administradores también atienden (llevan el rol de especialista)
const rolesDe = (r) => (r === 'recepcionista' ? ['recepcionista'] : r === 'especialista' ? ['especialista'] : [r, 'especialista'])
const principal = (roles) => ROLES.find(([r]) => roles.includes(r) && r !== 'especialista')?.[0] || (roles.includes('especialista') ? 'especialista' : roles[0])
const ROL_CORTO = { recepcionista: 'Recepcionista', especialista: 'Especialista', admin_sede: 'Admin. de sede', dueno: 'Admin. de organización' }

/**
 * Oficina: usuarios, sedes y tratamientos de la organización.
 * Administrador de organización: crea y modifica. Administrador de sede: consulta lo de sus sedes y cambia claves.
 */
export default function Oficina() {
  const { version, toast, refrescar } = useApp()
  const [cfg, setCfg] = useCargar(() => api('/config'), [version])
  const [usuarios] = useCargar(() => api('/usuarios'), [version])
  const [sede, setSede] = useState(null) // sede | 'nueva'
  const [trat, setTrat] = useState(null) // tratamiento | 'nuevo'
  const [org, setOrg] = useState(false)

  if (!cfg || !usuarios) return <div className="vacio">Cargando la oficina…</div>
  const editar = cfg.puede_editar
  const listo = (d, msg) => { setCfg(d); setSede(null); setTrat(null); setOrg(false); toast(msg); refrescar() }

  return (
    <>
      <TituloPagina titulo="Oficina"
        descripcion={editar ? `Usuarios, sedes y tratamientos de ${cfg.organizacion.nombre || 'la organización'}` : 'Usuarios y sedes que administras (solo consulta; los cambios los hace el administrador de organización)'} >
        {editar && <DescargarDatos />}
      </TituloPagina>
      <div className="oficina">
        <BloqueUsuarios lista={usuarios} sedes={cfg.sedes} editar={editar} />

        <BloqueAbrible icono={<Building2 size={17} />} titulo={editar ? 'Sedes de la organización' : 'Tus sedes'} cantidad={cfg.sedes.length}
          descripcion="Dirección, WhatsApp, enlace de Maps, horario y consultorios de cada sede"
          acciones={editar && <button className="btn chico primario" onClick={() => setSede('nueva')}><Plus size={14} /> Crear sede</button>}>
          <ListaSedes cfg={cfg} editar={editar} onEditar={setSede} onOrg={() => setOrg(true)} />
        </BloqueAbrible>

        <BloqueAbrible icono={<Stethoscope size={17} />} titulo="Tratamientos y precios" cantidad={cfg.tratamientos.length}
          descripcion="Descripción, precio, costo y ganancia de cada tratamiento"
          acciones={editar && <button className="btn chico primario" onClick={() => setTrat('nuevo')}><Plus size={14} /> Crear tratamiento</button>}>
          <ListaTratamientos lista={cfg.tratamientos} editar={editar} onEditar={setTrat} />
        </BloqueAbrible>
      </div>
      {sede && <EditarSede s={sede === 'nueva' ? null : sede} org={cfg.organizacion} onCerrar={() => setSede(null)} onListo={listo} />}
      {trat && <EditarTratamiento t={trat === 'nuevo' ? null : trat} onCerrar={() => setTrat(null)} onListo={listo} />}
      {org && <EditarOrganizacion o={cfg.organizacion} onCerrar={() => setOrg(false)} onListo={listo} />}
    </>
  )
}

// ---------------------------------------------------------------- descargar la base de datos
/** Botón a la derecha del título: descarga todas las tablas en Excel (una hoja por tabla) o en CSV (.zip). */
function DescargarDatos() {
  const { toast } = useApp()
  const [abierto, setAbierto] = useState(false)
  const [bajando, setBajando] = useState(false)
  const ref = useClickFuera(useCallback(() => setAbierto(false), []))
  const bajar = async (formato) => {
    setAbierto(false); setBajando(true)
    try { toast(`Descargado: ${await descargar('/exportar', { formato })}`) } catch (e) { toast(e.problemas[0], 'error') } finally { setBajando(false) }
  }
  return (
    <div className="menu-wrap" ref={ref}>
      <button className="btn primario" onClick={() => setAbierto(!abierto)} disabled={bajando} title="Descargar la base de datos">
        <Download size={16} /> {bajando ? 'Preparando…' : 'Descargar datos'}
      </button>
      {abierto && (
        <div className="menu menu-descarga">
          <button onClick={() => bajar('xlsx')}><FileSpreadsheet size={16} /> Excel (.xlsx) · una hoja por tabla</button>
          <button onClick={() => bajar('csv')}><FileText size={16} /> CSV (.zip) · un archivo por tabla</button>
          <small className="tenue">Sedes, usuarios, pacientes, citas, seguimientos, mensajes, tratamientos y más. Sin claves.</small>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------- usuarios
function BloqueUsuarios({ lista, sedes, editar }) {
  const { toast, refrescar } = useApp()
  const a = useAbierta()
  const [ver, setVer] = useState('activos')
  const [form, setForm] = useState(null) // usuario | 'nuevo'
  const [clave, setClave] = useState(null)
  const nombreSede = Object.fromEntries(sedes.map((s) => [s.id, s.nombre]))
  const visibles = lista.filter((u) => (ver === 'activos' ? u.activo : !u.activo))
  const bloqueados = lista.filter((u) => u.bloqueado && u.activo)
  return (
    <BloqueAbrible icono={<Users size={17} />} titulo="Usuarios" cantidad={lista.filter((u) => u.activo).length} inicial={bloqueados.length > 0}
      descripcion={editar ? 'Equipo de la organización: roles, sedes asignadas y acceso' : 'Equipo de tus sedes'}
      acciones={editar && <button className="btn chico primario" onClick={() => setForm('nuevo')}><UserPlus size={14} /> Crear usuario</button>}>
      {bloqueados.length > 0 && (
        <div className="aviso aviso-rojo" style={{ margin: '0 16px 10px' }}>
          <ShieldAlert size={16} /> {bloqueados.length === 1 ? 'Hay una cuenta bloqueada' : `Hay ${bloqueados.length} cuentas bloqueadas`} por intentos fallidos. Ábrela y usa “Cambiar clave de usuario”.
        </div>
      )}
      <div className="seg" style={{ margin: '0 16px 10px' }}>
        <button className={ver === 'activos' ? 'on' : ''} onClick={() => setVer('activos')}>Activos ({lista.filter((u) => u.activo).length})</button>
        <button className={ver === 'inactivos' ? 'on' : ''} onClick={() => setVer('inactivos')}>Desactivados ({lista.filter((u) => !u.activo).length})</button>
      </div>
      <div className="fa-lista">
        <div className="fa-fila fa-cab us2-fila"><span>Nombre</span><span>Rol</span><span>Estado</span><span /></div>
        {visibles.length === 0 && <div className="tenue" style={{ padding: 16 }}>No hay usuarios en esta lista.</div>}
        {visibles.map((u) => {
          const rol = principal(u.roles)
          return (
            <FilaAbrible key={u.id} a={a} id={u.id} className={`us2-fila ${u.bloqueado ? 'bloq' : ''}`}
              cabeza={<>
                <span className="fa-nombre"><b>{u.nombre}</b></span>
                <span><span className={`chip rol-${rol}`}>{ROL_CORTO[rol]}</span></span>
                <span>
                  {!u.activo ? <span className="chip neutro">Desactivado</span>
                    : u.bloqueado ? <span className="chip alta"><ShieldAlert size={12} /> Bloqueado</span>
                      : <span className="chip ok">Activo</span>}
                </span>
              </>}>
              <Datos items={[
                ['Correo de ingreso', u.correo],
                ['Celular', u.celular],
                ['Rol', ROLES.find(([r]) => r === rol)?.[1]],
                [rol === 'admin_sede' ? 'Sedes que administra' : 'Sedes', u.sedes.map((x) => nombreSede[x] || 'Otra sede').join(' · ')],
                u.especialidad && ['Especialidad', u.especialidad],
              ]} />
              <div className="fa-acciones">
                {u.activo && u.correo && (
                  <button className={`btn chico ${u.bloqueado ? 'primario' : ''}`} onClick={() => setClave(u)}><KeyRound size={14} /> Cambiar clave de usuario</button>
                )}
                {editar && <button className="btn chico" onClick={() => setForm(u)}><Pencil size={14} /> Modificar</button>}
              </div>
            </FilaAbrible>
          )
        })}
      </div>
      {form && <EditarUsuario u={form === 'nuevo' ? null : form} sedes={sedes} onCerrar={() => setForm(null)}
        onListo={(r, msg) => { setForm(null); toast(msg); refrescar() }} />}
      {clave && <CambiarClave usuario={clave} onCerrar={() => setClave(null)}
        onListo={(r) => { setClave(null); toast(`Clave de ${r.nombre} actualizada. La cuenta quedó desbloqueada.`); refrescar() }} />}
    </BloqueAbrible>
  )
}

function EditarUsuario({ u, sedes, onCerrar, onListo }) {
  const [f, setF] = useState(() => ({
    nombre: u?.nombre || '', correo: u?.correo || '', celular: u?.celular || '', rol: u ? principal(u.roles) : 'recepcionista',
    sedes: u?.sedes || [sedes[0]?.id], especialidad: u?.especialidad || '', clave: '', activo: u?.activo ?? true,
  }))
  const [error, setError] = useState(null)
  const [confirmar, setConfirmar] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const alternarSede = (id) => setF({ ...f, sedes: f.sedes.includes(id) ? f.sedes.filter((s) => s !== id) : [...f.sedes, id] })
  const guardar = async (activo = f.activo) => {
    setError(null)
    const body = { nombre: f.nombre, correo: f.correo, celular: f.celular, roles: rolesDe(f.rol), sedes: f.sedes, especialidad: f.especialidad, activo, clave: f.clave || null }
    try {
      const r = u ? await api(`/usuarios/${u.id}`, { method: 'PUT', body }) : await api('/usuarios', { method: 'POST', body })
      onListo(r, !u ? `Usuario ${r.nombre} creado.` : !activo ? `${r.nombre} quedó desactivado. Su registro se conserva.` : `Cambios de ${r.nombre} guardados.`)
    } catch (e) { setError(e.problemas.join(' ')) }
  }
  const listo = f.nombre.length >= 3 && f.correo.includes('@') && f.sedes.length > 0 && (u || f.clave.length >= 6)
  return (
    <Modal titulo={u ? 'Modificar usuario' : 'Crear usuario'} subtitulo={u ? u.nombre : 'Nuevo integrante del equipo'} onCerrar={onCerrar}
      pie={<>
        {u && f.activo && <button className="btn peligro" style={{ marginRight: 'auto' }} onClick={() => setConfirmar(true)}>Desactivar</button>}
        {u && !f.activo && <button className="btn" style={{ marginRight: 'auto' }} onClick={() => guardar(true)}>Reactivar</button>}
        <button className="btn fantasma" onClick={onCerrar}>Cancelar</button>
        <button className="btn primario" disabled={!listo} onClick={() => guardar()}>{u ? 'Guardar cambios' : 'Crear usuario'}</button>
      </>}>
      <div className="campo"><label>Nombre completo</label><input className="input" value={f.nombre} onChange={set('nombre')} autoFocus /></div>
      <div className="fila">
        <div className="campo"><label>Correo de ingreso</label><input className="input" type="email" value={f.correo} onChange={set('correo')} /></div>
        <div className="campo"><label>Celular</label><input className="input" inputMode="tel" value={f.celular} onChange={set('celular')} placeholder="+57 300 000 0000" /></div>
      </div>
      <div className="campo"><label>Rol</label>
        <select className="input" value={f.rol} onChange={set('rol')}>{ROLES.map(([r, l]) => <option key={r} value={r}>{l}</option>)}</select>
        {f.rol !== 'recepcionista' && f.rol !== 'especialista' && <small className="tenue">Los administradores también atienden pacientes como especialistas.</small>}
      </div>
      {f.rol !== 'recepcionista' && (
        <div className="campo"><label>Especialidad</label><input className="input" value={f.especialidad} onChange={set('especialidad')} placeholder="Ej.: Ortodoncia" /></div>
      )}
      <div className="campo"><label>{f.rol === 'admin_sede' ? 'Sedes que administra' : 'Sedes donde trabaja'}</label>
        <div className="sedes-check">
          {sedes.map((s) => (
            <label key={s.id} className={`chip-filtro ${f.sedes.includes(s.id) ? 'on' : ''}`}>
              <input type="checkbox" checked={f.sedes.includes(s.id)} onChange={() => alternarSede(s.id)} /> {s.nombre}
            </label>
          ))}
        </div>
      </div>
      {!u && <div className="campo"><label>Clave inicial (mínimo 6)</label><input className="input" type="text" autoComplete="off" value={f.clave} onChange={set('clave')} /></div>}
      {error && <div className="problemas">{error}</div>}
      {confirmar && (
        <div className="confirmar-caja">
          <b>¿Desactivar a {u.nombre}?</b>
          <span className="muted">No podrá ingresar. Su registro y su historial se conservan para saber quién trabajó en la organización.</span>
          <div className="pc-acciones">
            <button className="btn peligro" onClick={() => guardar(false)}>Sí, desactivar</button>
            <button className="btn fantasma" onClick={() => setConfirmar(false)}>No</button>
          </div>
        </div>
      )}
    </Modal>
  )
}

// ---------------------------------------------------------------- sedes
function ListaSedes({ cfg, editar, onEditar, onOrg }) {
  const a = useAbierta()
  const o = cfg.organizacion
  return (
    <>
      <div className="org-wa">
        <MessageCircle size={16} />
        <span>WhatsApp de la organización: <b>{o.celular || 'sin número'}</b>
          <small className="tenue">Las sedes que lo usan envían sus mensajes con este número; una sede puede tener uno propio. Las plantillas cambian según el número de la sede.</small>
        </span>
        {editar && <button className="btn chico" onClick={onOrg}><Pencil size={14} /> Modificar</button>}
      </div>
      <div className="fa-lista">
        <div className="fa-fila fa-cab sede2-fila"><span>Sede</span><span>Consultorios</span><span /></div>
        {cfg.sedes.map((s) => (
          <FilaAbrible key={s.id} a={a} id={s.id} className="sede2-fila"
            cabeza={<>
              <span className="fa-nombre"><b>{s.nombre}</b><small>{s.ciudad}</small></span>
              <span className="fa-num"><b>{s.consultorios}</b><small>Consultorios</small></span>
            </>}>
            <Datos items={[
              ['Dirección', s.direccion],
              ['WhatsApp de la sede', <>{s.celular || 'sin número'} <small className="tenue">({s.usa_celular_org ? 'el de la organización' : 'número propio'})</small></>],
              ['Cómo llegar (Maps)', s.maps_url && <a className="url-link" href={s.maps_url} target="_blank" rel="noopener noreferrer"><ExternalLink size={13} /> Abrir en Maps</a>],
              ['Horario', s.horario_texto],
              ['Especialistas', `${s.especialistas} activos`],
            ]} />
            {editar && <div className="fa-acciones"><button className="btn chico" onClick={() => onEditar(s)}><Pencil size={14} /> Modificar sede</button></div>}
          </FilaAbrible>
        ))}
      </div>
    </>
  )
}

const HORARIO_BASE = { semana: ['08:00', '17:00'], sabado: ['08:00', '12:00'] }

function EditarSede({ s, org, onCerrar, onListo }) {
  const h = s?.horario || HORARIO_BASE
  const [f, setF] = useState({
    nombre: s?.nombre || '', direccion: s?.direccion || '', ciudad: s?.ciudad || 'Medellín, Colombia', consultorios: s?.consultorios || 2,
    maps_url: s?.maps_url || '', usa_celular_org: s?.usa_celular_org ?? true, celular_propio: s?.celular_propio || '',
    semana: h.semana, sabado: h.sabado || ['08:00', '12:00'], conSabado: !!h.sabado,
  })
  const [error, setError] = useState(null)
  const set = (k) => (e) => setF({ ...f, [k]: k === 'consultorios' ? Number(e.target.value) : e.target.value })
  const hora = (k, i) => (e) => { const v = [...f[k]]; v[i] = e.target.value; setF({ ...f, [k]: v }) }
  const guardar = async () => {
    const body = {
      nombre: f.nombre, direccion: f.direccion, ciudad: f.ciudad, consultorios: f.consultorios, maps_url: f.maps_url,
      usa_celular_org: f.usa_celular_org, celular_propio: f.celular_propio,
      horario: { semana: f.semana, sabado: f.conSabado ? f.sabado : null },
    }
    try {
      const d = s ? await api(`/config/sedes/${s.id}`, { method: 'PUT', body }) : await api('/config/sedes', { method: 'POST', body })
      onListo(d, s ? `Sede ${f.nombre} actualizada.` : `Sede ${f.nombre} creada. Ya tienes acceso a ella.`)
    } catch (e) { setError(e.problemas.join(' ')) }
  }
  return (
    <Modal titulo={s ? 'Modificar sede' : 'Crear sede'} subtitulo={s?.nombre} onCerrar={onCerrar}
      pie={<><button className="btn fantasma" onClick={onCerrar}>Cancelar</button>
        <button className="btn primario" disabled={f.nombre.length < 2 || f.direccion.length < 5 || f.consultorios < 1} onClick={guardar}>Guardar</button></>}>
      <div className="fila">
        <div className="campo"><label>Nombre de la sede</label><input className="input" value={f.nombre} onChange={set('nombre')} autoFocus /></div>
        <div className="campo" style={{ maxWidth: 140 }}><label>Consultorios</label><input className="input" type="number" min={1} max={30} value={f.consultorios} onChange={set('consultorios')} /></div>
      </div>
      <div className="campo"><label>Dirección</label><input className="input" value={f.direccion} onChange={set('direccion')} /></div>
      <div className="fila">
        <div className="campo"><label>Ciudad</label><input className="input" value={f.ciudad} onChange={set('ciudad')} /></div>
        <div className="campo"><label>Enlace de Google Maps</label><input className="input" value={f.maps_url} onChange={set('maps_url')} placeholder="https://maps.app.goo.gl/…" /></div>
      </div>
      <div className="campo"><label>WhatsApp de la sede</label>
        <div className="seg">
          <button type="button" className={f.usa_celular_org ? 'on' : ''} onClick={() => setF({ ...f, usa_celular_org: true })}>El de la organización</button>
          <button type="button" className={!f.usa_celular_org ? 'on' : ''} onClick={() => setF({ ...f, usa_celular_org: false })}>Número propio</button>
        </div>
        {f.usa_celular_org
          ? <small className="tenue">Usa {org.celular || 'el número de la organización'} (todas las sedes con el mismo número).</small>
          : <input className="input" style={{ marginTop: 8 }} inputMode="tel" value={f.celular_propio} onChange={set('celular_propio')} placeholder="+57 300 000 0000" />}
      </div>
      <div className="campo"><label>Horario de atención</label>
        <div className="horario-fila"><span>Lunes a viernes</span>
          <input className="input" type="time" value={f.semana[0]} onChange={hora('semana', 0)} /> a
          <input className="input" type="time" value={f.semana[1]} onChange={hora('semana', 1)} />
        </div>
        <div className="horario-fila">
          <label className="check-linea"><input type="checkbox" checked={f.conSabado} onChange={(e) => setF({ ...f, conSabado: e.target.checked })} /> Sábados</label>
          {f.conSabado && <><input className="input" type="time" value={f.sabado[0]} onChange={hora('sabado', 0)} /> a
            <input className="input" type="time" value={f.sabado[1]} onChange={hora('sabado', 1)} /></>}
        </div>
        <small className="tenue">El horario y el WhatsApp de la sede salen en los mensajes a los pacientes.</small>
      </div>
      {error && <div className="problemas">{error}</div>}
    </Modal>
  )
}

function EditarOrganizacion({ o, onCerrar, onListo }) {
  const [f, setF] = useState({ nombre: o.nombre || '', celular: o.celular || '' })
  const [error, setError] = useState(null)
  const guardar = async () => {
    try { onListo(await api('/config/organizacion', { method: 'PUT', body: f }), 'Datos de la organización guardados.') } catch (e) { setError(e.problemas.join(' ')) }
  }
  return (
    <Modal titulo="Datos de la organización" onCerrar={onCerrar}
      pie={<><button className="btn fantasma" onClick={onCerrar}>Cancelar</button>
        <button className="btn primario" disabled={f.nombre.length < 3} onClick={guardar}>Guardar</button></>}>
      <div className="campo"><label>Nombre de la organización</label><input className="input" value={f.nombre} onChange={(e) => setF({ ...f, nombre: e.target.value })} autoFocus /></div>
      <div className="campo"><label>WhatsApp de la organización</label>
        <input className="input" inputMode="tel" value={f.celular} onChange={(e) => setF({ ...f, celular: e.target.value })} placeholder="+57 300 000 0000" />
        <small className="tenue">Lo usan todas las sedes que no tengan un número propio.</small>
      </div>
      {error && <div className="problemas">{error}</div>}
    </Modal>
  )
}

// ---------------------------------------------------------------- tratamientos
const ganancia = (t) => (t.precio || 0) - (t.costo || 0)
const margen = (t) => (t.precio ? Math.round((ganancia(t) * 100) / t.precio) : 0)

function ListaTratamientos({ lista, editar, onEditar }) {
  const a = useAbierta()
  return (
    <div className="fa-lista">
      <div className="fa-fila fa-cab trat2-fila"><span>Tratamiento</span><span>Precio</span><span /></div>
      {lista.map((t) => (
        <FilaAbrible key={t.id} a={a} id={t.id} className={`trat2-fila ${t.activo ? '' : 'inactivo'}`}
          cabeza={<>
            <span className="fa-nombre"><b>{t.nombre}</b>{!t.activo && <small>No se ofrece</small>}</span>
            <b className="cfg-precio">{pesos(t.precio)}</b>
          </>}>
          {t.descripcion && <p className="fa-desc">{t.descripcion}</p>}
          <div className="ganancia">
            <div><small>Precio</small><b>{pesos(t.precio)}</b></div>
            <span className="op">−</span>
            <div><small>Costo (materiales, laboratorio)</small><b>{pesos(t.costo)}</b></div>
            <span className="op">=</span>
            <div className="g-total"><small>Ganancia</small><b>{pesos(ganancia(t))}</b><span>{margen(t)}% del precio</span></div>
          </div>
          {editar && <div className="fa-acciones"><button className="btn chico" onClick={() => onEditar(t)}><Pencil size={14} /> Modificar tratamiento</button></div>}
        </FilaAbrible>
      ))}
      <div className="tenue" style={{ padding: '10px 16px 4px' }}>Los especialistas eligen de esta lista el procedimiento realizado al terminar cada cita.</div>
    </div>
  )
}

function EditarTratamiento({ t, onCerrar, onListo }) {
  const [f, setF] = useState({ nombre: t?.nombre || '', descripcion: t?.descripcion || '', precio: t?.precio ?? 0, costo: t?.costo ?? 0, activo: t?.activo ?? true })
  const [error, setError] = useState(null)
  const num = (k) => (e) => setF({ ...f, [k]: Number(e.target.value.replace(/\D/g, '')) })
  const guardar = async () => {
    try {
      const d = t ? await api(`/config/tratamientos/${t.id}`, { method: 'PUT', body: f }) : await api('/config/tratamientos', { method: 'POST', body: f })
      onListo(d, t ? `Tratamiento ${f.nombre} actualizado.` : `Tratamiento ${f.nombre} creado.`)
    } catch (e) { setError(e.problemas.join(' ')) }
  }
  return (
    <Modal titulo={t ? 'Modificar tratamiento' : 'Crear tratamiento'} onCerrar={onCerrar}
      pie={<><button className="btn fantasma" onClick={onCerrar}>Cancelar</button>
        <button className="btn primario" disabled={f.nombre.length < 3 || f.precio < 0} onClick={guardar}>Guardar</button></>}>
      <div className="campo"><label>Nombre del tratamiento</label><input className="input" value={f.nombre} onChange={(e) => setF({ ...f, nombre: e.target.value })} autoFocus /></div>
      <div className="campo"><label>Descripción</label>
        <textarea className="input" rows={3} value={f.descripcion} onChange={(e) => setF({ ...f, descripcion: e.target.value })} placeholder="Qué incluye el tratamiento" /></div>
      <div className="fila">
        <div className="campo"><label>Precio (COP)</label><input className="input" inputMode="numeric" value={f.precio} onChange={num('precio')} /><small className="tenue">{pesos(f.precio)}</small></div>
        <div className="campo"><label>Costo (COP)</label><input className="input" inputMode="numeric" value={f.costo} onChange={num('costo')} /><small className="tenue">Materiales, laboratorio e insumos</small></div>
      </div>
      <div className={`aviso ${ganancia(f) < 0 ? 'aviso-rojo' : ''}`}>Ganancia por tratamiento: <b>{pesos(ganancia(f))}</b> ({margen(f)}% del precio)</div>
      <label className="check-linea" style={{ marginTop: 10 }}><input type="checkbox" checked={f.activo} onChange={(e) => setF({ ...f, activo: e.target.checked })} /> Se ofrece actualmente</label>
      {error && <div className="problemas">{error}</div>}
    </Modal>
  )
}
