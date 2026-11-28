/* ==================================================================
 * HERRAMIENTAS PEQUEÑAS QUE SE USAN EN TODAS PARTES.
 * Funciones para escribir fechas en español ("viernes, 27 de noviembre de 2026"), sumar días,
 * sacar la hora de un texto, nombres de los estados de una cita, colores, y armar enlaces de WhatsApp.
 * ================================================================== */
const DIAS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado']
const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']

export const aFecha = (s) => new Date(s.length === 10 ? s + 'T00:00' : s)
export const pad = (n) => String(n).padStart(2, '0')
export const isoDia = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
export const isoMin = (d) => `${isoDia(d)}T${pad(d.getHours())}:${pad(d.getMinutes())}`
export const sumarDias = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x }
export const lunesDe = (d) => { const x = new Date(d); x.setHours(0, 0, 0, 0); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x }
export const hora = (s) => s.slice(11, 16)
export const minutos = (hhmm) => { const [h, m] = hhmm.split(':').map(Number); return h * 60 + m }
export const fechaLarga = (d) => { d = typeof d === 'string' ? aFecha(d) : d; return `${DIAS[d.getDay()]}, ${d.getDate()} de ${MESES[d.getMonth()]} de ${d.getFullYear()}` }
export const fechaCorta = (s) => { const d = aFecha(s); return `${DIAS[d.getDay()].slice(0, 3)} ${d.getDate()} ${MESES[d.getMonth()].slice(0, 3)}` }
export const fechaHora = (s) => s ? `${fechaCorta(s)} · ${hora(s)}` : '—'
export const mesAnio = (d) => `${MESES[d.getMonth()][0].toUpperCase()}${MESES[d.getMonth()].slice(1)} ${d.getFullYear()}`
export const capital = (t) => t ? t[0].toUpperCase() + t.slice(1) : t
export const iniciales = (n = '') => n.split(' ').filter((p) => !p.endsWith('.')).slice(0, 2).map((p) => p[0]).join('')
export const DIAS_CORTOS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']

export const ESTADOS = {
  por_confirmar: 'Por confirmar',
  confirmada: 'Confirmada',
  en_sala: 'En cita',
  atendida: 'Atendida',
  cancelada: 'Cancelada',
  no_asistio: 'No asistió',
}

export const DURACION_TIPO = { 'Valoración': 30, 'Control': 30, 'Diagnóstico': 60 }

// Enlace de WhatsApp con el mensaje ya escrito (sin costo de API)
export const linkWhatsApp = (telefono, texto) =>
  `https://wa.me/${telefono.replace(/\D/g, '')}?text=${encodeURIComponent(texto)}`

// Tono suave a partir del color del especialista
export const suave = (hex, a = 0.12) => {
  const n = parseInt(hex.slice(1), 16)
  return `rgba(${n >> 16}, ${(n >> 8) & 255}, ${n & 255}, ${a})`
}

// Colores de los motivos de gestión (Seguimiento y Pacientes)
export const COLOR_MOTIVO = {
  'Canceló': '#C8372D', 'No asistió': '#B8860B', 'Reagendó': '#2D6CDF', 'Sin iniciar tratamiento': '#7E57C2',
  'Inactivo (+3 meses)': '#5E6863', 'Abono pendiente': '#B4652A', 'Urgencia': '#B0123A', 'Lista de espera': '#2F6B57',
}
