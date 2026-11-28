/* ==================================================================
 * PIEZAS BÁSICAS REUTILIZABLES.
 * Modal (ventana), avisos (toasts), título de cada página, chips de estado, lista de problemas y
 * useCargar (pide datos al backend y los guarda; mientras llegan, la página muestra "Cargando…").
 * ================================================================== */
import { useEffect, useRef, useState } from 'react'
import { CheckCircle2, AlertCircle, X } from 'lucide-react'
import { ESTADOS } from '../util'

export function Toasts({ items }) {
  return (
    <div className="toasts">
      {items.map((t) => (
        <div key={t.id} className={`toast ${t.tipo === 'error' ? 'error' : ''}`}>
          {t.tipo === 'error' ? <AlertCircle size={18} /> : <CheckCircle2 size={18} />} {t.texto}
        </div>
      ))}
    </div>
  )
}

export function Modal({ titulo, subtitulo, onCerrar, children, pie, ancho, clase = '' }) {
  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && onCerrar()
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [onCerrar])
  return (
    <div className="velo" onMouseDown={(e) => e.target === e.currentTarget && onCerrar()}>
      <div className={`modal ${ancho ? 'ancho' : ''} ${clase}`}>
        <div className="modal-h">
          <div style={{ flex: 1 }}>
            <h2>{titulo}</h2>
            {subtitulo && <p>{subtitulo}</p>}
          </div>
          <button className="icon-btn" onClick={onCerrar}><X size={18} /></button>
        </div>
        <div className="modal-b">{children}</div>
        {pie && <div className="modal-f">{pie}</div>}
      </div>
    </div>
  )
}

export function Drawer({ titulo, subtitulo, onCerrar, children, pie }) {
  return (
    <>
      <div className="drawer-velo" onClick={onCerrar} />
      <div className="drawer">
        <div className="modal-h" style={{ paddingBottom: 14, borderBottom: '1px solid var(--borde)' }}>
          <div style={{ flex: 1 }}>
            <h2>{titulo}</h2>
            {subtitulo && <p>{subtitulo}</p>}
          </div>
          <button className="icon-btn" onClick={onCerrar}><X size={18} /></button>
        </div>
        <div className="cuerpo">{children}</div>
        {pie && <div className="modal-f">{pie}</div>}
      </div>
    </>
  )
}

/** Título de cada página (fijo arriba) con su descripción debajo. */
export function TituloPagina({ titulo, descripcion, children, antes }) {
  return (
    <div className="titulo titulo-fijo">
      {antes && <div className="titulo-antes">{antes}</div>}
      <div className="titulo-txt">
        <h1>{titulo}</h1>
        {descripcion && <span className="titulo-sub">{descripcion}</span>}
      </div>
      {children && <div className="acciones">{children}</div>}
    </div>
  )
}

export const ChipEstado = ({ estado }) => <span className={`chip ${estado}`}>{ESTADOS[estado] || estado}</span>

const CLASE_SEG = {
  'Por contactar': 'alta', 'Contactado': 'lila', 'Sin respuesta': 'media', 'Quiere reagendar': 'ok',
  'Reagendado': 'ok', 'No desea continuar': 'neutro', 'Resuelto': 'neutro',
}
export const ChipSeg = ({ estado }) => <span className={`chip ${CLASE_SEG[estado] || 'neutro'}`}>{estado}</span>

export function Problemas({ lista }) {
  if (!lista?.length) return null
  return (
    <div className="problemas">
      <b>No se puede guardar:</b>
      <ul>{lista.map((p) => <li key={p}>{p}</li>)}</ul>
    </div>
  )
}

export function useClickFuera(cb) {
  const ref = useRef(null)
  useEffect(() => {
    const h = (e) => ref.current && !ref.current.contains(e.target) && cb()
    document.addEventListener('mousedown', h)
    return () => document.removeEventListener('mousedown', h)
  }, [cb])
  return ref
}

export function Campo({ label, children }) {
  return <div className="campo"><label>{label}</label>{children}</div>
}

export function useCargar(fn, deps) {
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    let vivo = true
    fn().then((d) => vivo && setDatos(d)).catch((e) => vivo && setError(e))
    return () => { vivo = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return [datos, setDatos, error]
}
