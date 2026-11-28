/* ==================================================================
 * PIEZAS QUE SE ABREN CON LA FLECHA (Oficina y Rendimiento) y el FILTRO DE ADMINISTRACIÓN
 * (sedes, "Mis citas" y especialistas por sede). La selección se recuerda mientras dure la sesión.
 * ================================================================== */
import { useState } from 'react'
import { Building2, ChevronDown } from 'lucide-react'

/**
 * Bloque con título que se abre y se cierra con la flecha (flecha abajo muestra, arriba oculta).
 * `acciones` va al lado del título (p. ej. "+ Crear sede") y no abre el bloque al tocarlo.
 */
export function BloqueAbrible({ icono, titulo, descripcion, cantidad, acciones, inicial = false, children, className = '' }) {
  const [abierto, setAbierto] = useState(inicial)
  return (
    <div className={`card bloque-ab ${abierto ? 'abierto' : ''} ${className}`}>
      <div className="bloque-ab-h" role="button" tabIndex={0} aria-expanded={abierto}
        onClick={() => setAbierto(!abierto)} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), setAbierto(!abierto))}>
        {icono && <span className="ico-redondo">{icono}</span>}
        <div className="bloque-ab-txt">
          <h3>{titulo}{cantidad !== undefined && <span className="chip neutro">{cantidad}</span>}</h3>
          {descripcion && <p>{descripcion}</p>}
        </div>
        <span className="bloque-ab-acc" onClick={(e) => e.stopPropagation()}>{acciones}</span>
        <button className="icon-btn al-toggle" aria-label={abierto ? 'Ocultar' : 'Mostrar'} onClick={(e) => { e.stopPropagation(); setAbierto(!abierto) }}>
          <ChevronDown size={18} />
        </button>
      </div>
      <div className="desplegable"><div className="desplegable-in bloque-ab-in">{children}</div></div>
    </div>
  )
}

/** Lista de filas que se abren de a una con la flecha (mismo comportamiento que la lista de pacientes). */
export function useAbierta() {
  const [abierta, setAbierta] = useState(null)
  return { abierta, alternar: (id) => setAbierta((a) => (a === id ? null : id)) }
}

export function FilaAbrible({ a, id, cabeza, children, className = '' }) {
  const abierto = a.abierta === id
  return (
    <div className={`fa-item ${abierto ? 'abierto' : ''} ${a.abierta && !abierto ? 'atenuada' : ''}`}>
      <div className={`fa-fila ${className}`} role="button" tabIndex={0} aria-expanded={abierto}
        onClick={() => a.alternar(id)} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), a.alternar(id))}>
        {cabeza}
        <button className={`icon-btn al-toggle ${abierto ? 'on' : ''}`} aria-label={abierto ? 'Ocultar información' : 'Ver información'}
          onClick={(e) => { e.stopPropagation(); a.alternar(id) }}>
          <ChevronDown size={18} />
        </button>
      </div>
      <div className="desplegable"><div className="desplegable-in fa-in">{abierto && children}</div></div>
    </div>
  )
}

/** Datos en pares título / valor dentro de una fila abierta. */
export function Datos({ items }) {
  return (
    <dl className="fa-datos">
      {items.filter(Boolean).map(([t, v]) => (
        <div key={t}><dt>{t}</dt><dd>{v || '—'}</dd></div>
      ))}
    </dl>
  )
}

// ---------------------------------------------------------------- selección de sedes y especialistas (Citas y Rendimiento)
/** Selección guardada mientras dure la sesión: sedes enteras y pares "especialista@sede". */
export function useSeleccion(clave, inicial) {
  const k = `blissens_sel_${clave}`
  const [sel, setSel] = useState(() => {
    try { return JSON.parse(sessionStorage.getItem(k)) || inicial } catch { return inicial }
  })
  const cambiar = (n) => { setSel(n); sessionStorage.setItem(k, JSON.stringify(n)) }
  const alternarSede = (s) => cambiar({ ...sel, sedes: sel.sedes.includes(s) ? sel.sedes.filter((x) => x !== s) : [...sel.sedes, s] })
  const alternarPar = (e, s) => {
    const p = `${e}@${s}`
    cambiar({ ...sel, pares: sel.pares.includes(p) ? sel.pares.filter((x) => x !== p) : [...sel.pares, p] })
  }
  return { sel, alternarSede, alternarPar, params: { sedes: sel.sedes.join(','), pares: sel.pares.join(',') } }
}

/**
 * Filtro de administración (mismo estilo de "Pacientes en sala"):
 *   Sedes              [El Poblado] [Laureles]           → toda la sede
 *   ⌄ Especialistas | Mis citas   [El Poblado] [Laureles] → solo mis citas en esa sede
 *     (flecha) lista de especialistas: nombre · [sedes donde atiende]
 * Todo lo que esté encendido se suma a la lista.
 */
export function FiltroAdmin({ opciones, s, conSedes = true, tituloMio = 'Mis citas', etiquetaSedes = 'Sedes', abiertoInicial = false }) {
  const [abierto, setAbierto] = useState(abiertoInicial)
  const nombre = Object.fromEntries(opciones.sedes.map((x) => [x.id, x.nombre]))
  const yo = opciones.especialistas.find((e) => e.yo)
  const otros = opciones.especialistas.filter((e) => !e.yo)
  const enc = (e) => e.sedes.filter((x) => s.sel.pares.includes(`${e.id}@${x}`)).length
  const activosOtros = otros.filter((e) => enc(e) > 0).length
  const chipsPar = (e) => e.sedes.map((x) => {
    const on = s.sel.pares.includes(`${e.id}@${x}`) || (conSedes && s.sel.sedes.includes(x))
    return (
      <button key={x} className={`chip-filtro ${on ? 'on' : ''}`} disabled={conSedes && s.sel.sedes.includes(x)}
        title={conSedes && s.sel.sedes.includes(x) ? `Ya está incluida toda la sede ${nombre[x]}` : undefined}
        onClick={() => s.alternarPar(e.id, x)}>{nombre[x]}</button>
    )
  })
  return (
    <div className={`card filtro-admin ${abierto ? 'abierto' : ''}`}>
      {conSedes && (
        <div className="fadm-fila">
          <span className="fadm-t"><span className="ico-redondo"><Building2 size={16} /></span> {etiquetaSedes}</span>
          <div className="fadm-chips">
            {opciones.sedes.map((x) => (
              <button key={x.id} className={`chip-filtro ${s.sel.sedes.includes(x.id) ? 'on' : ''}`} onClick={() => s.alternarSede(x.id)}>{x.nombre}</button>
            ))}
          </div>
        </div>
      )}
      <div className="fadm-fila">
        <span className="fadm-t">
          <button className={`icon-btn al-toggle ${abierto ? 'on' : ''}`} onClick={() => setAbierto(!abierto)}
            aria-label={abierto ? 'Ocultar especialistas' : 'Ver todos los especialistas'} aria-expanded={abierto}>
            <ChevronDown size={18} />
          </button>
          <span className="fadm-esp" onClick={() => setAbierto(!abierto)}>
            Especialistas{activosOtros > 0 && <span className="chip neutro">{activosOtros}</span>}
          </span>
          {yo && <><span className="fadm-barra" />{tituloMio}</>}
        </span>
        <div className="fadm-chips">{yo && chipsPar(yo)}</div>
      </div>
      <div className="desplegable"><div className="desplegable-in fadm-lista">
        {otros.length === 0 && <div className="tenue" style={{ padding: '6px 16px 14px' }}>No hay otros especialistas en tus sedes.</div>}
        {otros.map((e) => (
          <div key={e.id} className={`fadm-esp-fila ${enc(e) ? 'on' : ''}`}>
            <span className="fadm-nombre"><span className="lt-dot" style={{ background: e.color }} /><b>{e.nombre}</b><small>{e.especialidad}</small></span>
            <div className="fadm-chips">{chipsPar(e)}</div>
          </div>
        ))}
      </div></div>
    </div>
  )
}

