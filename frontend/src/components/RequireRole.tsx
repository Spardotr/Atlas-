import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useStore } from '../store'
import type { Role } from '../types'
import NoPermiso from './NoPermiso'

export default function RequireRole({ roles, children, mensaje }: { roles: Role[]; children: ReactNode; mensaje?: string }) {
  const { role } = useStore()
  const loc = useLocation()
  if (role === 'visitante') {
    // HU-10: si el ingreso falló, el motivo va en la página de ingreso y no dentro del destino.
    const params = new URLSearchParams(loc.search)
    const motivo = new URLSearchParams()
    for (const clave of ['login_error', 'login_help']) {
      const valor = params.get(clave)
      if (valor !== null) motivo.set(clave, valor)
      params.delete(clave)
    }
    const error = motivo.toString()
    const resto = params.toString()
    const destino = loc.pathname + (error ? (resto ? `?${resto}` : '') : loc.search)
    return <Navigate to={`/ingresar?next=${encodeURIComponent(destino)}${error ? `&${error}` : ''}`} replace />
  }
  if (!roles.includes(role)) return <NoPermiso mensaje={mensaje} />
  return <>{children}</>
}
