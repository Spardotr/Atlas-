import { Link } from 'react-router-dom'
import { PageTitle } from '../components/UI'

/** HU-10: cómo entrar y qué hacer si no funciona. Página estática. */
export default function Ayuda() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <PageTitle hu={['HU-10']} sub="Cómo entrar a Atlas con tu cuenta de la Universidad.">Ayuda para iniciar sesión</PageTitle>
      <section className="card text-sm leading-relaxed" aria-labelledby="como-entrar">
        <h2 id="como-entrar" className="section-title mb-2">Cómo entrar</h2>
        <ol className="list-decimal space-y-2 pl-5">
          <li>Pulsa «Iniciar sesión», lee el aviso de privacidad y continúa.</li>
          <li>Elige tu cuenta <strong>@unal.edu.co</strong>. Si Google abre otra cuenta, usa la opción «Usar otra cuenta».</li>
          <li>Escribe tu contraseña en la página de Google. Atlas nunca la pide ni la guarda.</li>
        </ol>
      </section>
      <section className="card mt-5 text-sm leading-relaxed" aria-labelledby="no-funciona">
        <h2 id="no-funciona" className="section-title mb-2">Si no funciona</h2>
        <ul className="list-disc space-y-2 pl-5">
          <li>Las cuentas personales, como las de Gmail, no pueden entrar: usa tu correo institucional.</li>
          <li>Si olvidaste tu contraseña institucional, recupérala en los servicios de correo de la Universidad; Atlas no puede cambiarla.</li>
          <li>Revisa que tu navegador permita cookies para este sitio y vuelve a intentarlo.</li>
          <li>Si el problema sigue, acude a la Vicedecanatura de Investigación y Extensión de la Facultad de Ingeniería.</li>
        </ul>
      </section>
      <p className="mt-5"><Link to="/" className="btn-outline">Volver al catálogo</Link></p>
    </div>
  )
}
