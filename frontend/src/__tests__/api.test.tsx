import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import AppRoutes from '../App'
import { ApiStoreProvider } from '../api/ApiStore'
import {
  aMetricas,
  aPerfil,
  aPostulacionDeDirector,
  aProductoApi,
  aSemillero,
  aTrabajo,
  semestreNumero,
  semestreTexto,
  type ApiMe,
  type ApiMetrics,
  type ApiProduct,
  type ApiSeedbed,
} from '../api/mappers'

const FICHA: ApiSeedbed = {
  id: 'b1d5',
  name: 'Robótica y Control Móvil',
  area: 'Robótica y control',
  presentation: null,
  requirements: 'Python o C++',
  research_lines: ['Navegación autónoma', 'Control predictivo'],
  director: { name: 'Prof. Martín Salcedo', email: 'director.demo@unal.edu.co' },
  record_status: 'verified',
  updated_at: '2026-11-20T03:30:00+00:00', // 19 de noviembre en Bogotá
  contact: { phone: null, whatsapp: '300 555 0142' },
  call: { id: 'c1', seedbed_id: 'b1d5', term: '2026-2', status: 'open', closes_on: '2026-12-04', seats: 5, accepted: 2 },
}

describe('Datos reales: traducción de la API (HU-04, HU-12, HU-19)', () => {
  it('convierte una ficha y deja vacío lo que no tiene información', () => {
    const s = aSemillero(FICHA)
    expect(s.descripcion).toBe('')
    expect(s.linea).toBe('Navegación autónoma; Control predictivo')
    expect(s.estadoFicha).toBe('Verificada')
    expect(s.actualizadoEn).toBe('2026-11-19')
    expect(s.convocatoria).toEqual({ id: 'c1', abierta: true, cierre: '2026-12-04', cupos: 5, aceptados: 2 })
  })

  it('solo publica los números que la API entrega; el director ve sus ajustes', () => {
    expect(aSemillero(FICHA).contacto).toEqual({ telefono: undefined, whatsapp: '300 555 0142', publicarTelefono: false, publicarWhatsapp: true })
    const propia = aSemillero({ ...FICHA, contact_settings: { phone: '601 555 0100', phone_public: false, whatsapp: null, whatsapp_public: false } })
    expect(propia.contacto).toEqual({ telefono: '601 555 0100', whatsapp: undefined, publicarTelefono: false, publicarWhatsapp: false })
  })

  it('distingue un grupo de investigación de un semillero', () => {
    expect(aSemillero(FICHA).tipo).toBe('semillero')
    expect(aSemillero({ ...FICHA, kind: 'research_group' }).tipo).toBe('grupo')
  })

  it('traduce la categoría Minciencias de los grupos', () => {
    const grupo = { ...FICHA, kind: 'research_group' as const }
    expect(aSemillero({ ...grupo, minciencias_category: 'A1' }).categoriaMinciencias).toBe('A1')
    expect(aSemillero({ ...grupo, minciencias_category: 'recognized' }).categoriaMinciencias).toBe('Reconocido')
    expect(aSemillero({ ...grupo, minciencias_category: 'not_applicable' }).categoriaMinciencias).toBe('No aplica')
    expect(aSemillero({ ...grupo, minciencias_category: null }).categoriaMinciencias).toBeUndefined()
  })

  it('traduce el semestre «10 o más» en ambos sentidos', () => {
    expect(semestreTexto(10)).toBe('10 o más')
    expect(semestreTexto(4)).toBe('4')
    expect(semestreNumero('10 o más')).toBe(10)
  })

  it('sin declaración de mayoría de edad no hay perfil (HU-15)', () => {
    const base = { id: 'u', email: 'a@unal.edu.co', full_name: null, program: null, semester: null, role: 'student' as const }
    expect(aPerfil({ ...base, adult_declared_at: null })).toBeNull()
    expect(aPerfil({ ...base, adult_declared_at: '2026-11-01T10:00:00-05:00' })?.mayorEdadAt).toBe('2026-11-01T10:00:00')
  })

  it('una postulación retirada llega al director sin datos personales (HU-35)', () => {
    const p = aPostulacionDeDirector(
      { id: 'p1', number: 'ATL-2026-0001', status: 'withdrawn', submitted_at: '2026-11-10T10:00:00-05:00', decided_at: null, status_changed_at: '2026-11-10T10:00:00-05:00', term: '2026-2', form: null },
      'b1d5',
    )
    expect(p.estado).toBe('Retirada')
    expect([p.nombre, p.programa, p.mensaje, p.correo]).toEqual(['', '', '', ''])
  })

  it('traduce los indicadores agregados (HU-24, HU-25, HU-26)', () => {
    const m: ApiMetrics = {
      application_growth: { current_term: '2026-2', previous_term: '2026-1', current: 17, previous: 15, variation_pct: 13.3, goal_pct: 30, below_goal: true },
      verified_records: { total: 26, verified: 14, verified_pct: 53.8, goal_pct: 85, stale_count: 3 },
      authorized_applications: { term: '2026-2', total: 17, authorized: 16, authorized_pct: 94.1, goal_pct: 100, unauthorized_count: 1, alert: true },
      response_time: { goal_pct: 90, months: [] },
    }
    const k = aMetricas(m)
    expect(k.crecimiento.bajoMeta).toBe(true)
    expect(k.fichas.desactualizadas).toBe(3)
    expect(k.autorizacion).toMatchObject({ sinAutorizacion: 1, alerta: true })
  })
})

describe('Datos reales: la interfaz lee del backend', () => {
  afterEach(() => vi.unstubAllGlobals())

  function backend(rutas: Record<string, { status: number; body?: unknown }>) {
    const fetchMock = vi.fn(async (url: string) => {
      const ruta = url.replace('/api/v1', '')
      const r = rutas[ruta] ?? { status: 404, body: { code: 'not_found', message: 'No encontrado', field: null } }
      return new Response(r.body === undefined ? null : JSON.stringify(r.body), { status: r.status, headers: { 'Content-Type': 'application/json' } })
    })
    vi.stubGlobal('fetch', fetchMock)
    return fetchMock
  }

  it('muestra el catálogo del backend sin sesión (HU-01)', async () => {
    backend({
      '/auth/options': { status: 200, body: { google: true, dev_login: false } },
      '/areas': { status: 200, body: { items: ['Robótica y control'] } },
      '/seedbeds?page=1': { status: 200, body: { items: [FICHA], page: 1, page_size: 20, total: 1 } },
      '/me': { status: 401, body: { code: 'authentication_required', message: 'Debes iniciar sesión para continuar.', field: null } },
    })
    render(
      <MemoryRouter initialEntries={['/']}>
        <ApiStoreProvider>
          <AppRoutes />
        </ApiStoreProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByRole('link', { name: /Robótica y Control Móvil/ })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Modo evaluación/ })).not.toBeInTheDocument()
  })

  it('muestra la foto de Google solo a su dueño y, si no carga, sus iniciales', async () => {
    const foto = 'https://lh3.googleusercontent.com/a/foto-de-prueba=s96-c'
    const yo: ApiMe = {
      id: 'u1',
      email: 'ana.perez@unal.edu.co',
      full_name: 'Ana Pérez',
      program: null,
      semester: null,
      role: 'student',
      adult_declared_at: null,
      seedbeds: [],
      picture: foto,
    }
    backend({
      '/auth/options': { status: 200, body: { google: true, dev_login: false } },
      '/areas': { status: 200, body: { items: ['Robótica y control'] } },
      '/seedbeds?page=1': { status: 200, body: { items: [FICHA], page: 1, page_size: 20, total: 1 } },
      '/me': { status: 200, body: yo },
      '/me/data': { status: 200, body: { profile: yo, consents: [], applications: [], call_alerts: [] } },
    })
    render(
      <MemoryRouter initialEntries={['/']}>
        <ApiStoreProvider>
          <AppRoutes />
        </ApiStoreProvider>
      </MemoryRouter>,
    )
    const menu = await screen.findByRole('button', { name: /Menú de la cuenta/ })
    const imagen = menu.querySelector('img')
    expect(imagen).toHaveAttribute('src', foto)
    expect(imagen).toHaveAttribute('referrerpolicy', 'no-referrer')

    fireEvent.error(imagen!)
    expect(menu.querySelector('img')).toBeNull()
    expect(menu).toHaveTextContent('AP')
  })

  it('el director no puede dejar su ficha sin línea de investigación', async () => {
    const director: ApiMe = {
      id: 'd1',
      email: 'director.demo@unal.edu.co',
      full_name: 'Prof. Martín Salcedo',
      program: null,
      semester: null,
      role: 'director',
      adult_declared_at: null,
      seedbeds: [{ id: FICHA.id, name: FICHA.name }],
    }
    const fetchMock = backend({
      '/auth/options': { status: 200, body: { google: true, dev_login: false } },
      '/areas': { status: 200, body: { items: ['Robótica y control'] } },
      '/seedbeds?page=1': { status: 200, body: { items: [FICHA], page: 1, page_size: 20, total: 1 } },
      [`/seedbeds/${FICHA.id}`]: { status: 200, body: FICHA },
      [`/seedbeds/${FICHA.id}/applications`]: { status: 200, body: { items: [] } },
      '/me': { status: 200, body: director },
    })
    render(
      <MemoryRouter initialEntries={['/director/ficha']}>
        <ApiStoreProvider>
          <AppRoutes />
        </ApiStoreProvider>
      </MemoryRouter>,
    )
    const linea = await screen.findByLabelText(/Línea de investigación/)
    fireEvent.change(linea, { target: { value: ' ; ' } })
    fireEvent.click(screen.getByRole('button', { name: /Guardar/ }))

    expect(await screen.findByText('Escribe al menos una línea de investigación.')).toBeInTheDocument()
    const llamadas = fetchMock.mock.calls as unknown as [string, RequestInit | undefined][]
    expect(llamadas.some(([, init]) => init?.method === 'PATCH')).toBe(false)
  })

  it('avisa si no puede conectar con el backend y permite reintentar', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch') }))
    render(
      <MemoryRouter>
        <ApiStoreProvider>
          <AppRoutes />
        </ApiStoreProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByRole('alert')).toHaveTextContent('No pudimos conectar con Atlas.')
    expect(screen.getByRole('button', { name: 'Intentar de nuevo' })).toBeInTheDocument()
  })
})


describe('Semilleros y grupos de investigación van separados', () => {
  afterEach(() => vi.unstubAllGlobals())

  const SEMILLERO: ApiSeedbed = { ...FICHA, id: 's1', name: 'Semillero de robótica', kind: 'seedbed' }
  const GRUPO: ApiSeedbed = { ...FICHA, id: 'g1', name: 'Grupo de robótica', kind: 'research_group', minciencias_category: 'B', call: null }

  function renderizar() {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        const cuerpos: Record<string, unknown> = {
          '/auth/options': { google: true, dev_login: false },
          '/seedbeds?page=1': { items: [SEMILLERO, GRUPO], page: 1, page_size: 20, total: 2 },
        }
        const ruta = url.replace('/api/v1', '')
        const cuerpo = cuerpos[ruta] ?? { code: 'authentication_required', message: 'Debes iniciar sesión para continuar.', field: null }
        return new Response(JSON.stringify(cuerpo), { status: ruta in cuerpos ? 200 : 401, headers: { 'Content-Type': 'application/json' } })
      }),
    )
    render(
      <MemoryRouter initialEntries={['/']}>
        <ApiStoreProvider>
          <AppRoutes />
        </ApiStoreProvider>
      </MemoryRouter>,
    )
  }

  it('el catálogo abre en los semilleros y los grupos están en otra pestaña', async () => {
    renderizar()

    expect(await screen.findByRole('link', { name: /Semillero Semillero de robótica/ })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Grupo de robótica/ })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Semilleros (1)' })).toHaveAttribute('aria-pressed', 'true')

    fireEvent.click(screen.getByRole('button', { name: 'Grupos de investigación (1)' }))

    const tarjeta = await screen.findByRole('link', { name: /Grupo de investigación Grupo de robótica/ })
    expect(tarjeta).toHaveTextContent('Grupo de investigación')
    expect(tarjeta).not.toHaveTextContent('Convocatoria')
    expect(tarjeta).toHaveTextContent('Minciencias B')
    expect(screen.queryByRole('link', { name: /Semillero Semillero de robótica/ })).not.toBeInTheDocument()
    expect(screen.getByTestId('contador')).toHaveTextContent('1 grupos de investigación')
  })
})


describe('Ponencias y trabajos de los estudiantes', () => {
  afterEach(() => vi.unstubAllGlobals())

  const PONENCIA: ApiProduct = {
    id: 'p1',
    product_type: 'talk',
    title: 'Navegación autónoma en invernaderos',
    venue: 'Encuentro Nacional de Semilleros 2026',
    year: 2026,
    url: 'https://repositorio.unal.edu.co/handle/123',
    authors: null,
  }
  const TESIS: ApiProduct = { ...PONENCIA, id: 'p2', product_type: 'thesis', title: 'Control de un brazo', venue: null, year: 2025, url: null, authors: 'Ana Pérez' }

  function backend(rutas: Record<string, unknown>, me: ApiMe | null = null) {
    const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      const ruta = url.replace('/api/v1', '')
      const cuerpos: Record<string, unknown> = {
        '/auth/options': { google: true, dev_login: false },
        '/areas': { items: ['Robótica y control'] },
        '/seedbeds?page=1': { items: [FICHA], page: 1, page_size: 20, total: 1 },
        ...(me ? { '/me': me, [`/seedbeds/${FICHA.id}/applications`]: { items: [] } } : {}),
        ...rutas,
      }
      if (!(ruta in cuerpos)) {
        const cuerpo = { code: 'authentication_required', message: 'Debes iniciar sesión para continuar.', field: null }
        return new Response(JSON.stringify(cuerpo), { status: 401, headers: { 'Content-Type': 'application/json' } })
      }
      const status = init?.method === 'POST' ? 201 : 200
      return new Response(JSON.stringify(cuerpos[ruta]), { status, headers: { 'Content-Type': 'application/json' } })
    })
    vi.stubGlobal('fetch', fetchMock)
    return fetchMock
  }

  function abrir(ruta: string) {
    render(
      <MemoryRouter initialEntries={[ruta]}>
        <ApiStoreProvider>
          <AppRoutes />
        </ApiStoreProvider>
      </MemoryRouter>,
    )
  }

  it('traduce los trabajos en ambos sentidos', () => {
    expect(aTrabajo(PONENCIA)).toEqual({
      id: 'p1',
      tipo: 'Ponencia',
      titulo: 'Navegación autónoma en invernaderos',
      evento: 'Encuentro Nacional de Semilleros 2026',
      anio: 2026,
      enlace: 'https://repositorio.unal.edu.co/handle/123',
      autores: undefined,
      publicarAutores: undefined,
    })
    expect(aProductoApi({ tipo: 'Trabajo de grado', titulo: ' Brazo ', anio: 2025, autores: '  ', publicarAutores: true })).toEqual({
      product_type: 'thesis',
      title: 'Brazo',
      venue: null,
      year: 2025,
      url: null,
      authors: null,
      authors_public: false,
    })
    expect(aSemillero(FICHA).trabajos).toBeUndefined()
  })

  it('la ficha pública lee del detalle y muestra los trabajos, con autores solo si autorizaron', async () => {
    backend({ [`/seedbeds/${FICHA.id}`]: { ...FICHA, products: [PONENCIA, TESIS] } })
    abrir(`/semilleros/${FICHA.id}`)

    const seccion = (await screen.findByRole('heading', { name: 'Ponencias y trabajos de los estudiantes' })).closest('section')!
    expect(seccion).toHaveTextContent('Encuentro Nacional de Semilleros 2026 · 2026')
    expect(seccion).toHaveTextContent('Trabajo de grado')
    expect(seccion).toHaveTextContent('Autores: Ana Pérez')
    expect(screen.getByRole('link', { name: /Navegación autónoma en invernaderos/ })).toHaveAttribute('href', PONENCIA.url)
    expect(seccion.textContent!.match(/Autores:/g)).toHaveLength(1)
  })

  it('sin trabajos, la ficha no muestra la sección', async () => {
    backend({ [`/seedbeds/${FICHA.id}`]: { ...FICHA, products: [] } })
    abrir(`/semilleros/${FICHA.id}`)

    expect(await screen.findByRole('heading', { name: 'Robótica y Control Móvil' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Ponencias y trabajos de los estudiantes' })).not.toBeInTheDocument()
  })

  it('el director publica un trabajo; los autores solo se publican si lo marca', async () => {
    const director: ApiMe = {
      id: 'd1',
      email: 'director.demo@unal.edu.co',
      full_name: 'Prof. Martín Salcedo',
      program: null,
      semester: null,
      role: 'director',
      adult_declared_at: null,
      seedbeds: [{ id: FICHA.id, name: FICHA.name }],
    }
    const fetchMock = backend(
      {
        [`/seedbeds/${FICHA.id}`]: { ...FICHA, products: [] },
        [`/seedbeds/${FICHA.id}/products`]: { ...TESIS, authors_public: false },
      },
      director,
    )
    abrir('/director/ficha')

    fireEvent.click(await screen.findByRole('button', { name: 'Agregar trabajo' }))
    fireEvent.change(screen.getByLabelText('Tipo'), { target: { value: 'Trabajo de grado' } })
    fireEvent.change(screen.getByLabelText('Título'), { target: { value: 'Control de un brazo' } })
    fireEvent.change(screen.getByLabelText('Año'), { target: { value: '2025' } })
    fireEvent.change(screen.getByLabelText(/^Autores/), { target: { value: 'Ana Pérez' } })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar trabajo' }))

    await screen.findByText('Trabajo publicado en la ficha')
    const llamadas = fetchMock.mock.calls as unknown as [string, RequestInit | undefined][]
    const post = llamadas.find(([url, init]) => url.endsWith(`/seedbeds/${FICHA.id}/products`) && init?.method === 'POST')!
    expect(JSON.parse(post[1]!.body as string)).toEqual({
      product_type: 'thesis',
      title: 'Control de un brazo',
      venue: null,
      year: 2025,
      url: null,
      authors: 'Ana Pérez',
      authors_public: false,
    })
  })

  it('el formulario del director valida título, año y enlace antes de enviar', async () => {
    const director: ApiMe = {
      id: 'd1',
      email: 'director.demo@unal.edu.co',
      full_name: 'Prof. Martín Salcedo',
      program: null,
      semester: null,
      role: 'director',
      adult_declared_at: null,
      seedbeds: [{ id: FICHA.id, name: FICHA.name }],
    }
    const fetchMock = backend({ [`/seedbeds/${FICHA.id}`]: { ...FICHA, products: [] } }, director)
    abrir('/director/ficha')

    fireEvent.click(await screen.findByRole('button', { name: 'Agregar trabajo' }))
    fireEvent.change(screen.getByLabelText('Año'), { target: { value: '1800' } })
    fireEvent.change(screen.getByLabelText(/^Enlace/), { target: { value: 'javascript:alert(1)' } })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar trabajo' }))

    expect(await screen.findByText('Escribe el título.')).toBeInTheDocument()
    expect(screen.getByText(/Escribe un año entre 1950/)).toBeInTheDocument()
    expect(screen.getByText(/Escribe un enlace válido/)).toBeInTheDocument()
    const llamadas = fetchMock.mock.calls as unknown as [string, RequestInit | undefined][]
    expect(llamadas.some(([, init]) => init?.method === 'POST')).toBe(false)
  })
})
