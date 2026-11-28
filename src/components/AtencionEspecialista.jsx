/* ==================================================================
 * ATENCIÓN DEL ESPECIALISTA (recepción nunca la ve).
 * Se abre con "Comenzar cita" cuando el paciente está en sala: enlace de la historia clínica,
 * procedimiento realizado y comentario obligatorio, y "Guardar y terminar cita".
 * ================================================================== */
import { useEffect, useState } from 'react'
import { CheckCircle2, ExternalLink, Lock, Pencil, Play, Save, Stethoscope } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../contexto'
import { ChipEstado, Modal } from './ui'
import { capital, fechaLarga, hora } from '../util'

/** Datos de la atención del especialista para la ficha: su cita de hoy, procedimientos y enlace de historia clínica. */
export function useAtencion(pacienteId, activo) {
  const { version } = useApp()
  const [a, setA] = useState(null)
  const [n, setN] = useState(0)
  useEffect(() => { if (activo) api(`/pacientes/${pacienteId}/atencion`).then(setA).catch(() => setA(null)) }, [pacienteId, activo, version, n])
  return [a, () => setN((x) => x + 1)]
}

/** Botón "Comenzar cita": solo se activa con el paciente en sala (recepción marcó que llegó). */
export function BotonComenzar({ a, onComenzar }) {
  const cita = a?.cita
  const enSala = cita?.estado === 'en_sala'
  const ayuda = !cita ? 'No tienes cita con este paciente hoy'
    : cita.estado === 'atendida' ? 'Esta cita ya terminó'
      : !enSala ? 'Se activa cuando recepción marca que el paciente llegó' : ''
  return (
    <button className="btn primario grande" disabled={!enSala} onClick={onComenzar} title={ayuda}>
      <Play size={17} /> Comenzar cita
    </button>
  )
}

/**
 * Atención del especialista (recepción nunca la ve). Se abre con "Comenzar cita":
 * datos de la cita · enlace a la historia clínica (opcional) · procedimiento y comentario · Guardar y terminar cita.
 */
export default function AtencionEspecialista({ paciente, a, recargar, onTerminada }) {
  const { toast, refrescar } = useApp()
  const cita = a.cita
  const [conUrl, setConUrl] = useState(!!a.historia_url)
  const [url, setUrl] = useState(a.historia_url || '')
  const [editandoUrl, setEditandoUrl] = useState(!a.historia_url)
  const [quitarUrl, setQuitarUrl] = useState(false)
  const [proc, setProc] = useState(cita?.procedimiento || a.procedimiento_sugerido || '')
  const [comentario, setComentario] = useState('')
  const [confirmar, setConfirmar] = useState(false)
  const [error, setError] = useState(null)

  const guardarUrl = async () => {
    try {
      await api(`/pacientes/${paciente.id}/historia-medica`, { method: 'PUT', body: { url } })
      setEditandoUrl(false); toast('Enlace de la historia clínica guardado.'); recargar()
    } catch (e) { toast(e.problemas[0], 'error') }
  }
  const alternarUrl = (on) => {
    if (on) { setConUrl(true); return }
    if (a.historia_url) setQuitarUrl(true) // ya guardada: confirmar antes de borrarla
    else { setConUrl(false); setUrl('') }
  }
  const borrarUrl = async () => {
    await api(`/pacientes/${paciente.id}/historia-medica`, { method: 'DELETE' })
    setQuitarUrl(false); setConUrl(false); setUrl(''); setEditandoUrl(true); toast('Enlace de la historia clínica eliminado.'); recargar()
  }
  const terminar = async () => {
    setError(null)
    try {
      await api(`/citas/${cita.id}/terminar`, { method: 'POST', body: { comentario, procedimiento: proc } })
      setConfirmar(false); toast('Cita terminada. El paciente quedó como atendido.'); refrescar(); onTerminada?.()
    } catch (e) { setConfirmar(false); setError(e.problemas[0]) }
  }

  return (
    <div className="card atencion">
      <div className="atencion-h">
        <Stethoscope size={18} />
        <h3>Atención del especialista</h3>
        <span className="candado" style={{ marginLeft: 'auto' }}><Lock size={12} /> Recepción no ve esta sección</span>
      </div>

      <div className="atencion-cita">
        <div>
          <b>{capital(fechaLarga(cita.inicio))} · {hora(cita.inicio)} – {hora(cita.fin)}</b>
          <div className="tenue">{cita.tipo} · {cita.consultorio} · {cita.especialista?.nombre}</div>
        </div>
        <ChipEstado estado={cita.estado} />
      </div>

      <div className="atencion-url">
        <label className="interruptor">
          <input type="checkbox" checked={conUrl} onChange={(e) => alternarUrl(e.target.checked)} />
          <span className="int-pista"><i /></span>
          ¿Desea agregar la URL de la historia clínica?
        </label>
        {conUrl && (editandoUrl ? (
          <div className="lt-comentar">
            <input className="input" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://…" autoFocus />
            <button className="btn primario" disabled={url.trim().length < 9} onClick={guardarUrl}><Save size={15} /> Guardar</button>
            {a.historia_url && <button className="btn" onClick={() => { setEditandoUrl(false); setUrl(a.historia_url) }}>Cancelar</button>}
          </div>
        ) : (
          <div className="atencion-url-ok">
            <a href={a.historia_url} target="_blank" rel="noopener noreferrer" className="url-link"><ExternalLink size={14} /> {a.historia_url}</a>
            <button className="btn chico" onClick={() => setEditandoUrl(true)}><Pencil size={14} /> Modificar</button>
          </div>
        ))}
      </div>

      <hr className="separador" />

      <div className="seccion">
        <h4 className="seccion-t">Procedimiento de la cita</h4>
        <div className="campo">
          <label>Tratamiento realizado</label>
          <select className="input" value={proc} onChange={(e) => setProc(e.target.value)}>
            <option value="">Elige el tratamiento…</option>
            {a.servicios.map((s) => <option key={s}>{s}</option>)}
          </select>
        </div>
        <div className="campo">
          <label>Comentario del especialista (obligatorio)</label>
          <textarea className="input atencion-texto" rows={7} value={comentario} onChange={(e) => setComentario(e.target.value)}
            placeholder="Qué se hizo hoy, cómo respondió el paciente y qué queda para la próxima cita." />
        </div>
        {error && <div className="problemas">{error}</div>}
        <div className="atencion-fin">
          <span className="tenue">Al terminar, el comentario queda en las notas del especialista.</span>
          <button className="btn primario grande" disabled={comentario.trim().length < 3 || !proc} onClick={() => setConfirmar(true)}>
            <CheckCircle2 size={17} /> Guardar y terminar cita
          </button>
        </div>
      </div>

      {confirmar && (
        <Modal titulo="¿Terminar la cita?" subtitulo={`${paciente.nombre} · ${hora(cita.inicio)} – ${hora(cita.fin)}`} onCerrar={() => setConfirmar(false)}
          pie={<><button className="btn" onClick={() => setConfirmar(false)}>Volver</button>
            <button className="btn primario" onClick={terminar}><CheckCircle2 size={16} /> Sí, guardar y terminar</button></>}>
          <p style={{ marginTop: 0 }}>Se guarda el procedimiento <b>{proc}</b> con tu comentario y el paciente queda como <b>atendido</b>. Después no se puede cambiar.</p>
        </Modal>
      )}
      {quitarUrl && (
        <Modal titulo="¿Eliminar el enlace de la historia clínica?" onCerrar={() => setQuitarUrl(false)}
          pie={<><button className="btn" onClick={() => setQuitarUrl(false)}>No, conservarlo</button>
            <button className="btn peligro" onClick={borrarUrl}>Sí, eliminar</button></>}>
          <p style={{ marginTop: 0 }}>El enlace guardado se eliminará <b>definitivamente</b> de la ficha de {paciente.nombre}.</p>
        </Modal>
      )}
    </div>
  )
}
