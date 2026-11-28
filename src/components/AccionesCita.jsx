/* ==================================================================
 * ACCIONES DE UNA CITA (menú ⋮).
 * Llega a la cita, confirmar, no asiste, cancelar y reagendar. Cada acción solo se activa cuando tiene
 * sentido (por ejemplo, "No asiste" solo después de la hora de la cita).
 * ================================================================== */
import { useCallback, useEffect, useState } from 'react'
import { MoreVertical, DoorOpen, CheckCheck, UserX, XCircle, CalendarClock, CalendarCheck, Save } from 'lucide-react'
import { api } from '../api'
import { esEspecialista, useApp } from '../contexto'
import { Campo, Modal, Problemas, useClickFuera } from './ui'
import { aFecha, capital, fechaHora, fechaLarga, hora, isoMin } from '../util'
import MensajeWhatsApp from './MensajeWhatsApp'

const MOTIVOS = ['Viaje o trabajo', 'Enfermedad', 'Cruce con otra cita', 'Motivos económicos', 'Motivos personales', 'Otro']

/** Lógica de las 4 acciones de recepción sobre una cita. Devuelve [ejecutar, dialogos]. */
export function useAccionesCita(onCambio) {
  const { toast, refrescar, abrirCita, cat } = useApp()
  const [cancelar, setCancelar] = useState(null)
  const [reprogramar, setReprogramar] = useState(null)

  const ejecutar = async (cita, accion, motivo = '') => {
    try {
      const c = await api(`/citas/${cita.id}/accion`, { method: 'POST', body: { accion, motivo } })
      const msgs = {
        llega: `${cita.paciente.nombre} llegó a la cita. Se avisó a ${cita.especialista.nombre}.`,
        confirmar: `Asistencia confirmada para ${cita.paciente.nombre}.`,
        no_asiste: `${cita.paciente.nombre} quedó como "No asistió" y pasó a Seguimiento.`,
        cancelar: `Cita cancelada. Se creó un caso en Seguimiento.`,
      }
      toast(msgs[accion])
      refrescar()
      onCambio?.(c)
      return c
    } catch (e) {
      toast(e.problemas?.[0] || e.message, 'error')
    }
  }

  const pedir = (cita, accion) => {
    if (accion === 'cancelar') setCancelar(cita)
    else if (accion === 'editar') abrirCita({ cita })
    else if (accion === 'no_asiste') ejecutar(cita, accion).then((c) => c && !esEspecialista(cat) && setReprogramar(c))
    else ejecutar(cita, accion)
  }

  const dialogos = (
    <>
      {cancelar && (
        <DialogoCancelar cita={cancelar} onCerrar={() => setCancelar(null)}
          onReagendar={() => { const c = cancelar; setCancelar(null); abrirCita({ cita: c }) }}
          onConfirmar={async (motivo) => {
            const c = await ejecutar(cancelar, 'cancelar', motivo)
            setCancelar(null)
            if (c && !esEspecialista(cat)) setReprogramar(c)
          }} />
      )}
      {reprogramar && <GestionCancelacion c={reprogramar} onCerrar={() => setReprogramar(null)} />}
    </>
  )
  return [pedir, dialogos]
}

function DialogoCancelar({ cita, onCerrar, onConfirmar, onReagendar }) {
  const [motivo, setMotivo] = useState(MOTIVOS[0])
  const [detalle, setDetalle] = useState('')
  return (
    <Modal titulo="Cancelar cita" subtitulo={`${cita.paciente.nombre} · ${fechaHora(cita.inicio)} · ${cita.especialista.nombre}`}
      onCerrar={onCerrar}
      pie={<>
        <button className="btn" onClick={onCerrar}>Volver</button>
        <button className="btn" onClick={onReagendar} title="Si solo quiere otra fecha, se mueve la cita y no se abre seguimiento">
          <CalendarClock size={16} /> Mejor reagendar
        </button>
        <button className="btn peligro lleno" onClick={() => onConfirmar(detalle ? `${motivo}: ${detalle}` : motivo)}>Cancelar cita</button>
      </>}>
      <Campo label="Motivo de la cancelación">
        <select className="input" value={motivo} onChange={(e) => setMotivo(e.target.value)}>
          {MOTIVOS.map((m) => <option key={m}>{m}</option>)}
        </select>
      </Campo>
      <Campo label="Detalle (opcional, sin información clínica)">
        <input className="input" value={detalle} onChange={(e) => setDetalle(e.target.value)} placeholder="Ej.: viaja hasta el 15 de diciembre" />
      </Campo>
      <div className="aviso">¿Solo quiere otra fecha? Usa <b>Mejor reagendar</b>: la cita se mueve y no se abre seguimiento. Si cancelas, el espacio queda libre y el paciente pasa a Seguimiento.</div>
    </Modal>
  )
}

/** Qué acciones permite la cita en este momento (las mismas reglas que valida el backend). */
export function accionesPosibles(cita, ahoraIso) {
  const abierta = ['por_confirmar', 'confirmada'].includes(cita.estado)
  const ahora = aFecha(ahoraIso)
  const ini = aFecha(cita.inicio)
  const mismoDia = cita.inicio.slice(0, 10) === ahoraIso.slice(0, 10)
  return {
    llega: abierta && mismoDia,
    confirmar: cita.estado === 'por_confirmar' && ini > ahora,
    no_asiste: abierta && ini <= ahora,
    cancelar: abierta && ini > ahora,
    editar: abierta && ini > ahora,
  }
}

export function MenuAcciones({ cita, pedir }) {
  const { cat } = useApp()
  const [abierto, setAbierto] = useState(false)
  const ref = useClickFuera(useCallback(() => setAbierto(false), []))
  const p = accionesPosibles(cita, isoMin(new Date()))
  const hacer = (a) => { setAbierto(false); pedir(cita, a) }
  return (
    <div className="menu-wrap" ref={ref} onClick={(e) => e.stopPropagation()}>
      <button className="icon-btn" onClick={() => setAbierto(!abierto)} title="Acciones"><MoreVertical size={18} /></button>
      {abierto && (
        <div className="menu">
          <button disabled={!p.llega} onClick={() => hacer('llega')}><DoorOpen size={16} /> Llega a la cita</button>
          <button disabled={!p.confirmar} onClick={() => hacer('confirmar')}><CheckCheck size={16} /> Confirmar</button>
          <button disabled={!p.no_asiste} onClick={() => hacer('no_asiste')}><UserX size={16} /> No asiste</button>
          <button disabled={!p.cancelar} className="rojo" onClick={() => hacer('cancelar')}><XCircle size={16} /> Cancelar</button>
          <button disabled={!p.editar} onClick={() => hacer('editar')}><CalendarClock size={16} /> Reagendar</button>
        </div>
      )}
    </div>
  )
}

export function ErrorLista({ error }) {
  return error ? <Problemas lista={error.problemas || [error.message]} /> : null
}

const ESTADOS_GESTION = ['Contactado', 'Sin respuesta', 'Quiere reagendar', 'No desea continuar', 'Resuelto']

/**
 * Después de cancelar o marcar "No asiste": una sola pantalla para cerrar bien el caso.
 * 1) Reagendar ya (dos horarios sugeridos en un toque, u otros horarios)
 * 2) Mensaje por WhatsApp   3) Registrar gestión (estado obligatorio + nota)
 */
function GestionCancelacion({ c, onCerrar }) {
  const { toast, refrescar, abrirCita, cat } = useApp()
  const [opciones, setOpciones] = useState(null)
  const [estado, setEstado] = useState('')
  const [canal, setCanal] = useState('WhatsApp')
  const [nota, setNota] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const sid = c.seguimiento_id
  const esInasistencia = c.estado === 'no_asistio'

  useEffect(() => {
    if (sid) api(`/seguimientos/${sid}/mensajes`).then((m) => setOpciones(m.opciones))
  }, [sid])

  const reagendarEn = async (inicio) => {
    setOcupado(true)
    try {
      await api(`/seguimientos/${sid}/reagendar-rapido`, { method: 'POST', body: { inicio } })
      toast(`${c.paciente.nombre} quedó reagendado: ${fechaHora(inicio)}.`)
      refrescar(); onCerrar()
    } catch (e) {
      toast(e.problemas?.[0] || e.message, 'error')
      api(`/seguimientos/${sid}/mensajes`).then((m) => setOpciones(m.opciones))
    } finally { setOcupado(false) }
  }
  const otrosHorarios = () => {
    onCerrar()
    abrirCita({ seguimiento: sid, inicial: { paciente: c.paciente, especialista_id: c.especialista.id, tipo: c.tipo } })
  }
  const guardar = async () => {
    await api(`/seguimientos/${sid}/gestion`, { method: 'POST', body: { estado, canal, nota } })
    toast(`Gestión guardada: ${estado}. El caso sigue en Seguimiento.`)
    refrescar(); onCerrar()
  }

  return (
    <Modal ancho clase="modal-gestion" titulo={esInasistencia ? 'Gestión de la inasistencia' : 'Gestión de la cancelación'}
      subtitulo={`${c.paciente.nombre} · cita del ${fechaHora(c.inicio)} · ${c.especialista.nombre} · ${cat.sede.nombre}`}
      onCerrar={onCerrar}
      pie={<button className="btn" onClick={onCerrar}>Cerrar (queda en Seguimiento)</button>}>
      <section className="seccion">
        <h4 className="seccion-t">1 · Reagendar ya</h4>
        <p className="muted" style={{ margin: 0 }}>Si el paciente está al teléfono o en recepción, elige uno de los horarios libres de {c.especialista.nombre}:</p>
        <div className="reag-opciones">
          {opciones === null && <span className="tenue">Buscando horarios libres…</span>}
          {opciones?.length === 0 && <span className="tenue">No hay horarios libres en las próximas semanas.</span>}
          {opciones?.map((o) => (
            <button key={o} className="btn reag-btn" disabled={ocupado} onClick={() => reagendarEn(o)}>
              <CalendarCheck size={16} /> {capital(fechaLarga(o))} · {hora(o)}
            </button>
          ))}
          <button className="btn fantasma" onClick={otrosHorarios}><CalendarClock size={16} /> Ver otros horarios</button>
        </div>
      </section>
      <section className="seccion">
        <h4 className="seccion-t">2 · Mensaje por WhatsApp</h4>
        {sid && <MensajeWhatsApp seguimientoId={sid} />}
      </section>
      <section className="seccion">
        <h4 className="seccion-t">3 · Registrar gestión</h4>
        <div className="fila">
          <Campo label="Estado de la gestión (obligatorio)">
            <select className="input" value={estado} onChange={(e) => setEstado(e.target.value)}>
              <option value="">Elige cómo quedó…</option>
              {ESTADOS_GESTION.map((e) => <option key={e}>{e}</option>)}
            </select>
          </Campo>
          <Campo label="Canal">
            <select className="input" value={canal} onChange={(e) => setCanal(e.target.value)}>
              {['WhatsApp', 'Llamada', 'Presencial'].map((x) => <option key={x}>{x}</option>)}
            </select>
          </Campo>
        </div>
        <Campo label="Nota (sin información clínica)">
          <input className="input" value={nota} onChange={(e) => setNota(e.target.value)} placeholder="Ej.: dice que llama la otra semana para elegir horario" />
        </Campo>
        <button className="btn primario" style={{ alignSelf: 'flex-start' }} disabled={!estado} onClick={guardar}><Save size={16} /> Guardar gestión</button>
      </section>
    </Modal>
  )
}
