/* ==================================================================
 * VISTA PREVIA DE UN MENSAJE DE WHATSAPP con botón para abrirlo en WhatsApp ya escrito.
 * ================================================================== */
import { useEffect, useState } from 'react'
import { MessageCircle } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../contexto'
import { fechaHora, linkWhatsApp } from '../util'
import { ChipIdioma } from './LineaTiempo'

/**
 * Redactor del mensaje de seguimiento (banco bilingüe del archivo 16, versión legible).
 * 1) botones de categoría (motivos)  2) desplegable con los mensajes de esa categoría  3) texto editable.
 * Al abrir WhatsApp queda registrada la gestión "Contactado" con el código del mensaje.
 */
export default function MensajeWhatsApp({ seguimientoId, onEnviado }) {
  const { toast, refrescar } = useApp()
  const [m, setM] = useState(null)
  const [categoria, setCategoria] = useState(null)
  const [codigo, setCodigo] = useState(null)
  const [texto, setTexto] = useState('')

  useEffect(() => {
    api(`/seguimientos/${seguimientoId}/mensajes`).then((r) => {
      setM(r)
      const cat = r.categorias.find((c) => c.motivo === r.motivo) || r.categorias[0]
      const msj = cat.mensajes.find((x) => x.codigo === r.sugerido) || cat.mensajes[0]
      setCategoria(cat.motivo); setCodigo(msj.codigo); setTexto(msj.texto)
    })
  }, [seguimientoId])

  if (!m) return <div className="tenue">Preparando mensajes…</div>
  const cat = m.categorias.find((c) => c.motivo === categoria)
  const elegirCategoria = (motivo) => {
    const c = m.categorias.find((x) => x.motivo === motivo)
    setCategoria(motivo); setCodigo(c.mensajes[0].codigo); setTexto(c.mensajes[0].texto)
  }
  const elegirMensaje = (cod) => {
    const x = cat.mensajes.find((y) => y.codigo === cod)
    setCodigo(cod); setTexto(x.texto)
  }
  const enviar = async () => {
    window.open(linkWhatsApp(m.telefono, texto), '_blank')
    await api(`/seguimientos/${seguimientoId}/gestion`, {
      method: 'POST', body: { estado: 'Contactado', canal: 'WhatsApp', nota: `Mensaje ${codigo} enviado por WhatsApp`, mensaje: codigo },
    })
    toast('Se abrió WhatsApp con el mensaje listo y quedó registrada la gestión.')
    refrescar()
    onEnviado?.()
  }
  return (
    <div className="wa-msj">
      <div className="cat-botones">
        {m.categorias.map((c) => (
          <button key={c.motivo} className={`chip-filtro ${c.motivo === categoria ? 'on' : ''} ${c.motivo === m.motivo ? 'propio' : ''}`}
            onClick={() => elegirCategoria(c.motivo)} title={c.motivo === m.motivo ? 'Motivo de este caso' : ''}>
            {c.motivo}
          </button>
        ))}
      </div>
      <div className="wa-msj-h">
        <select className="input" value={codigo || ''} onChange={(e) => elegirMensaje(e.target.value)} style={{ flex: 1, minWidth: 220 }}>
          {cat.mensajes.map((x) => <option key={x.codigo} value={x.codigo}>{x.nombre}{x.codigo === m.sugerido ? ' (sugerido)' : ''}</option>)}
        </select>
        <ChipIdioma idioma={m.idioma} />
      </div>
      {m.opciones.length > 0 && (
        <div className="tenue">Horarios sugeridos (próximos libres del mismo especialista): <b>{m.opciones.map(fechaHora).join(' · ')}</b></div>
      )}
      <textarea className="input wa-texto" value={texto} onChange={(e) => setTexto(e.target.value)} rows={8} />
      <button className="btn whatsapp" onClick={enviar}><MessageCircle size={16} /> Abrir WhatsApp con este mensaje</button>
    </div>
  )
}
