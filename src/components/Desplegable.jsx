/* ==================================================================
 * FILAS QUE SE DESPLIEGAN.
 * Al tocar un paciente en una lista, su información se abre debajo y los demás se atenúan.
 * La fila abierta se queda pegada arriba mientras se lee su información.
 * ================================================================== */
import { useEffect, useRef, useState } from 'react'
import { ChevronDown } from 'lucide-react'

/**
 * Sistema de filas desplegables (Citas, Inicio, Pacientes, Seguimiento, Comunicación).
 * Al abrir una fila, el contenido se desenrolla debajo y las demás filas se atenúan.
 * El contenido se queda montado después de abrirlo para que al cerrar se enrolle con animación.
 */
export function useDesplegable() {
  const [abierta, setAbierta] = useState(null)
  const [vistas, setVistas] = useState(() => new Set())
  const alternar = (id) => {
    setVistas((v) => new Set(v).add(id))
    setAbierta((a) => (a === id ? null : id))
  }
  const abrir = (id) => { setVistas((v) => new Set(v).add(id)); setAbierta(id) }
  return { abierta, alternar, abrir, cerrar: () => setAbierta(null), montada: (id) => vistas.has(id) }
}

export function ListaDesplegable({ d, className = '', children }) {
  return <div className={`lista-desp ${d.abierta ? 'hay-abierto' : ''} ${className}`}>{children}</div>
}

/** Borde inferior de lo que está fijo arriba (barra superior, título, zona fija y encabezado de la lista). */
function topeFijo(el) {
  const cab = el.closest('.agenda-card')?.querySelector('.agenda-cab')
  const titulo = document.querySelector('.titulo-fijo')?.getBoundingClientRect().bottom || 72
  const b = cab ? cab.getBoundingClientRect().bottom : titulo
  return Math.max(60, b)
}

/**
 * fila: contenido de la línea; al tocarla (o la flecha) se despliega `children`.
 * Al abrir:
 * - la información se muestra completa (sin recuadro con scroll propio)
 * - la fila (hora, nombre, estado, ⌄ y ⋮) se queda fija arriba mientras se recorre la información
 * - al llegar al final, el scroll hace una pausa antes de pasar a los otros pacientes
 */
export function ItemDesplegable({ d, id, fila, children, acciones, className = '' }) {
  const abierto = d.abierta === id
  const ref = useRef(null)
  const filaRef = useRef(null)
  const panelRef = useRef(null)

  useEffect(() => {
    if (!abierto) return
    const f = filaRef.current
    if (!f) return
    // alto del encabezado de la lista: la fila abierta se pega justo debajo
    const cab = f.closest('.agenda-card')?.querySelector('.agenda-cab')
    const ro = cab ? new ResizeObserver(() => document.documentElement.style.setProperty('--alto-cab', `${cab.offsetHeight}px`)) : null
    if (cab) { ro.observe(cab); document.documentElement.style.setProperty('--alto-cab', `${cab.offsetHeight}px`) }
    const ubicar = () => {
      const dy = f.getBoundingClientRect().top - topeFijo(f)
      if (Math.abs(dy) > 2) window.scrollBy({ top: dy })
    }
    const t1 = setTimeout(ubicar, 60)
    const t2 = setTimeout(ubicar, 420)

    // pausa al final de la información desplegada
    let pausa = 0
    const alFinal = (delta) => {
      const p = panelRef.current
      if (!p || delta <= 0) return false
      const fondo = p.getBoundingClientRect().bottom
      const vh = window.innerHeight
      if (Date.now() < pausa) return true // durante la pausa no avanza
      if (fondo > vh + 2 && fondo - delta < vh - 2) { // este paso pasaría el final: se detiene justo ahí
        window.scrollBy({ top: fondo - vh })
        pausa = Date.now() + 700
        return true
      }
      return false
    }
    const onWheel = (e) => { if (alFinal(e.deltaY)) e.preventDefault() }
    let ty = null
    const onTouchStart = (e) => { ty = e.touches[0].clientY }
    const onTouchMove = (e) => {
      if (ty === null) return
      const y = e.touches[0].clientY
      if (alFinal(ty - y)) e.preventDefault()
      ty = y
    }
    window.addEventListener('wheel', onWheel, { passive: false })
    window.addEventListener('touchstart', onTouchStart, { passive: true })
    window.addEventListener('touchmove', onTouchMove, { passive: false })
    return () => {
      clearTimeout(t1); clearTimeout(t2); ro?.disconnect()
      window.removeEventListener('wheel', onWheel)
      window.removeEventListener('touchstart', onTouchStart)
      window.removeEventListener('touchmove', onTouchMove)
    }
  }, [abierto])

  return (
    <div ref={ref} className={`al-item ${abierto ? 'abierto' : ''}`}>
      <div ref={filaRef} className={`fila-desp ${className}`} role="button" tabIndex={0} aria-expanded={abierto}
        onClick={() => d.alternar(id)} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), d.alternar(id))}>
        {fila}
        <span className="al-acc" onClick={(e) => e.stopPropagation()}>
          <button className={`icon-btn al-toggle ${abierto ? 'on' : ''}`} aria-label={abierto ? 'Ocultar información del paciente' : 'Ver información del paciente'}
            onClick={() => d.alternar(id)}>
            <ChevronDown size={18} />
          </button>
          {acciones}
        </span>
      </div>
      <div className="desplegable" aria-hidden={!abierto}>
        <div className="desplegable-in">
          <div className="panel-scroll" ref={panelRef}>
            {d.montada(id) && children}
          </div>
        </div>
      </div>
    </div>
  )
}

export const Idioma = ({ idioma }) => (idioma === 'en'
  ? <span className="chip idioma-en" title="Paciente en inglés: sus mensajes salen en inglés">EN</span>
  : null)
