/* ==================================================================
 * SEGUIMIENTO.
 * Casos de pacientes que no asistieron, cancelaron o reagendaron varias veces. Recepción los contacta,
 * registra cada gestión y los reagenda; al reagendar, el caso se cierra.
 * ================================================================== */
import { useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { CalendarCheck, CalendarClock, MoreVertical, Save } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../contexto'
import { Campo, ChipSeg, useClickFuera, TituloPagina } from '../components/ui'
import { Idioma, ItemDesplegable, ListaDesplegable, useDesplegable } from '../components/Desplegable'
import { InfoPaciente, Linea, Resumen, usePaciente } from '../components/LineaTiempo'
import MensajeWhatsApp from '../components/MensajeWhatsApp'
import FiltroMenu from '../components/FiltroMenu'
import { BloqueResumen, Kpi, ZonaFija, useCompacto } from '../components/ZonaFija'
import { COLOR_MOTIVO, fechaCorta, fechaHora } from '../util'

const ESTADOS_ABIERTOS = ['Por contactar', 'Contactado', 'Sin respuesta', 'Quiere reagendar']
const ESTADOS_GESTION = [...ESTADOS_ABIERTOS, 'No desea continuar', 'Resuelto']

export default function Seguimiento() {
  const { version, abrirCita, toast } = useApp()
  const [params, setParams] = useSearchParams()
  const [motivo, setMotivo] = useState('')
  const [estado, setEstado] = useState('')
  const vista = estado === 'cerrados' ? 'cerrados' : 'abiertos'
  const [lista, setLista] = useState(null)
  const [resumen, setResumen] = useState(null)
  const [reagendados, setReagendados] = useState([])
  const [bloque, setBloque] = useState(false)
  const desp = useDesplegable()
  const compacto = useCompacto()
  useEffect(() => { if (compacto) setBloque(false) }, [compacto])
  const inicial = useRef(params.get('caso'))

  useEffect(() => { api('/seguimientos', { params: { vista } }).then(setLista) }, [vista, version])
  useEffect(() => {
    api('/seguimientos/resumen').then(setResumen)
    api('/seguimientos', { params: { vista: 'reagendados' } }).then(setReagendados)
  }, [version])
  // si se llega desde Inicio ("Seguimiento de citas"), se abre ese caso
  useEffect(() => {
    if (lista && inicial.current && lista.some((s) => s.id === inicial.current)) {
      const id = inicial.current
      inicial.current = null
      desp.abrir(id)
      setTimeout(() => document.getElementById(`caso-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 120)
      setParams({}, { replace: true })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lista])

  const filtrada = (lista || []).filter((s) => (!motivo || s.motivo === motivo) && (!estado || estado === 'cerrados' || s.estado === estado))
  const cuentaEstado = (e) => (lista || []).filter((s) => s.estado === e && (!motivo || s.motivo === motivo)).length
  const OPCIONES = [['', 'Todos'], ...ESTADOS_ABIERTOS.map((e) => [e, e, vista === 'abiertos' ? cuentaEstado(e) : undefined]), ['cerrados', 'Cerrados']]
  const cambiarFiltro = (e) => { setEstado(e); if (!e) setMotivo(''); desp.cerrar() }
  const reagendar = (s) => abrirCita({
    seguimiento: s.id,
    inicial: { paciente: s.paciente, especialista_id: s.especialista.id, tipo: 'Control' },
    onGuardada: () => toast(`${s.paciente.nombre} quedó reagendado y pasó a "Pacientes reagendados".`),
  })

  return (
    <>
      <TituloPagina titulo="Seguimiento" descripcion={'Pacientes que necesitan una gestión: cancelaciones, inasistencias, abonos y más'} />

      <ZonaFija compacto={compacto}>
        <div className="kpis kpis-8">
          {resumen?.motivos.map((m) => (
            <Kpi key={m.motivo} titulo={m.motivo} valor={<>{m.n} <span className="kpi-pct">{m.pct}%</span></>}
              pie={`${m.pct}% de los ${resumen.total} casos abiertos`}
              icono={<span className="dot" style={{ background: COLOR_MOTIVO[m.motivo], borderRadius: '50%' }} />}
              color="var(--fondo)" activo={motivo === m.motivo}
              onClick={() => { setMotivo(motivo === m.motivo ? '' : m.motivo); if (estado === 'cerrados') setEstado(''); desp.cerrar() }} />
          ))}
        </div>
        <div className="bloques-res una">
          <BloqueResumen icono={<CalendarCheck size={17} />} colorIcono={{ background: 'var(--verde-100)', color: 'var(--verde-700)' }}
            titulo="Pacientes reagendados" descripcion="Gestiones que terminaron en una nueva cita"
            cantidad={reagendados.length} abierto={bloque} onAlternar={() => setBloque(!bloque)}
            vacio="Cuando reagendes a un paciente desde aquí, aparece en este bloque.">
            {reagendados.map((s) => (
              <div key={s.id} className="res-item">
                <span className="dot" style={{ background: 'var(--verde-600)', borderRadius: '50%' }} />
                <b>{s.paciente.nombre} <Idioma idioma={s.paciente.idioma} /></b>
                <span className="muted">{s.motivo} · nueva cita {s.cita_nueva_inicio ? fechaHora(s.cita_nueva_inicio) : '—'} · {s.especialista.nombre}</span>
              </div>
            ))}
          </BloqueResumen>
        </div>
      </ZonaFija>

      <div className="card agenda-card">
        <div className="agenda-cab">
          <div className="card-h">
            <div>
              <h3>Pacientes a gestionar</h3>
              <p>{filtrada.length} casos{motivo ? ` · ${motivo}` : ''} · ⋮ para cambiar el estado o reagendar</p>
            </div>
            <div className="der">
              <span className={compacto ? '' : 'solo-movil'}><FiltroMenu valor={estado} opciones={OPCIONES} onCambiar={cambiarFiltro} /></span>
            </div>
          </div>
          {/* web: fichas arriba; al hacer scroll se vuelven un solo botón en el mismo espacio (sin cambiar el alto) */}
          <div className={`filtros-caja solo-web ${compacto ? 'colapsada' : ''}`}>
            {compacto ? null : (
              <div className="filtros-chips">
                {OPCIONES.map(([e, l, n]) => (
                  <button key={e} className={`chip-filtro ${estado === e ? 'on' : ''}`} onClick={() => cambiarFiltro(e)}>
                    {l} {n !== undefined && <span>{n}</span>}
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className="seg-fila al-head"><span>Paciente</span><span>Motivo</span><span>Estado</span><span /></div>
        </div>
        <ListaDesplegable d={desp} className="agenda-lista">
          {filtrada.map((s) => (
            <div key={s.id} id={`caso-${s.id}`} style={{ scrollMarginTop: 'calc(140px + var(--alto-fijo, 0px))' }}>
              <ItemDesplegable d={desp} id={s.id} className="seg-fila"
                acciones={vista === 'abiertos' && <MenuCaso caso={s} onReagendar={() => reagendar(s)} />}
                fila={<>
                  <span className="sf-pac"><b>{s.paciente.nombre} <Idioma idioma={s.paciente.idioma} /></b><small>{s.especialista.nombre}</small></span>
                  <span className="sf-mot">
                    <span className="mot-web"><span className="dot" style={{ background: COLOR_MOTIVO[s.motivo], borderRadius: '50%' }} /> {s.motivo}<small>{fechaCorta(s.fecha_origen)}</small></span>
                    <span className="mot-movil" title={s.motivo}><span className="dot" style={{ background: COLOR_MOTIVO[s.motivo], borderRadius: '50%' }} /> {fechaCorta(s.fecha_origen)}</span>
                  </span>
                  <span className="sf-est"><ChipSeg estado={s.estado} /></span>
                </>}>
                <Caso caso={s} abierto={vista === 'abiertos'} onReagendar={() => reagendar(s)} />
              </ItemDesplegable>
            </div>
          ))}
        </ListaDesplegable>
        {lista && filtrada.length === 0 && <div className="vacio">No hay casos con estos filtros.</div>}
      </div>
    </>
  )
}

/** ⋮ del caso: cambiar el estado de la gestión en un toque, o reagendar. */
function MenuCaso({ caso, onReagendar }) {
  const { toast, refrescar } = useApp()
  const [abierto, setAbierto] = useState(false)
  const ref = useClickFuera(useCallback(() => setAbierto(false), []))
  const marcar = async (e) => {
    setAbierto(false)
    await api(`/seguimientos/${caso.id}/gestion`, { method: 'POST', body: { estado: e, canal: 'WhatsApp', nota: '' } })
    toast(`${caso.paciente.nombre}: ${e}.`); refrescar()
  }
  return (
    <div className="menu-wrap" ref={ref}>
      <button className="icon-btn" onClick={() => setAbierto(!abierto)} aria-label="Opciones del seguimiento"><MoreVertical size={18} /></button>
      {abierto && (
        <div className="menu">
          <div className="tenue" style={{ padding: '6px 10px' }}>Cambiar estado</div>
          {ESTADOS_GESTION.map((e) => <button key={e} disabled={e === caso.estado} onClick={() => marcar(e)}>{e}</button>)}
          <button onClick={() => { setAbierto(false); onReagendar() }}><CalendarClock size={16} /> Reagendar</button>
        </div>
      )}
    </div>
  )
}

/** Contenido del caso desplegado, con secciones tituladas. */
function Caso({ caso, abierto, onReagendar }) {
  const { toast, refrescar } = useApp()
  const [d, recargar] = usePaciente(caso.paciente.id)
  const [estado, setEstado] = useState('')
  const [canal, setCanal] = useState('WhatsApp')
  const [nota, setNota] = useState('')

  const registrar = async () => {
    await api(`/seguimientos/${caso.id}/gestion`, { method: 'POST', body: { estado, canal, nota } })
    setNota(''); setEstado('')
    toast(`Gestión registrada: ${estado}.`)
    refrescar()
  }

  return (
    <div className="caso">
      <section className="seccion">
        <h4 className="seccion-t">Información general</h4>
        {d && <InfoPaciente p={d.paciente} />}
        <div className="tenue">Motivo: <b>{caso.motivo}</b>{caso.detalle ? ` · ${caso.detalle}` : ''} · especialista {caso.especialista.nombre} · próxima acción: {caso.proxima_accion}</div>
      </section>

      {abierto && (
        <div className="caso-grid">
          <section className="seccion caso-col">
            <h4 className="seccion-t">Mensaje</h4>
            <MensajeWhatsApp seguimientoId={caso.id} />
          </section>
          <section className="seccion caso-col">
            <h4 className="seccion-t">Notas de la gestión</h4>
            <div className="fila">
              <Campo label="Estado de la gestión (obligatorio)">
                <select className="input" value={estado} onChange={(e) => setEstado(e.target.value)}>
                  <option value="">Elige cómo quedó…</option>
                  {ESTADOS_GESTION.map((e) => <option key={e}>{e}</option>)}
                </select>
              </Campo>
              <Campo label="Canal">
                <select className="input" value={canal} onChange={(e) => setCanal(e.target.value)}>
                  {['WhatsApp', 'Llamada', 'Presencial'].map((r) => <option key={r}>{r}</option>)}
                </select>
              </Campo>
            </div>
            <Campo label="Nota (sin información clínica)">
              <input className="input" value={nota} onChange={(e) => setNota(e.target.value)} placeholder="Ej.: pide que le escriban el lunes" />
            </Campo>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button className="btn" disabled={!estado} onClick={registrar}><Save size={16} /> Registrar gestión</button>
              <button className="btn primario" onClick={onReagendar}><CalendarClock size={16} /> Reagendar</button>
            </div>
            <div className="linea" style={{ marginTop: 6 }}>
              {[...caso.gestiones].reverse().map((g, i) => (
                <div className="ev-l" key={i}>
                  <div><ChipSeg estado={g.resultado} /> <span className="muted">· {g.canal}</span>{g.nota && <div className="muted">{g.nota}</div>}<small>{g.fecha.replace('T', ' ')} · {g.usuario}</small></div>
                </div>
              ))}
              <div className="ev-l"><div><b>Caso abierto</b> <span className="muted">· {caso.motivo}</span><br /><small>{caso.creado.replace('T', ' ')} · {caso.responsable}</small></div></div>
            </div>
          </section>
        </div>
      )}

      {d && (
        <>
          <section className="seccion">
            <h4 className="seccion-t">Total de citas</h4>
            <Resumen d={d} />
          </section>
          <section className="seccion">
            <h4 className="seccion-t">Línea de tiempo</h4>
            <Linea d={d} pacienteId={caso.paciente.id} onNota={recargar} tituloNotas="Mensajes en la línea de tiempo" />
          </section>
        </>
      )}
    </div>
  )
}
