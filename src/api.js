/* ==================================================================
 * EL "TELÉFONO" ENTRE LA PANTALLA Y EL BACKEND.
 * La función api('/citas') llama al backend (Python) y devuelve su respuesta.
 * - Agrega en cada llamada el token de la sesión y la sede elegida, para que el backend sepa quién pregunta.
 * - Si el backend responde con error, lo convierte en un ApiError con la lista de "problemas" para mostrarla.
 * La sesión se guarda en localStorage (memoria del navegador) para no tener que ingresar cada vez.
 * ================================================================== */
// Cliente del backend.
// Personal: token del ingreso con correo y clave (Authorization) + sede elegida (X-Sede).
// Paciente (portal): token propio en X-Paciente.
const CLAVE = 'blissens_sesion'
const CLAVE_PACIENTE = 'blissens_paciente'

export const sesion = {
  leer: () => JSON.parse(localStorage.getItem(CLAVE) || 'null'),
  guardar: (s) => localStorage.setItem(CLAVE, JSON.stringify(s)),
  cerrar: () => localStorage.removeItem(CLAVE),
}

export const sesionPaciente = {
  leer: () => localStorage.getItem(CLAVE_PACIENTE),
  guardar: (t) => localStorage.setItem(CLAVE_PACIENTE, t),
  cerrar: () => localStorage.removeItem(CLAVE_PACIENTE),
}

export class ApiError extends Error {
  constructor(problemas, status) {
    super(problemas.join(' '))
    this.problemas = problemas
    this.status = status
  }
}

/** Descarga un archivo del backend (con la sesión) y lo guarda en el computador. */
export async function descargar(ruta, params = {}) {
  const s = sesion.leer()
  const qs = '?' + new URLSearchParams(params)
  const r = await fetch('/api' + ruta + qs, { headers: { Authorization: `Bearer ${s?.token}`, 'X-Sede': s?.sede || '' } })
  if (!r.ok) throw new ApiError(['No se pudo descargar el archivo.'], r.status)
  const nombre = (r.headers.get('Content-Disposition') || '').match(/filename="(.+)"/)?.[1] || 'descarga'
  const url = URL.createObjectURL(await r.blob())
  const a = document.createElement('a')
  a.href = url; a.download = nombre; document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
  return nombre
}

export async function api(ruta, { method = 'GET', body, params, paciente = false } = {}) {
  const s = sesion.leer()
  const qs = params ? '?' + new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '')) : ''
  const headers = { 'Content-Type': 'application/json' }
  if (paciente) {
    const t = sesionPaciente.leer()
    if (t) headers['X-Paciente'] = t
  } else if (s?.token) {
    headers.Authorization = `Bearer ${s.token}`
    if (s.sede) headers['X-Sede'] = s.sede
  }
  const r = await fetch('/api' + ruta + qs, { method, headers, body: body ? JSON.stringify(body) : undefined })
  if (!r.ok) {
    let det
    try { det = (await r.json()).detail } catch { det = r.statusText }
    let problemas
    if (det && det.problemas) problemas = det.problemas
    else if (Array.isArray(det)) problemas = det.map((d) => `${d.loc?.slice(-1)[0]}: ${d.msg}`)
    else problemas = [String(det || 'Error del servidor')]
    throw new ApiError(problemas, r.status)
  }
  return r.json()
}
