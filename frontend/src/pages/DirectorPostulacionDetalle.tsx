import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useStore } from '../store'
import { cuposDisponibles, fmtFechaHora } from '../lib/utils'
import { Alerta, Dialog, HU, PageTitle } from '../components/UI'
import NoPermiso from '../components/NoPermiso'
import { BadgeEstado } from './DirectorPostulaciones'

export default function DirectorPostulacionDetalle() {
  const { id } = useParams()
  const { semilleros, sesion, postulaciones, abrirPostulacion, decidir, modo } = useStore()
  const [confirmar, setConfirmar] = useState<null | 'Aceptada' | 'Rechazada'>(null)
  const p = postulaciones.find((x) => x.id === id)
  const s = semilleros.find((x) => x.id === sesion?.semilleroId)
  const permitido = !!p && !!s && p.semilleroId === s.id

  useEffect(() => {
    if (permitido && id) abrirPostulacion(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [permitido, id])

  if (!permitido || !p || !s) return <NoPermiso mensaje="No tienes permiso para ver esta postulación" />

  const retirada = p.estado === 'Retirada'
  const pendiente = p.estado === 'Enviada' || p.estado === 'En revisión'
  const sinCupos = s.convocatoria.aceptados >= s.convocatoria.cupos
  const otrasPendientes = postulaciones.filter(
    (x) => x.semilleroId === s.id && x.id !== p.id && (x.estado === 'Enviada' || x.estado === 'En revisión'),
  ).length

  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <nav className="mb-4 text-sm"><Link to="/director/postulaciones" className="text-unal-verde-oscuro underline">← Volver a postulaciones</Link></nav>
      <PageTitle hu={['HU-19']}>Postulación {p.numero}</PageTitle>
      <div className="mb-4 flex flex-wrap items-center gap-3 text-sm">
        <BadgeEstado e={p.estado} />
        <span className="text-unal-gris-oscuro">Recibida el {fmtFechaHora(p.fechaEnvio)}</span>
      </div>

      {retirada ? (
        <Alerta>
          <p className="font-semibold">Postulación retirada</p>
          <p className="mt-1">La persona retiró su postulación o revocó su autorización. Atlas no conserva sus datos.</p>
        </Alerta>
      ) : (
        <section className="card" aria-labelledby="datos-p">
          <h2 id="datos-p" className="section-title mb-2">Datos del formulario</h2>
          <dl className="text-sm">
            {[
              ['Nombre completo', p.nombre],
              ['Programa curricular', p.programa],
              ['Semestre', p.semestre],
              ['Disponibilidad semanal', p.disponibilidad],
              ['Mensaje', p.mensaje || 'Sin mensaje'],
            ].map(([k, v]) => (
              <div key={k} className="border-b py-3 sm:grid sm:grid-cols-[13rem_1fr]">
                <dt className="text-sm font-semibold text-unal-gris-oscuro">{k}</dt>
                <dd className="mt-1 whitespace-pre-wrap sm:mt-0">{v}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {pendiente && (
        <div className="mt-6 flex flex-wrap justify-end gap-3">
          <button className="btn-danger" onClick={() => setConfirmar('Rechazada')}>Rechazar</button>
          <button className="btn-primary" disabled={sinCupos} onClick={() => setConfirmar('Aceptada')}>Aceptar</button>
        </div>
      )}
      {pendiente && sinCupos && (
        <p className="mt-2 text-right text-sm text-unal-gris-oscuro" role="note">
          No puedes aceptar: los cupos están llenos. Aumenta los cupos en <Link to="/director/convocatoria" className="font-semibold text-unal-verde-oscuro underline">Convocatoria</Link> para aceptar más postulaciones.
        </p>
      )}
      {(p.estado === 'Aceptada' || p.estado === 'Rechazada') && p.decisionAt && (
        <div className="mt-6"><Alerta tono="ok">Decisión registrada el {fmtFechaHora(p.decisionAt)}</Alerta></div>
      )}
      <HU id="HU-19" />

      {confirmar && (
        <Dialog
          titulo={confirmar === 'Aceptada' ? 'Aceptar postulación' : 'Rechazar postulación'}
          onClose={() => setConfirmar(null)}
          acciones={
            <>
              <button className="btn-outline" onClick={() => setConfirmar(null)}>Cancelar</button>
              <button className={confirmar === 'Aceptada' ? 'btn-primary' : 'btn-danger'} onClick={() => { decidir(p.id, confirmar); setConfirmar(null) }}>
                Confirmar
              </button>
            </>
          }
        >
          {modo === 'api' ? (
            <AlcanceDecision decision={confirmar} numero={p.numero} otrasPendientes={otrasPendientes} cuposTras={cuposDisponibles(s) - 1} cupos={s.convocatoria.cupos} />
          ) : (
            <p>
              {confirmar === 'Aceptada' ? 'Aceptarás' : 'Rechazarás'} la postulación {p.numero}. Se le notificará a la persona por correo y la decisión quedará registrada con fecha y hora.
            </p>
          )}
        </Dialog>
      )}
    </div>
  )
}

/**
 * Versión conectada. Deja claro que la decisión afecta solo a esta postulación: en las pruebas de usabilidad
 * un director preguntó, justo después de aceptar, «¿a todos o solo?».
 */
function AlcanceDecision({
  decision,
  numero,
  otrasPendientes,
  cuposTras,
  cupos,
}: {
  decision: 'Aceptada' | 'Rechazada'
  numero: string
  otrasPendientes: number
  cuposTras: number
  cupos: number
}) {
  const otras =
    otrasPendientes === 0
      ? 'No hay otras postulaciones pendientes.'
      : otrasPendientes === 1
        ? 'La otra postulación pendiente no cambia.'
        : `Las otras ${otrasPendientes} postulaciones pendientes no cambian.`
  return (
    <div className="space-y-2">
      <p>
        {decision === 'Aceptada' ? 'Aceptarás' : 'Rechazarás'} <strong>solo</strong> la postulación {numero}. {otras}
      </p>
      {decision === 'Aceptada' && (
        <p>
          Aceptar no cierra la convocatoria.{' '}
          {cuposTras > 0
            ? `Después quedarán ${cuposTras} de ${cupos} cupos.`
            : 'Con esta se llenan los cupos: si quieres, cierra la convocatoria desde «Convocatoria».'}
        </p>
      )}
      <p>Se le notificará a la persona por correo y la decisión quedará registrada con fecha y hora.</p>
    </div>
  )
}
