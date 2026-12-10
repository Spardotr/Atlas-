/**
 * Correcciones de las pruebas de usabilidad con directores (versión conectada; el prototipo no cambia):
 * duración de la convocatoria, alcance de la decisión y un solo significado para el verde.
 */
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import AppRoutes from '../App'
import { ApiStoreProvider } from '../api/ApiStore'
import type { ApiDirectorApplication, ApiMe, ApiSeedbed } from '../api/mappers'
import { addDias, diasHasta, enCuanto, fmtFecha, sumarMes } from '../lib/utils'

const FICHA: ApiSeedbed = {
  id: 'b1d5',
  name: 'Robótica y Control Móvil',
  area: 'Robótica y control',
  presentation: null,
  requirements: 'Python o C++',
  research_lines: ['Navegación autónoma'],
  director: { name: 'Prof. Martín Salcedo', email: 'director.demo@unal.edu.co' },
  record_status: 'verified',
  updated_at: '2026-11-20T03:30:00+00:00',
  contact: { phone: null, whatsapp: null },
  call: { id: 'c1', seedbed_id: 'b1d5', term: '2026-2', status: 'open', closes_on: addDias(new Date(), 3), seats: 5, accepted: 2 },
}

const DIRECTOR: ApiMe = {
  id: 'd1',
  email: 'director.demo@unal.edu.co',
  full_name: 'Prof. Martín Salcedo',
  program: null,
  semester: null,
  role: 'director',
  adult_declared_at: null,
  seedbeds: [{ id: FICHA.id, name: FICHA.name }],
}

function postulacion(id: string, numero: string): ApiDirectorApplication {
  return {
    id,
    number: numero,
    status: 'in_review',
    submitted_at: '2026-11-18T15:00:00+00:00',
    decided_at: null,
    status_changed_at: '2026-11-18T15:00:00+00:00',
    term: '2026-2',
    form: { full_name: 'Ana Pérez', program: 'Ingeniería Mecatrónica', semester: 6, availability: '10 horas', motivation: 'Me interesa.' },
  }
}

function backend(rutas: Record<string, unknown>, me: ApiMe | null = DIRECTOR) {
  const fetchMock = vi.fn(async (url: string) => {
    const ruta = url.replace('/api/v1', '')
    const cuerpos: Record<string, unknown> = {
      '/auth/options': { google: true, dev_login: false },
      '/areas': { items: ['Robótica y control'] },
      '/seedbeds?page=1': { items: [FICHA], page: 1, page_size: 20, total: 1 },
      [`/seedbeds/${FICHA.id}`]: FICHA,
      [`/seedbeds/${FICHA.id}/applications`]: { items: [] },
      ...(me ? { '/me': me } : {}),
      ...rutas,
    }
    if (!(ruta in cuerpos)) {
      const cuerpo = { code: 'authentication_required', message: 'Debes iniciar sesión para continuar.', field: null }
      return new Response(JSON.stringify(cuerpo), { status: 401, headers: { 'Content-Type': 'application/json' } })
    }
    return new Response(JSON.stringify(cuerpos[ruta]), { status: 200, headers: { 'Content-Type': 'application/json' } })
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

function metodos(fetchMock: ReturnType<typeof backend>) {
  return (fetchMock.mock.calls as unknown as [string, RequestInit | undefined][]).map(([url, init]) => `${init?.method ?? 'GET'} ${url}`)
}

afterEach(() => vi.unstubAllGlobals())

describe('Fechas: de duración a fecha de cierre', () => {
  it('cuenta los días de calendario y los dice como los diría una persona', () => {
    const hoy = new Date(2026, 11, 9)
    expect(diasHasta('2026-12-09', hoy)).toBe(0)
    expect(diasHasta('2026-12-23', hoy)).toBe(14)
    expect(diasHasta('2027-03-03', hoy)).toBe(84)
    expect([0, 1, 14, 20, 21, 84].map(enCuanto)).toEqual(['hoy', 'mañana', 'en 14 días', 'en 20 días', 'en 3 semanas', 'en 12 semanas'])
  })

  it('un mes después es la misma fecha, o el último día del mes si no existe', () => {
    expect(sumarMes(new Date(2026, 11, 9))).toBe('2027-01-09')
    expect(sumarMes(new Date(2027, 0, 31))).toBe('2027-02-28')
    expect(sumarMes(new Date(2028, 0, 31))).toBe('2028-02-29')
  })
})

describe('Convocatoria: el director elige cuánto tiempo estará abierta', () => {
  it('«2 semanas» llena la fecha y la pantalla dice en cuántos días cierra', async () => {
    backend({})
    abrir('/director/convocatoria')

    fireEvent.click(await screen.findByRole('button', { name: '2 semanas' }))

    const catorce = addDias(new Date(), 14)
    expect(screen.getByLabelText('Fecha de cierre')).toHaveValue(catorce)
    expect(screen.getByRole('button', { name: '2 semanas' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('status')).toHaveTextContent(`se cierra sola el ${fmtFecha(catorce)} a las 23:59: en 14 días`)
  })

  it('un plazo de 12 semanas pide confirmación antes de guardar', async () => {
    const fetchMock = backend({ '/calls/c1': { ...FICHA.call } })
    abrir('/director/convocatoria')

    const doce = addDias(new Date(), 84)
    fireEvent.change(await screen.findByLabelText('Fecha de cierre'), { target: { value: doce } })
    expect(screen.getByRole('button', { name: 'Otra fecha' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('status')).toHaveTextContent('en 12 semanas')
    expect(screen.getByRole('status')).toHaveTextContent('Es un plazo largo')

    fireEvent.click(screen.getByRole('button', { name: 'Guardar convocatoria' }))
    const dialogo = await screen.findByRole('dialog')
    expect(dialogo).toHaveTextContent(`quedará abierta 12 semanas, hasta el ${fmtFecha(doce)}`)
    expect(metodos(fetchMock).some((m) => m.startsWith('PATCH'))).toBe(false)

    fireEvent.click(within(dialogo).getByRole('button', { name: 'Revisar la fecha' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(metodos(fetchMock).some((m) => m.startsWith('PATCH'))).toBe(false)

    fireEvent.click(screen.getByRole('button', { name: 'Guardar convocatoria' }))
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Sí, guardar' }))
    await vi.waitFor(() => expect(metodos(fetchMock)).toContain('PATCH /api/v1/calls/c1'))
  })

  it('un plazo normal se guarda sin preguntar', async () => {
    const fetchMock = backend({ '/calls/c1': { ...FICHA.call } })
    abrir('/director/convocatoria')

    fireEvent.click(await screen.findByRole('button', { name: '1 mes' }))
    fireEvent.click(screen.getByRole('button', { name: 'Guardar convocatoria' }))

    await vi.waitFor(() => expect(metodos(fetchMock)).toContain('PATCH /api/v1/calls/c1'))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})

describe('Decisión: queda claro que afecta solo a esta postulación', () => {
  const rutas = {
    [`/seedbeds/${FICHA.id}/applications`]: { items: [postulacion('a1', 'ATL-2026-0001'), postulacion('a2', 'ATL-2026-0002')] },
    '/applications/a1': postulacion('a1', 'ATL-2026-0001'),
    '/applications/a1/review': { status: 'in_review', status_changed_at: '2026-11-18T15:00:00+00:00' },
  }

  it('al aceptar dice que las demás no cambian, que no cierra la convocatoria y cuántos cupos quedan', async () => {
    backend(rutas)
    abrir('/director/postulaciones/a1')

    fireEvent.click(await screen.findByRole('button', { name: 'Aceptar' }))

    const dialogo = await screen.findByRole('dialog')
    expect(dialogo).toHaveTextContent('Aceptarás solo la postulación ATL-2026-0001')
    expect(dialogo).toHaveTextContent('La otra postulación pendiente no cambia.')
    expect(dialogo).toHaveTextContent('Aceptar no cierra la convocatoria. Después quedarán 2 de 5 cupos.')
  })

  it('al rechazar también dice que las demás no cambian', async () => {
    backend(rutas)
    abrir('/director/postulaciones/a1')

    fireEvent.click(await screen.findByRole('button', { name: 'Rechazar' }))

    const dialogo = await screen.findByRole('dialog')
    expect(dialogo).toHaveTextContent('Rechazarás solo la postulación ATL-2026-0001')
    expect(dialogo).toHaveTextContent('La otra postulación pendiente no cambia.')
    expect(dialogo).not.toHaveTextContent('cupos')
  })
})

describe('Color: el verde solo significa «Convocatoria abierta»', () => {
  it('la ficha verificada no usa verde; la convocatoria abierta sí', async () => {
    backend({}, null)
    abrir(`/semilleros/${FICHA.id}`)

    const verificada = await screen.findByText('Verificada')
    expect(verificada.closest('span')).not.toHaveClass('text-unal-verde-oscuro')
    expect(verificada.closest('span')).toHaveClass('text-unal-texto')
    const abiertas = screen.getAllByText('Convocatoria abierta')
    expect(abiertas.every((b) => b.closest('span')?.classList.contains('text-unal-verde-oscuro'))).toBe(true)
  })
})
