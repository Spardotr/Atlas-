export type Role = 'visitante' | 'estudiante' | 'director' | 'vicedecanatura'

// The prototype (Vercel, simulated data) keeps its ten areas. The connected catalog adds five more
// (backend migration 008), so the extra ones are only offered when the data comes from the API.
const AREAS_PROTOTIPO = [
  'Inteligencia artificial',
  'Robótica y control',
  'Ingeniería de software',
  'Redes y telecomunicaciones',
  'Energía y sostenibilidad',
  'Bioingeniería',
  'Ciencia de datos',
  'Electrónica',
  'Materiales',
  'Estructuras y construcción',
] as const
const AREAS_API = [
  'Agroindustria y biosistemas',
  'Ambiente y recursos hídricos',
  'Procesos químicos y bioprocesos',
  'Educación y divulgación científica',
  'Gestión industrial y logística',
] as const
export type Area = (typeof AREAS_PROTOTIPO)[number] | (typeof AREAS_API)[number]
export const AREAS: readonly Area[] =
  import.meta.env.VITE_DATA_SOURCE === 'api' ? [...AREAS_PROTOTIPO, ...AREAS_API] : AREAS_PROTOTIPO

export const PROGRAMAS = [
  'Ingeniería de Sistemas y Computación',
  'Ingeniería Eléctrica',
  'Ingeniería Electrónica',
  'Ingeniería Mecánica',
  'Ingeniería Mecatrónica',
  'Ingeniería Civil',
  'Ingeniería Industrial',
  'Ingeniería Química',
  'Ingeniería Agrícola',
] as const

export const DISPONIBILIDADES = ['Menos de 5 h por semana', 'Entre 5 y 10 h por semana', 'Más de 10 h por semana'] as const

export interface Contacto {
  telefono?: string
  whatsapp?: string
  publicarTelefono: boolean
  publicarWhatsapp: boolean
}

export interface Convocatoria {
  id?: string // solo con datos reales: identificador de la convocatoria en el backend
  abierta: boolean
  cierre: string // ISO yyyy-mm-dd; se cierra sola a las 23:59 de ese día
  cupos: number
  aceptados: number
}

export type CategoriaMinciencias = 'A1' | 'A' | 'B' | 'C' | 'Reconocido' | 'No aplica'

export interface Semillero {
  id: string
  nombre: string
  descripcion: string
  linea: string
  tipo?: 'semillero' | 'grupo' // sin dato (modo simulado) es un semillero; los grupos de investigación solo vienen de la API
  categoriaMinciencias?: CategoriaMinciencias // solo grupos de investigación; sin dato es «Sin información»
  area: Area
  director: { nombre: string; correo: string }
  requisitos: string
  convocatoria: Convocatoria
  estadoFicha: 'Verificada' | 'Precargada'
  actualizadoEn: string // ISO yyyy-mm-dd
  contacto?: Contacto
  sitioWeb?: string // URL https opcional
  logo?: string // imagen (data URL) opcional
  trabajos?: Trabajo[] // ponencias y trabajos de los estudiantes; solo en la versión conectada y en el detalle de la ficha
}

export const TIPOS_TRABAJO = ['Ponencia', 'Póster', 'Artículo', 'Trabajo de grado', 'Software', 'Otro'] as const
export type TipoTrabajo = (typeof TIPOS_TRABAJO)[number]

/** Ponencia o trabajo de estudiantes que el director publica en la ficha. */
export interface Trabajo {
  id: string
  tipo: TipoTrabajo
  titulo: string
  evento?: string
  anio: number
  enlace?: string
  /** Nombres de los autores: el público solo los ve si los autores autorizaron; el director siempre. */
  autores?: string
  /** Solo lo conoce el director: «Los autores autorizaron publicar su nombre». */
  publicarAutores?: boolean
}

export type DatosTrabajo = Omit<Trabajo, 'id'>

export interface Perfil {
  correo: string
  nombre: string
  programa: string
  semestre: string
  mayorEdadAt: string // ISO datetime
}

export type FinalidadAut = 'postulacion' | 'avisos'

export interface Autorizacion {
  id: string
  correo: string
  finalidad: FinalidadAut
  version: string
  fechaHora: string
  estado: 'Vigente' | 'Revocada'
  revocadaAt?: string
}

/** «En revisión» solo existe con datos reales (HU-23). */
export type EstadoPostulacion = 'Enviada' | 'En revisión' | 'Aceptada' | 'Rechazada' | 'Retirada'

export interface Postulacion {
  id: string
  numero: string
  semilleroId: string
  correo: string
  nombre: string
  programa: string
  semestre: string
  disponibilidad: string
  mensaje: string
  fechaEnvio: string
  periodo: '2026-2' | '2026-1'
  estado: EstadoPostulacion
  decisionAt?: string
  cambioEstadoAt?: string // solo con datos reales: fecha del último cambio de estado (HU-23)
  autorizacionId: string | null
  revisada: boolean
}

export interface CorreoSimulado {
  id: string
  para: string
  asunto: string
  cuerpo: string
  enlace?: { texto: string; to: string }
  fechaHora: string
}

export interface Sesion {
  correo: string
  nombre: string
  role: Exclude<Role, 'visitante'>
  semilleroId?: string
  /** Foto de perfil de Google. Solo la ve su dueño; si no hay o no carga, se muestran las iniciales. */
  foto?: string
}

/** Indicadores agregados de GET /metrics (HU-24 a HU-27). Sin nombres ni correos. */
export interface Metricas {
  crecimiento: {
    periodoActual: string
    periodoAnterior: string
    actual: number
    anterior: number
    variacion: number | null
    bajoMeta: boolean | null
    meta: number
  }
  fichas: { total: number; verificadas: number; porcentaje: number | null; meta: number; desactualizadas: number }
  autorizacion: { periodo: string; total: number; autorizadas: number; porcentaje: number | null; meta: number; sinAutorizacion: number; alerta: boolean }
  /** HU-27: un mes sin postulaciones medidas no tiene porcentaje. */
  respuesta: { meta: number; meses: { mes: string; medidas: number; aTiempo: number | null; tarde: number | null; alerta: boolean }[] }
}

/** Aviso activo para la próxima convocatoria de un semillero (HU-13). Solo existe con datos reales. */
export interface AvisoConvocatoria {
  semilleroId: string
  semillero: string
  fechaHora: string
}

export interface AccesoBitacora {
  quien: string
  cuando: string
  postulacionId: string
}

export const VICEDECANATURA_CORREO = 'vicedecanatura.demo@unal.edu.co'
export const VERSION_AVISO = 'v1.0'
export const PERIODO_ACTUAL = '2026-2'
export const PERIODO_ANTERIOR = '2026-1'
