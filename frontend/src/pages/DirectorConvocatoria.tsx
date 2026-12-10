import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useStore } from '../store'
import { useCambiosSinGuardar } from '../components/CambiosSinGuardar'
import { addDias, cuposDisponibles, diasHasta, enCuanto, fmtFecha, hoyISO, sumarMes } from '../lib/utils'
import { Alerta, Campo, Dialog, HU, PageTitle } from '../components/UI'
import { BadgeConvocatoria } from '../components/Semillero'
import NoPermiso from '../components/NoPermiso'
import type { Semillero } from '../types'

// Un plazo más largo que este pide confirmación (pruebas de usabilidad: un director escribió 12 semanas por 2).
const PLAZO_LARGO_DIAS = 56

function Formulario({ s }: { s: Semillero }) {
  const { actualizarConvocatoria, modo } = useStore()
  // Versión conectada: el director elige la duración y el sistema calcula la fecha. El prototipo no cambia.
  const conectada = modo === 'api'
  const [plazoLargo, setPlazoLargo] = useState(false)
  const [abierta, setAbierta] = useState(s.convocatoria.abierta)
  const [cierre, setCierre] = useState(s.convocatoria.cierre)
  const [cupos, setCupos] = useState(String(s.convocatoria.cupos))
  const [errores, setErrores] = useState<Record<string, string>>({})
  const [cerrarAhora, setCerrarAhora] = useState(false)

  const llenos = s.convocatoria.aceptados >= s.convocatoria.cupos

  // Control y libertad: avisar si se intenta salir con cambios sin guardar
  const instantanea = JSON.stringify({ abierta, cierre, cupos })
  const [guardado, setGuardado] = useState(instantanea)
  const { aviso } = useCambiosSinGuardar(instantanea !== guardado)

  const hoy = new Date()
  const duraciones = [
    { etiqueta: '1 semana', fecha: addDias(hoy, 7) },
    { etiqueta: '2 semanas', fecha: addDias(hoy, 14) },
    { etiqueta: '1 mes', fecha: sumarMes(hoy) },
  ]
  const [otraFecha, setOtraFecha] = useState(false)
  const elegida = otraFecha ? null : duraciones.find((d) => d.fecha === cierre)?.etiqueta ?? null
  const dias = cierre ? diasHasta(cierre, hoy) : null

  const registrar = () => {
    actualizarConvocatoria(s.id, { abierta, cierre, cupos: Number(cupos) })
    setGuardado(instantanea)
  }

  const guardar = (e: React.FormEvent) => {
    e.preventDefault()
    const err: Record<string, string> = {}
    const n = Number(cupos)
    if (!Number.isInteger(n) || n < 1) err.cupos = 'Ingresa un número de cupos mayor o igual a 1'
    if (abierta && cierre < hoyISO()) err.cierre = 'La fecha de cierre debe ser hoy o posterior'
    if (!cierre) err.cierre = 'Elige una fecha de cierre'
    setErrores(err)
    if (Object.keys(err).length) return
    if (conectada && abierta && dias !== null && dias > PLAZO_LARGO_DIAS) {
      setPlazoLargo(true)
      return
    }
    registrar()
  }

  return (
    <>
      <form onSubmit={guardar} className="card space-y-5" aria-labelledby="cv">
        <h2 id="cv" className="section-title">Estado de la convocatoria<HU id="HU-32" /></h2>
        <div className="flex items-center justify-between gap-4 rounded border p-4">
          <div>
            <p className="font-semibold">Convocatoria {abierta ? 'abierta' : 'cerrada'}</p>
            <p className="text-sm text-unal-gris-oscuro">{abierta ? 'Los estudiantes pueden postularse.' : 'No recibes postulaciones.'}</p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={abierta}
            aria-label="Convocatoria abierta"
            onClick={() => setAbierta((v) => !v)}
            className={`relative h-8 w-14 shrink-0 rounded-full transition-colors ${abierta ? 'bg-unal-verde-oscuro' : 'bg-unal-gris-claro'}`}
          >
            <span className={`absolute top-1 h-6 w-6 rounded-full bg-white transition-all ${abierta ? 'left-7' : 'left-1'}`} />
          </button>
        </div>
        {conectada && (
          <fieldset>
            <legend className="mb-2 font-semibold">¿Cuánto tiempo estará abierta?</legend>
            <div className="flex flex-wrap gap-2">
              {duraciones.map((d) => (
                <button
                  key={d.etiqueta}
                  type="button"
                  aria-pressed={elegida === d.etiqueta}
                  className={elegida === d.etiqueta ? 'btn-primary' : 'btn-outline'}
                  onClick={() => { setOtraFecha(false); setCierre(d.fecha) }}
                >
                  {d.etiqueta}
                </button>
              ))}
              <button
                type="button"
                aria-pressed={elegida === null}
                className={elegida === null ? 'btn-primary' : 'btn-outline'}
                onClick={() => { setOtraFecha(true); document.getElementById('c-cierre')?.focus() }}
              >
                Otra fecha
              </button>
            </div>
          </fieldset>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo label="Fecha de cierre" error={errores.cierre} htmlFor="c-cierre">
            <input id="c-cierre" type="date" value={cierre} onChange={(e) => { setOtraFecha(true); setCierre(e.target.value) }} className="input" />
          </Campo>
          <Campo label="Cupos" error={errores.cupos} htmlFor="c-cupos">
            <input id="c-cupos" type="number" min={1} value={cupos} onChange={(e) => setCupos(e.target.value)} className="input" />
          </Campo>
        </div>
        {cierre && (!conectada || dias === null || dias < 0) && <p className="text-sm">La convocatoria se cierra sola el {fmtFecha(cierre)} a las 23:59.</p>}
        {cierre && conectada && dias !== null && dias >= 0 && (
          <div role="status" className="space-y-1 text-sm">
            <p>
              La convocatoria se cierra sola el {fmtFecha(cierre)} a las 23:59: <strong>{enCuanto(dias)}</strong>.
            </p>
            {dias > PLAZO_LARGO_DIAS && (
              <p className="font-semibold text-unal-vino">Es un plazo largo. Revisa que la fecha sea la que quieres.</p>
            )}
          </div>
        )}
        <div className="flex justify-end gap-2">
          <Link to="/director" className="btn-outline">Cancelar</Link>
          <button type="submit" className="btn-primary">Guardar convocatoria</button>
        </div>
        {aviso}
      </form>

      {llenos && s.convocatoria.abierta && (
        <div className="mt-4">
          <Alerta>
            <p className="font-semibold">Cupos llenos: puedes cerrar la convocatoria antes</p>
            <button className="btn-danger mt-3" onClick={() => setCerrarAhora(true)}>Cerrar convocatoria ahora</button>
          </Alerta>
        </div>
      )}
      {plazoLargo && dias !== null && (
        <Dialog
          titulo="¿Confirmas un plazo tan largo?"
          onClose={() => setPlazoLargo(false)}
          acciones={
            <>
              <button className="btn-outline" onClick={() => setPlazoLargo(false)}>Revisar la fecha</button>
              <button className="btn-primary" onClick={() => { setPlazoLargo(false); registrar() }}>Sí, guardar</button>
            </>
          }
        >
          La convocatoria quedará abierta {enCuanto(dias).replace(/^en /, '')}, hasta el {fmtFecha(cierre)}. Los estudiantes podrán postularse hasta esa fecha.
        </Dialog>
      )}
      {cerrarAhora && (
        <Dialog
          titulo="Cerrar convocatoria"
          onClose={() => setCerrarAhora(false)}
          acciones={
            <>
              <button className="btn-outline" onClick={() => setCerrarAhora(false)}>Cancelar</button>
              <button className="btn-danger" onClick={() => { actualizarConvocatoria(s.id, { abierta: false }); setAbierta(false); setCerrarAhora(false) }}>Cerrar ahora</button>
            </>
          }
        >
          Los estudiantes dejarán de ver el botón «Quiero unirme» de inmediato.
        </Dialog>
      )}
    </>
  )
}

export default function DirectorConvocatoria() {
  const { semilleros, sesion } = useStore()
  const s = semilleros.find((x) => x.id === sesion?.semilleroId)
  if (!s) return <NoPermiso />
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <PageTitle hu={['HU-32']} sub={`Convocatoria de «${s.nombre}».`}>Convocatoria</PageTitle>
      <div className="mb-4 flex flex-wrap items-center gap-3 text-sm">
        <BadgeConvocatoria s={s} />
        <span>Cupos disponibles: <strong>{cuposDisponibles(s)}</strong> de {s.convocatoria.cupos}</span>
      </div>
      <Formulario key={`${s.convocatoria.abierta}-${s.convocatoria.cierre}-${s.convocatoria.cupos}`} s={s} />
    </div>
  )
}
