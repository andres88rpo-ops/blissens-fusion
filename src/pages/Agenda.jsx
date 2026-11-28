/* ==================================================================
 * AGENDA (vista de calendario).
 * Día (una columna por especialista), semana y mes. Tocar un espacio libre abre "Nueva cita";
 * tocar una cita muestra su detalle y acciones.
 * ================================================================== */
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ChevronLeft, ChevronRight, DoorOpen, CheckCheck, UserX, XCircle, CalendarClock, Plus, User } from 'lucide-react'
import { api } from '../api'
import { esAdmin, esEspecialista, useApp } from '../contexto'
import { ChipEstado, Drawer, TituloPagina } from '../components/ui'
import { accionesPosibles, useAccionesCita } from '../components/AccionesCita'
import { DetalleCitaSecciones, DiaLista, MesCuadricula, SemanaCuadricula } from '../components/AgendaMovil'
import { FichaContenido } from './Ficha'
import { Modal } from '../components/ui'
import { useEsMovil } from '../components/LineaTiempo'
import {
  DIAS_CORTOS, ESTADOS, aFecha, capital, fechaLarga, hora, isoDia, isoMin, lunesDe, mesAnio, minutos, pad, sumarDias, suave,
} from '../util'

const PX = 42 // alto de 30 minutos

export default function Agenda() {
  const { cat, version, abrirCita } = useApp()
  const movil = useEsMovil()
  const [vista, setVista] = useState('dia')
  const [fecha, setFecha] = useState(() => { const d = new Date(); d.setHours(0, 0, 0, 0); return d })
  const [ocultos, setOcultos] = useState(new Set())
  const [estado, setEstado] = useState('')
  const [citas, setCitas] = useState([])
  const [detalle, setDetalle] = useState(null)
  const [pedir, dialogos] = useAccionesCita((c) => setDetalle((d) => (d && d.id === c.id ? c : d)))

  const rango = useMemo(() => {
    if (vista === 'dia') return [fecha, sumarDias(fecha, 1)]
    if (vista === 'semana') { const l = lunesDe(fecha); return [l, sumarDias(l, 7)] }
    const p = new Date(fecha.getFullYear(), fecha.getMonth(), 1)
    const l = lunesDe(p)
    return [l, sumarDias(l, 42)]
  }, [vista, fecha])

  useEffect(() => {
    api('/citas', { params: { desde: isoDia(rango[0]), hasta: isoDia(rango[1]) } }).then(setCitas)
  }, [rango, version, cat.sede.id])

  const visibles = citas.filter((c) => !ocultos.has(c.especialista.id) && (!estado || c.estado === estado))
  const mover = (n) => {
    if (vista === 'dia') setFecha(sumarDias(fecha, n))
    else if (vista === 'semana') setFecha(sumarDias(fecha, 7 * n))
    else setFecha(new Date(fecha.getFullYear(), fecha.getMonth() + n, 1))
  }
  const hoy = () => { const d = new Date(); d.setHours(0, 0, 0, 0); setFecha(d) }
  const nuevaEn = (esp, inicio) => abrirCita({ inicial: { especialista_id: esp, inicio } })
  const toggle = (id) => { const s = new Set(ocultos); s.has(id) ? s.delete(id) : s.add(id); setOcultos(s) }

  const titulo = vista === 'dia' ? capital(fechaLarga(fecha))
    : vista === 'semana' ? `Semana del ${rango[0].getDate()} al ${sumarDias(rango[0], 5).getDate()} · ${mesAnio(sumarDias(rango[0], 5))}`
      : mesAnio(fecha)
  const activas = citas.filter((c) => !['cancelada'].includes(c.estado))

  return (
    <>
      <TituloPagina titulo="Agenda" descripcion={esEspecialista(cat) && !esAdmin(cat) ? `Tu agenda en la sede ${cat.sede.nombre}` : `Agenda general de la sede ${cat.sede.nombre}`} />

      <div className="agenda-ctrl">
        <button className="btn" onClick={hoy}>Hoy</button>
        <h2>{titulo}</h2>
        <button className="icon-btn" onClick={() => mover(-1)} aria-label="Anterior"><ChevronLeft size={18} /></button>
        <button className="icon-btn" onClick={() => mover(1)} aria-label="Siguiente"><ChevronRight size={18} /></button>
        <div style={{ marginLeft: 'auto' }} className="seg">
          {[['dia', 'Día'], ['semana', 'Semana'], ['mes', 'Mes']].map(([k, l]) => (
            <button key={k} className={vista === k ? 'on' : ''} onClick={() => setVista(k)}>{l}</button>
          ))}
        </div>
      </div>

      <div className="filtros">
        {cat.especialistas.map((e) => (
          <button key={e.id} className={`filtro-esp ${ocultos.has(e.id) ? 'off' : ''}`} onClick={() => toggle(e.id)} title="Mostrar u ocultar">
            <span className="dot" style={{ background: e.color }} /> {e.nombre}
          </button>
        ))}
        <select className="input" style={{ width: 200, height: 36, marginLeft: 'auto' }} value={estado} onChange={(e) => setEstado(e.target.value)}>
          <option value="">Todos los estados</option>
          {Object.entries(ESTADOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>

      {movil && vista === 'dia' && <DiaLista fecha={fecha} citas={visibles} onCita={setDetalle} onLibre={(e, t) => abrirCita({ inicial: { inicio: t } })} />}
      {movil && vista === 'semana' && <SemanaCuadricula lunes={rango[0]} citas={visibles} onCita={setDetalle} onDia={(d) => { setFecha(d); setVista('dia') }} />}
      {movil && vista === 'mes' && <MesCuadricula fecha={fecha} inicio={rango[0]} citas={visibles} onDia={(d) => { setFecha(d); setVista('dia') }} />}
      {!movil && vista === 'dia' && <VistaDia fecha={fecha} citas={visibles} especialistas={cat.especialistas.filter((e) => !ocultos.has(e.id))} onCita={setDetalle} onLibre={nuevaEn} />}
      {!movil && vista === 'semana' && <VistaSemana lunes={rango[0]} citas={visibles} especialistas={cat.especialistas} onCita={setDetalle} onDia={(d) => { setFecha(d); setVista('dia') }} />}
      {!movil && vista === 'mes' && <VistaMes fecha={fecha} inicio={rango[0]} citas={visibles} onDia={(d) => { setFecha(d); setVista('dia') }} />}

      <div className="leyenda">
        <span>Haz clic en un espacio libre para agendar · las franjas rayadas están fuera del horario del especialista</span>
        <span>El color identifica al especialista</span>
      </div>

      {detalle && (esEspecialista(cat)
        ? <Modal ancho clase="modal-ficha" titulo="Ficha del paciente" subtitulo={detalle.paciente.nombre} onCerrar={() => setDetalle(null)}>
            <FichaContenido id={detalle.paciente.id} enModal />
          </Modal>
        : <DetalleCitaSecciones cita={detalle} pedir={pedir} onCerrar={() => setDetalle(null)} />)}
      {dialogos}
    </>
  )
}

/* ---------------------------------------------------------- día: una columna por especialista */
function rangoHoras(especialistas, dia) {
  let ini = 8 * 60, fin = 18 * 60
  const bloques = especialistas.flatMap((e) => e.horarios.filter((h) => h.dia === dia))
  if (bloques.length) {
    ini = Math.min(...bloques.map((b) => minutos(b.inicio)))
    fin = Math.max(...bloques.map((b) => minutos(b.fin)))
  }
  return [Math.floor(ini / 60) * 60, Math.ceil(fin / 60) * 60]
}

function useAhora() {
  const [a, setA] = useState(new Date())
  useEffect(() => { const t = setInterval(() => setA(new Date()), 60000); return () => clearInterval(t) }, [])
  return a
}

function VistaDia({ fecha, citas, especialistas, onCita, onLibre }) {
  const diaSemana = (fecha.getDay() + 6) % 7
  const presentes = especialistas.filter((e) => e.horarios.some((h) => h.dia === diaSemana))
  const [ini, fin] = rangoHoras(presentes, diaSemana)
  const ahora = useAhora()
  const scroll = useRef(null)
  const n = (fin - ini) / 30
  const esHoy = isoDia(fecha) === isoDia(ahora)
  const minAhora = ahora.getHours() * 60 + ahora.getMinutes()

  if (!presentes.length) return <div className="card vacio">Ningún especialista atiende en esta sede este día.</div>
  const cols = `64px repeat(${presentes.length}, 1fr)`
  const dia = isoDia(fecha)

  return (
    <div className="card cal">
      <div className="cal-head" style={{ gridTemplateColumns: cols }}>
        <div>HORA</div>
        {presentes.map((e) => (
          <div key={e.id}>
            <b><span className="dot" style={{ background: e.color, borderRadius: '50%' }} />{e.nombre}</b>
            <small>{e.especialidad} · {e.horarios.filter((h) => h.dia === diaSemana).map((h) => `${h.inicio}–${h.fin}`).join(', ')}</small>
          </div>
        ))}
      </div>
      <div className="cal-body" ref={scroll} style={{ gridTemplateColumns: cols }}>
        <div className="cal-horas" style={{ height: n * PX }}>
          {Array.from({ length: n / 2 + 1 }, (_, i) => (
            <div key={i} style={{ top: Math.max(8, i * 2 * PX) }}>{pad(ini / 60 + i)}:00</div>
          ))}
        </div>
        {presentes.map((e) => {
          const bloques = e.horarios.filter((h) => h.dia === diaSemana)
          return (
            <div className="cal-col" key={e.id} style={{ height: n * PX }}>
              {Array.from({ length: n }, (_, i) => {
                const m = ini + i * 30
                const abierto = bloques.some((b) => minutos(b.inicio) <= m && m + 30 <= minutos(b.fin))
                const t = `${dia}T${pad(Math.floor(m / 60))}:${pad(m % 60)}`
                const pasado = t <= isoMin(ahora)
                return (
                  <div key={i} className={`cal-slot ${i % 2 === 0 ? 'hora' : ''} ${!abierto ? 'cerrado' : !pasado ? 'libre' : ''}`}
                    style={{ top: i * PX, height: PX }}
                    onClick={() => abierto && !pasado && onLibre(e.id, t)} />
                )
              })}
              {citas.filter((c) => c.especialista.id === e.id).map((c) => (
                <Evento key={c.id} c={c} top={((minutos(hora(c.inicio)) - ini) / 30) * PX} alto={(c.duracion / 30) * PX}
                  izq={4} der={4} onClick={() => onCita(c)} />
              ))}
              {esHoy && minAhora >= ini && minAhora <= fin && (
                <div className="ahora-linea" style={{ top: ((minAhora - ini) / 30) * PX }} />
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

function Evento({ c, top, alto, izq, der, onClick, compacto }) {
  const { cat } = useApp()
  const ajena = esEspecialista(cat) && c.especialista.id !== cat.usuario.id
  const col = c.especialista.color
  const tachada = ['cancelada', 'no_asistio'].includes(c.estado)
  return (
    <div className={`ev ${tachada ? 'tachada' : ''} ${ajena ? 'ajena' : ''}`} onClick={(e) => { e.stopPropagation(); onClick() }}
      style={{ top: top + 2, height: alto - 4, left: izq, right: der, background: suave(col, 0.13), borderColor: col, color: col }}>
      <b>{c.paciente.nombre}{c.paciente.idioma === 'en' ? ' · EN' : ''}</b>
      {!compacto && <span style={{ color: 'var(--texto-2)' }}>{hora(c.inicio)} – {hora(c.fin)} · {c.consultorio.replace('Consultorio ', 'Cons. ')}<br /></span>}
      {alto > 60 && <span>{c.tipo} · {ESTADOS[c.estado]}</span>}
    </div>
  )
}

/* ---------------------------------------------------------- semana: carriles para citas simultáneas */
function VistaSemana({ lunes, citas, especialistas, onCita, onDia }) {
  const dias = Array.from({ length: 6 }, (_, i) => sumarDias(lunes, i))
  const [ini, fin] = rangoHoras(especialistas, -1)
  const n = (fin - ini) / 30
  const hoy = isoDia(new Date())
  const cols = `64px repeat(6, 1fr)`
  return (
    <div className="card cal">
      <div className="cal-head" style={{ gridTemplateColumns: cols }}>
        <div>HORA</div>
        {dias.map((d, i) => (
          <div key={i} className={isoDia(d) === hoy ? 'hoy' : ''} style={{ cursor: 'pointer' }} onClick={() => onDia(d)}>
            <b>{DIAS_CORTOS[i]} {d.getDate()}</b>
            <small style={{ marginLeft: 0 }}>{citas.filter((c) => c.inicio.startsWith(isoDia(d)) && c.estado !== 'cancelada').length} citas</small>
          </div>
        ))}
      </div>
      <div className="cal-body" style={{ gridTemplateColumns: cols }}>
        <div className="cal-horas" style={{ height: n * PX }}>
          {Array.from({ length: n / 2 + 1 }, (_, i) => <div key={i} style={{ top: Math.max(8, i * 2 * PX) }}>{pad(ini / 60 + i)}:00</div>)}
        </div>
        {dias.map((d, di) => {
          const delDia = citas.filter((c) => c.inicio.startsWith(isoDia(d)))
          const carriles = asignarCarriles(delDia)
          return (
            <div className="cal-col" key={di} style={{ height: n * PX }}>
              {Array.from({ length: n }, (_, i) => <div key={i} className={`cal-slot ${i % 2 === 0 ? 'hora' : ''}`} style={{ top: i * PX, height: PX, cursor: 'default' }} />)}
              {delDia.map((c) => {
                const { carril, total } = carriles[c.id]
                const ancho = 100 / total
                return (
                  <Evento key={c.id} c={c} compacto top={((minutos(hora(c.inicio)) - ini) / 30) * PX} alto={(c.duracion / 30) * PX}
                    izq={`calc(${carril * ancho}% + 2px)`} der={`calc(${100 - (carril + 1) * ancho}% + 2px)`} onClick={() => onCita(c)} />
                )
              })}
            </div>
          )
        })}
      </div>
    </div>
  )
}

function asignarCarriles(citas) {
  const orden = [...citas].sort((a, b) => a.inicio.localeCompare(b.inicio))
  const res = {}
  let grupo = [], finGrupo = ''
  const cerrar = () => { const t = Math.max(1, ...grupo.map((c) => res[c.id].carril + 1)); grupo.forEach((c) => (res[c.id].total = t)) }
  for (const c of orden) {
    if (grupo.length && c.inicio >= finGrupo) { cerrar(); grupo = []; finGrupo = '' }
    const usados = new Set(grupo.filter((g) => g.fin > c.inicio).map((g) => res[g.id].carril))
    let k = 0
    while (usados.has(k)) k++
    res[c.id] = { carril: k, total: 1 }
    grupo.push(c)
    if (c.fin > finGrupo) finGrupo = c.fin
  }
  if (grupo.length) cerrar()
  return res
}

/* ---------------------------------------------------------- mes */
function VistaMes({ fecha, inicio, citas, onDia }) {
  const hoy = isoDia(new Date())
  const celdas = Array.from({ length: 42 }, (_, i) => sumarDias(inicio, i))
  return (
    <div className="card cal">
      <div className="mes">
        {DIAS_CORTOS.map((d) => <div key={d} className="dia-n">{d}</div>)}
        {celdas.map((d) => {
          const k = isoDia(d)
          const del = citas.filter((c) => c.inicio.startsWith(k) && c.estado !== 'cancelada')
          const porConf = del.filter((c) => c.estado === 'por_confirmar').length
          return (
            <div key={k} className={`celda ${d.getMonth() !== fecha.getMonth() ? 'fuera' : ''} ${k === hoy ? 'hoy' : ''}`} onClick={() => onDia(d)}>
              <div className="num"><span>{d.getDate()}</span>{del.length > 0 && <span className="tenue">{del.length} citas</span>}</div>
              {del.slice(0, 3).map((c) => (
                <div key={c.id} className="mini" style={{ background: suave(c.especialista.color, 0.13), color: c.especialista.color }}>
                  {hora(c.inicio)} {c.paciente.nombre.split(' ')[0]}
                </div>
              ))}
              {del.length > 3 && <span className="tenue">+{del.length - 3} más</span>}
              {porConf > 0 && <span className="chip por_confirmar" style={{ alignSelf: 'flex-start', marginTop: 'auto' }}>{porConf} por confirmar</span>}
            </div>
          )
        })}
      </div>
    </div>
  )
}

/* ---------------------------------------------------------- detalle de la cita */
function DetalleCita({ cita, pedir, onCerrar }) {
  const { abrirFicha } = useApp()
  const p = accionesPosibles(cita, isoMin(new Date()))
  const hacer = (a) => { if (a === 'editar' || a === 'cancelar') onCerrar(); pedir(cita, a) }
  return (
    <Drawer titulo={cita.paciente.nombre} subtitulo={`${capital(fechaLarga(cita.inicio))} · ${hora(cita.inicio)}–${hora(cita.fin)}`} onCerrar={onCerrar}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <ChipEstado estado={cita.estado} /> <span className="chip neutro">{cita.tipo}</span>
      </div>
      <div className="datos" style={{ padding: 0 }}>
        <div className="d"><small>Especialista</small><span>{cita.especialista.nombre} · {cita.especialista.especialidad}</span></div>
        <div className="d"><small>Consultorio</small><span>{cita.consultorio}</span></div>
        <div className="d"><small>Celular</small><span>{cita.paciente.telefono}</span></div>
        {cita.motivo && <div className="d"><small>Motivo</small><span>{cita.motivo}</span></div>}
        {cita.nota_admin && <div className="d"><small>Nota administrativa</small><span>{cita.nota_admin}</span></div>}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
        <button className="btn" disabled={!p.llega} onClick={() => hacer('llega')}><DoorOpen size={16} /> Llega a la cita</button>
        <button className="btn" disabled={!p.confirmar} onClick={() => hacer('confirmar')}><CheckCheck size={16} /> Confirmar</button>
        <button className="btn" disabled={!p.no_asiste} onClick={() => hacer('no_asiste')}><UserX size={16} /> No asiste</button>
        <button className="btn peligro" disabled={!p.cancelar} onClick={() => hacer('cancelar')}><XCircle size={16} /> Cancelar</button>
        <button className="btn" disabled={!p.editar} onClick={() => hacer('editar')}><CalendarClock size={16} /> Reagendar</button>
        <button className="btn" onClick={() => abrirFicha(cita.paciente.id)}><User size={16} /> Ficha del paciente</button>
      </div>
      {!p.editar && <div className="tenue">Las citas pasadas o en curso no se pueden reagendar.</div>}
      <div>
        <div className="eyebrow" style={{ marginBottom: 10 }}>Historial de la cita</div>
        <div className="linea">
          {[...(cita.historial || [])].reverse().map((h, i) => (
            <div className="ev-l" key={i}>
              <div><b>{h.accion}</b>{h.detalle && <span className="muted"> · {h.detalle}</span>}<br /><small>{h.fecha.replace('T', ' ')} · {h.usuario}</small></div>
            </div>
          ))}
        </div>
      </div>
    </Drawer>
  )
}
