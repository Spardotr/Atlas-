import { createContext, useContext } from 'react'
import type {
  AccesoBitacora,
  Area,
  Autorizacion,
  AvisoConvocatoria,
  CorreoSimulado,
  DatosTrabajo,
  FinalidadAut,
  Metricas,
  Perfil,
  Postulacion,
  Role,
  Semillero,
  Sesion,
} from './types'

export interface DatosPostulacion {
  nombre: string
  programa: string
  semestre: string
  disponibilidad: string
  mensaje: string
}

export interface Toast {
  id: string
  texto: string
}

export type ResultadoIngreso = { ok: boolean; error?: 'dominio' | 'vacio'; role?: Role }

/**
 * Fuente de datos de la interfaz. Hay dos implementaciones con el mismo contrato:
 * - 'mock' (src/store.tsx): datos simulados en memoria; la usa el prototipo publicado en Vercel y las pruebas.
 * - 'api' (src/api/ApiStore.tsx): datos reales del backend (PostgreSQL).
 */
export interface Store {
  modo: 'mock' | 'api'
  opcionesLogin: { google: boolean; devLogin: boolean }
  role: Role
  sesion: Sesion | null
  perfil: Perfil | null
  semilleros: Semillero[]
  /** Áreas con al menos un semillero (HU-03). Con null, como en el prototipo, se muestran todas. */
  areasConSemilleros: readonly Area[] | null
  postulaciones: Postulacion[]
  autorizaciones: Autorizacion[]
  /** Avisos de convocatoria activos (HU-13). El prototipo no los tiene. */
  avisos: AvisoConvocatoria[]
  metricas: Metricas | null
  correos: CorreoSimulado[]
  bitacora: AccesoBitacora[]
  toasts: Toast[]
  showHU: boolean
  setShowHU: (v: boolean) => void
  privacidadOk: boolean
  aceptarPrivacidad: () => void
  toast: (texto: string) => void
  loginAs: (correo: string) => Promise<ResultadoIngreso>
  logout: () => void
  declararMayorEdad: () => void | Promise<void>
  autorizar: (finalidad: FinalidadAut) => Promise<Autorizacion | null>
  autorizacionVigente: (finalidad: FinalidadAut) => Autorizacion | undefined
  revocar: (autId: string) => void
  pedirAviso: (semilleroId: string) => Promise<boolean>
  cancelarAviso: (semilleroId: string) => Promise<void>
  enviarPostulacion: (semilleroId: string, datos: DatosPostulacion) => Promise<Postulacion | null>
  abrirPostulacion: (id: string) => void
  decidir: (id: string, estado: 'Aceptada' | 'Rechazada') => void
  retirarPostulacion: (id: string) => void
  actualizarSemillero: (id: string, patch: Partial<Semillero>) => void
  actualizarConvocatoria: (id: string, patch: Partial<Semillero['convocatoria']>) => void
  reclamarFicha: (id: string) => void
  /** Lee el detalle de una ficha (con sus trabajos). El prototipo no lo necesita. */
  cargarFicha: (id: string) => Promise<void>
  /** Publica (sin id) o corrige (con id) una ponencia o trabajo. El prototipo no los tiene. */
  guardarTrabajo: (semilleroId: string, datos: DatosTrabajo, id?: string) => Promise<boolean>
  borrarTrabajo: (semilleroId: string, id: string) => Promise<boolean>
  actualizarPerfil: (patch: Partial<Pick<Perfil, 'nombre' | 'programa' | 'semestre'>>) => void
  eliminarPerfil: () => void
  resetear: () => void
}

export const StoreContext = createContext<Store | null>(null)

export function useStore(): Store {
  const s = useContext(StoreContext)
  if (!s) throw new Error('useStore fuera de StoreProvider')
  return s
}
