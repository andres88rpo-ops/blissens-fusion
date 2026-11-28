/* ==================================================================
 * MENÚ DE FILTROS COMPACTO (el botón con el ícono de embudo), usado en celular o al bajar la página.
 * ================================================================== */
import { useCallback, useState } from 'react'
import { Check, ListFilter } from 'lucide-react'
import { useClickFuera } from './ui'

/**
 * Filtro compacto para celular: un botón con ícono que despliega las opciones.
 * Evita que una fila de fichas se mueva con el scroll. En web se siguen usando las fichas.
 * opciones: [[valor, etiqueta, cantidad?], ...]
 */
export default function FiltroMenu({ opciones, valor, onCambiar }) {
  const [abierto, setAbierto] = useState(false)
  const ref = useClickFuera(useCallback(() => setAbierto(false), []))
  const actual = opciones.find(([v]) => v === valor) || opciones[0]
  return (
    <div className="menu-wrap filtro-menu" ref={ref}>
      <button className={`btn chico filtro-btn ${valor !== opciones[0][0] ? 'activo' : ''}`} onClick={() => setAbierto(!abierto)}
        aria-label={`Filtrar: ${actual[1]}`}>
        <ListFilter size={15} /> <span className="filtro-txt">{actual[1]}</span>
      </button>
      {abierto && (
        <div className="menu">
          {opciones.map(([v, l, n]) => (
            <button key={v} onClick={() => { setAbierto(false); onCambiar(v) }} className={v === valor ? 'sel' : ''}>
              <span style={{ width: 16 }}>{v === valor && <Check size={15} />}</span>
              <span style={{ flex: 1 }}>{l}</span>
              {n !== undefined && <span className="tenue">{n}</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
