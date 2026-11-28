/* ==================================================================
 * ZONA SUPERIOR DE LAS PÁGINAS DE CITAS: tarjetas de números (Kpi) y bloques desplegables
 * como "Pacientes en sala". Se desplaza junto con la página.
 * ================================================================== */
import { useEffect } from 'react'
import { ChevronDown } from 'lucide-react'

/**
 * Zona superior (Citas, Citas del día y Seguimiento): tarjetas de números + bloques desplegables.
 * Se desplaza con la página, igual que en Pacientes: al bajar, la página se mueve completa y solo
 * quedan fijos el título y el encabezado de la lista (antes se quedaba pegada arriba y, al mover
 * la página, parecía que solo se movían las listas).
 */
export function useCompacto() {
  return false
}

export function ZonaFija({ children }) {
  useEffect(() => { document.documentElement.style.setProperty('--alto-fijo', '0px') }, [])
  return <div className="zona-fija zona-libre">{children}</div>
}

export function Kpi({ titulo, valor, pie, icono, color, onClick, activo }) {
  return (
    <button className={`card kpi ${activo ? 'activo' : ''}`} onClick={onClick} title={pie}>
      <div className="top"><span className="kpi-t">{titulo}</span><span className="ico" style={{ background: color }}>{icono}</span></div>
      <b>{valor}</b>
      <small>{pie}</small>
    </button>
  )
}

/** Bloque desplegable de resumen (Pacientes en cita, Seguimiento de citas, Pacientes reagendados). */
export function BloqueResumen({ icono, colorIcono, titulo, descripcion, cantidad, abierto, onAlternar, vacio, children }) {
  return (
    <div className={`card bloque-res ${abierto ? 'abierto' : ''}`}>
      <button className="card-h bloque-res-h" onClick={onAlternar} aria-expanded={abierto}>
        <span className="ico-redondo" style={colorIcono}>{icono}</span>
        <div className="bloque-res-txt">
          <h3>{titulo}</h3>
          <p>{descripcion}</p>
        </div>
        <span className="der"><span className="chip neutro">{cantidad}</span><ChevronDown className="giro" size={18} /></span>
      </button>
      <div className="desplegable"><div className="desplegable-in bloque-res-lista">
        {cantidad === 0 ? <div className="tenue" style={{ padding: '4px 20px 16px' }}>{vacio}</div> : children}
      </div></div>
    </div>
  )
}
