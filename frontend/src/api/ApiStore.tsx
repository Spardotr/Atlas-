import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { StoreContext, type Store, type Toast } from '../storeContext'
import { VERSION_AVISO, type Area, type Autorizacion, type AvisoConvocatoria, type Metricas, type Perfil, type Postulacion, type Role, type Semillero, type Sesion } from '../types'
import { uid } from '../lib/utils'
import { api, ApiError } from './client'
import {
  aAutorizacion,
  aAviso,
  aEstado,
  aMetricas,
  aPerfil,
  aPostulacionDeDirector,
  aPostulacionDeEstudiante,
  aProductoApi,
  aSemillero,
  aSesion,
  horaBogota,
  semestreNumero,
  type ApiConsent,
  type ApiDirectorApplication,
  type ApiMe,
  type ApiMetrics,
  type ApiMyData,
  type ApiPage,
  type ApiSeedbed,
} from './mappers'

/** Fuente de datos real: todas las lecturas y cambios pasan por la API del backend. */
export function ApiStoreProvider({ children }: { children: ReactNode }) {
  const [estadoCarga, setEstadoCarga] = useState<'cargando' | 'listo' | 'error'>('cargando')
  const [intento, setIntento] = useState(0)
  const [opcionesLogin, setOpcionesLogin] = useState({ google: false, devLogin: false })
  const [semilleros, setSemilleros] = useState<Semillero[]>([])
  const [areasConSemilleros, setAreasConSemilleros] = useState<Area[] | null>(null)
  const [sesion, setSesion] = useState<Sesion | null>(null)
  const [perfil, setPerfil] = useState<Perfil | null>(null)
  const [postulaciones, setPostulaciones] = useState<Postulacion[]>([])
  const [autorizaciones, setAutorizaciones] = useState<Autorizacion[]>([])
  const [avisos, setAvisos] = useState<AvisoConvocatoria[]>([])
  const [metricas, setMetricas] = useState<Metricas | null>(null)
  const [toasts, setToasts] = useState<Toast[]>([])
  const [showHU, setShowHU] = useState(false)
  const [privacidadOk, setPrivacidadOk] = useState(false)

  const toast = useCallback((texto: string) => {
    const id = uid('t')
    setToasts((t) => [...t, { id, texto }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4500)
  }, [])

  const avisarError = useCallback(
    (e: unknown) => toast(e instanceof ApiError ? e.message : 'No pudimos completar la operación. Intenta de nuevo.'),
    [toast],
  )

  // Lecturas -----------------------------------------------------------------------------------

  const cargarCatalogo = useCallback(async () => {
    const primera = await api<ApiPage<ApiSeedbed>>('/seedbeds?page=1')
    const paginas = Math.ceil(primera.total / primera.page_size)
    const resto = await Promise.all(
      Array.from({ length: Math.max(0, paginas - 1) }, (_, i) => api<ApiPage<ApiSeedbed>>(`/seedbeds?page=${i + 2}`)),
    )
    setSemilleros([primera, ...resto].flatMap((p) => p.items).map(aSemillero))
  }, [])

  /** Vuelve a leer una ficha; si es del director con sesión, trae también sus datos de contacto sin publicar. */
  const refrescarSemillero = useCallback(async (id: string) => {
    const s = aSemillero(await api<ApiSeedbed>(`/seedbeds/${id}`))
    setSemilleros((prev) => prev.map((x) => (x.id === id ? s : x)))
  }, [])

  const cargarCuenta = useCallback(
    async (me: ApiMe | null): Promise<Sesion | null> => {
      if (!me) {
        setSesion(null)
        setPerfil(null)
        setPostulaciones([])
        setAutorizaciones([])
        setAvisos([])
        setMetricas(null)
        return null
      }
      const nueva = aSesion(me)
      setAvisos([])
      if (me.role === 'student') {
        const datos = await api<ApiMyData>('/me/data')
        setPerfil(aPerfil(datos.profile))
        setAutorizaciones(datos.consents.map((c) => aAutorizacion(c, me.email)))
        setAvisos(datos.call_alerts.map(aAviso))
        setPostulaciones(datos.applications.map((a) => aPostulacionDeEstudiante(a, datos.profile)))
        setMetricas(null)
      } else if (me.role === 'director') {
        const listas = await Promise.all(
          me.seedbeds.map(async (s) => {
            const [bandeja] = await Promise.all([
              api<{ items: ApiDirectorApplication[] }>(`/seedbeds/${s.id}/applications`),
              refrescarSemillero(s.id),
            ])
            return bandeja.items.map((a) => aPostulacionDeDirector(a, s.id))
          }),
        )
        setPerfil(null)
        setAutorizaciones([])
        setPostulaciones(listas.flat())
        setMetricas(null)
      } else {
        setPerfil(null)
        setAutorizaciones([])
        setPostulaciones([])
        setMetricas(aMetricas(await api<ApiMetrics>('/metrics')))
      }
      setSesion(nueva)
      return nueva
    },
    [refrescarSemillero],
  )

  const recargarCuenta = useCallback(async () => {
    const me = await api<ApiMe>('/me').catch((e) => {
      if (e instanceof ApiError && e.status === 401) return null
      throw e
    })
    return cargarCuenta(me)
  }, [cargarCuenta])

  useEffect(() => {
    let vigente = true
    setEstadoCarga('cargando')
    ;(async () => {
      try {
        const [opciones, areas] = await Promise.all([
          api<{ google: boolean; dev_login: boolean }>('/auth/options'),
          api<{ items: Area[] }>('/areas').catch(() => null), // sin esta lista se muestran todas las áreas
          cargarCatalogo(),
        ])
        if (!vigente) return
        setAreasConSemilleros(areas?.items ?? null)
        setOpcionesLogin({ google: opciones.google, devLogin: opciones.dev_login })
        await recargarCuenta()
        if (vigente) setEstadoCarga('listo')
      } catch {
        if (vigente) setEstadoCarga('error')
      }
    })()
    return () => {
      vigente = false
    }
  }, [cargarCatalogo, recargarCuenta, intento])

  // Sesión --------------------------------------------------------------------------------------

  const loginAs: Store['loginAs'] = useCallback(
    async (correo) => {
      const c = correo.trim().toLowerCase()
      if (!c) return { ok: false, error: 'vacio' }
      try {
        const nueva = await cargarCuenta(await api<ApiMe>('/auth/dev-login', { method: 'POST', body: { email: c } }))
        toast(`Bienvenido/a, ${nueva!.nombre}`)
        return { ok: true, role: nueva!.role as Role }
      } catch (e) {
        if (e instanceof ApiError && e.status === 403 && e.code !== 'dev_login_not_allowed') return { ok: false, error: 'dominio' }
        avisarError(e)
        return { ok: false }
      }
    },
    [cargarCuenta, toast, avisarError],
  )

  const logout = useCallback(() => {
    void api('/auth/logout', { method: 'POST' }).catch(() => undefined)
    void cargarCuenta(null)
    setPrivacidadOk(false)
  }, [cargarCuenta])

  // Estudiante ----------------------------------------------------------------------------------

  const declararMayorEdad = useCallback(async () => {
    try {
      await api('/me/adult-declaration', { method: 'POST' })
      await recargarCuenta()
    } catch (e) {
      avisarError(e)
    }
  }, [recargarCuenta, avisarError])

  const autorizacionVigente = useCallback(
    (finalidad: Autorizacion['finalidad']) => autorizaciones.find((a) => a.finalidad === finalidad && a.estado === 'Vigente'),
    [autorizaciones],
  )

  const autorizar: Store['autorizar'] = useCallback(
    async (finalidad) => {
      try {
        const consent = await api<ApiConsent>('/me/consents', {
          method: 'POST',
          body: { purpose: finalidad === 'postulacion' ? 'application' : 'notices', notice_version: VERSION_AVISO },
        })
        await recargarCuenta()
        return aAutorizacion(consent, sesion?.correo ?? '')
      } catch (e) {
        avisarError(e)
        return null
      }
    },
    [recargarCuenta, avisarError, sesion],
  )

  const revocar = useCallback(
    async (autId: string) => {
      try {
        const r = await api<{ consent: ApiConsent; withdrawn_applications: number }>(`/me/consents/${autId}/revocation`, { method: 'POST' })
        await recargarCuenta()
        toast(
          r.consent.purpose === 'application'
            ? 'Autorización revocada: tus postulaciones abiertas fueron retiradas'
            : 'Autorización revocada: dejarás de recibir avisos por correo',
        )
      } catch (e) {
        avisarError(e)
      }
    },
    [recargarCuenta, toast, avisarError],
  )

  /** HU-13. La declaración de mayoría de edad y la autorización de avisos se registran antes, por separado. */
  const pedirAviso: Store['pedirAviso'] = useCallback(
    async (semilleroId) => {
      try {
        await api(`/me/call-alerts/${semilleroId}`, { method: 'PUT' })
        await recargarCuenta()
        toast('Te avisaremos por correo cuando abra la convocatoria')
        return true
      } catch (e) {
        // La convocatoria pudo abrirse mientras la ficha estaba en pantalla.
        if (e instanceof ApiError && e.code === 'call_open') await refrescarSemillero(semilleroId).catch(() => undefined)
        avisarError(e)
        return false
      }
    },
    [recargarCuenta, refrescarSemillero, toast, avisarError],
  )

  const cancelarAviso: Store['cancelarAviso'] = useCallback(
    async (semilleroId) => {
      try {
        await api(`/me/call-alerts/${semilleroId}`, { method: 'DELETE' })
        await recargarCuenta()
        toast('Aviso cancelado')
      } catch (e) {
        avisarError(e)
      }
    },
    [recargarCuenta, toast, avisarError],
  )

  const enviarPostulacion: Store['enviarPostulacion'] = useCallback(
    async (semilleroId, datos) => {
      const convocatoria = semilleros.find((s) => s.id === semilleroId)?.convocatoria
      if (!convocatoria?.id) {
        toast('Este semillero no tiene convocatoria abierta.')
        return null
      }
      try {
        const r = await api<{ id: string; number: string; submitted_at: string }>(`/calls/${convocatoria.id}/applications`, {
          method: 'POST',
          body: {
            full_name: datos.nombre.trim(),
            program: datos.programa,
            semester: semestreNumero(datos.semestre),
            availability: datos.disponibilidad,
            motivation: datos.mensaje,
          },
        })
        await recargarCuenta()
        toast('Notificamos por correo al director del semillero')
        return {
          id: r.id,
          numero: r.number,
          semilleroId,
          correo: sesion?.correo ?? '',
          ...datos,
          fechaEnvio: horaBogota(r.submitted_at),
          periodo: '2026-2',
          estado: 'Enviada',
          autorizacionId: 'registrada',
          revisada: false,
        }
      } catch (e) {
        avisarError(e)
        return null
      }
    },
    [semilleros, recargarCuenta, toast, avisarError, sesion],
  )

  const actualizarPerfil: Store['actualizarPerfil'] = useCallback(
    async (patch) => {
      const body: Record<string, unknown> = {}
      if (patch.nombre !== undefined) body.full_name = patch.nombre
      if (patch.programa !== undefined) body.program = patch.programa
      if (patch.semestre !== undefined) body.semester = semestreNumero(patch.semestre)
      try {
        await api('/me/data', { method: 'PATCH', body })
        await recargarCuenta()
        toast('Datos actualizados. Actualizamos tus postulaciones abiertas.')
      } catch (e) {
        avisarError(e)
      }
    },
    [recargarCuenta, toast, avisarError],
  )

  const eliminarPerfil = useCallback(async () => {
    try {
      const r = await api<{ message: string }>('/me', { method: 'DELETE' })
      await cargarCuenta(null)
      setPrivacidadOk(false)
      toast(r.message)
    } catch (e) {
      avisarError(e)
    }
  }, [cargarCuenta, toast, avisarError])

  // Director ------------------------------------------------------------------------------------

  const decidir: Store['decidir'] = useCallback(
    async (id, estado) => {
      const p = postulaciones.find((x) => x.id === id)
      try {
        await api(`/applications/${id}/decision`, { method: 'POST', body: { decision: estado === 'Aceptada' ? 'accepted' : 'rejected' } })
        await recargarCuenta()
        if (p) await refrescarSemillero(p.semilleroId)
        toast('Decisión registrada. Notificamos por correo a la persona.')
      } catch (e) {
        avisarError(e)
      }
    },
    [postulaciones, recargarCuenta, refrescarSemillero, toast, avisarError],
  )

  /** Abrir el detalle: queda registrado quién la abrió (TH-04) y pasa a revisión (HU-23). */
  const abrirPostulacion = useCallback(
    async (id: string) => {
      try {
        await api(`/applications/${id}`)
        const r = await api<{ status: string; status_changed_at: string }>(`/applications/${id}/review`, { method: 'POST' })
        setPostulaciones((prev) =>
          prev.map((p) =>
            p.id === id ? { ...p, estado: aEstado(r.status), cambioEstadoAt: horaBogota(r.status_changed_at), revisada: true } : p,
          ),
        )
      } catch (e) {
        avisarError(e)
      }
    },
    [avisarError],
  )

  const actualizarSemillero: Store['actualizarSemillero'] = useCallback(
    async (id, patch) => {
      const body: Record<string, unknown> = {}
      if (patch.descripcion !== undefined) body.presentation = patch.descripcion
      if (patch.requisitos !== undefined) body.requirements = patch.requisitos
      if (patch.linea !== undefined) body.research_lines = patch.linea.split(';').map((l) => l.trim()).filter(Boolean)
      if ('contacto' in patch) {
        const c = patch.contacto
        body.phone = c?.telefono ?? null
        body.phone_public = !!c?.telefono && !!c?.publicarTelefono
        body.whatsapp = c?.whatsapp ?? null
        body.whatsapp_public = !!c?.whatsapp && !!c?.publicarWhatsapp
      }
      try {
        const s = aSemillero(await api<ApiSeedbed>(`/seedbeds/${id}`, { method: 'PATCH', body }))
        setSemilleros((prev) => prev.map((x) => (x.id === id ? s : x)))
        toast('Cambios publicados')
      } catch (e) {
        avisarError(e)
      }
    },
    [toast, avisarError],
  )

  const actualizarConvocatoria: Store['actualizarConvocatoria'] = useCallback(
    async (id, patch) => {
      const actual = semilleros.find((s) => s.id === id)?.convocatoria
      if (!actual) return
      try {
        if (actual.id && actual.abierta) {
          const body: Record<string, unknown> = {}
          if (patch.cierre !== undefined && patch.cierre !== actual.cierre) body.closes_on = patch.cierre
          if (patch.cupos !== undefined && patch.cupos !== actual.cupos) body.seats = patch.cupos
          if (patch.abierta === false) body.status = 'closed'
          if (Object.keys(body).length) await api(`/calls/${actual.id}`, { method: 'PATCH', body })
        } else if (patch.abierta) {
          await api(`/seedbeds/${id}/calls`, { method: 'POST', body: { closes_on: patch.cierre ?? actual.cierre, seats: patch.cupos ?? actual.cupos } })
        }
        await refrescarSemillero(id)
        toast('Convocatoria actualizada')
      } catch (e) {
        avisarError(e)
      }
    },
    [semilleros, refrescarSemillero, toast, avisarError],
  )

  const reclamarFicha = useCallback(
    async (id: string) => {
      try {
        const s = aSemillero(await api<ApiSeedbed>(`/seedbeds/${id}/verification`, { method: 'POST' }))
        setSemilleros((prev) => prev.map((x) => (x.id === id ? s : x)))
        toast('Ficha verificada. ¡Gracias por confirmar la información!')
      } catch (e) {
        avisarError(e)
      }
    },
    [toast, avisarError],
  )

  // Ponencias y trabajos de los estudiantes -----------------------------------------------------

  const cargarFicha: Store['cargarFicha'] = useCallback(
    async (id) => {
      await refrescarSemillero(id).catch(() => undefined) // si falla, la ficha sigue con los datos del catálogo
    },
    [refrescarSemillero],
  )

  const guardarTrabajo: Store['guardarTrabajo'] = useCallback(
    async (semilleroId, datos, id) => {
      try {
        const body = aProductoApi(datos)
        if (id) await api(`/products/${id}`, { method: 'PATCH', body })
        else await api(`/seedbeds/${semilleroId}/products`, { method: 'POST', body })
        await refrescarSemillero(semilleroId)
        toast(id ? 'Trabajo actualizado' : 'Trabajo publicado en la ficha')
        return true
      } catch (e) {
        avisarError(e)
        return false
      }
    },
    [refrescarSemillero, toast, avisarError],
  )

  const borrarTrabajo: Store['borrarTrabajo'] = useCallback(
    async (semilleroId, id) => {
      try {
        await api(`/products/${id}`, { method: 'DELETE' })
        await refrescarSemillero(semilleroId)
        toast('Trabajo quitado de la ficha')
        return true
      } catch (e) {
        avisarError(e)
        return false
      }
    },
    [refrescarSemillero, toast, avisarError],
  )

  // Funciones del prototipo que la API del MVP no cubre: las pantallas las ocultan en modo API.
  const noDisponible = useCallback(() => toast('Esta función no está disponible en esta versión.'), [toast])

  const value = useMemo<Store>(
    () => ({
      modo: 'api',
      opcionesLogin,
      role: sesion?.role ?? 'visitante',
      sesion,
      perfil,
      semilleros,
      areasConSemilleros,
      postulaciones,
      autorizaciones,
      avisos,
      metricas,
      correos: [],
      bitacora: [],
      toasts,
      showHU,
      setShowHU,
      privacidadOk,
      aceptarPrivacidad: () => setPrivacidadOk(true),
      toast,
      loginAs,
      logout,
      declararMayorEdad,
      autorizar,
      autorizacionVigente,
      revocar,
      pedirAviso,
      cancelarAviso,
      enviarPostulacion,
      abrirPostulacion,
      decidir,
      retirarPostulacion: noDisponible,
      actualizarSemillero,
      actualizarConvocatoria,
      reclamarFicha,
      cargarFicha,
      guardarTrabajo,
      borrarTrabajo,
      actualizarPerfil,
      eliminarPerfil,
      resetear: noDisponible,
    }),
    [
      opcionesLogin, sesion, perfil, semilleros, areasConSemilleros, postulaciones, autorizaciones, avisos, metricas, toasts, showHU, privacidadOk,
      toast, loginAs, logout, declararMayorEdad, autorizar, autorizacionVigente, revocar, pedirAviso, cancelarAviso, enviarPostulacion, abrirPostulacion, decidir,
      noDisponible, actualizarSemillero, actualizarConvocatoria, reclamarFicha, cargarFicha, guardarTrabajo, borrarTrabajo,
      actualizarPerfil, eliminarPerfil,
    ],
  )

  if (estadoCarga !== 'listo') {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 p-6 text-center">
        {estadoCarga === 'cargando' ? (
          <p role="status" className="text-sm text-unal-gris-oscuro">Cargando Atlas…</p>
        ) : (
          <>
            <p role="alert" className="font-semibold">No pudimos conectar con Atlas.</p>
            <button className="btn-primary" onClick={() => setIntento((n) => n + 1)}>Intentar de nuevo</button>
          </>
        )}
      </div>
    )
  }
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>
}
