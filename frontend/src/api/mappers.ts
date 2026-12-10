/** Traduce las respuestas de la API (claves en inglés) a los tipos que usan las pantallas. */
import type {
  Area,
  Autorizacion,
  CategoriaMinciencias,
  AvisoConvocatoria,
  EstadoPostulacion,
  Metricas,
  Perfil,
  Postulacion,
  Role,
  Semillero,
  Sesion,
} from '../types'
import type { DatosTrabajo, TipoTrabajo, Trabajo } from '../types'
import { nombreDesdeCorreo } from '../lib/utils'

export interface ApiCall {
  id: string
  seedbed_id: string
  term: string
  status: 'open' | 'closed'
  closes_on: string
  seats: number
  accepted?: number
}

export interface ApiSeedbed {
  id: string
  kind?: 'seedbed' | 'research_group'
  minciencias_category?: 'A1' | 'A' | 'B' | 'C' | 'recognized' | 'not_applicable' | null
  name: string
  area: string
  presentation: string | null
  requirements: string | null
  research_lines: string[]
  director: { name: string | null; email: string }
  record_status: 'preloaded' | 'verified'
  updated_at: string
  contact: { phone: string | null; whatsapp: string | null }
  contact_settings?: { phone: string | null; phone_public: boolean; whatsapp: string | null; whatsapp_public: boolean }
  call: ApiCall | null
  /** Solo en el detalle (GET /seedbeds/{id}). */
  products?: ApiProduct[]
}

export type ApiProductType = 'talk' | 'poster' | 'article' | 'thesis' | 'software' | 'other'

export interface ApiProduct {
  id: string
  product_type: ApiProductType
  title: string
  venue: string | null
  year: number
  url: string | null
  authors: string | null
  authors_public?: boolean
}

const TIPOS_DE_API: Record<ApiProductType, TipoTrabajo> = {
  talk: 'Ponencia',
  poster: 'Póster',
  article: 'Artículo',
  thesis: 'Trabajo de grado',
  software: 'Software',
  other: 'Otro',
}

export function aTrabajo(p: ApiProduct): Trabajo {
  return {
    id: p.id,
    tipo: TIPOS_DE_API[p.product_type],
    titulo: p.title,
    evento: p.venue ?? undefined,
    anio: p.year,
    enlace: p.url ?? undefined,
    autores: p.authors ?? undefined,
    publicarAutores: p.authors_public,
  }
}

/** Cuerpo de POST /seedbeds/{id}/products y PATCH /products/{id}: asigna todos los campos. */
export function aProductoApi(t: DatosTrabajo): Omit<ApiProduct, 'id'> {
  const tipo = (Object.keys(TIPOS_DE_API) as ApiProductType[]).find((k) => TIPOS_DE_API[k] === t.tipo) ?? 'other'
  const autores = t.autores?.trim() || null
  return {
    product_type: tipo,
    title: t.titulo.trim(),
    venue: t.evento?.trim() || null,
    year: t.anio,
    url: t.enlace?.trim() || null,
    authors: autores,
    authors_public: !!autores && !!t.publicarAutores,
  }
}

export interface ApiPage<T> {
  items: T[]
  page: number
  page_size: number
  total: number
}

export interface ApiProfile {
  id: string
  email: string
  full_name: string | null
  program: string | null
  semester: number | null
  role: 'student' | 'director' | 'vice_dean'
  adult_declared_at: string | null
}

export interface ApiMe extends ApiProfile {
  seedbeds: { id: string; name: string }[]
  picture?: string | null
}

export interface ApiConsent {
  id: string
  purpose: 'application' | 'notices'
  notice_version: string
  granted_at: string
  revoked_at: string | null
  status: 'valid' | 'revoked'
}

export interface ApiStudentApplication {
  id: string
  number: string
  status: string
  submitted_at: string
  decided_at: string | null
  status_changed_at: string
  availability: string | null
  motivation: string | null
  term: string
  seedbed: { id: string; name: string | null }
}

export interface ApiCallAlert {
  seedbed: { id: string; name: string | null }
  created_at: string
}

export interface ApiMyData {
  profile: ApiProfile
  consents: ApiConsent[]
  applications: ApiStudentApplication[]
  call_alerts: ApiCallAlert[]
}

export interface ApiDirectorApplication {
  id: string
  number: string
  status: string
  submitted_at: string
  decided_at: string | null
  status_changed_at: string
  term: string
  form: { full_name: string | null; program: string | null; semester: number | null; availability: string | null; motivation: string | null } | null
}

export interface ApiMetrics {
  application_growth: {
    current_term: string
    previous_term: string
    current: number
    previous: number
    variation_pct: number | null
    goal_pct: number
    below_goal: boolean | null
  }
  verified_records: { total: number; verified: number; verified_pct: number | null; goal_pct: number; stale_count: number }
  authorized_applications: {
    term: string
    total: number
    authorized: number
    authorized_pct: number | null
    goal_pct: number
    unauthorized_count: number
    alert: boolean
  }
  response_time: {
    goal_pct: number
    months: { month: string; measured: number; on_time_pct: number | null; late_pct: number | null; kri1_alert: boolean }[]
  }
}

const ROLES: Record<ApiProfile['role'], Exclude<Role, 'visitante'>> = {
  student: 'estudiante',
  director: 'director',
  vice_dean: 'vicedecanatura',
}

const ESTADOS: Record<string, EstadoPostulacion> = {
  submitted: 'Enviada',
  in_review: 'En revisión',
  accepted: 'Aceptada',
  rejected: 'Rechazada',
  withdrawn: 'Retirada',
}

const FECHA_BOGOTA = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota' })

/** Fecha AAAA-MM-DD en hora de Bogotá. */
export function fechaBogota(iso: string): string {
  return FECHA_BOGOTA.format(new Date(iso))
}

const HORA_BOGOTA = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/Bogota', dateStyle: 'short', timeStyle: 'medium' })

/**
 * Fecha y hora de Bogotá sin zona (AAAA-MM-DDTHH:mm:ss). Las pantallas toman el día del texto y la hora del
 * navegador: así el día y la hora coinciden, aunque la API responda en UTC o el navegador esté en otra zona.
 */
export function horaBogota(iso: string): string {
  return HORA_BOGOTA.format(new Date(iso)).replace(' ', 'T')
}

export function aEstado(status: string): EstadoPostulacion {
  return ESTADOS[status] ?? 'Enviada'
}

export function semestreTexto(n: number | null | undefined): string {
  if (n == null) return ''
  return n >= 10 ? '10 o más' : String(n)
}

export function semestreNumero(texto: string): number {
  return texto === '10 o más' ? 10 : Number(texto)
}

const CATEGORIAS_MINCIENCIAS: Record<NonNullable<ApiSeedbed['minciencias_category']>, CategoriaMinciencias> = {
  A1: 'A1',
  A: 'A',
  B: 'B',
  C: 'C',
  recognized: 'Reconocido',
  not_applicable: 'No aplica',
}

export function aSemillero(s: ApiSeedbed): Semillero {
  const ajustes = s.contact_settings
  const telefono = ajustes ? ajustes.phone : s.contact.phone
  const whatsapp = ajustes ? ajustes.whatsapp : s.contact.whatsapp
  return {
    id: s.id,
    tipo: s.kind === 'research_group' ? 'grupo' : 'semillero',
    categoriaMinciencias: s.minciencias_category ? CATEGORIAS_MINCIENCIAS[s.minciencias_category] : undefined,
    nombre: s.name,
    descripcion: s.presentation ?? '',
    linea: s.research_lines.join('; '),
    area: s.area as Area,
    director: { nombre: s.director.name ?? '', correo: s.director.email },
    requisitos: s.requirements ?? '',
    trabajos: s.products?.map(aTrabajo),
    convocatoria: s.call
      ? { id: s.call.id, abierta: s.call.status === 'open', cierre: s.call.closes_on, cupos: s.call.seats, aceptados: s.call.accepted ?? 0 }
      : { abierta: false, cierre: fechaBogota(new Date().toISOString()), cupos: 0, aceptados: 0 },
    estadoFicha: s.record_status === 'verified' ? 'Verificada' : 'Precargada',
    actualizadoEn: fechaBogota(s.updated_at),
    contacto:
      telefono || whatsapp
        ? {
            telefono: telefono ?? undefined,
            whatsapp: whatsapp ?? undefined,
            // La API solo entrega al público los números autorizados (HU-04); el director ve sus ajustes.
            publicarTelefono: ajustes ? ajustes.phone_public : !!telefono,
            publicarWhatsapp: ajustes ? ajustes.whatsapp_public : !!whatsapp,
          }
        : undefined,
  }
}

export function aSesion(me: ApiMe): Sesion {
  return {
    correo: me.email,
    nombre: me.full_name ?? nombreDesdeCorreo(me.email),
    role: ROLES[me.role],
    semilleroId: me.seedbeds[0]?.id,
    foto: me.picture ?? undefined,
  }
}

/** Sin declaración de mayoría de edad no hay perfil de postulación (HU-15), igual que en el prototipo. */
export function aPerfil(p: ApiProfile): Perfil | null {
  if (!p.adult_declared_at) return null
  return {
    correo: p.email,
    nombre: p.full_name ?? '',
    programa: p.program ?? '',
    semestre: semestreTexto(p.semester),
    mayorEdadAt: horaBogota(p.adult_declared_at),
  }
}

export function aAutorizacion(c: ApiConsent, correo: string): Autorizacion {
  return {
    id: c.id,
    correo,
    finalidad: c.purpose === 'application' ? 'postulacion' : 'avisos',
    version: c.notice_version,
    fechaHora: horaBogota(c.granted_at),
    estado: c.status === 'valid' ? 'Vigente' : 'Revocada',
    revocadaAt: c.revoked_at ? horaBogota(c.revoked_at) : undefined,
  }
}

export function aAviso(a: ApiCallAlert): AvisoConvocatoria {
  return { semilleroId: a.seedbed.id, semillero: a.seedbed.name ?? '', fechaHora: horaBogota(a.created_at) }
}

export function aPostulacionDeEstudiante(a: ApiStudentApplication, perfil: ApiProfile): Postulacion {
  return {
    id: a.id,
    numero: a.number,
    semilleroId: a.seedbed.id,
    correo: perfil.email,
    // Los datos personales se leen del perfil: una corrección se ve en todas las postulaciones (HU-34).
    nombre: perfil.full_name ?? '',
    programa: perfil.program ?? '',
    semestre: semestreTexto(perfil.semester),
    disponibilidad: a.availability ?? '',
    mensaje: a.motivation ?? '',
    fechaEnvio: horaBogota(a.submitted_at),
    periodo: a.term as Postulacion['periodo'],
    estado: aEstado(a.status),
    decisionAt: a.decided_at ? horaBogota(a.decided_at) : undefined,
    cambioEstadoAt: horaBogota(a.status_changed_at),
    autorizacionId: 'registrada',
    revisada: true,
  }
}

export function aPostulacionDeDirector(a: ApiDirectorApplication, semilleroId: string): Postulacion {
  return {
    id: a.id,
    numero: a.number,
    semilleroId,
    correo: '', // el director solo ve los datos del formulario (HU-19)
    nombre: a.form?.full_name ?? '',
    programa: a.form?.program ?? '',
    semestre: semestreTexto(a.form?.semester),
    disponibilidad: a.form?.availability ?? '',
    mensaje: a.form?.motivation ?? '',
    fechaEnvio: horaBogota(a.submitted_at),
    periodo: a.term as Postulacion['periodo'],
    estado: aEstado(a.status),
    decisionAt: a.decided_at ? horaBogota(a.decided_at) : undefined,
    cambioEstadoAt: horaBogota(a.status_changed_at),
    autorizacionId: 'registrada',
    revisada: a.status !== 'submitted',
  }
}

export function aMetricas(m: ApiMetrics): Metricas {
  const g = m.application_growth
  const v = m.verified_records
  const a = m.authorized_applications
  return {
    crecimiento: {
      periodoActual: g.current_term,
      periodoAnterior: g.previous_term,
      actual: g.current,
      anterior: g.previous,
      variacion: g.variation_pct,
      bajoMeta: g.below_goal,
      meta: g.goal_pct,
    },
    fichas: { total: v.total, verificadas: v.verified, porcentaje: v.verified_pct, meta: v.goal_pct, desactualizadas: v.stale_count },
    autorizacion: {
      periodo: a.term,
      total: a.total,
      autorizadas: a.authorized,
      porcentaje: a.authorized_pct,
      meta: a.goal_pct,
      sinAutorizacion: a.unauthorized_count,
      alerta: a.alert,
    },
    respuesta: {
      meta: m.response_time.goal_pct,
      meses: m.response_time.months.map((x) => ({
        mes: x.month,
        medidas: x.measured,
        aTiempo: x.on_time_pct,
        tarde: x.late_pct,
        alerta: x.kri1_alert,
      })),
    },
  }
}
