import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useStore } from '../store'
import { VERSION_AVISO, type Semillero } from '../types'
import { Dialog, HU } from './UI'

/**
 * HU-13: «Avisarme por correo» en la ficha de un semillero con la convocatoria cerrada (solo con datos reales).
 * La casilla empieza sin marcar y no se guarda nada hasta que la persona acepta la autorización de avisos, que se
 * registra aparte de la de postulación.
 */
export default function AvisoConvocatoria({ s }: { s: Semillero }) {
  const { role, perfil, avisos, autorizacionVigente, declararMayorEdad, autorizar, pedirAviso, cancelarAviso } = useStore()
  const navigate = useNavigate()
  const location = useLocation()
  const [pidiendo, setPidiendo] = useState(false)
  const [mayorEdad, setMayorEdad] = useState(false)
  const [acepta, setAcepta] = useState(false)
  const [ocupado, setOcupado] = useState(false)

  if (role !== 'visitante' && role !== 'estudiante') return null
  const activo = avisos.some((a) => a.semilleroId === s.id)
  const faltaDeclaracion = !perfil
  const faltaAutorizacion = !autorizacionVigente('avisos')

  const ejecutar = async (accion: () => Promise<unknown>) => {
    setOcupado(true)
    try {
      await accion()
    } finally {
      setOcupado(false)
    }
  }

  const cambiar = () => {
    if (role === 'visitante') {
      navigate(`/ingresar?next=${encodeURIComponent(location.pathname + location.search)}`)
    } else if (activo) {
      void ejecutar(() => cancelarAviso(s.id))
    } else if (faltaDeclaracion || faltaAutorizacion) {
      setMayorEdad(false)
      setAcepta(false)
      setPidiendo(true)
    } else {
      void ejecutar(() => pedirAviso(s.id))
    }
  }

  const aceptar = () =>
    ejecutar(async () => {
      if (faltaDeclaracion) await declararMayorEdad()
      if (faltaAutorizacion && !(await autorizar('avisos'))) return
      if (await pedirAviso(s.id)) setPidiendo(false)
    })

  const listo = (!faltaDeclaracion || mayorEdad) && (!faltaAutorizacion || acepta)

  return (
    <div className="rounded bg-unal-fondo p-3 text-sm">
      <label className="flex cursor-pointer items-start gap-2">
        <input type="checkbox" className="mt-0.5 h-4 w-4 shrink-0" checked={activo} disabled={ocupado} onChange={cambiar} />
        <span>
          <span className="font-semibold">Avisarme por correo</span>
          <HU id="HU-13" />
          <span className="block text-xs text-unal-gris-oscuro">
            {activo ? 'Te escribiremos cuando abra la próxima convocatoria.' : 'Cuando abra la próxima convocatoria de este semillero.'}
          </span>
        </span>
      </label>

      {pidiendo && (
        <Dialog
          titulo="Avisarme por correo"
          onClose={() => setPidiendo(false)}
          acciones={
            <>
              <button className="btn-outline" onClick={() => setPidiendo(false)}>Cancelar</button>
              <button className="btn-primary" disabled={!listo || ocupado} onClick={() => void aceptar()}>Activar aviso</button>
            </>
          }
        >
          <p>Te escribiremos a tu correo institucional una sola vez, cuando «{s.nombre}» abra su próxima convocatoria.</p>
          {faltaDeclaracion && (
            <label className="mt-4 flex items-start gap-2">
              <input type="checkbox" className="mt-0.5 h-4 w-4 shrink-0" checked={mayorEdad} onChange={(e) => setMayorEdad(e.target.checked)} />
              <span>Declaro que soy mayor de 18 años.</span>
            </label>
          )}
          {faltaAutorizacion && (
            <label className="mt-4 flex items-start gap-2">
              <input type="checkbox" className="mt-0.5 h-4 w-4 shrink-0" checked={acepta} onChange={(e) => setAcepta(e.target.checked)} />
              <span>
                Autorizo a la Universidad Nacional de Colombia a usar mi correo institucional para enviarme avisos de convocatorias (aviso de privacidad {VERSION_AVISO}). Esta autorización es distinta de la de postulación y puedo revocarla en «Mis datos y privacidad».
              </span>
            </label>
          )}
        </Dialog>
      )}
    </div>
  )
}
