/* ==================================================================
 * COMUNICACIÓN.
 * Recordatorios de WhatsApp pendientes (7 días y 1 día antes). El mensaje ya viene escrito en el idioma
 * del paciente; recepción lo revisa, lo puede editar y lo envía abriendo WhatsApp.
 * ================================================================== */
import { useCallback, useEffect, useState } from 'react'
import { CheckCheck, MessageCircle, MoreVertical, Send, SkipForward, Sparkles, Undo2 } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../contexto'
import { ChipEstado, Modal, TituloPagina, useClickFuera } from '../components/ui'
import { Idioma, ItemDesplegable, ListaDesplegable, useDesplegable } from '../components/Desplegable'
import { InfoPaciente, Linea, Resumen, usePaciente } from '../components/LineaTiempo'
import { fechaCorta, hora, isoDia, linkWhatsApp, sumarDias } from '../util'

// "Mañana" es el siguiente día hábil: el sábado se preparan los mensajes del lunes (el domingo no se atiende)
function proximoHabil(d) {
  let x = sumarDias(d, 1)
  while (x.getDay() === 0) x = sumarDias(x, 1)
  return x
}

export default function Comunicacion() {
  const { version, toast, refrescar } = useApp()
  const [lista, setLista] = useState(null)
  const [tipo, setTipo] = useState('recordatorio_1')
  const [estado, setEstado] = useState('pendiente')
  const [cola, setCola] = useState(null)
  const desp = useDesplegable()

  useEffect(() => { api('/comunicacion').then(setLista) }, [version])

  const hoy = new Date()
  const fechas = { recordatorio_1: proximoHabil(hoy), recordatorio_7: sumarDias(hoy, 7) }
  const de = (t, e) => (lista || []).filter((m) => m.tipo === t && m.estado === e)
  const visibles = de(tipo, estado)
  const pendientes = de(tipo, 'pendiente')

  const marcar = async (m, e) => { await api(`/mensajes/${m.id}/estado`, { method: 'POST', body: { estado: e } }); refrescar() }
  const enviar = async (m, texto = m.texto) => {
    if (texto !== m.texto) await api(`/mensajes/${m.id}`, { method: 'PUT', body: { texto } })
    window.open(linkWhatsApp(m.telefono, texto), '_blank')
    await marcar(m, 'enviado')
    toast(`Recordatorio enviado a ${m.cita.paciente.nombre}.`)
  }
  const confirmar = async (m) => {
    try {
      await api(`/citas/${m.cita_id}/accion`, { method: 'POST', body: { accion: 'confirmar', motivo: 'Respondió al recordatorio de WhatsApp' } })
      toast(`${m.cita.paciente.nombre} confirmó su asistencia.`); refrescar()
    } catch (e) { toast(e.problemas[0], 'error') }
  }

  return (
    <>
      <TituloPagina titulo="Comunicación" descripcion="Recordatorios por WhatsApp a 7 días y a 1 día de cada cita">
          <button className="btn whatsapp" disabled={!pendientes.length} onClick={() => setCola(pendientes)}>
            <Send size={16} /> Enviar<span className="solo-web-inline"> pendientes</span> ({pendientes.length})
          </button>
      </TituloPagina>

      <div className="aviso" style={{ marginBottom: 18 }}>
        <Sparkles size={16} />
        <span>Envío manual sin costo: cada botón abre WhatsApp con el mensaje escrito y tú presionas enviar. <b>Plan Plus:</b> envío automático con la API de WhatsApp Business.</span>
      </div>

      <div className="card agenda-card">
        <div className="agenda-cab">
          <div className="card-h">
            <div>
              <h3>Clientes a notificar</h3>
              <p>Toca un cliente para escoger el mensaje y ver su historial · ⋮ para enviar, omitir o marcar la confirmación</p>
            </div>
            <div className="der">
              <div className="seg seg-estado">
                {[['pendiente', 'Por enviar'], ['enviado', 'Enviados'], ['omitido', 'Omitidos']].map(([e, l]) => (
                  <button key={e} className={estado === e ? 'on' : ''} onClick={() => { setEstado(e); desp.cerrar() }}>
                    {l} <span className="seg-n">{de(tipo, e).length}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
          <div className="filtros-chips">
            {[['recordatorio_1', 'Mañana'], ['recordatorio_7', 'En 7 días']].map(([t, l]) => (
              <button key={t} className={`chip-filtro ${tipo === t ? 'on' : ''}`} onClick={() => { setTipo(t); desp.cerrar() }}>
                {l} · {fechaCorta(isoDia(fechas[t]))} <span>{de(t, 'pendiente').length}</span>
              </button>
            ))}
          </div>
          <div className="com-fila al-head"><span>Cliente</span><span>Cita</span><span>Hora</span><span>Estado de la cita</span><span /></div>
        </div>
        {lista === null && <div className="vacio">Preparando recordatorios…</div>}
        <ListaDesplegable d={desp} className="agenda-lista">
          {visibles.map((m) => (
            <ItemDesplegable key={m.id} d={desp} id={m.id} className="com-fila"
              acciones={<MenuMensaje m={m} onEnviar={() => enviar(m)} onOmitir={() => marcar(m, 'omitido')}
                onRestaurar={() => marcar(m, 'pendiente')} onConfirmar={() => confirmar(m)} />}
              fila={<>
                <span className="cf-pac"><b>{m.cita?.paciente.nombre} <Idioma idioma={m.idioma || m.cita?.paciente.idioma} /></b><small>{m.cita?.especialista.nombre}</small></span>
                <span className="cf-cita">{fechaCorta(m.cita_inicio)}</span>
                <span className="cf-hora">{hora(m.cita_inicio)}</span>
                <span className="cf-est">{m.cita && <ChipEstado estado={m.cita.estado} />}</span>
              </>}>
              <Cliente m={m} onEnviar={(texto) => enviar(m, texto)} />
            </ItemDesplegable>
          ))}
        </ListaDesplegable>
        {lista && visibles.length === 0 && (
          <div className="vacio">{estado === 'pendiente' ? 'No hay recordatorios por enviar para esta fecha. ¡Todo al día!' : 'Nada por aquí todavía.'}</div>
        )}
      </div>

      {cola && <ColaEnvio cola={cola} onCerrar={() => { setCola(null); refrescar() }} />}
    </>
  )
}

function MenuMensaje({ m, onEnviar, onOmitir, onRestaurar, onConfirmar }) {
  const [abierto, setAbierto] = useState(false)
  const ref = useClickFuera(useCallback(() => setAbierto(false), []))
  const hacer = (f) => { setAbierto(false); f() }
  return (
    <div className="menu-wrap" ref={ref}>
      <button className="icon-btn" onClick={() => setAbierto(!abierto)} aria-label="Opciones del recordatorio"><MoreVertical size={18} /></button>
      {abierto && (
        <div className="menu">
          {m.estado === 'pendiente' && <button onClick={() => hacer(onEnviar)}><MessageCircle size={16} /> Enviar ahora</button>}
          {m.estado === 'pendiente' && <button onClick={() => hacer(onOmitir)}><SkipForward size={16} /> Omitir</button>}
          {m.estado !== 'pendiente' && <button onClick={() => hacer(onRestaurar)}><Undo2 size={16} /> Volver a por enviar</button>}
          <button disabled={m.cita?.estado !== 'por_confirmar'} onClick={() => hacer(onConfirmar)}><CheckCheck size={16} /> Paciente confirmó</button>
        </div>
      )}
    </div>
  )
}

/** Cliente desplegado: información, mensajes para escoger, resumen de citas y línea de tiempo (sin notas). */
function Cliente({ m, onEnviar }) {
  const [d] = usePaciente(m.cita.paciente.id)
  const opciones = m.opciones_mensaje || []
  const [codigo, setCodigo] = useState(m.plantilla)
  const [texto, setTexto] = useState(m.texto)
  const elegir = (o) => { setCodigo(o.codigo); setTexto(o.texto) }
  return (
    <div className="caso">
      <section className="seccion">
        <h4 className="seccion-t">Información general</h4>
        {d && <InfoPaciente p={d.paciente} />}
      </section>
      <section className="seccion">
        <h4 className="seccion-t">Mensaje</h4>
        <div className="opciones-msj">
          {opciones.map((o) => (
            <button key={o.codigo} className={`opcion-msj ${codigo === o.codigo ? 'on' : ''}`} onClick={() => elegir(o)}>
              <b>{o.nombre}</b>
              <span>{o.texto.split('\n')[0]}</span>
            </button>
          ))}
        </div>
        <textarea className="input wa-texto" value={texto} onChange={(e) => setTexto(e.target.value)} rows={8} disabled={m.estado !== 'pendiente'} />
        {m.estado === 'pendiente'
          ? <button className="btn whatsapp" style={{ alignSelf: 'flex-start' }} onClick={() => onEnviar(texto)}><MessageCircle size={16} /> Abrir WhatsApp y marcar enviado</button>
          : <span className="tenue">Enviado {m.enviado?.replace('T', ' ')} por {m.enviado_por}</span>}
      </section>
      {d && (
        <>
          <section className="seccion">
            <h4 className="seccion-t">Total de citas</h4>
            <Resumen d={d} />
          </section>
          <section className="seccion">
            <h4 className="seccion-t">Línea de tiempo</h4>
            <Linea d={d} pacienteId={m.cita.paciente.id} conNotas={false} />
          </section>
        </>
      )}
    </div>
  )
}

/** Envío guiado: el navegador solo permite abrir una ventana por clic, así que se envían uno por uno. */
function ColaEnvio({ cola, onCerrar }) {
  const [i, setI] = useState(0)
  const [enviados, setEnviados] = useState(0)
  const m = cola[i]
  const enviar = async () => {
    window.open(linkWhatsApp(m.telefono, m.texto), '_blank')
    await api(`/mensajes/${m.id}/estado`, { method: 'POST', body: { estado: 'enviado' } })
    setEnviados(enviados + 1); setI(i + 1)
  }
  if (!m) {
    return (
      <Modal titulo="Envío terminado" onCerrar={onCerrar} pie={<button className="btn primario" onClick={onCerrar}>Listo</button>}>
        <p style={{ margin: 0 }}>Se abrieron <b>{enviados}</b> conversaciones de WhatsApp con el mensaje listo. Recuerda marcar
          "Paciente confirmó" cuando respondan.</p>
      </Modal>
    )
  }
  return (
    <Modal titulo={`Enviar pendientes · ${i + 1} de ${cola.length}`} subtitulo={`${m.tipo_nombre} · ${m.cita?.paciente.nombre} · ${m.telefono}`}
      onCerrar={onCerrar}
      pie={<>
        <button className="btn" onClick={() => setI(i + 1)}><SkipForward size={15} /> Saltar</button>
        <button className="btn whatsapp" onClick={enviar}><MessageCircle size={16} /> Abrir WhatsApp y marcar enviado</button>
      </>}>
      <div className="barra" style={{ background: 'var(--gris-bg)', margin: 0 }}><i style={{ width: `${(i / cola.length) * 100}%` }} /></div>
      <div className="wa-texto input" style={{ height: 'auto' }}>{m.texto}</div>
      <span className="tenue">WhatsApp se abre en otra pestaña con el texto escrito; presiona enviar allí y vuelve para el siguiente.</span>
    </Modal>
  )
}
