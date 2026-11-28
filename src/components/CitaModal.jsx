/* ==================================================================
 * VENTANA "NUEVA CITA" / "REAGENDAR CITA".
 * 1) Elegir paciente, especialista, tipo y duración. 2) Elegir uno de los próximos 30 días disponibles.
 * 3) Elegir un espacio libre en la mini agenda de ese día. El backend vuelve a validar todo al guardar.
 * ================================================================== */
import { useEffect, useState } from 'react'
import { CalendarCheck, UserPlus, X } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../contexto'
import { Campo, Modal, Problemas } from './ui'
import PacienteModal from './PacienteModal'
import { DURACION_TIPO, aFecha, fechaLarga, hora, isoDia } from '../util'

const DIAS_C = ['Dom', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb']
const MESES_C = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']

/**
 * Crear, mover o reprogramar una cita.
 * - cita: cita existente (modo mover/editar)
 * - inicial: { paciente, especialista_id, tipo, inicio } para precargar
 * - seguimiento: id del caso de seguimiento (la cita nueva lo cierra como "Reprogramado")
 */
export default function CitaModal({ cita, inicial = {}, seguimiento, onCerrar, onGuardada }) {
  const { cat, toast } = useApp()
  const base = cita || {}
  const [paciente, setPaciente] = useState(cita?.paciente || inicial.paciente || null)
  const [especialista, setEspecialista] = useState(base.especialista?.id || inicial.especialista_id || cat.especialistas[0]?.id)
  const [tipo, setTipo] = useState(base.tipo || inicial.tipo || 'Valoración')
  const [duracion, setDuracion] = useState(base.duracion || DURACION_TIPO[inicial.tipo || 'Valoración'])
  const [fecha, setFecha] = useState((base.inicio || inicial.inicio || '').slice(0, 10) || isoDia(new Date()))
  const [inicio, setInicio] = useState(base.inicio || inicial.inicio || '')
  const [consultorio, setConsultorio] = useState(cita ? cita.consultorio_id : '')
  const [nota, setNota] = useState(base.nota_admin || '')
  const [slots, setSlots] = useState(null)
  const [problemas, setProblemas] = useState([])
  const [guardando, setGuardando] = useState(false)
  const [nuevoPaciente, setNuevoPaciente] = useState(false)

  const esp = cat.especialistas.find((e) => e.id === especialista)

  // Próximos 30 días en que el especialista atiende en esta sede y tiene horas libres
  const [dias, setDias] = useState(null)
  useEffect(() => {
    if (!especialista) return
    setDias(null)
    api('/disponibilidad/dias', { params: { especialista, duracion, excluir: cita?.id } }).then((ds) => {
      setDias(ds)
      if (ds.length && !ds.some((x) => x.fecha === fecha)) setFecha(ds[0].fecha)
    }).catch(() => setDias([]))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [especialista, duracion])

  // Agenda del día elegido: franjas libres, ocupadas y bloqueadas (solo las libres se pueden tomar)
  const [agenda, setAgenda] = useState(null)
  useEffect(() => {
    if (!especialista || !fecha) return
    setSlots(null); setAgenda(null)
    api('/disponibilidad/agenda', { params: { fecha, especialista, duracion, excluir: cita?.id } }).then((a) => {
      setAgenda(a)
      const s = a.filter((x) => x.estado === 'libre')
      setSlots(s)
      const sel = s.find((x) => x.inicio === inicio)
      if (!sel) { setInicio(''); setConsultorio('') }
      else if (!sel.consultorios.some((c) => c.id === consultorio)) setConsultorio(sel.consultorios[0].id)
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [especialista, fecha, duracion])

  const slotSel = slots?.find((s) => s.inicio === inicio)
  const elegirSlot = (s) => { setInicio(s.inicio); setConsultorio(s.consultorios[0].id); setProblemas([]) }

  const guardar = async () => {
    if (!paciente) return setProblemas(['Elige o registra un paciente.'])
    if (!inicio) return setProblemas(['Elige una hora disponible.'])
    setGuardando(true)
    const body = {
      paciente_id: paciente.id, especialista_id: especialista, consultorio_id: consultorio,
      inicio, duracion: Number(duracion), tipo, nota_admin: nota,
    }
    try {
      let c
      if (cita) c = await api(`/citas/${cita.id}`, { method: 'PATCH', body })
      else if (seguimiento) c = await api(`/seguimientos/${seguimiento}/reprogramar`, { method: 'POST', body })
      else c = await api('/citas', { method: 'POST', body })
      toast(cita ? 'Cita actualizada. Queda por confirmar de nuevo.' : `Cita agendada para ${paciente.nombre} · ${fechaLarga(inicio)} ${hora(inicio)}.`)
      onGuardada(c)
    } catch (e) {
      setProblemas(e.problemas)
    } finally {
      setGuardando(false)
    }
  }

  const titulo = cita || seguimiento ? 'Reagendar cita' : 'Nueva cita'
  return (
    <>
      <Modal ancho titulo={titulo} onCerrar={onCerrar}
        subtitulo={`Sede ${cat.sede.nombre} · solo se ofrecen horas libres del especialista y con consultorio disponible`}
        pie={<>
          <button className="btn" onClick={onCerrar}>Cancelar</button>
          <button className="btn primario" disabled={guardando} onClick={guardar}><CalendarCheck size={16} /> {titulo}</button>
        </>}>
        <Campo label="Paciente">
          {paciente ? (
            <div className="elegido">
              <div><b>{paciente.nombre}</b> <span className="tenue">· {paciente.telefono}</span></div>
              {!cita && !seguimiento && <button className="icon-btn" onClick={() => setPaciente(null)}><X size={16} /></button>}
            </div>
          ) : (
            <BuscarPaciente onElegir={setPaciente} onNuevo={() => setNuevoPaciente(true)} />
          )}
        </Campo>

        <div className="fila tres">
          <Campo label="Especialista">
            <select className="input" value={especialista} onChange={(e) => setEspecialista(e.target.value)}>
              {cat.especialistas.map((e) => <option key={e.id} value={e.id}>{e.nombre} · {e.especialidad}</option>)}
            </select>
          </Campo>
          <Campo label="Tipo de cita">
            <select className="input" value={tipo} onChange={(e) => { setTipo(e.target.value); setDuracion(DURACION_TIPO[e.target.value]) }}>
              {cat.tipos_cita.map((t) => <option key={t}>{t}</option>)}
            </select>
          </Campo>
          <Campo label="Duración">
            <select className="input" value={duracion} onChange={(e) => setDuracion(Number(e.target.value))}>
              {[30, 45, 60, 90, 120].map((d) => <option key={d} value={d}>{d} min</option>)}
            </select>
          </Campo>
        </div>

        <Campo label={`Días disponibles de ${esp?.nombre || 'el especialista'} · próximos 30 días`}>
          {dias === null && <div className="tenue">Buscando días disponibles…</div>}
          {dias?.length === 0 && <div className="tenue">No tiene horas libres en esta sede en los próximos 30 días. Prueba con otro especialista.</div>}
          {dias?.length > 0 && (
            <div className="dias-disp">
              {dias.map((x) => {
                const d = aFecha(x.fecha)
                return (
                  <button key={x.fecha} type="button" className={`dia-disp ${x.fecha === fecha ? 'on' : ''}`} onClick={() => setFecha(x.fecha)}>
                    <small>{DIAS_C[d.getDay()]}</small><b>{d.getDate()}</b><small>{MESES_C[d.getMonth()]}</small>
                    <span>{x.libres} libres</span>
                  </button>
                )
              })}
            </div>
          )}
        </Campo>

        {dias?.length > 0 && (
          <Campo label={`Agenda del ${fecha ? fechaLarga(fecha) : ''} · toca un espacio libre`}>
            {agenda === null && <div className="tenue">Cargando la agenda…</div>}
            {agenda?.length === 0 && <div className="tenue">Ese día no atiende en esta sede.</div>}
            {agenda?.length > 0 && (
              <div className="mini-agenda">
                {agenda.filter((f) => f.estado !== 'pasada').map((f) => {
                  const libre = f.estado === 'libre'
                  const actual = cita && f.inicio === cita.inicio
                  return (
                    <button key={f.inicio} type="button" disabled={!libre} onClick={() => libre && elegirSlot(f)}
                      className={`ma-fila ${f.estado} ${f.inicio === inicio ? 'on' : ''}`}>
                      <span className="ma-hora">{hora(f.inicio)}<small>{hora(f.fin)}</small></span>
                      <span className="ma-txt">
                        {libre ? <>{actual ? 'Hora actual de la cita · ' : 'Libre · '}{f.consultorios.length} consultorio{f.consultorios.length === 1 ? '' : 's'}</>
                          : f.estado === 'ocupada' ? 'Ocupado: ya tiene una cita'
                            : f.estado === 'bloqueada' ? `No disponible · ${f.motivo}`
                              : 'Sin consultorio libre'}
                      </span>
                      {f.inicio === inicio && <CalendarCheck size={16} />}
                    </button>
                  )
                })}
              </div>
            )}
          </Campo>
        )}

        <div className="fila">
          <Campo label="Consultorio">
            <select className="input" value={consultorio} disabled={!slotSel} onChange={(e) => setConsultorio(e.target.value)}>
              {!slotSel && <option>Elige una hora</option>}
              {slotSel?.consultorios.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
            </select>
          </Campo>
          <Campo label="Nota administrativa (opcional)">
            <input className="input" value={nota} onChange={(e) => setNota(e.target.value)} placeholder="Ej.: prefiere que le escriban por WhatsApp" />
          </Campo>
        </div>
        <Problemas lista={problemas} />
      </Modal>
      {nuevoPaciente && (
        <PacienteModal onCerrar={() => setNuevoPaciente(false)}
          onGuardado={(p) => { setPaciente(p); setNuevoPaciente(false) }} />
      )}
    </>
  )
}

export function BuscarPaciente({ onElegir, onNuevo }) {
  const [q, setQ] = useState('')
  const [res, setRes] = useState([])
  useEffect(() => {
    if (q.trim().length < 2) return setRes([])
    const t = setTimeout(() => api('/pacientes', { params: { q, limite: 8 } }).then(setRes), 200)
    return () => clearTimeout(t)
  }, [q])
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', gap: 8 }}>
        <input className="input" autoFocus placeholder="Nombre, documento o celular…" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn" type="button" onClick={onNuevo}><UserPlus size={16} /> Registrar nuevo</button>
      </div>
      {res.length > 0 && (
        <div className="sugerencias">
          {res.map((p) => (
            <button key={p.id} type="button" onClick={() => onElegir(p)}>
              <span><b>{p.nombre}</b> <span className="tenue">{p.tipo_documento} {p.documento}</span></span>
              <span className="tenue">{p.telefono}</span>
            </button>
          ))}
        </div>
      )}
      {q.trim().length >= 2 && res.length === 0 && <span className="tenue">Sin resultados. ¿Es un paciente nuevo?</span>}
    </div>
  )
}
