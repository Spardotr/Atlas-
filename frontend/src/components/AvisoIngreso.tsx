import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useStore } from '../store'
import { Dialog } from './UI'

const FALLO_GENERAL = 'No pudimos iniciar tu sesión. Intenta de nuevo.'
const MENSAJES = new Map([
  ['domain_not_allowed', 'Solo puedes entrar con tu correo @unal.edu.co'],
  ['access_denied', 'Cancelaste el inicio de sesión.'],
  ['login_failed', FALLO_GENERAL],
])

/** HU-10: explica por qué falló el inicio de sesión al volver de Google (solo con datos reales). */
export default function AvisoIngreso() {
  const { modo, sesion } = useStore()
  const location = useLocation()
  const navigate = useNavigate()
  const params = new URLSearchParams(location.search)
  const codigo = params.get('login_error')
  if (modo !== 'api' || !codigo) return null

  const ayuda = params.get('login_help') === '1'
  params.delete('login_error')
  params.delete('login_help')
  const resto = params.toString()
  const limpia = `${location.pathname}${resto ? `?${resto}` : ''}${location.hash}`
  const cerrar = () => navigate(limpia, { replace: true })
  const enIngresar = location.pathname === '/ingresar'

  return (
    <Dialog
      titulo="No pudiste iniciar sesión"
      onClose={cerrar}
      acciones={
        <>
          {ayuda && <Link to="/" replace className="btn-outline">Volver al catálogo</Link>}
          {ayuda && <Link to="/ayuda" className="btn-outline">Ayuda para entrar</Link>}
          {!sesion && !enIngresar ? (
            <Link to={`/ingresar?next=${encodeURIComponent(limpia)}`} replace className="btn-primary">Intentar de nuevo</Link>
          ) : (
            <button className="btn-primary" onClick={cerrar}>Entendido</button>
          )}
        </>
      }
    >
      {/* Un código desconocido se trata como un fallo general: nunca se muestra el texto de la URL. */}
      <p className="text-base">{MENSAJES.get(codigo) ?? FALLO_GENERAL}</p>
    </Dialog>
  )
}
