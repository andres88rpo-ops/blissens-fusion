/* ==================================================================
 * FORMULARIO PARA REGISTRAR O EDITAR UN PACIENTE.
 * ================================================================== */
import { useState } from 'react'
import { Lock } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../contexto'
import { Campo, Modal, Problemas } from './ui'

const VACIO = {
  nombre: '', tipo_documento: 'CC', documento: '', telefono: '+57 ', correo: '',
  fecha_nacimiento: '', contacto_emergencia: '', autoriza_whatsapp: true, idioma: 'es',
}

/** Crear o editar un paciente. Nunca se elimina. */
export default function PacienteModal({ paciente, onCerrar, onGuardado }) {
  const { toast } = useApp()
  const [f, setF] = useState(paciente ? { ...VACIO, ...paciente } : VACIO)
  const [problemas, setProblemas] = useState([])
  const [guardando, setGuardando] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  const guardar = async () => {
    setGuardando(true)
    try {
      const body = { ...f }
      delete body.id; delete body.notas_admin; delete body.creado; delete body.creado_por; delete body.activo
      delete body.proxima_cita; delete body.ultima_cita; delete body.plan
      const p = paciente
        ? await api(`/pacientes/${paciente.id}`, { method: 'PUT', body })
        : await api('/pacientes', { method: 'POST', body })
      toast(paciente ? 'Datos del paciente actualizados.' : `${p.nombre} quedó registrado.`)
      onGuardado(p)
    } catch (e) {
      setProblemas(e.problemas)
    } finally {
      setGuardando(false)
    }
  }

  return (
    <Modal titulo={paciente ? 'Editar paciente' : 'Registrar paciente'}
      subtitulo="Solo datos administrativos y de contacto."
      onCerrar={onCerrar}
      pie={<>
        <button className="btn" onClick={onCerrar}>Cancelar</button>
        <button className="btn primario" disabled={guardando} onClick={guardar}>{paciente ? 'Guardar cambios' : 'Registrar paciente'}</button>
      </>}>
      <Campo label="Nombre completo">
        <input className="input" value={f.nombre} onChange={set('nombre')} autoFocus />
      </Campo>
      <div className="fila tres">
        <Campo label="Tipo de documento">
          <select className="input" value={f.tipo_documento} onChange={set('tipo_documento')}>
            {['CC', 'TI', 'CE', 'PA', 'RC'].map((t) => <option key={t}>{t}</option>)}
          </select>
        </Campo>
        <Campo label="Número de documento">
          <input className="input" value={f.documento} onChange={set('documento')} />
        </Campo>
        <Campo label="Fecha de nacimiento">
          <input className="input" type="date" value={f.fecha_nacimiento} onChange={set('fecha_nacimiento')} />
        </Campo>
      </div>
      <div className="fila">
        <Campo label="Celular / WhatsApp">
          <input className="input" value={f.telefono} onChange={set('telefono')} />
        </Campo>
        <Campo label="Correo electrónico">
          <input className="input" type="email" value={f.correo} onChange={set('correo')} />
        </Campo>
      </div>
      <Campo label="Idioma de los mensajes">
        <select className="input" value={f.idioma} onChange={set('idioma')}>
          <option value="es">Español</option>
          <option value="en">Inglés</option>
        </select>
      </Campo>
      <Campo label="Contacto de emergencia (opcional)">
        <input className="input" value={f.contacto_emergencia} onChange={set('contacto_emergencia')} placeholder="Nombre y teléfono" />
      </Campo>
      <label style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
        <input type="checkbox" checked={f.autoriza_whatsapp} onChange={set('autoriza_whatsapp')} />
        Autoriza recibir recordatorios por WhatsApp
      </label>
      <div className="candado"><Lock size={13} /> La información clínica no se registra ni se ve desde recepción.</div>
      <Problemas lista={problemas} />
    </Modal>
  )
}
