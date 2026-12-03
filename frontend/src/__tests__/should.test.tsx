import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import AppRoutes from '../App'
import { ApiStoreProvider } from '../api/ApiStore'
import { aPostulacionDeEstudiante, horaBogota, type ApiMe, type ApiSeedbed, type ApiStudentApplication } from '../api/mappers'
import { MockStoreProvider } from '../store'

// Historias Should (fases 10 y 11) con datos reales, sobre un backend simulado que registra cada llamada.

const FICHA: ApiSeedbed = {
  id: 's1',
  name: 'Robótica y Control Móvil',
  area: 'Robótica y control',
  presentation: null,
  requirements: null,
  research_lines: ['Navegación autónoma'],
  director: { name: 'Prof. Martín Salcedo', email: 'director.demo@unal.edu.co' },
  record_status: 'verified',
  updated_at: '2026-11-20T03:30:00+00:00',
  contact: { phone: null, whatsapp: null },
  call: { id: 'c1', seedbed_id: 's1', term: '2026-2', status: 'open', closes_on: '2099-12-04', seats: 5, accepted: 0 },
}
const MATERIALES: ApiSeedbed = { ...FICHA, id: 's2', name: 'Aleaciones Ligeras', area: 'Materiales', call: null }

const ANA: ApiMe = {
  id: 'u1',
  email: 'ana.perez@unal.edu.co',
  full_name: 'Ana Pérez',
  program: 'Ingeniería Civil',
  semester: 5,
  role: 'student',
  adult_declared_at: '2026-11-01T15:00:00+00:00',
  seedbeds: [],
  picture: null,
}
const DIRECTOR: ApiMe = { ...ANA, id: 'd1', email: 'director.demo@unal.edu.co', full_name: 'Prof. Martín Salcedo', role: 'director', seedbeds: [{ id: 's1', name: FICHA.name }] }
const SIN_SESION = { status: 401, body: { code: 'authentication_required', message: 'Debes iniciar sesión para continuar.', field: null } }

type Respuesta = { status: number; body?: unknown }
type Rutas = Record<string, Respuesta | ((body: unknown) => Respuesta)>

function backend(rutas: Rutas, fichas: ApiSeedbed[] = [FICHA, MATERIALES]) {
  const llamadas: string[] = []
  const todas: Rutas = {
    'GET /auth/options': { status: 200, body: { google: true, dev_login: false } },
    'GET /areas': { status: 200, body: { items: ['Robótica y control', 'Materiales'] } },
    'GET /seedbeds?page=1': { status: 200, body: { items: fichas, page: 1, page_size: 20, total: fichas.length } },
    'GET /me': SIN_SESION,
    ...rutas,
  }
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const clave = `${init?.method ?? 'GET'} ${url.replace('/api/v1', '')}`
    llamadas.push(clave)
    const r = todas[clave] ?? { status: 404, body: { code: 'not_found', message: 'No encontrado', field: null } }
    const { status, body } = typeof r === 'function' ? r(init?.body ? JSON.parse(String(init.body)) : undefined) : r
    return new Response(body === undefined ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
  }))
  return llamadas
}

function Ubicacion() {
  const l = useLocation()
  return <output data-testid="ubicacion">{l.pathname + l.search}</output>
}

function abrir(ruta: string) {
  return render(
    <MemoryRouter initialEntries={[ruta]}>
      <ApiStoreProvider>
        <AppRoutes />
        <Ubicacion />
      </ApiStoreProvider>
    </MemoryRouter>,
  )
}

const ubicacion = () => screen.getByTestId('ubicacion').textContent

afterEach(() => vi.unstubAllGlobals())

describe('HU-03: salida clara cuando la búsqueda no tiene resultados', () => {
  it('dice qué no encontró, conserva el término y enlaza solo áreas con semilleros', async () => {
    backend({})
    abrir('/?q=xyz')

    expect(await screen.findByText('No encontramos semilleros para «xyz»')).toBeInTheDocument()
    expect(screen.getByRole('combobox')).toHaveValue('xyz')
    const aviso = screen.getByText('No encontramos semilleros para «xyz»').closest('[role=status]') as HTMLElement
    const areas = within(aviso).getAllByRole('link')
    expect(areas.map((a) => a.textContent)).toEqual(['Robótica y control', 'Materiales'])

    await userEvent.click(within(aviso).getByRole('link', { name: 'Materiales' }))
    expect(await screen.findByRole('link', { name: /Aleaciones Ligeras/ })).toBeInTheDocument()
    expect(screen.getByRole('combobox')).toHaveValue('')
  })

  it('«Ver todos los semilleros» vuelve al catálogo completo', async () => {
    backend({})
    abrir('/?q=xyz&area=Materiales')

    await userEvent.click(await screen.findByRole('button', { name: 'Ver todos los semilleros' }))

    expect(ubicacion()).toBe('/')
    expect(screen.getByRole('link', { name: /Robótica y Control Móvil/ })).toBeInTheDocument()
  })

  it('muestra el término como texto, nunca como HTML', async () => {
    backend({})
    const { container } = abrir(`/?q=${encodeURIComponent('<img src=x onerror=alert(1)>')}`)

    expect(await screen.findByText(/No encontramos semilleros para «<img src=x/)).toBeInTheDocument()
    expect(container.querySelector('img[src="x"]')).toBeNull()
  })

  it('en el prototipo las áreas siguen siendo botones', async () => {
    render(
      <MemoryRouter initialEntries={['/?q=xyzxyz']}>
        <MockStoreProvider><AppRoutes /></MockStoreProvider>
      </MemoryRouter>,
    )
    const aviso = (await screen.findByText('No encontramos semilleros para «xyzxyz»')).closest('[role=status]') as HTMLElement
    expect(within(aviso).getByRole('button', { name: 'Materiales' })).toBeInTheDocument()
  })
})

describe('HU-10: instrucciones cuando falla el inicio de sesión', () => {
  it.each([
    ['domain_not_allowed', 'Solo puedes entrar con tu correo @unal.edu.co'],
    ['access_denied', 'Cancelaste el inicio de sesión.'],
    ['login_failed', 'No pudimos iniciar tu sesión. Intenta de nuevo.'],
    ['__proto__', 'No pudimos iniciar tu sesión. Intenta de nuevo.'],
  ])('explica el motivo %s en un diálogo, sin ayuda en los primeros fallos', async (codigo, mensaje) => {
    backend({})
    abrir(`/semilleros/s1?login_error=${codigo}`)

    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByText(mensaje)).toBeInTheDocument()
    expect(within(dialogo).queryByRole('link', { name: 'Ayuda para entrar' })).not.toBeInTheDocument()
  })

  it('al cerrar queda en la misma página, sin el motivo en la dirección', async () => {
    backend({})
    abrir('/?q=rob&login_error=access_denied&login_help=1')

    await userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Cerrar' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(ubicacion()).toBe('/?q=rob')
  })

  it('tras 3 fallos seguidos ofrece la ayuda y volver al catálogo', async () => {
    backend({})
    abrir('/semilleros/s1?login_error=domain_not_allowed&login_help=1')

    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByRole('link', { name: 'Volver al catálogo' })).toHaveAttribute('href', '/')
    await userEvent.click(within(dialogo).getByRole('link', { name: 'Ayuda para entrar' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { name: /Ayuda para iniciar sesión/ })).toBeInTheDocument()
  })

  it('si el destino pide sesión, el motivo se ve en la página de ingreso y el destino no se pierde', async () => {
    backend({})
    abrir('/postular/s1?login_error=domain_not_allowed')

    expect(await screen.findByRole('dialog')).toHaveTextContent('Solo puedes entrar con tu correo @unal.edu.co')
    expect(ubicacion()).toBe('/ingresar?next=%2Fpostular%2Fs1&login_error=domain_not_allowed')
    await userEvent.click(screen.getByRole('button', { name: 'Entendido' }))
    expect(ubicacion()).toBe('/ingresar?next=%2Fpostular%2Fs1')
    expect(screen.getByRole('button', { name: /Iniciar sesión con Google/ })).toBeInTheDocument()
  })

  it('el prototipo no muestra el diálogo ni la página de ayuda', async () => {
    render(
      <MemoryRouter initialEntries={['/ayuda?login_error=login_failed']}>
        <MockStoreProvider><AppRoutes /></MockStoreProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('No encontramos esta página')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})

const POSTULACION: ApiStudentApplication = {
  id: 'p1',
  number: 'ATL-2026-0001',
  status: 'submitted',
  submitted_at: '2026-11-10T15:00:00+00:00',
  decided_at: null,
  status_changed_at: '2026-11-11T02:30:00+00:00', // 10 de noviembre, 9:30 p. m. en Bogotá
  availability: 'Entre 5 y 10 h por semana',
  motivation: null,
  term: '2026-2',
  seedbed: { id: 's1', name: FICHA.name },
}

describe('HU-23: estado de mis postulaciones', () => {
  it.each([
    ['submitted', 'Enviada'],
    ['in_review', 'En revisión'],
    ['accepted', 'Aceptada'],
    ['rejected', 'Rechazada'],
    ['withdrawn', 'Retirada'],
  ])('el estado %s se muestra como «%s»', (status, texto) => {
    expect(aPostulacionDeEstudiante({ ...POSTULACION, status }, ANA).estado).toBe(texto)
  })

  it('las fechas van en hora de Bogotá aunque el día en UTC sea otro', () => {
    expect(horaBogota('2026-11-11T02:30:00+00:00')).toBe('2026-11-10T21:30:00')
  })

  it('«Mis postulaciones» muestra el estado y la fecha del último cambio', async () => {
    backend({
      'GET /me': { status: 200, body: ANA },
      'GET /me/data': { status: 200, body: { profile: ANA, consents: [], applications: [{ ...POSTULACION, status: 'in_review' }], call_alerts: [] } },
    })
    abrir('/mi-cuenta?tab=postulaciones')

    const item = await screen.findByTestId('mi-postulacion')
    expect(item).toHaveTextContent('En revisión')
    expect(item).toHaveTextContent('Último cambio: 10/11/2026 a las 21:30')
  })

  it('al abrir el detalle, el director queda registrado (TH-04) y la postulación pasa a revisión', async () => {
    const form = { full_name: 'Ana Pérez', program: 'Ingeniería Civil', semester: 5, availability: 'Entre 5 y 10 h por semana', motivation: null }
    const aplicacion = { id: 'p1', number: 'ATL-2026-0001', status: 'submitted', submitted_at: POSTULACION.submitted_at, decided_at: null, status_changed_at: POSTULACION.submitted_at, term: '2026-2', form }
    const llamadas = backend({
      'GET /me': { status: 200, body: DIRECTOR },
      'GET /seedbeds/s1': { status: 200, body: FICHA },
      'GET /seedbeds/s1/applications': { status: 200, body: { items: [aplicacion] } },
      'GET /applications/p1': { status: 200, body: aplicacion },
      'POST /applications/p1/review': { status: 200, body: { id: 'p1', status: 'in_review', status_changed_at: '2026-11-11T15:00:00+00:00' } },
    })
    abrir('/director/postulaciones/p1')

    expect(await screen.findByText('En revisión')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Aceptar' })).toBeEnabled()
    const orden = llamadas.filter((l) => l.includes('/applications/p1'))
    expect(orden).toEqual(['GET /applications/p1', 'POST /applications/p1/review'])
  })
})

describe('HU-27: respuesta en 48 horas o menos', () => {
  const METRICAS = {
    application_growth: { current_term: '2026-2', previous_term: '2026-1', current: 17, previous: 15, variation_pct: 13.3, goal_pct: 30, below_goal: true },
    verified_records: { total: 26, verified: 14, verified_pct: 53.8, goal_pct: 85, stale_count: 3 },
    authorized_applications: { term: '2026-2', total: 17, authorized: 16, authorized_pct: 94.1, goal_pct: 100, unauthorized_count: 1, alert: true },
    response_time: {
      goal_pct: 90,
      months: [
        { month: '2026-10', measured: 0, on_time_pct: null, late_pct: null, kri1_alert: false },
        { month: '2026-11', measured: 20, on_time_pct: 95, late_pct: 5, kri1_alert: false },
        { month: '2026-12', measured: 10, on_time_pct: 80, late_pct: 20, kri1_alert: true },
      ],
    },
  }

  it('muestra el porcentaje de cada mes, la alerta del KRI 1 y «Sin datos» sin postulaciones medidas', async () => {
    backend({
      'GET /me': { status: 200, body: { ...ANA, role: 'vice_dean', email: 'vicedecanatura@unal.edu.co' } },
      'GET /metrics': { status: 200, body: METRICAS },
    })
    abrir('/vicedecanatura/tablero')

    const diciembre = await screen.findByTestId('respuesta-2026-12')
    expect(diciembre).toHaveTextContent('Diciembre de 2026')
    expect(diciembre).toHaveTextContent('80 %')
    expect(diciembre).toHaveTextContent('Alerta KRI 1')
    expect(diciembre).toHaveTextContent('Bajo la meta')
    const noviembre = screen.getByTestId('respuesta-2026-11')
    expect(noviembre).toHaveTextContent('Meta alcanzada')
    expect(noviembre).not.toHaveTextContent('Alerta')
    expect(screen.getByTestId('respuesta-2026-10')).toHaveTextContent('Sin datos')
    expect(screen.getByTestId('respuesta-2026-10')).not.toHaveTextContent('0 %')
  })
})
