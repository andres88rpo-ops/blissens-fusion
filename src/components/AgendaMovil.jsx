/* ==================================================================
 * AGENDA EN CELULAR: la misma información de la agenda pensada para pantallas pequeñas.
 * ================================================================== */
import { useNavigate } from 'react-router-dom'
import { CalendarClock, CheckCheck, DoorOpen, Plus, User, UserX, XCircle } from 'lucide-react'
import { useApp } from '../contexto'
import { ChipEstado, Modal } from './ui'
import { accionesPosibles } from './AccionesCita'
import PacienteVista, { useEsMovil } from './LineaTiempo'
import { Idioma } from './Desplegable'
import { DIAS_CORTOS, ESTADOS, capital, fechaLarga, hora, isoDia, isoMin, pad, sumarDias, suave } from '../util'

const HORAS = Array.from({ length: 10 }, (_, i) => 8 + i) // 8:00 a 17:00

/* ------------------------------------------------ Día: lista hacia abajo, por hora (estilo calendario del celular) */
export function DiaLista({ fecha, citas, onCita, onLibre }) {
  const del = citas.filter((c) => c.inicio.startsWith(isoDia(fecha))).sort((a, b) => a.inicio.localeCompare(b.inicio))
  const ahora = isoMin(new Date())
  const finDia = fecha.getDay() === 6 ? 12 : 17
  return (
    <div className="card dia-lista">
      {HORAS.filter((h) => h < finDia).map((h) => {
        const enHora = del.filter((c) => Number(c.inicio.slice(11, 13)) === h)
        const t = `${isoDia(fecha)}T${pad(h)}:00`
        const pasada = `${isoDia(fecha)}T${pad(h)}:59` < ahora
        return (
          <div key={h} className={`dl-hora ${pasada ? 'pasada' : ''}`}>
            <div className="dl-h">{pad(h)}:00</div>
            <div className="dl-citas">
              {enHora.map((c) => (
                <button key={c.id} className={`dl-cita ${['cancelada', 'no_asistio'].includes(c.estado) ? 'tachada' : ''}`}
                  style={{ borderColor: c.especialista.color, background: suave(c.especialista.color, 0.1) }} onClick={() => onCita(c)}>
                  <b>{c.paciente.nombre} <Idioma idioma={c.paciente.idioma} /></b>
                  <span>{hora(c.inicio)} – {hora(c.fin)} · {c.consultorio.replace('Consultorio ', 'Cons. ')} · {c.especialista.nombre}</span>
                  <ChipEstado estado={c.estado} />
                </button>
              ))}
              {enHora.length === 0 && !pasada && fecha.getDay() !== 0 && (
                <button className="dl-libre" onClick={() => onLibre(null, t)}><Plus size={14} /> Agendar</button>
              )}
            </div>
          </div>
        )
      })}
      {fecha.getDay() === 0 && <div className="vacio">Domingo: la clínica no atiende.</div>}
    </div>
  )
}

/* ------------------------------------------------ Semana: cuadrícula de horas por días */
export function SemanaCuadricula({ lunes, citas, onCita, onDia }) {
  const dias = Array.from({ length: 6 }, (_, i) => sumarDias(lunes, i))
  const hoy = isoDia(new Date())
  return (
    <div className="card sem-cuad">
      <div className="sc-fila sc-cab">
        <span />
        {dias.map((d, i) => (
          <button key={i} className={isoDia(d) === hoy ? 'hoy' : ''} onClick={() => onDia(d)}>
            <small>{DIAS_CORTOS[i]}</small><b>{d.getDate()}</b>
          </button>
        ))}
      </div>
      {HORAS.map((h) => (
        <div key={h} className="sc-fila">
          <span className="sc-h">{pad(h)}</span>
          {dias.map((d, i) => {
            const del = citas.filter((c) => c.inicio.startsWith(isoDia(d)) && Number(c.inicio.slice(11, 13)) === h && c.estado !== 'cancelada')
            const cerrado = i === 5 && h >= 12
            return (
              <div key={i} className={`sc-celda ${cerrado ? 'cerrado' : ''}`}>
                {del.slice(0, 3).map((c) => (
                  <button key={c.id} className="sc-ev" style={{ background: c.especialista.color }} onClick={() => onCita(c)}
                    title={`${hora(c.inicio)} ${c.paciente.nombre} · ${c.especialista.nombre}`}>
                    {c.paciente.nombre.split(' ')[0]}
                  </button>
                ))}
                {del.length > 3 && <span className="sc-mas" onClick={() => onDia(d)}>+{del.length - 3}</span>}
              </div>
            )
          })}
        </div>
      ))}
    </div>
  )
}

/* ------------------------------------------------ Mes: cuadrícula de días de la semana, semana por semana */
export function MesCuadricula({ fecha, inicio, citas, onDia }) {
  const hoy = isoDia(new Date())
  const celdas = Array.from({ length: 42 }, (_, i) => sumarDias(inicio, i))
  return (
    <div className="card mes-cuad">
      {['L', 'M', 'M', 'J', 'V', 'S', 'D'].map((d, i) => <span key={i} className="mc-dia">{d}</span>)}
      {celdas.map((d) => {
        const k = isoDia(d)
        const del = citas.filter((c) => c.inicio.startsWith(k) && c.estado !== 'cancelada')
        const esps = [...new Map(del.map((c) => [c.especialista.id, c.especialista.color])).values()]
        return (
          <button key={k} className={`mc-celda ${d.getMonth() !== fecha.getMonth() ? 'fuera' : ''} ${k === hoy ? 'hoy' : ''}`} onClick={() => onDia(d)}>
            <span className="mc-num">{d.getDate()}</span>
            {del.length > 0 && <span className="mc-n">{del.length}</span>}
            <span className="mc-dots">{esps.slice(0, 4).map((c, i) => <i key={i} style={{ background: c }} />)}</span>
          </button>
        )
      })}
    </div>
  )
}

/* ------------------------------------------------ Detalle de la cita por secciones (web y celular) */
export function DetalleCitaSecciones({ cita, pedir, onCerrar }) {
  const nav = useNavigate()
  const { cat, abrirFicha } = useApp()
  const movil = useEsMovil()
  const p = accionesPosibles(cita, isoMin(new Date()))
  const esRecepcion = cat.usuario.roles?.includes('recepcionista')
  const hacer = (a) => { if (['editar', 'cancelar'].includes(a)) onCerrar(); pedir(cita, a) }
  return (
    <Modal clase="modal-detalle" titulo={<>{cita.paciente.nombre} <Idioma idioma={cita.paciente.idioma} /></>}
      subtitulo={`${capital(fechaLarga(cita.inicio))} · ${hora(cita.inicio)}–${hora(cita.fin)}`} onCerrar={onCerrar}>
      <section className="seccion">
        <h4 className="seccion-t">Paciente</h4>
        <dl className="det-dl">
          <div><dt>Fecha de la cita</dt><dd>{capital(fechaLarga(cita.inicio))}</dd></div>
          <div><dt>Hora</dt><dd>{hora(cita.inicio)} – {hora(cita.fin)}</dd></div>
          <div><dt>Celular</dt><dd>{cita.paciente.telefono}</dd></div>
          <div><dt>Estado</dt><dd><ChipEstado estado={cita.estado} /></dd></div>
        </dl>
      </section>
      <section className="seccion">
        <h4 className="seccion-t">Opciones de la cita</h4>
        <div className="det-opciones">
          <button className="btn" disabled={!p.llega} onClick={() => hacer('llega')}><DoorOpen size={16} /> Llega a la cita</button>
          <button className="btn" disabled={!p.confirmar} onClick={() => hacer('confirmar')}><CheckCheck size={16} /> Confirmar</button>
          <button className="btn" disabled={!p.no_asiste} onClick={() => hacer('no_asiste')} title="Disponible cuando ya pasó la hora de la cita"><UserX size={16} /> No asiste</button>
          <button className="btn" disabled={!p.editar} onClick={() => hacer('editar')}><CalendarClock size={16} /> Reagendar</button>
          <button className="btn peligro" disabled={!p.cancelar} onClick={() => hacer('cancelar')}><XCircle size={16} /> Cancelar</button>
          {!esRecepcion && <button className="btn" onClick={() => abrirFicha(cita.paciente.id)}><User size={16} /> Ficha del paciente</button>}
        </div>
      </section>
      <section className="seccion">
        <h4 className="seccion-t">Datos de la cita</h4>
        <dl className="det-dl">
          <div><dt>Especialista</dt><dd>{cita.especialista.nombre}</dd></div>
          <div><dt>Especialidad</dt><dd>{cita.especialista.especialidad}</dd></div>
          <div><dt>Consultorio</dt><dd>{cita.consultorio}</dd></div>
          <div><dt>Tipo</dt><dd>{cita.tipo}</dd></div>
          {cita.motivo && <div><dt>Motivo</dt><dd>{cita.motivo}</dd></div>}
          {cita.nota_admin && <div><dt>Nota administrativa</dt><dd>{cita.nota_admin}</dd></div>}
        </dl>
        <div className="tenue">Estado: {ESTADOS[cita.estado]}{(cita.historial || []).length ? ` · ${cita.historial.length} movimientos en el historial` : ''}</div>
      </section>
      <PacienteVista pacienteId={cita.paciente.id} vertical={movil} sinInfo />
    </Modal>
  )
}
