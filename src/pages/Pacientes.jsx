/* ==================================================================
 * LISTA DE PACIENTES.
 * Buscar por nombre, documento o celular; registrar uno nuevo; ver su información al desplegarlo.
 * Los pacientes nunca se eliminan (se conserva su historial).
 * ================================================================== */
import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { CalendarClock, CalendarPlus, CheckCheck, DoorOpen, Flag, Lock, MoreVertical, Search, UserPlus, UserX, XCircle } from 'lucide-react'
import { api } from '../api'
import { esEspecialista, useApp } from '../contexto'
import PacienteModal from '../components/PacienteModal'
import PacienteVista, { ChipIdioma } from '../components/LineaTiempo'
import { Idioma, ItemDesplegable, ListaDesplegable, useDesplegable } from '../components/Desplegable'
import { accionesPosibles, useAccionesCita } from '../components/AccionesCita'
import { useClickFuera, TituloPagina } from '../components/ui'
import { COLOR_MOTIVO, fechaHora, isoMin } from '../util'

// Estados del día (gestión de la cita)
const CLASE_ESTADO_CITA = {
  'Llegó a la cita': 'en_sala', 'Por confirmar': 'por_confirmar', 'Confirmada': 'confirmada',
  'Reagendó': 'reagendo', 'No asistió': 'no_asistio', 'Canceló': 'cancelada',
}

export const ChipsEstadoPaciente = ({ p }) => (
  <span className="chips-pac">
    {p.estado_cita && <span className={`chip ${CLASE_ESTADO_CITA[p.estado_cita]}`}>{p.estado_cita}</span>}
    {p.motivos?.filter((m) => m !== p.estado_cita).map((m) => (
      <span key={m} className="chip motivo" style={{ color: COLOR_MOTIVO[m], borderColor: COLOR_MOTIVO[m] + '66' }}>{m}</span>
    ))}
  </span>
)

export default function Pacientes() {
  const { version } = useApp()
  const nav = useNavigate()
  const [params] = useSearchParams()
  const [q, setQ] = useState(params.get('q') || '')
  const [lista, setLista] = useState(null)
  const [nuevo, setNuevo] = useState(false)
  const desp = useDesplegable()
  const [pedir, dialogos] = useAccionesCita()

  useEffect(() => { setQ(params.get('q') || '') }, [params])
  useEffect(() => {
    const t = setTimeout(() => api('/pacientes', { params: { q, limite: 100 } }).then(setLista), 180)
    return () => clearTimeout(t)
  }, [q, version])

  return (
    <>
      <TituloPagina titulo="Pacientes" descripcion={'Busca, crea y actualiza la información de los pacientes de la sede'} />
      <div className="card agenda-card">
        <div className="agenda-cab pac-cab">
          <div className="card-h">
            <div className="buscador" style={{ margin: 0, flex: 1, maxWidth: 420, background: 'var(--fondo)' }}>
              <Search size={16} />
              <input placeholder="Buscar paciente: nombre, documento, celular o correo…" value={q} onChange={(e) => setQ(e.target.value)} />
            </div>
            <div className="der">
              <span className="candado ocultar-movil"><Lock size={13} /> Sin información clínica</span>
              <button className="btn primario" onClick={() => setNuevo(true)}><UserPlus size={17} /><span className="txt-btn"> Registrar paciente</span></button>
            </div>
          </div>
          <div className="pac-fila al-head"><span>Paciente</span><span>Idioma</span><span>Estado</span><span>Próxima cita</span><span /></div>
        </div>
        <ListaDesplegable d={desp} className="agenda-lista">
          {lista?.map((p) => (
            <ItemDesplegable key={p.id} d={desp} id={p.id} className="pac-fila"
              acciones={<MenuPaciente p={p} pedir={pedir} />}
              fila={<>
                <span className="pf-nom"><b>{p.nombre}</b></span>
                <span className="pf-idi"><ChipIdioma idioma={p.idioma} /></span>
                <span className="pf-est"><ChipsEstadoPaciente p={p} /></span>
                <span className="pf-prox">{p.proxima_cita ? fechaHora(p.proxima_cita) : <span className="tenue">Sin cita</span>}</span>
              </>}>
              <PacienteVista pacienteId={p.id} vertical="auto" />
            </ItemDesplegable>
          ))}
        </ListaDesplegable>
        {lista?.length === 0 && <div className="vacio">No encontramos pacientes con “{q}”.</div>}
        {lista && <div className="card-h tenue">Mostrando {lista.length} pacientes{lista.length === 100 ? ' (refina la búsqueda para ver más)' : ''}</div>}
      </div>
      {nuevo && <PacienteModal onCerrar={() => setNuevo(false)} onGuardado={(p) => { setNuevo(false); nav(`/pacientes/${p.id}`) }} />}
      {dialogos}
    </>
  )
}

/** ⋮ del paciente: opciones de su cita (hoy o próxima), nueva cita y marcar motivos de gestión. */
function MenuPaciente({ p, pedir }) {
  const { abrirCita, toast, refrescar, cat } = useApp()
  const [abierto, setAbierto] = useState(false)
  const ref = useClickFuera(useCallback(() => setAbierto(false), []))
  const c = p.cita
  const ok = c ? accionesPosibles(c, isoMin(new Date())) : {}
  const hacer = (f) => { setAbierto(false); f() }
  const marcarMotivo = async (motivo) => {
    await api(`/pacientes/${p.id}/motivos`, { method: 'POST', body: { motivo } })
    toast(`${p.nombre}: "${motivo}" quedó en Seguimiento.`); refrescar()
  }
  return (
    <div className="menu-wrap" ref={ref}>
      <button className="icon-btn" onClick={() => setAbierto(!abierto)} aria-label="Opciones del paciente"><MoreVertical size={18} /></button>
      {abierto && (
        <div className="menu menu-ancho">
          <div className="tenue" style={{ padding: '6px 10px' }}>{c ? `Cita ${fechaHora(c.inicio)}` : 'Sin cita abierta'}</div>
          <button disabled={!ok.llega} onClick={() => hacer(() => pedir(c, 'llega'))}><DoorOpen size={16} /> Llega a la cita</button>
          <button disabled={!ok.confirmar} onClick={() => hacer(() => pedir(c, 'confirmar'))}><CheckCheck size={16} /> Confirmar</button>
          <button disabled={!ok.no_asiste} onClick={() => hacer(() => pedir(c, 'no_asiste'))}><UserX size={16} /> No asiste</button>
          <button disabled={!ok.cancelar} className="rojo" onClick={() => hacer(() => pedir(c, 'cancelar'))}><XCircle size={16} /> Cancelar</button>
          <button disabled={!ok.editar} onClick={() => hacer(() => pedir(c, 'editar'))}><CalendarClock size={16} /> Reagendar</button>
          <button onClick={() => hacer(() => abrirCita({ inicial: { paciente: p } }))}><CalendarPlus size={16} /> Nueva cita</button>
          {!esEspecialista(cat) && <div className="tenue" style={{ padding: '8px 10px 4px', borderTop: '1px solid var(--borde)', marginTop: 4 }}>Marcar para gestión</div>}
          {!esEspecialista(cat) && ['Abono pendiente', 'Urgencia', 'Lista de espera', 'Reagendó'].map((m) => (
            <button key={m} disabled={p.motivos?.includes(m)} onClick={() => hacer(() => marcarMotivo(m))}>
              <Flag size={15} style={{ color: COLOR_MOTIVO[m] }} /> {m}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
