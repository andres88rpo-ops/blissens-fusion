/* ==================================================================
 * FICHA DEL PACIENTE (se abre en una ventana desde cualquier lista).
 * Conteo de citas, botones (editar, nueva cita, comenzar cita), bloques de identificación, contacto,
 * preferencias, próxima cita y la línea de tiempo con las notas entre recepción y el especialista.
 * ================================================================== */
import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, CalendarPlus, Lock, Mail, Pencil, Phone } from 'lucide-react'
import { api } from '../api'
import { esEspecialista, useApp } from '../contexto'
import AtencionEspecialista, { BotonComenzar, useAtencion } from '../components/AtencionEspecialista'
import PacienteModal from '../components/PacienteModal'
import { ChipSeg, useCargar } from '../components/ui'
import { ChipIdioma, Linea, Resumen, TIPOS_PUNTO, useEsMovil, usePaciente } from '../components/LineaTiempo'
import { COLOR_MOTIVO, fechaCorta, fechaHora, hora } from '../util'

export default function Ficha() {
  const { id } = useParams()
  return <FichaContenido id={id} />
}

/** Ficha completa del paciente. enModal: se muestra dentro de una ventana (Agenda del especialista). */
export function FichaContenido({ id, enModal = false }) {
  const { cat, version, abrirCita } = useApp()
  const nav = useNavigate()
  const [d] = useCargar(() => api(`/pacientes/${id}`), [id, version])
  const [lt, recargar] = usePaciente(id)
  const [editar, setEditar] = useState(false)
  const movil = useEsMovil()
  const clinico = esEspecialista(cat) // especialistas y administradores
  const [atencion, recargarAtencion] = useAtencion(id, clinico)
  const [comenzada, setComenzada] = useState(false)
  // en celular, al bajar, el encabezado se reduce y deja solo correo y celular
  const [compacta, setCompacta] = useState(false)
  useEffect(() => {
    const f = () => setCompacta(window.scrollY > 90)
    window.addEventListener('scroll', f, { passive: true })
    return () => window.removeEventListener('scroll', f)
  }, [])

  if (!d) return <div className="vacio">Cargando ficha…</div>
  const p = d.paciente
  const proxima = d.citas.filter((c) => ['por_confirmar', 'confirmada'].includes(c.estado)).slice(-1)[0]
  const stats = {
    total: d.citas.length,
    asistio: d.citas.filter((c) => ['atendida', 'en_sala'].includes(c.estado)).length,
    no: d.citas.filter((c) => c.estado === 'no_asistio').length,
    canc: d.citas.filter((c) => c.estado === 'cancelada').length,
  }
  const abiertos = d.seguimientos.filter((s) => ['Por contactar', 'Contactado', 'Sin respuesta', 'Quiere reagendar'].includes(s.estado))

  return (
    <>
      {!enModal && <button className="btn fantasma" style={{ padding: 0, marginBottom: 8 }} onClick={() => nav('/pacientes')}><ArrowLeft size={16} /> Pacientes</button>}
      <div className={`ficha-cab ${compacta ? 'compacta' : ''}`}>
        <div className="fc-completa">
          {!enModal && <div className="eyebrow">Ficha del paciente</div>}
          <h1>{p.nombre} <ChipIdioma idioma={p.idioma} /></h1>
          <p>{p.tipo_documento} {p.documento} · {p.telefono}</p>
        </div>
        <div className="fc-mini">
          <b>{p.nombre}</b>
          <span><Mail size={13} /> {p.correo || '—'}</span>
          <span><Phone size={13} /> {p.telefono}</span>
        </div>
      </div>
      {/* conteo de citas y, debajo, los botones */}
      <div className="ficha-titulo ficha-titulo-col">
        <div className="ficha-stats">
          {[['Citas', stats.total, 'neutro'], ['Asistió', stats.asistio, 'asistio'], ['No asistió', stats.no, 'no_asistio_c'], ['Canceló', stats.canc, 'cancelo']].map(([l, v, c]) => (
            <span key={l} className={`fs ${c}`}><b>{v}</b> {l}</span>
          ))}
        </div>
        <div className="acciones ficha-botones">
          <button className="btn grande" onClick={() => setEditar(true)}><Pencil size={16} /> Editar datos</button>
          <button className={`btn grande ${clinico ? '' : 'primario'}`} onClick={() => abrirCita({ inicial: { paciente: p } })}><CalendarPlus size={18} /> Nueva cita</button>
          {clinico && !comenzada && <BotonComenzar a={atencion} onComenzar={() => setComenzada(true)} />}
        </div>
      </div>
      {clinico && atencion?.cita && !comenzada && atencion.cita.estado !== 'en_sala' && atencion.cita.estado !== 'atendida' && (
        <div className="tenue" style={{ margin: '-6px 0 12px', textAlign: 'right' }}>“Comenzar cita” se activa cuando recepción marca que el paciente llegó.</div>
      )}

      {clinico && comenzada && atencion?.cita && (
        <AtencionEspecialista paciente={p} a={atencion} recargar={recargarAtencion} onTerminada={() => { setComenzada(false); recargarAtencion(); recargar() }} />
      )}

      <div className="ficha-grupos">
        <div className="card grupo grupo-ident">
          <h4 className="seccion-t">Identificación</h4>
          <b className="gi-nombre">{p.nombre}</b>
          <span className="gi-doc">{p.tipo_documento} {p.documento}</span>
          <div className="gi-nac"><small>Fecha de nacimiento</small><span>{p.fecha_nacimiento ? fechaNacimiento(p.fecha_nacimiento) : '—'}</span></div>
        </div>
        <div className="card grupo grupo-contacto">
          <h4 className="seccion-t">Contacto</h4>
          <div className="gc-espacios">
            {[['Celular / WhatsApp', p.telefono], ['Email', p.correo || '—'], ['Contacto de emergencia', p.contacto_emergencia || '—']].map(([t, v]) => (
              <div key={t} className="gc-espacio">
                <small>{t}</small>
                <hr className="gc-linea" />
                <div className="gc-valor">{v}</div>
              </div>
            ))}
          </div>
        </div>
        <Grupo clase="grupo-pref" titulo="Preferencias" filas={[['Idioma de los mensajes', <ChipIdioma key="i" idioma={p.idioma} />], ['Recordatorios por WhatsApp', p.autoriza_whatsapp ? 'Autorizados' : 'No autorizados']]} />
        <Grupo clase="grupo-citas" titulo="Citas y gestión" filas={[
          ['Próxima cita', proxima ? `${fechaHora(proxima.inicio)} · ${proxima.especialista.nombre}` : 'Sin cita agendada'],
          ['Gestión abierta', abiertos.length
            ? <span key="g" className="chips-pac">{abiertos.map((s) => <span key={s.id} className="chip motivo" style={{ color: COLOR_MOTIVO[s.motivo], borderColor: COLOR_MOTIVO[s.motivo] + '66' }}>{s.motivo} · {s.estado}</span>)}</span>
            : 'Ninguna']]} />
      </div>
      {!clinico && <div className="candado" style={{ margin: '0 0 16px' }}><Lock size={13} /> Diagnósticos, notas clínicas y odontograma no se muestran a recepción.</div>}

      {lt && (
        <div className="card ficha-lt">
          <section className="seccion">
            <h4 className="seccion-t">Total de citas</h4>
            <Resumen d={lt} />
          </section>
          <section className="seccion">
            <h4 className="seccion-t">Línea de tiempo del tratamiento</h4>
            <Linea d={lt} pacienteId={id} onNota={recargar} vertical={movil}
              tituloNotas={clinico ? 'Notas de la cita para el recepcionista' : 'Notas de la cita para el especialista'} />
          </section>
          <Bitacora lt={lt} ficha={d} especialista={esEspecialista(cat)} pacienteId={id} />
        </div>
      )}
      {editar && <PacienteModal paciente={p} onCerrar={() => setEditar(false)} onGuardado={() => setEditar(false)} />}
    </>
  )
}

const MESES_N = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
// "1990-04-12" → "12 de abril de 1990 · 36 años"
function fechaNacimiento(f) {
  const [a, m, d] = f.split('-').map(Number)
  if (!a || !m || !d) return f
  const hoy = new Date()
  const edad = hoy.getFullYear() - a - (hoy.getMonth() + 1 < m || (hoy.getMonth() + 1 === m && hoy.getDate() < d) ? 1 : 0)
  return `${d} de ${MESES_N[m - 1]} de ${a} · ${edad} años`
}

function Grupo({ titulo, filas, clase = '' }) {
  return (
    <div className={`card grupo ${clase}`}>
      <h4 className="seccion-t">{titulo}</h4>
      <dl>
        {filas.map(([t, v]) => <div key={t}><dt>{t}</dt><dd>{v}</dd></div>)}
      </dl>
    </div>
  )
}

/**
 * Todos los mensajes y notas del paciente, del más reciente al más antiguo.
 * Recepción: notas de recepción, comunicaciones y seguimientos.
 * Especialista: histórico de notas de especialista + histórico de notas de recepción.
 */
function Bitacora({ lt, ficha, especialista, pacienteId }) {
  const { version } = useApp()
  const [filtro, setFiltro] = useState('todos')
  const [clinicas, setClinicas] = useState([])
  useEffect(() => {
    if (especialista) api(`/pacientes/${pacienteId}/historia-clinica`).then(setClinicas).catch(() => setClinicas([]))
  }, [especialista, pacienteId, version])
  const items = useMemo(() => {
    const out = []
    lt.puntos.forEach((pt) => pt.notas.forEach((n) => {
      if (n.clinica) return
      const tipo = n.texto.startsWith('Seguimiento') ? 'seguimiento' : n.texto.startsWith('Recordatorio') ? 'comunicacion' : 'nota'
      out.push({ fecha: n.fecha, texto: n.texto, autor: n.para ? `${n.autor} → ${n.para}` : n.autor, tipo, punto: pt,
        titulo: n.para ? 'Nota de la cita' : undefined })
    }))
    if (especialista) {
      clinicas.forEach((n) => out.push({ fecha: n.fecha, texto: n.texto, autor: n.autor, tipo: 'especialista',
        titulo: n.tipo === 'cierre' ? 'Comentario de cita' : 'Comentario de especialista' }))
    } else {
      ficha.mensajes.filter((m) => m.estado === 'enviado').forEach((m) => out.push({
        fecha: m.enviado, texto: m.texto, autor: m.enviado_por, tipo: 'comunicacion', titulo: m.tipo === 'recordatorio_7' ? 'Recordatorio 7 días' : 'Recordatorio 1 día' }))
      ficha.seguimientos.forEach((sg) => sg.gestiones.forEach((g) => out.push({
        fecha: g.fecha, texto: `${sg.motivo} · ${g.resultado}${g.nota ? ` — ${g.nota}` : ''}`, autor: g.usuario, tipo: 'seguimiento', estado: g.resultado })))
    }
    const vistos = new Set()
    return out.filter((x) => (especialista ? ['nota', 'especialista'].includes(x.tipo) : true))
      .filter((x) => { const k = x.fecha + x.texto; if (vistos.has(k)) return false; vistos.add(k); return true })
      .sort((a, b) => b.fecha.localeCompare(a.fecha))
  }, [lt, ficha, especialista, clinicas])
  const FILTROS = especialista
    ? [['todos', 'Todas'], ['especialista', 'Notas de especialista'], ['nota', 'Notas de recepción']]
    : [['todos', 'Todos'], ['nota', 'Notas de recepción'], ['comunicacion', 'Comunicaciones'], ['seguimiento', 'Seguimientos']]
  const visibles = items.filter((x) => filtro === 'todos' || x.tipo === filtro)
  const cuenta = (t) => items.filter((x) => t === 'todos' || x.tipo === t).length
  const TITULO = { nota: 'Nota de recepción', comunicacion: 'Comunicación', seguimiento: 'Seguimiento', especialista: 'Nota de especialista' }
  return (
    <section className="seccion">
      <h4 className="seccion-t">{especialista ? 'Todas las notas' : 'Todos los mensajes y notas'}</h4>
      <div className="filtros-chips" style={{ padding: 0 }}>
        {FILTROS.map(([k, l]) => (
          <button key={k} className={`chip-filtro ${filtro === k ? 'on' : ''}`} onClick={() => setFiltro(k)}>{l} <span>{cuenta(k)}</span></button>
        ))}
      </div>
      <div className="bitacora">
        {visibles.length === 0 && <div className="tenue" style={{ padding: 14 }}>Sin registros.</div>}
        {visibles.map((x, i) => (
          <div key={i} className={`bit-item ${x.tipo === 'especialista' ? 'bit-esp' : ''}`}>
            <span className="lt-dot" style={{ background: x.tipo === 'especialista' ? 'var(--verde-800)' : x.punto ? TIPOS_PUNTO[x.punto.tipo].color : x.tipo === 'comunicacion' ? '#1F8A4C' : 'var(--rojo)' }} />
            <div>
              <div className="bit-cab">
                <b>{x.titulo || TITULO[x.tipo]}</b>
                {x.estado && <ChipSeg estado={x.estado} />}
                <small>{x.fecha.replace('T', ' ')} · {x.autor}{x.punto && x.punto.tipo !== 'hoy' ? ` · cita del ${fechaCorta(x.punto.fecha)} ${hora(x.punto.fecha)}` : ''}</small>
              </div>
              <div className="bit-texto">{x.texto}</div>
            </div>
          </div>
        ))}
      </div>
    </section>
  )
}
