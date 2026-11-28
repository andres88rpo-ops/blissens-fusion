/* ==================================================================
 * RENDIMIENTO.
 * Números por día, semana o mes comparados con el periodo anterior: atendidos, ocupación, asistencia,
 * tratamientos realizados. Los administradores pueden sumar sedes y especialistas.
 * ================================================================== */
import { useState } from 'react'
import { ArrowDownRight, ArrowUpRight, Check, ChevronLeft, ChevronRight, Minus, Plus } from 'lucide-react'
import { api } from '../api'
import { esAdmin, useApp } from '../contexto'
import { TituloPagina, useCargar } from '../components/ui'
import { TIPOS_PUNTO } from '../components/LineaTiempo'
import { Datos, FilaAbrible, FiltroAdmin, useAbierta, useSeleccion } from '../components/Abrible'
import { capital, fechaCorta, fechaLarga, isoDia, mesAnio, sumarDias } from '../util'

const PERIODOS = [['dia', 'Día'], ['semana', 'Semana'], ['mes', 'Mes']]
const ANTERIOR = { dia: 'el día anterior', semana: 'la semana anterior', mes: 'el mes anterior' }

function mover(fecha, periodo, n) {
  if (periodo === 'dia') return sumarDias(fecha, n)
  if (periodo === 'semana') return sumarDias(fecha, 7 * n)
  return new Date(fecha.getFullYear(), fecha.getMonth() + n, 1)
}

function etiqueta(fecha, periodo) {
  if (periodo === 'dia') return capital(fechaLarga(fecha))
  if (periodo === 'semana') {
    const lunes = sumarDias(fecha, -((fecha.getDay() + 6) % 7))
    return `Semana del ${fechaCorta(isoDia(lunes))} al ${fechaCorta(isoDia(sumarDias(lunes, 5)))}`
  }
  return capital(mesAnio(fecha))
}

/**
 * Rendimiento por día, semana o mes, comparado con el periodo anterior.
 * Especialista: solo sus métricas, por sede.
 * Administración: Sedes (lo que esté encendido se suma) · Especialistas (cada uno en sus sedes, se suman) · Mi rendimiento.
 */
export default function Rendimiento() {
  const { cat, version } = useApp()
  const admin = esAdmin(cat)
  const uid = cat.usuario.id
  const [periodo, setPeriodo] = useState('mes')
  const [fecha, setFecha] = useState(() => { const d = new Date(); d.setHours(0, 0, 0, 0); return d })
  const [vista, setVista] = useState(admin ? 'sedes' : 'mio') // sedes | especialistas | mio
  const [sedeSel, setSedeSel] = useState(null)
  const sSedes = useSeleccion(`rend_sedes_${uid}`, { sedes: [cat.sede.id], pares: [] })
  const sEsp = useSeleccion(`rend_esp_${uid}`, { sedes: [], pares: [`${uid}@${cat.sede.id}`] })
  const params = { periodo, fecha: isoDia(fecha) }
  const sel = vista === 'sedes' ? { sedes: sSedes.params.sedes, pares: '' } : { sedes: '', pares: sEsp.params.pares }
  const [mio] = useCargar(() => api('/especialista/rendimiento', { params }), [periodo, isoDia(fecha), version])
  const clave = JSON.stringify([periodo, isoDia(fecha), vista, sel])
  const [adm] = useCargar(() => (admin && vista !== 'mio'
    ? api('/admin/rendimiento', { params: { ...params, ...sel } }).then((d) => ({ ...d, _k: clave })) : Promise.resolve(null)),
    [periodo, isoDia(fecha), version, vista, sel.sedes, sel.pares])

  const barra = (
    <div className="rend-ctrl rend-ctrl-col">
      <div className="seg">{PERIODOS.map(([p, l]) => <button key={p} className={periodo === p ? 'on' : ''} onClick={() => setPeriodo(p)}>{l}</button>)}</div>
      <div className="rend-mes">
        <button className="icon-btn" onClick={() => setFecha(mover(fecha, periodo, -1))} aria-label="Periodo anterior"><ChevronLeft size={18} /></button>
        <b>{etiqueta(fecha, periodo)}</b>
        <button className="icon-btn" onClick={() => setFecha(mover(fecha, periodo, 1))} aria-label="Periodo siguiente"><ChevronRight size={18} /></button>
      </div>
    </div>
  )

  let contenido = <div className="vacio">Calculando el rendimiento…</div>
  if (vista === 'mio' && mio) {
    const s = mio.sedes.find((x) => x.id === sedeSel) || mio.sedes.find((x) => x.id === cat.sede.id) || mio.sedes[0]
    contenido = (
      <>
        {mio.sedes.length > 1 && (
          <div className="seg rend-sedes">
            {mio.sedes.map((x) => <button key={x.id} className={x.id === s.id ? 'on' : ''} onClick={() => setSedeSel(x.id)}>{x.nombre}</button>)}
          </div>
        )}
        <Tablero a={s.actual} b={s.anterior} periodo={periodo} propio />
        <p className="tenue">Las comparaciones son contra {ANTERIOR[periodo]} en la sede {s.nombre}.</p>
      </>
    )
  }
  if (vista !== 'mio' && adm) {
    const nombreSede = Object.fromEntries(adm.sedes.map((x) => [x.id, x.nombre]))
    const nombreEsp = Object.fromEntries(adm.especialistas.map((x) => [x.id, x.yo ? 'Yo' : x.nombre]))
    const suma = vista === 'sedes'
      ? sSedes.sel.sedes.filter((x) => nombreSede[x]).map((x) => nombreSede[x])
      : sEsp.sel.pares.map((p) => p.split('@')).filter(([e, x]) => nombreEsp[e] && nombreSede[x]).map(([e, x]) => `${nombreEsp[e]} (${nombreSede[x]})`)
    contenido = (
      <>
        {vista === 'sedes'
          ? <SedesRend adm={adm} s={sSedes} />
          : <FiltroAdmin opciones={adm} s={sEsp} conSedes={false} tituloMio="Mi rendimiento" abiertoInicial />}
        <div className="rend-suma">
          {suma.length ? <>Sumando: <b>{suma.join(' + ')}</b></> : vista === 'sedes' ? 'Enciende una o más sedes para ver sus resultados.' : 'Elige especialistas y sus sedes para ver sus resultados.'}
          {adm._k !== clave && <span className="rend-actualizando"> · Actualizando…</span>}
        </div>
        <div className={adm._k !== clave ? 'rend-viejo' : ''}><Tablero a={adm.actual} b={adm.anterior} periodo={periodo} /></div>
        <p className="tenue">Las comparaciones son contra {ANTERIOR[periodo]}.</p>
      </>
    )
  }

  return (
    <>
      <TituloPagina titulo="Rendimiento"
        descripcion={admin ? 'Resultados por sede, por especialista y los tuyos: lo que enciendas se suma en las gráficas' : 'Tus resultados por día, semana o mes en cada sede donde atiendes'} />
      {admin && (
        <div className="seg rend-vista">
          <button className={vista === 'sedes' ? 'on' : ''} onClick={() => setVista('sedes')}>Sedes</button>
          <button className={vista === 'especialistas' ? 'on' : ''} onClick={() => setVista('especialistas')}>Especialistas</button>
          <button className={vista === 'mio' ? 'on' : ''} onClick={() => setVista('mio')}>Mi rendimiento</button>
        </div>
      )}
      {barra}
      {contenido}
    </>
  )
}

/** Lista de sedes (flecha para ver su información); el botón de cada sede la suma a las gráficas. */
function SedesRend({ adm, s }) {
  const a = useAbierta()
  return (
    <div className="card fa-card">
      <div className="fa-card-h"><h3>Sedes</h3><span className="tenue">Toca el botón de una sede para sumarla a las gráficas</span></div>
      <div className="fa-lista">
        <div className="fa-fila fa-cab rsede-fila"><span /><span>Sede</span><span>Horario</span><span>Atendidos</span><span>Ocupación</span><span /></div>
        {adm.sedes.map((x) => {
          const on = s.sel.sedes.includes(x.id)
          const m = adm.por_sede[x.id] || {}
          return (
            <FilaAbrible key={x.id} a={a} id={x.id} className={`rsede-fila ${on ? 'on' : ''}`}
              cabeza={<>
                <span onClick={(e) => e.stopPropagation()}>
                  <button className={`chip-filtro ${on ? 'on' : ''}`} onClick={() => s.alternarSede(x.id)} aria-pressed={on}>
                    {on ? <Check size={13} /> : <Plus size={13} />} {on ? 'Activa' : 'Sumar'}
                  </button>
                </span>
                <span className="fa-nombre"><b>{x.nombre}</b><small>{x.ciudad}</small></span>
                <span className="rs-horario">{x.horario_texto.replace('Atendemos de ', '')}</span>
                <b>{m.atendidos ?? '—'}</b>
                <span>{m.ocupacion ?? 0}%</span>
              </>}>
              <Datos items={[
                ['Dirección', x.direccion],
                ['Consultorios', x.consultorios],
                ['Especialistas', `${x.especialistas} activos`],
                ['WhatsApp de la sede', x.celular],
                ['Citas programadas', m.programadas],
                ['Asistencia', `${m.asistencia ?? 0}%`],
              ]} />
            </FilaAbrible>
          )
        })}
      </div>
    </div>
  )
}

function Tablero({ a, b, periodo, propio }) {
  const max = Math.max(1, ...a.semanas.map((s) => s.atendidos))
  const tramo = periodo === 'dia' ? 'hora' : periodo === 'semana' ? 'día' : 'semana'
  const etiquetaTramo = (s) => (periodo === 'dia' ? s.desde.slice(11, 16) : periodo === 'semana' ? capital(fechaLarga(s.desde).split(',')[0]).slice(0, 3) : fechaCorta(s.desde))
  const vs = ANTERIOR[periodo]
  return (
    <>
      <div className="rend-grid">
        <Metrica titulo="Pacientes atendidos" valor={a.atendidos} antes={b.atendidos} vs={vs} ayuda="Citas terminadas en el periodo" />
        <Metrica titulo="Citas programadas" valor={a.programadas} antes={b.programadas} vs={vs} pie={`${a.restantes} por venir`} ayuda="Citas del periodo sin contar canceladas" />
        <Metrica titulo={propio ? 'Ocupación de tu agenda' : 'Ocupación de la agenda'} valor={a.ocupacion} antes={b.ocupacion} vs={vs} sufijo="%" ayuda="Horas agendadas sobre horas disponibles" />
        <Metrica titulo="Pacientes nuevos" valor={a.nuevos} antes={b.nuevos} vs={vs} ayuda="Valoraciones atendidas" />
        <Metrica titulo="Asistencia" valor={a.asistencia.porcentajes.asistio} antes={b.asistencia.porcentajes.asistio} vs={vs} sufijo="%" ayuda="Citas pasadas en que el paciente asistió" />
        <Metrica titulo="Avance de tratamientos" valor={a.avance_promedio} antes={b.avance_promedio} vs={vs} sufijo="%" ayuda="Avance promedio del plan de los pacientes" />
        <Metrica titulo="Seguimientos abiertos" valor={a.seguimientos_abiertos} invertido ayuda="Casos que recepción está gestionando" />
      </div>
      <div className="rend-dos">
        <div className="card rend-card">
          <h3>Asistencia</h3>
          <div className="rend-barra">
            {['asistio', 'no_asistio', 'cancelo', 'reagendo'].map((k) => a.asistencia.porcentajes[k] > 0 && (
              <i key={k} style={{ width: `${a.asistencia.porcentajes[k]}%`, background: TIPOS_PUNTO[k].color }} title={`${TIPOS_PUNTO[k].label}: ${a.asistencia.porcentajes[k]}%`} />
            ))}
          </div>
          <div className="rend-leyenda">
            {['asistio', 'no_asistio', 'cancelo', 'reagendo'].map((k) => (
              <span key={k}><span className="lt-dot" style={{ background: TIPOS_PUNTO[k].color }} /> {TIPOS_PUNTO[k].label} <b>{a.asistencia.porcentajes[k]}%</b> <small>({a.asistencia.conteos[k]})</small></span>
            ))}
          </div>
        </div>
        <div className="card rend-card">
          <h3>Atendidos por {tramo}</h3>
          <div className="rend-semanas">
            {a.semanas.map((s) => (
              <div key={s.desde} className="rs-col" title={`${s.atendidos} atendidos`}>
                <span className="rs-n">{s.atendidos}</span>
                <i style={{ height: `${(s.atendidos / max) * 100}%` }} />
                <small>{etiquetaTramo(s)}</small>
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="card rend-card">
        <div className="rt-cab">
          <h3>Tratamientos realizados</h3>
          <span className="rt-total"><b>{a.total_tratamientos}</b> en total</span>
        </div>
        {a.tratamientos.length === 0 && <div className="tenue">Todavía no hay citas atendidas en este periodo.</div>}
        <div className="rend-trat">
          {a.tratamientos.map((t) => (
            <div key={t.nombre} className="rt-fila">
              <span className="rt-nombre">{t.nombre}</span>
              <span className="rt-barra"><i style={{ width: `${t.pct}%` }} /></span>
              <b className="rt-n">{t.n}</b>
              <span className="rt-pct">{t.pct}%</span>
            </div>
          ))}
          {a.tratamientos.length > 0 && (
            <div className="rt-fila rt-suma">
              <span className="rt-nombre">Total</span><span /><b className="rt-n">{a.total_tratamientos}</b><span className="rt-pct">100%</span>
            </div>
          )}
        </div>
      </div>
    </>
  )
}

function Metrica({ titulo, valor, antes, sufijo = '', pie, ayuda, invertido, vs }) {
  const dif = antes === undefined ? null : valor - antes
  const sube = dif > 0
  const bien = invertido ? !sube : sube
  return (
    <div className="card rend-met" title={ayuda}>
      <small>{titulo}</small>
      <b>{valor}{sufijo}</b>
      {dif !== null && (
        <span className={`rend-dif ${dif === 0 ? 'igual' : bien ? 'bien' : 'mal'}`}>
          {dif === 0 ? <Minus size={13} /> : sube ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}
          {dif === 0 ? `igual que ${vs}` : `${dif > 0 ? '+' : ''}${dif}${sufijo} vs. ${vs}`}
        </span>
      )}
      {pie && <span className="tenue">{pie}</span>}
    </div>
  )
}
