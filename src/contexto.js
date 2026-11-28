/* ==================================================================
 * INFORMACIÓN COMPARTIDA Y ROLES.
 * useApp() da acceso, desde cualquier página, al usuario, la sede, el catálogo y funciones comunes
 * (mostrar un aviso, abrir el formulario de cita, abrir la ficha del paciente…).
 * esRecepcion, esEspecialista, esAdmin y esDueno responden "¿qué rol tiene quien está usando la app?".
 * ================================================================== */
import { createContext, useContext } from 'react'

// Contexto global de la app en su propio módulo: evita que la recarga en caliente lo deje en null
export const Ctx = createContext(null)
export const useApp = () => useContext(Ctx)

// Especialista (sin rol de recepción): no ve Inicio, Seguimiento ni Comunicación
// Los administradores (de sede y de organización) también atienden: trabajan como especialistas con opciones extra.
const roles = (cat) => cat?.usuario?.roles || []
export const esRecepcion = (cat) => roles(cat).includes('recepcionista')
export const esAdmin = (cat) => roles(cat).includes('admin_sede') || roles(cat).includes('dueno')
export const esDueno = (cat) => roles(cat).includes('dueno')
export const esEspecialista = (cat) => !esRecepcion(cat) && (roles(cat).includes('especialista') || esAdmin(cat))
export const rolDe = (cat) => (esDueno(cat) ? 'Administrador de organización' : esAdmin(cat) ? 'Administrador de sede'
  : esRecepcion(cat) ? 'Recepcionista' : 'Especialista')
