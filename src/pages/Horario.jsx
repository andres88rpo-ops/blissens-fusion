/* ==================================================================
 * MI HORARIO.
 * El especialista define qué días y franjas atiende en cada sede (dentro del horario de la sede)
 * y puede quitar horas o días de su agenda. No se puede quitar tiempo donde ya hay una cita.
 * ================================================================== */
import { useEffect, useState } from 'react'
import { Ban, CalendarX2, Plus, Save, Trash2, Undo2 } from 'lucide-react'
import { api } from '../api'
import { esAdmin, useApp } from '../contexto'
import { Campo, Problemas, TituloPagina, useCargar } from '../components/ui'
import { capital, fechaLarga, isoDia } from '../util'

const DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']
const franjaSede = (h, dia) => (dia < 5 ? h.semana : dia === 5 ? h.sabado : null)

/**
 * Mi horario: la agenda del especialista dentro del horario de cada sede (fuera de él está cerrada).
 * - Horario semanal por sede: qué días y en qué franjas atiende.
 * - Bloqueos: quitar horas o días (vacaciones, diligencias) como en un calendario.
 * Donde ya hay una cita no se puede quitar el horario: primero se reagenda.
 * La administración puede ver y cambiar el horario de los especialistas de sus sedes.
 */
export default function Horario() {
  const { cat, toast, refrescar } = useApp()
  const admin = esAdmin(cat)
  const [quien, setQuien] = useState(cat.usuario.id)
  const [d, setD] = useCargar(() => api('/horario', { params: { especialista: quien } }), [quien])
  if (!d) return <div className="vacio">Cargando el horario…</div>
  const propio = quien === cat.usuario.id
  const listo = (nuevo, msg) => { setD(nuevo); toast(msg); refrescar() }

  return (
    <>
      <TituloPagina titulo={propio ? 'Mi horario' : `Horario de ${d.especialista.nombre}`}
        descripcion="La agenda funciona dentro del horario de cada sede. Quita horas o días como en un calendario; donde ya hay citas, primero hay que reagendarlas">
        {admin && d.especialistas && (
          <select className="input" value={quien} onChange={(e) => setQuien(e.target.value)} style={{ minWidth: 220 }}>
            {d.especialistas.map((e) => <option key={e.id} value={e.id}>{e.id === cat.usuario.id ? `${e.nombre} (yo)` : e.nombre}</option>)}
          </select>
        )}
      </TituloPagina>
      <div className="horario-grid">
        <div className="horario-col">
          {d.sedes.map((s) => <SemanaSede key={`${quien}-${s.id}`} eid={quien} sede={s} onListo={listo} />)}
        </div>
        <Bloqueos eid={quien} d={d} onListo={listo} />
      </div>
    </>
  )
}

function SemanaSede({ eid, sede, onListo }) {
  const inicial = () => Object.fromEntries(DIAS.map((_, i) => [i, sede.bloques.filter((b) => b.dia === i).map((b) => ({ inicio: b.inicio, fin: b.fin }))]))
  const [sem, setSem] = useState(inicial)
  const [problemas, setProblemas] = useState([])
  useEffect(() => { setSem(inicial()) }, [sede]) // eslint-disable-line react-hooks/exhaustive-deps
  const cambiar = (dia, k, campo, v) => setSem({ ...sem, [dia]: sem[dia].map((f, i) => (i === k ? { ...f, [campo]: v } : f)) })
  const agregar = (dia) => {
    const f = franjaSede(sede.horario, dia)
    setSem({ ...sem, [dia]: [...sem[dia], { inicio: f[0], fin: f[1] }] })
  }
  const quitar = (dia, k) => setSem({ ...sem, [dia]: sem[dia].filter((_, i) => i !== k) })
  const guardar = async () => {
    setProblemas([])
    const bloques = Object.entries(sem).flatMap(([dia, fs]) => fs.map((f) => ({ dia: Number(dia), ...f })))
    try {
      onListo(await api(`/horario/${eid}/semana`, { method: 'PUT', body: { sede_id: sede.id, bloques } }), `Horario semanal en ${sede.nombre} guardado.`)
    } catch (e) { setProblemas(e.problemas) }
  }
  return (
    <div className="card horario-card">
      <div className="hc-cab">
        <div><h3>{sede.nombre}</h3><span className="tenue">{sede.horario_texto}</span></div>
        <button className="btn primario chico" onClick={guardar}><Save size={14} /> Guardar horario</button>
      </div>
      {DIAS.map((nombre, dia) => {
        const f = franjaSede(sede.horario, dia)
        return (
          <div key={dia} className={`hc-dia ${f ? '' : 'cerrado'}`}>
            <b>{nombre}</b>
            {!f ? <span className="tenue">La sede no abre</span> : (
              <div className="hc-franjas">
                {sem[dia].length === 0 && <span className="tenue">No atiende</span>}
                {sem[dia].map((x, k) => (
                  <span key={k} className="hc-franja">
                    <input className="input" type="time" min={f[0]} max={f[1]} value={x.inicio} onChange={(e) => cambiar(dia, k, 'inicio', e.target.value)} />
                    –
                    <input className="input" type="time" min={f[0]} max={f[1]} value={x.fin} onChange={(e) => cambiar(dia, k, 'fin', e.target.value)} />
                    <button className="icon-btn" onClick={() => quitar(dia, k)} aria-label="Quitar franja"><Trash2 size={15} /></button>
                  </span>
                ))}
                <button className="btn fantasma chico" onClick={() => agregar(dia)}><Plus size={14} /> Franja</button>
              </div>
            )}
          </div>
        )
      })}
      <Problemas lista={problemas} />
    </div>
  )
}

function Bloqueos({ eid, d, onListo }) {
  const hoy = isoDia(new Date())
  const [f, setF] = useState({ fecha: hoy, hasta_fecha: '', todo_el_dia: true, desde: '08:00', hasta: '12:00', motivo: '', sede_id: '' })
  const [problemas, setProblemas] = useState([])
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const bloquear = async () => {
    setProblemas([])
    try {
      const body = { ...f, hasta_fecha: f.hasta_fecha || null, sede_id: f.sede_id || null }
      onListo(await api(`/horario/${eid}/bloqueos`, { method: 'POST', body }), 'Listo: ese tiempo ya no se ofrece para agendar.')
      setF({ ...f, motivo: '', hasta_fecha: '' })
    } catch (e) { setProblemas(e.problemas) }
  }
  const devolver = async (b) => onListo(await api(`/horario/${eid}/bloqueos/${b.id}`, { method: 'DELETE' }), 'Ese tiempo volvió a la agenda.')
  const rango = (b) => {
    const [fi, hi] = b.inicio.split('T'); const [ff, hf] = b.fin.split('T')
    const todo = hi === '00:00' && hf === '23:59'
    if (fi === ff) return `${capital(fechaLarga(fi))}${todo ? ' · todo el día' : ` · ${hi} a ${hf}`}`
    return `Del ${fechaLarga(fi)} al ${fechaLarga(ff)}${todo ? '' : ` (${hi} – ${hf})`}`
  }
  return (
    <div className="card horario-card bloqueos-card">
      <div className="hc-cab"><div><h3><CalendarX2 size={17} /> Quitar horas o días</h3><span className="tenue">Vacaciones, diligencias o un día libre</span></div></div>
      <div className="fila">
        <Campo label="Desde el día"><input className="input" type="date" min={hoy} value={f.fecha} onChange={set('fecha')} /></Campo>
        <Campo label="Hasta el día (opcional)"><input className="input" type="date" min={f.fecha} value={f.hasta_fecha} onChange={set('hasta_fecha')} /></Campo>
      </div>
      <label className="check-linea"><input type="checkbox" checked={f.todo_el_dia} onChange={set('todo_el_dia')} /> Todo el día</label>
      {!f.todo_el_dia && (
        <div className="fila">
          <Campo label="Desde la hora"><input className="input" type="time" value={f.desde} onChange={set('desde')} /></Campo>
          <Campo label="Hasta la hora"><input className="input" type="time" value={f.hasta} onChange={set('hasta')} /></Campo>
        </div>
      )}
      <div className="fila">
        <Campo label="Sede">
          <select className="input" value={f.sede_id} onChange={set('sede_id')}>
            <option value="">Todas sus sedes</option>
            {d.sedes.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}
          </select>
        </Campo>
        <Campo label="Motivo (opcional)"><input className="input" value={f.motivo} onChange={set('motivo')} placeholder="Ej.: vacaciones" /></Campo>
      </div>
      <Problemas lista={problemas} />
      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
        <button className="btn primario" onClick={bloquear}><Ban size={15} /> Quitar de la agenda</button>
      </div>

      <h4 className="seccion-t" style={{ marginTop: 18 }}>Tiempo quitado de la agenda</h4>
      {d.bloqueos.length === 0 && <div className="tenue">No hay horas ni días quitados.</div>}
      <div className="bloq-lista">
        {d.bloqueos.map((b) => (
          <div key={b.id} className="bloq-item">
            <div><b>{rango(b)}</b><small>{b.motivo || 'Sin motivo'} · {b.sede}{b.creado_por ? ` · por ${b.creado_por}` : ''}</small></div>
            <button className="btn chico" onClick={() => devolver(b)}><Undo2 size={14} /> Devolver a la agenda</button>
          </div>
        ))}
      </div>
    </div>
  )
}
