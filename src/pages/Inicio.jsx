/* ==================================================================
 * "CITAS DEL DÍA" (página principal de RECEPCIÓN).
 * Arriba: números del día (citas, confirmadas, por confirmar, seguimientos).
 * Bloque "Pacientes en cita": quienes ya llegaron. Lista de la agenda del día con las acciones
 * de cada cita (menú ⋮). A la derecha: seguimientos pendientes y avance de los recordatorios de WhatsApp.
 * ================================================================== */
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, CalendarDays, Check, ChevronDown, Clock, DoorOpen, MessageCircle, Users } from 'lucide-react'
import { api } from '../api'
import { esAdmin, useApp } from '../contexto'
import { ChipEstado, ChipSeg, TituloPagina, useCargar } from '../components/ui'
import { MenuAcciones, useAccionesCita } from '../components/AccionesCita'
import { Idioma, ItemDesplegable, ListaDesplegable, useDesplegable } from '../components/Desplegable'
import PacienteVista from '../components/LineaTiempo'
import { BloqueResumen, Kpi, ZonaFija, useCompacto } from '../components/ZonaFija'
import FiltroMenu from '../components/FiltroMenu'
import { fechaLarga, hora, isoMin } from '../util'

const FILTROS = [
  ['todas', 'Todas'], ['en_sala', 'En cita'], ['confirmada', 'Confirmada'],
  ['por_confirmar', 'Por confirmar'], ['cancelada', 'Cancelada'], ['no_asistio', 'No asiste'],
]

export default function Inicio() {
  const { cat, version } = useApp()
  const nav = useNavigate()
  const [d] = useCargar(() => api('/inicio'), [version, cat.sede.id])
  const [filtro, setFiltro] = useState('todas')
  const [pedir, dialogos] = useAccionesCita()
  const desp = useDesplegable()
  const [bloque, setBloque] = useState(null) // 'en_cita' | 'seguimiento'
  const [agendaOculta, setAgendaOculta] = useState(false)
  const compacto = useCompacto()
  // al empezar a hacer scroll, los bloques abiertos se cierran
  useEffect(() => { if (compacto) setBloque(null) }, [compacto])

  if (!d) return <div className="vacio">Cargando la jornada…</div>
  const k = d.kpis
  const ahora = isoMin(new Date())
  // Quien llega a la cita sale de la lista y pasa al bloque "Pacientes en cita"
  const enCita = d.citas_hoy.filter((c) => c.estado === 'en_sala')
  const citas = d.citas_hoy.filter((c) => (filtro === 'todas' ? c.estado !== 'en_sala' : c.estado === filtro))
  const actual = citas.find((c) => c.inicio <= ahora && c.fin > ahora)?.id
  const total = d.mensajes.pendientes + d.mensajes.enviados_hoy
  const cuenta = (f) => (f === 'todas' ? d.citas_hoy.filter((c) => c.estado !== 'en_sala').length : d.citas_hoy.filter((c) => c.estado === f).length)
  const alternar = (b) => setBloque(bloque === b ? null : b)

  return (
    <>
      <TituloPagina titulo="Citas del día" descripcion={`Pacientes de la sede ${cat.sede.nombre} para el ${fechaLarga(new Date())}`} />

      <ZonaFija compacto={compacto}>
        <div className="kpis">
          <Kpi titulo="Citas de hoy" valor={k.citas_hoy} pie={`${k.confirmadas_hoy} confirmadas · ${k.por_confirmar_hoy} por confirmar`}
            icono={<CalendarDays size={17} />} color="var(--verde-100)" onClick={() => nav('/agenda')} />
          <Kpi titulo="Pacientes atendidos" valor={k.atendidos} pie={`de ${k.citas_hoy} pacientes programados`}
            icono={<Check size={17} />} color="var(--verde-100)" onClick={() => setBloque('en_cita')} />
          <Kpi titulo="Por confirmar" valor={k.por_confirmar} pie="hoy y mañana · envía un recordatorio"
            icono={<Clock size={17} />} color="var(--ambar-bg)" onClick={() => setFiltro('por_confirmar')} />
          <Kpi titulo="Requieren seguimiento" valor={k.seguimientos} pie={`${k.seguimientos_nuevos} por contactar`}
            icono={<Users size={17} />} color="var(--rojo-bg)" onClick={() => setBloque('seguimiento')} />
        </div>
        <div className="bloques-res">
          <BloqueResumen icono={<DoorOpen size={17} />} titulo="Pacientes en cita"
            descripcion={enCita.length ? `${enCita.length} paciente${enCita.length > 1 ? 's' : ''} en este momento` : 'Nadie en cita en este momento'}
            cantidad={enCita.length} abierto={bloque === 'en_cita'} onAlternar={() => alternar('en_cita')}
            vacio={'Cuando marques "Llega a la cita", el paciente aparece aquí.'}>
            {enCita.map((c) => (
              <div key={c.id} className="res-item">
                <span className="dot" style={{ background: c.especialista.color, borderRadius: '50%' }} />
                <b>{c.paciente.nombre} <Idioma idioma={c.paciente.idioma} /></b>
                <span className="muted">{c.consultorio} · {hora(c.inicio)} – {hora(c.fin)} · {c.especialista.nombre}</span>
              </div>
            ))}
          </BloqueResumen>
          <div className="solo-movil">
            <SeguimientoCitas d={d} abierto={bloque === 'seguimiento'} onAlternar={() => alternar('seguimiento')} />
          </div>
        </div>
      </ZonaFija>

      <div className="grid-inicio">
        <div className={`card agenda-card ${agendaOculta ? 'oculta' : ''}`}>
          <div className="agenda-cab">
            <div className="card-h">
              <div>
                <h3>Agenda del día</h3>
                <p>Toca un paciente para ver su información · ⋮ para llegada, confirmación, inasistencia o cancelación</p>
              </div>
              <div className="der">
                {!agendaOculta && (
                  <span className={compacto ? '' : 'solo-movil'}>
                    <FiltroMenu opciones={FILTROS.map(([f, l]) => [f, l, cuenta(f)])} valor={filtro} onCambiar={(f) => { setFiltro(f); desp.cerrar() }} />
                  </span>
                )}
                <button className={`icon-btn ocultar-agenda ${agendaOculta ? '' : 'on'}`} onClick={() => setAgendaOculta(!agendaOculta)}
                  aria-label={agendaOculta ? 'Mostrar pacientes' : 'Ocultar pacientes'} title={agendaOculta ? 'Mostrar pacientes' : 'Ocultar pacientes'}>
                  <ChevronDown size={18} />
                </button>
              </div>
            </div>
            {!agendaOculta && (
              <>
                <div className={`filtros-caja solo-web ${compacto ? 'colapsada' : ''}`}>
                  {compacto ? null : (
                      <div className="filtros-chips">
                        {FILTROS.map(([f, l]) => (
                          <button key={f} className={`chip-filtro ${filtro === f ? 'on' : ''}`} onClick={() => { setFiltro(f); desp.cerrar() }}>
                            {l} <span>{cuenta(f)}</span>
                          </button>
                        ))}
                      </div>
                    )}
                </div>
                <div className="al-fila al-head">
                  <span>Hora</span><span>Paciente</span><span>Especialista</span><span>Consult.</span><span>Estado</span><span />
                </div>
              </>
            )}
          </div>
          {!agendaOculta && (
            <>
              <ListaDesplegable d={desp} className="agenda-lista">
                {citas.map((c) => (
                  <ItemDesplegable key={c.id} d={desp} id={c.id} className={`al-fila ${c.id === actual ? 'actual' : ''}`}
                    acciones={<MenuAcciones cita={c} pedir={pedir} />}
                    fila={<>
                      <span className="al-hora"><b>{hora(c.inicio)}</b><small>{hora(c.fin)}</small></span>
                      <span className="al-pac"><b>{c.paciente.nombre} <Idioma idioma={c.paciente.idioma} /></b><small>{c.tipo}</small></span>
                      <span className="al-esp">{c.especialista.nombre}<small>{c.especialista.especialidad}</small></span>
                      <span className="al-cons">{c.consultorio.replace('Consultorio ', 'Cons. ')}</span>
                      <span className="al-estado"><ChipEstado estado={c.estado} /></span>
                    </>}>
                    <PacienteVista pacienteId={c.paciente.id} />
                  </ItemDesplegable>
                ))}
              </ListaDesplegable>
              {citas.length === 0 && <div className="vacio">No hay citas con este filtro.</div>}
              <div className="card-h" style={{ borderTop: '1px solid var(--borde)' }}>
                <span className="tenue">{d.citas_hoy.length} citas registradas hoy</span>
                <div className="der"><button className="btn fantasma" onClick={() => nav('/agenda')}>Ver agenda completa <ArrowRight size={16} /></button></div>
              </div>
            </>
          )}
        </div>

        <div className="col col-fija">
          <div className="solo-web">
            <SeguimientoCitas d={d} abierto={bloque === 'seguimiento-web'} onAlternar={() => alternar('seguimiento-web')} />
          </div>
          <div className="card wa-card">
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <div className="ico-redondo blanco"><MessageCircle size={17} /></div>
              <div><b>WhatsApp</b><div className="tenue">Recordatorios 7 días y 1 día antes · ES / EN</div></div>
            </div>
            <h3>{d.mensajes.pendientes > 0 ? `${d.mensajes.pendientes} recordatorios por enviar` : 'Recordatorios al día'}</h3>
            <p className="muted" style={{ margin: 0, fontSize: 13 }}>
              El mensaje ya está escrito en el idioma de cada paciente; solo abres WhatsApp y presionas enviar.
            </p>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 14, fontSize: 13 }}>
              <b>{d.mensajes.enviados_hoy} de {total} enviados hoy</b>
              <b>{total ? Math.round((d.mensajes.enviados_hoy / total) * 100) : 100} %</b>
            </div>
            <div className="barra"><i style={{ width: `${total ? (d.mensajes.enviados_hoy / total) * 100 : 100}%` }} /></div>
            <button className="btn fantasma" style={{ width: '100%', justifyContent: 'space-between', padding: 0 }} onClick={() => nav('/comunicacion')}>
              Ir a Comunicación <ArrowRight size={16} />
            </button>
          </div>
          <p className="eslogan">Cada cita, una sonrisa.</p>
        </div>
      </div>
      {dialogos}
    </>
  )
}

// Orden de urgencia del estado de avance: el punto de cada paciente muestra el más urgente
const URGENCIA = ['Por contactar', 'Sin respuesta', 'Quiere reagendar', 'Contactado']
const COLOR_AVANCE = { 'Por contactar': '#C8372D', 'Sin respuesta': '#E0A800', 'Quiere reagendar': '#2E8B57', 'Contactado': '#6B4FB3' }

/** Seguimiento de citas: un paciente por línea, punto del estado, EN, y hasta 2 seguimientos + "+N". */
function SeguimientoCitas({ d, abierto, onAlternar }) {
  const nav = useNavigate()
  const porPaciente = []
  const idx = {}
  d.seguimientos.forEach((s) => {
    if (!(s.paciente.id in idx)) { idx[s.paciente.id] = porPaciente.length; porPaciente.push({ paciente: s.paciente, casos: [] }) }
    porPaciente[idx[s.paciente.id]].casos.push(s)
  })
  porPaciente.forEach((g) => g.casos.sort((a, b) => URGENCIA.indexOf(a.estado) - URGENCIA.indexOf(b.estado)))
  return (
    <BloqueResumen icono={<Users size={17} />} colorIcono={{ background: 'var(--rojo-bg)', color: 'var(--rojo)' }}
      titulo="Seguimiento de citas" descripcion={`${porPaciente.length} pacientes por gestionar`}
      cantidad={porPaciente.length} abierto={abierto} onAlternar={onAlternar} vacio="Sin pacientes por gestionar 🎉">
      {porPaciente.map((g) => {
        const principal = g.casos[0]
        return (
          <button key={g.paciente.id} className="res-item res-seg" onClick={() => nav(`/seguimiento?caso=${principal.id}`)}
            title={`Ir a Seguimiento · ${g.casos.map((c) => `${c.motivo} (${c.estado})`).join(', ')}`}>
            <span className="dot" style={{ background: COLOR_AVANCE[principal.estado], borderRadius: '50%' }} />
            <span className="rs-nom"><b>{g.paciente.nombre}</b> <Idioma idioma={g.paciente.idioma} /></span>
            <ArrowRight className="rs-ir" size={17} />
            <span className="rs-chips">
              {g.casos.slice(0, 2).map((c) => <span key={c.id} className="chip neutro rs-chip">{c.motivo} · {c.estado}</span>)}
              {g.casos.length > 2 && <span className="chip neutro rs-chip">+{g.casos.length - 2}</span>}
            </span>
          </button>
        )
      })}
    </BloqueResumen>
  )
}
