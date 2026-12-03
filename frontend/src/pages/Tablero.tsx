import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Link } from 'react-router-dom'
import { useStore } from '../store'
import { diasDesde, fmtFecha, hoyISO } from '../lib/utils'
import { Badge, HU, PageTitle } from '../components/UI'
import { PERIODO_ACTUAL, PERIODO_ANTERIOR } from '../types'

const META_CRECIMIENTO = 30
const META_VERIFICADAS = 85
const META_AUTORIZACION = 100

function Progreso({ valor, meta, rojo }: { valor: number; meta: number; rojo?: boolean }) {
  return (
    <div className="relative mt-3 h-4 w-full rounded bg-unal-gris-claro/50" role="img" aria-label={`${valor.toFixed(0)} por ciento, meta ${meta} por ciento`}>
      <div className={`h-full rounded ${rojo ? 'bg-unal-rojo' : 'bg-unal-verde-oscuro'}`} style={{ width: `${Math.min(100, valor)}%` }} />
      <div className="absolute -top-1 h-6 w-0.5 bg-unal-texto" style={{ left: `${meta}%` }} title={`Meta ${meta}%`} />
    </div>
  )
}

/** Cifras del tablero. Con datos reales vienen agregadas de GET /metrics; en el prototipo se calculan en memoria. */
function useIndicadores() {
  const { postulaciones, semilleros, metricas } = useStore()
  const viejas = semilleros.filter((s) => diasDesde(s.actualizadoEn) > 182).sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'))
  if (metricas) {
    const { crecimiento: c, fichas: f, autorizacion: a } = metricas
    return {
      periodoActual: c.periodoActual,
      periodoAnterior: c.periodoAnterior,
      actual: c.actual,
      anterior: c.anterior,
      variacion: c.variacion ?? 0,
      bajoMeta: c.bajoMeta ?? false,
      verificadas: f.verificadas,
      totalFichas: f.total,
      pctVerif: f.porcentaje ?? 0,
      cantidadViejas: f.desactualizadas,
      viejas,
      totalAut: a.total,
      sinAut: a.sinAutorizacion,
      pctAut: a.porcentaje ?? 100,
    }
  }
  const actual = postulaciones.filter((p) => p.periodo === PERIODO_ACTUAL).length
  const anterior = postulaciones.filter((p) => p.periodo === PERIODO_ANTERIOR).length
  const variacion = anterior > 0 ? ((actual - anterior) / anterior) * 100 : 0
  const verificadas = semilleros.filter((s) => s.estadoFicha === 'Verificada').length
  const delActual = postulaciones.filter((p) => p.periodo === PERIODO_ACTUAL)
  const sinAut = delActual.filter((p) => p.autorizacionId === null).length
  return {
    periodoActual: PERIODO_ACTUAL as string,
    periodoAnterior: PERIODO_ANTERIOR as string,
    actual,
    anterior,
    variacion,
    bajoMeta: variacion < META_CRECIMIENTO,
    verificadas,
    totalFichas: semilleros.length,
    pctVerif: semilleros.length ? (verificadas / semilleros.length) * 100 : 0,
    cantidadViejas: viejas.length,
    viejas,
    totalAut: delActual.length,
    sinAut,
    pctAut: delActual.length ? ((delActual.length - sinAut) / delActual.length) * 100 : 100,
  }
}

const MES = new Intl.DateTimeFormat('es-CO', { month: 'long', year: 'numeric', timeZone: 'UTC' })

function nombreMes(mes: string): string {
  const texto = MES.format(new Date(`${mes}-01T00:00:00Z`))
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

/** HU-27: respuesta en 48 horas o menos, por mes. Solo existe con datos reales. */
function TiempoDeRespuesta() {
  const { metricas } = useStore()
  if (!metricas) return null
  const { meta, meses } = metricas.respuesta
  return (
    <section className="card mt-5" aria-labelledby="k4">
      <h2 id="k4" className="section-title mb-1">Postulaciones respondidas en 48 horas o menos<HU id="HU-27" /></h2>
      <p className="text-xs text-unal-gris-oscuro">Por mes de envío · Meta: {meta} % · Alerta del KRI 1: más del 15 % tarda más de 48 horas</p>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full text-sm">
          <caption className="sr-only">Porcentaje de postulaciones respondidas a tiempo en los últimos meses</caption>
          <thead className="bg-unal-fondo text-left text-xs font-bold uppercase tracking-wider">
            <tr>
              <th scope="col" className="px-4 py-2">Mes</th>
              <th scope="col" className="px-4 py-2">A tiempo</th>
              <th scope="col" className="px-4 py-2">Más de 48 h</th>
              <th scope="col" className="px-4 py-2">Medidas</th>
              <th scope="col" className="px-4 py-2">Estado</th>
            </tr>
          </thead>
          <tbody>
            {[...meses].reverse().map((m) => (
              <tr key={m.mes} className="border-t" data-testid={`respuesta-${m.mes}`}>
                <th scope="row" className="px-4 py-2 text-left font-semibold">{nombreMes(m.mes)}</th>
                {m.aTiempo === null || m.tarde === null ? (
                  <td colSpan={4} className="px-4 py-2 italic text-unal-gris-oscuro">Sin datos</td>
                ) : (
                  <>
                    <td className="px-4 py-2 font-semibold">{m.aTiempo.toLocaleString('es-CO')} %</td>
                    <td className="px-4 py-2">{m.tarde.toLocaleString('es-CO')} %</td>
                    <td className="px-4 py-2">{m.medidas}</td>
                    <td className="px-4 py-2">
                      <span className="flex flex-wrap gap-3">
                        {m.aTiempo >= meta ? <Badge tone="verde">Meta alcanzada</Badge> : <Badge tone="gris">Bajo la meta</Badge>}
                        {m.alerta && <Badge tone="rojo">Alerta KRI 1</Badge>}
                      </span>
                    </td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export default function Tablero() {
  const k = useIndicadores()
  const { actual, anterior, variacion, bajoMeta, verificadas, pctVerif, viejas, sinAut, pctAut } = k
  const autRoja = pctAut < META_AUTORIZACION

  const datos = [
    { periodo: `Semestre anterior (${k.periodoAnterior})`, total: anterior },
    { periodo: `Semestre actual (${k.periodoActual})`, total: actual },
  ]
  const corte = fmtFecha(hoyISO())

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <PageTitle hu={['HU-24', 'HU-25', 'HU-26']} sub="Vicedecanatura de Investigación y Extensión · Facultad de Ingeniería">Tablero de seguimiento</PageTitle>
      <p className="mb-6 rounded border-l-4 border-unal-gris-oscuro bg-white p-3 text-sm">Reportes agregados: no muestran nombres ni correos de personas.</p>

      <div className="grid gap-5 lg:grid-cols-3">
        <section className="card" aria-labelledby="k1">
          <h2 id="k1" className="section-title mb-1">Crecimiento de postulaciones<HU id="HU-24" /></h2>
          <p className="text-xs text-unal-gris-oscuro">Datos al {corte} · Meta: +{META_CRECIMIENTO} %</p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <span className="flex items-center text-4xl font-bold" data-testid="variacion">
              {variacion >= 0 ? <ArrowUpRight className="mr-1" /> : <ArrowDownRight className="mr-1" />}
              {variacion >= 0 ? '+' : ''}{variacion.toFixed(0)} %
            </span>
            {bajoMeta ? <Badge tone="rojo">Bajo la meta</Badge> : <Badge tone="verde">Meta alcanzada</Badge>}
          </div>
          <p className="mt-2 text-sm">{actual} postulaciones este semestre frente a {anterior} del anterior.</p>
          <div className="mt-3 h-40" role="img" aria-label="Gráfico de postulaciones por semestre">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={datos} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="periodo" tick={{ fontSize: 12 }} interval={0} tickFormatter={(v: string) => v.replace('Semestre ', '').replace(' (', '\n(')} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="total" name="Postulaciones" radius={[2, 2, 0, 0]}>
                  <Cell fill="#565A5C" />
                  <Cell fill="#94B43B" />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="card" aria-labelledby="k2">
          <h2 id="k2" className="section-title mb-1">Fichas verificadas por su director<HU id="HU-25" /></h2>
          <p className="text-xs text-unal-gris-oscuro">Datos al {corte} · Meta: {META_VERIFICADAS} %</p>
          <p className="mt-3 text-4xl font-bold" data-testid="pct-verificadas">{pctVerif.toFixed(0)} %</p>
          <p className="text-sm">{verificadas} de {k.totalFichas} fichas verificadas</p>
          <Progreso valor={pctVerif} meta={META_VERIFICADAS} rojo={pctVerif < META_VERIFICADAS} />
          <p className="mt-4 text-sm font-semibold" data-testid="viejas">{k.cantidadViejas} fichas llevan más de 6 meses sin actualizar</p>
          <ul className="mt-2 max-h-32 space-y-1 overflow-auto text-sm">
            {viejas.map((s) => (
              <li key={s.id}><Link to={`/semilleros/${s.id}`} className="text-unal-verde-oscuro underline">{s.nombre}</Link></li>
            ))}
          </ul>
        </section>

        <section className="card" aria-labelledby="k3">
          <h2 id="k3" className="section-title mb-1">Postulaciones con autorización registrada<HU id="HU-26" /></h2>
          <p className="text-xs text-unal-gris-oscuro">Datos al {corte} · Meta: {META_AUTORIZACION} %</p>
          <p className={`mt-3 text-4xl font-bold ${autRoja ? 'text-unal-rojo' : 'text-unal-verde-oscuro'}`} data-testid="pct-autorizacion">{pctAut.toFixed(0)} %</p>
          <p className="text-sm">{k.totalAut - sinAut} de {k.totalAut} postulaciones del semestre actual</p>
          <Progreso valor={pctAut} meta={META_AUTORIZACION} rojo={autRoja} />
          {autRoja ? (
            <p className="mt-4 rounded bg-unal-rojo p-3 text-sm font-semibold text-white" role="alert" data-testid="casos-sin-aut">
              {sinAut} {sinAut === 1 ? 'caso' : 'casos'} sin autorización registrada
            </p>
          ) : (
            <p className="mt-4 text-sm font-semibold text-unal-verde-oscuro">Todas las postulaciones tienen autorización registrada.</p>
          )}
        </section>
      </div>
      <TiempoDeRespuesta />
    </div>
  )
}
