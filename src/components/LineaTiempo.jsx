/* ==================================================================
 * LÍNEA DE TIEMPO DEL PACIENTE.
 * Muestra sus citas pasadas y futuras como puntos de colores (asistió, no asistió, canceló…),
 * el avance de su tratamiento y las notas de cada cita entre recepción y el especialista.
 * ================================================================== */
import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, ExternalLink, MessagesSquare, Send } from 'lucide-react'
import { api } from '../api'
import { esEspecialista, useApp } from '../contexto'
import { fechaCorta, hora } from '../util'

export const TIPOS_PUNTO = {
  asistio: { label: 'Asistió', color: '#2E8B57', ayuda: 'Asistió: el paciente llegó a la cita.' },
  no_asistio: { label: 'No asistió', color: '#E0A800', ayuda: 'No asistió: no llegó y no avisó.' },
  cancelo: { label: 'Canceló', color: '#C8372D', ayuda: 'Canceló: avisó que no iba y se liberó el espacio.' },
  reagendo: { label: 'Reagendó', color: '#2D6CDF', ayuda: 'Reagendó: la cita se movió a otra fecha (este punto es la fecha original).' },
  proxima: { label: 'Agendada', color: '#9AA39E', ayuda: 'Agendada: cita futura, todavía no ha ocurrido.' },
  hoy: { label: 'Hoy', color: '#24584A', ayuda: 'Hoy: aquí se escriben los comentarios de gestión del día.' },
}

/** En celular (pantallas angostas) algunas vistas cambian de forma */
export function useEsMovil(ancho = 760) {
  const [m, setM] = useState(() => window.innerWidth <= ancho)
  useEffect(() => {
    const f = () => setM(window.innerWidth <= ancho)
    window.addEventListener('resize', f)
    return () => window.removeEventListener('resize', f)
  }, [ancho])
  return m
}

/** Datos del paciente para la vista de recepción (resumen, plan y puntos de la línea de tiempo). */
export function usePaciente(pacienteId) {
  const { version } = useApp()
  const [d, setD] = useState(null)
  const [n, setN] = useState(0)
  useEffect(() => { api(`/pacientes/${pacienteId}/linea-tiempo`).then(setD) }, [pacienteId, version, n])
  return [d, () => setN((x) => x + 1)]
}

export const ChipIdioma = ({ idioma }) => (
  <span className={`chip ${idioma === 'en' ? 'idioma-en' : 'idioma-es'}`} title={idioma === 'en' ? 'Mensajes en inglés' : 'Mensajes en español'}>
    {idioma === 'en' ? 'EN' : 'ES'}
  </span>
)

/** Información del paciente con título y valor, idioma y botón destacado "Ficha del paciente" (se abre en una ventana). */
export function InfoPaciente({ p }) {
  const { abrirFicha } = useApp()
  return (
    <div className="info-pac">
      {/* tres espacios: Identificación / Idioma · Celular / Email · Ficha del paciente */}
      <dl>
        <div><dt>Identificación</dt><dd>{p.documento}</dd></div>
        <div><dt>Celular</dt><dd>{p.telefono}</dd></div>
        <div><dt>Idioma</dt><dd><ChipIdioma idioma={p.idioma} /></dd></div>
        <div><dt>Email</dt><dd>{p.correo || '—'}</dd></div>
      </dl>
      <button className="btn primario ver-ficha" onClick={() => abrirFicha(p.id)}><ExternalLink size={15} /> Ficha del paciente</button>
    </div>
  )
}

/** Total de citas, porcentaje por tipo (suma 100 %) y avance del tratamiento. */
export function Resumen({ d }) {
  const r = d.resumen
  return (
    <div className="lt-resumen">
      <div className="lt-total" title="Citas que ya ocurrieron (sin contar las agendadas)">
        <small>Total de citas</small>
        <b>{r.total_registros}</b>
        {r.proximas > 0 && <small>+{r.proximas} agendada{r.proximas > 1 ? 's' : ''}</small>}
      </div>
      {['asistio', 'no_asistio', 'cancelo', 'reagendo'].map((k) => (
        <div key={k} className="lt-stat" title={TIPOS_PUNTO[k].ayuda}>
          <span className="lt-dot" style={{ background: TIPOS_PUNTO[k].color }} />
          <div><b>{r.porcentajes[k]}%</b><small>{TIPOS_PUNTO[k].label} · {r.conteos[k]}</small></div>
        </div>
      ))}
      <div className="lt-plan" title="Citas atendidas sobre las citas del plan; las no asistidas y canceladas no suman">
        <div className="lt-plan-top"><small>Avance del tratamiento</small><b>{d.plan.porcentaje}%</b></div>
        <div className="barra lt-barra"><i style={{ width: `${d.plan.porcentaje}%` }} /></div>
        <small>{d.plan.cumplidas} de {d.plan.total_citas} citas cumplidas</small>
      </div>
    </div>
  )
}

function Dot({ tipo }) {
  const t = TIPOS_PUNTO[tipo]
  const hueco = tipo === 'proxima'
  return <span className={`lt-dot grande ${tipo === 'hoy' ? 'hoy' : ''}`} style={{ background: hueco ? '#fff' : t.color, borderColor: t.color }} />
}

const ayudaPunto = (p) => `${TIPOS_PUNTO[p.tipo].ayuda}${p.tipo === 'hoy' ? '' : `\n${fechaCorta(p.fecha)} · ${hora(p.fecha)}`}${p.especialista ? ` · ${p.especialista}` : ''}${p.notas.length ? `\n${p.notas.length} nota(s) de recepción` : ''}`

/**
 * Línea de tiempo del tratamiento.
 * - vertical: viaja hacia abajo por las citas; si no, horizontal y deslizable.
 * - conNotas: muestra las notas de recepción del punto elegido (y el campo de comentario en "hoy").
 * - tituloNotas: si se da, las notas van en su propia sección con ese título.
 */
export function Linea({ d, pacienteId, onNota, vertical = false, conNotas = true, tituloNotas }) {
  const [sel, setSel] = useState(d.hoy_index)
  const pista = useRef(null)
  const arrastre = useRef(null)

  useEffect(() => {
    const el = pista.current?.children[d.hoy_index]
    if (!el) return
    if (vertical) pista.current.scrollTop = el.offsetTop - pista.current.clientHeight / 2
    else pista.current.scrollLeft = el.offsetLeft - pista.current.clientWidth / 2 + el.clientWidth / 2
  }, [d.hoy_index, vertical])

  const punto = d.puntos[sel]
  const notas = conNotas && punto && (
    tituloNotas
      ? <section className="seccion"><h4 className="seccion-t">{tituloNotas}</h4><NotasPunto punto={punto} pacienteId={pacienteId} onNota={onNota} /></section>
      : <NotasPunto punto={punto} pacienteId={pacienteId} onNota={onNota} />
  )

  if (vertical) {
    return (
      <>
        <div className="lv" ref={pista}>
          {d.puntos.map((p, i) => (
            <div key={i} className={`lv-item ${i === sel ? 'on' : ''}`}>
              <button className="lv-cab" onClick={() => setSel(i)} title={ayudaPunto(p)}>
                <Dot tipo={p.tipo} />
                <span className="lv-fecha">{p.tipo === 'hoy' ? `Hoy · ${fechaCorta(p.fecha)}` : `${fechaCorta(p.fecha)} · ${hora(p.fecha)}`}</span>
                <span className="chip" style={{ background: TIPOS_PUNTO[p.tipo].color + '22', color: TIPOS_PUNTO[p.tipo].color }}>{TIPOS_PUNTO[p.tipo].label}</span>
                {p.notas.length > 0 && <span className="tenue">{p.notas.length} nota{p.notas.length > 1 ? 's' : ''}</span>}
              </button>
            </div>
          ))}
        </div>
        {notas}
      </>
    )
  }

  const mover = (dir) => pista.current?.scrollBy({ left: dir * 260, behavior: 'smooth' })
  const onDown = (e) => { if (e.pointerType === 'mouse') arrastre.current = { x: e.clientX, left: pista.current.scrollLeft, movio: false } }
  const onMove = (e) => {
    const a = arrastre.current
    if (!a) return
    const dx = e.clientX - a.x
    if (Math.abs(dx) > 4) a.movio = true
    pista.current.scrollLeft = a.left - dx
  }
  const onUp = () => setTimeout(() => (arrastre.current = null), 0)
  const elegir = (i) => { if (!arrastre.current?.movio) setSel(i) }
  return (
    <>
      <div className="lt-carril">
        <button className="icon-btn lt-flecha" onClick={() => mover(-1)} aria-label="Anteriores"><ChevronLeft size={18} /></button>
        <div className="lt-pista" ref={pista} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerLeave={onUp}>
          {d.puntos.map((p, i) => (
            <button key={i} className={`lt-punto ${i === sel ? 'on' : ''} ${p.tipo === 'proxima' ? 'futuro' : ''}`}
              onClick={() => elegir(i)} title={ayudaPunto(p)} aria-label={ayudaPunto(p)}>
              <Dot tipo={p.tipo} />
              <span className="lt-fecha">{p.tipo === 'hoy' ? 'Hoy' : fechaCorta(p.fecha)}</span>
              <span className="lt-hora">{p.tipo === 'hoy' ? fechaCorta(p.fecha) : hora(p.fecha)}</span>
            </button>
          ))}
        </div>
        <button className="icon-btn lt-flecha" onClick={() => mover(1)} aria-label="Siguientes"><ChevronRight size={18} /></button>
      </div>
      <Leyenda />
      {notas}
    </>
  )
}

export function Leyenda() {
  return (
    <div className="lt-leyenda">
      {['asistio', 'no_asistio', 'cancelo', 'reagendo', 'proxima'].map((k) => (
        <span key={k} title={TIPOS_PUNTO[k].ayuda}><Dot tipo={k} /> {TIPOS_PUNTO[k].label}</span>
      ))}
    </div>
  )
}

/** Quién escribió la nota y a quién va dirigida: "Penélope Díaz → Dra. Laura Mejía". */
export const quienNota = (n) => (n.para ? `${n.autor} → ${n.para}` : n.autor)

/**
 * Notas del punto elegido.
 * Arriba, las notas de la cita: el canal donde recepción y el especialista se hablan (solo el día de la cita).
 * Debajo, el resto de notas de esa fecha (gestión, recordatorios y comentarios de especialista).
 */
export function NotasPunto({ punto, pacienteId, onNota }) {
  const { toast, cat } = useApp()
  const especialista = esEspecialista(cat) // especialistas y administradores
  const [texto, setTexto] = useState('')
  const guardar = async () => {
    try {
      await api(`/pacientes/${pacienteId}/notas`, { method: 'POST', body: { texto } })
      setTexto(''); toast(especialista ? 'Nota enviada a recepción.' : 'Nota enviada al especialista.'); onNota?.()
    } catch (e) { toast(e.problemas[0], 'error') }
  }
  const t = TIPOS_PUNTO[punto.tipo]
  const canal = punto.notas.filter((n) => n.para)
  const otras = punto.notas.filter((n) => !n.para)
  const para = especialista ? 'recepción' : (punto.especialista || 'el especialista')
  return (
    <div className="lt-nota">
      <div className="lt-nota-h">
        <span className="chip" style={{ background: t.color + '22', color: t.color }}>{t.label}</span>
        <b>{fechaCorta(punto.fecha)}{punto.tipo !== 'hoy' && ` · ${hora(punto.fecha)}`}</b>
        {punto.especialista && <span className="tenue">{punto.tipo_cita} · {punto.especialista} · {punto.sede}</span>}
        <span className="candado" style={{ marginLeft: 'auto' }}><MessagesSquare size={12} /> Recepción y especialista</span>
      </div>

      <div className="canal">
        {canal.length === 0 && (
          <div className="tenue">{punto.tipo === 'hoy' ? 'Hoy no hay cita con este paciente.' : punto.editable ? 'Todavía no hay notas de la cita.' : 'Sin notas de la cita en esta fecha.'}</div>
        )}
        {canal.map((n, i) => {
          const mia = n.autor_id ? n.autor_id === cat.usuario.id : n.autor === cat.usuario.nombre
          return (
            <div key={i} className={`canal-msj ${n.rol === 'especialista' ? 'de-esp' : 'de-rec'} ${mia ? 'mia' : ''}`}>
              <span className="lt-nota-quien">{quienNota(n)}</span>
              {n.texto}<small>{n.fecha.replace('T', ' ')}</small>
            </div>
          )
        })}
        {punto.editable ? (
          <div className="lt-comentar">
            <input className="input" value={texto} onChange={(e) => setTexto(e.target.value)}
              placeholder={`Escribe una nota para ${para}${especialista ? '' : ' (sin información clínica)'}`}
              onKeyDown={(e) => e.key === 'Enter' && texto.trim().length > 1 && guardar()} />
            <button className="btn primario" disabled={texto.trim().length < 2} onClick={guardar}><Send size={15} /> Enviar</button>
          </div>
        ) : (
          <div className="tenue" style={{ fontSize: 11.5 }}>Solo lectura: las notas de la cita se escriben el día de la cita del paciente.</div>
        )}
      </div>

      {otras.length > 0 && (
        <div className="otras-notas">
          <div className="seccion-t" style={{ fontSize: 11 }}>Otras notas de esta fecha</div>
          {otras.map((n, i) => (
            <div key={i} className={`lt-nota-item ${n.clinica ? 'clinica' : 'recepcion'}`}>
              <span className="lt-nota-quien">{n.clinica ? (n.titulo || 'Especialista') : 'Recepción'}</span>
              {n.texto}<small>{n.fecha.replace('T', ' ')} · {n.autor}</small>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

/**
 * Vista completa del paciente (recepción): información, resumen y línea de tiempo con notas.
 * vertical: 'auto' = vertical en celular y horizontal en web.
 */
export default function PacienteVista({ pacienteId, vertical = false, conNotas = true, sinInfo = false }) {
  const { cat } = useApp()
  const [d, recargar] = usePaciente(pacienteId)
  const movil = useEsMovil()
  if (!d) return <div className="tenue" style={{ padding: 16 }}>Cargando información del paciente…</div>
  const v = vertical === 'auto' ? movil : vertical
  return (
    <div className="lt">
      {!sinInfo && <InfoPaciente p={d.paciente} />}
      {esEspecialista(cat) && <h4 className="lt-titulo">¿Cómo voy con mi tratamiento?</h4>}
      <Resumen d={d} />
      <h4 className="lt-titulo">Línea de tiempo del tratamiento</h4>
      <Linea d={d} pacienteId={pacienteId} onNota={recargar} vertical={v} conNotas={conNotas}
        tituloNotas={conNotas ? (esEspecialista(cat) ? 'Notas de la cita para el recepcionista' : 'Notas de la cita para el especialista') : undefined} />
    </div>
  )
}
