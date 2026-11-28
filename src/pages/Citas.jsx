/* ==================================================================
 * "MIS CITAS" (página principal del ESPECIALISTA).
 * Muestra solo los pacientes del especialista en el día elegido, con filtros por estado
 * (en sala, atendidos, por confirmar, no asistió, canceladas). Al tocar un paciente se despliega su información.
 * ================================================================== */
import { useEffect, useState } from 'react'
import { CalendarDays, Check, ChevronLeft, ChevronRight, Clock, DoorOpen } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../contexto'
import { ChipEstado, TituloPagina, useCargar } from '../components/ui'
import { MenuAcciones, useAccionesCita } from '../components/AccionesCita'
import { Idioma, ItemDesplegable, ListaDesplegable, useDesplegable } from '../components/Desplegable'
import PacienteVista from '../components/LineaTiempo'
import { BloqueResumen, Kpi, ZonaFija, useCompacto } from '../components/ZonaFija'
import FiltroMenu from '../components/FiltroMenu'
import { capital, fechaLarga, hora, isoDia, isoMin, sumarDias } from '../util'

const FILTROS = [
  ['todas', 'Todas'], ['en_sala', 'En sala'], ['atendida', 'Atendidos'], ['por_confirmar', 'Por confirmar'], ['confirmada', 'Confirmados'],
  ['no_asistio', 'No asistió'], ['cancelada', 'Canceladas'],
]

/** Citas del especialista: como el Inicio de recepción, pero solo con sus pacientes (sin WhatsApp ni seguimiento). */
export default function Citas() {
  const { cat, version } = useApp()
  const [dia, setDia] = useState(() => { const d = new Date(); d.setHours(0, 0, 0, 0); return d })
  const [d] = useCargar(() => api('/especialista/citas', { params: { fecha: isoDia(dia) } }), [version, cat.sede.id, isoDia(dia)])
  const [filtro, setFiltro] = useState('todas')
  const [pedir, dialogos] = useAccionesCita()
  const desp = useDesplegable()
  const [bloque, setBloque] = useState(false)
  const compacto = useCompacto()
  useEffect(() => { if (compacto) setBloque(false) }, [compacto])

  if (!d) return <div className="vacio">Cargando tus citas…</div>
  const todas = d.citas
  const enSala = todas.filter((c) => c.estado === 'en_sala')
  const citas = todas.filter((c) => (filtro === 'todas' ? c.estado !== 'en_sala' : c.estado === filtro))
  const cuenta = (f) => (f === 'todas' ? todas.filter((c) => c.estado !== 'en_sala').length : todas.filter((c) => c.estado === f).length)
  const ahora = isoMin(new Date())
  const actual = citas.find((c) => c.inicio <= ahora && c.fin > ahora)?.id
  const esHoy = isoDia(dia) === isoDia(new Date())
  const k = {
    total: todas.filter((c) => c.estado !== 'cancelada').length,
    sala: enSala.length,
    atendidos: todas.filter((c) => c.estado === 'atendida').length,
    porConfirmar: todas.filter((c) => c.estado === 'por_confirmar').length,
  }
  const filtroMenu = <FiltroMenu opciones={FILTROS.map(([f, l]) => [f, l, cuenta(f)])} valor={filtro} onCambiar={(f) => { setFiltro(f); desp.cerrar() }} />

  return (
    <>
      <TituloPagina titulo="Mis citas" descripcion={`Pacientes asignados para el ${fechaLarga(dia)}`} />

      <ZonaFija compacto={compacto}>
        <div className="kpis">
          <Kpi titulo={esHoy ? 'Citas de hoy' : 'Citas del día'} valor={k.total} pie={`${capital(fechaLarga(dia))}`} icono={<CalendarDays size={17} />} color="var(--verde-100)" onClick={() => setFiltro('todas')} />
          <Kpi titulo="En sala" valor={k.sala} pie="pacientes que ya llegaron" icono={<DoorOpen size={17} />} color="var(--azul-bg)" onClick={() => setBloque(true)} />
          <Kpi titulo="Atendidos" valor={k.atendidos} pie={`de ${k.total} citas`} icono={<Check size={17} />} color="var(--verde-100)" onClick={() => setFiltro('atendida')} />
          <Kpi titulo="Por confirmar" valor={k.porConfirmar} pie="recepción les recuerda" icono={<Clock size={17} />} color="var(--ambar-bg)" onClick={() => setFiltro('por_confirmar')} />
        </div>
        <div className="bloques-res">
          <BloqueResumen icono={<DoorOpen size={17} />} titulo="Pacientes en sala"
            descripcion={enSala.length ? `${enSala.length} esperando por ti` : 'Nadie en sala en este momento'}
            cantidad={enSala.length} abierto={bloque} onAlternar={() => setBloque(!bloque)}
            vacio='Cuando recepción marque "Llega a la cita", el paciente aparece aquí.'>
            {enSala.map((c) => (
              <div key={c.id} className="res-item">
                <span className="dot" style={{ background: 'var(--azul)', borderRadius: '50%' }} />
                <b>{c.paciente.nombre} <Idioma idioma={c.paciente.idioma} /></b>
                <span className="muted">{c.consultorio} · {hora(c.inicio)} – {hora(c.fin)} · {c.tipo}</span>
              </div>
            ))}
          </BloqueResumen>
        </div>
      </ZonaFija>

      <div className="card agenda-card">
        <div className="agenda-cab">
          <div className="card-h">
            <div>
              <h3>Mis pacientes</h3>
              <p>{capital(fechaLarga(dia))} · toca un paciente para ver su información</p>
            </div>
            <div className="der">
              <span className={compacto ? '' : 'solo-movil'}>{filtroMenu}</span>
              <button className="icon-btn" onClick={() => setDia(sumarDias(dia, -1))} aria-label="Día anterior"><ChevronLeft size={18} /></button>
              <button className="btn chico" onClick={() => { const x = new Date(); x.setHours(0, 0, 0, 0); setDia(x) }}>Hoy</button>
              <button className="icon-btn" onClick={() => setDia(sumarDias(dia, 1))} aria-label="Día siguiente"><ChevronRight size={18} /></button>
            </div>
          </div>
          <div className={`filtros-caja solo-web ${compacto ? 'colapsada' : ''}`}>
            {!compacto && (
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
            <span>Hora</span><span>Paciente</span><span>Tipo</span><span>Consult.</span><span>Estado</span><span />
          </div>
        </div>
        <ListaDesplegable d={desp} className="agenda-lista">
          {citas.map((c) => (
            <ItemDesplegable key={c.id} d={desp} id={c.id} className={`al-fila ${c.id === actual ? 'actual' : ''}`}
              acciones={<MenuAcciones cita={c} pedir={pedir} />}
              fila={<>
                <span className="al-hora"><b>{hora(c.inicio)}</b><small>{hora(c.fin)}</small></span>
                <span className="al-pac"><b>{c.paciente.nombre} <Idioma idioma={c.paciente.idioma} /></b></span>
                <span className="al-esp">{c.tipo}<small>{c.duracion} min</small></span>
                <span className="al-cons">{c.consultorio.replace('Consultorio ', 'Cons. ')}</span>
                <span className="al-estado"><ChipEstado estado={c.estado} /></span>
              </>}>
              <PacienteVista pacienteId={c.paciente.id} />
            </ItemDesplegable>
          ))}
        </ListaDesplegable>
        {citas.length === 0 && <div className="vacio">{todas.length ? 'No hay citas con este filtro.' : 'No tienes citas este día en esta sede.'}</div>}
      </div>
      {dialogos}
    </>
  )
}
