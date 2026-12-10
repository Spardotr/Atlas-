import { useState } from 'react'
import { useStore } from '../store'
import { normalizarUrl } from '../lib/utils'
import { TIPOS_TRABAJO, type DatosTrabajo, type Semillero, type TipoTrabajo, type Trabajo } from '../types'
import { Badge, Campo, Dialog } from './UI'

/** Ponencias y trabajos de los estudiantes, del más reciente al más antiguo (los ordena el servidor). */
export function ListaTrabajos({ trabajos, acciones }: { trabajos: Trabajo[]; acciones?: (t: Trabajo) => React.ReactNode }) {
  return (
    <ul className="divide-y">
      {trabajos.map((t) => (
        <li key={t.id} className="py-3 first:pt-0 last:pb-0">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              <Badge tone="gris" punto={false}>{t.tipo}</Badge>
              <p className="mt-1 font-semibold leading-snug">
                {t.enlace ? (
                  <a className="text-unal-verde-oscuro underline" href={t.enlace} target="_blank" rel="noopener noreferrer">
                    {t.titulo}
                    <span className="sr-only"> (se abre en una pestaña nueva)</span>
                  </a>
                ) : (
                  t.titulo
                )}
              </p>
              <p className="text-sm text-unal-gris-oscuro">{[t.evento, t.anio].filter(Boolean).join(' · ')}</p>
              {t.autores && <p className="text-sm">Autores: {t.autores}</p>}
            </div>
            {acciones?.(t)}
          </div>
        </li>
      ))}
    </ul>
  )
}

const VACIO = { tipo: 'Ponencia' as TipoTrabajo, titulo: '', evento: '', anio: '', enlace: '', autores: '', publicarAutores: false }
type Errores = Partial<Record<'titulo' | 'anio' | 'enlace', string>>

/** Versión conectada: el director publica, corrige y quita las ponencias y trabajos de su ficha. */
export function GestionTrabajos({ s }: { s: Semillero }) {
  const { guardarTrabajo, borrarTrabajo } = useStore()
  const [editando, setEditando] = useState<string | 'nuevo' | null>(null)
  const [f, setF] = useState(VACIO)
  const [errores, setErrores] = useState<Errores>({})
  const [enviando, setEnviando] = useState(false)
  const [quitar, setQuitar] = useState<Trabajo | null>(null)
  const trabajos = s.trabajos ?? []
  const ultimoAnio = new Date().getFullYear() + 1

  const abrir = (t?: Trabajo) => {
    setErrores({})
    setEditando(t ? t.id : 'nuevo')
    setF(
      t
        ? { tipo: t.tipo, titulo: t.titulo, evento: t.evento ?? '', anio: String(t.anio), enlace: t.enlace ?? '', autores: t.autores ?? '', publicarAutores: !!t.publicarAutores }
        : VACIO,
    )
  }

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault()
    const anio = Number(f.anio)
    const enlace = f.enlace.trim() ? normalizarUrl(f.enlace) : ''
    const nuevos: Errores = {}
    if (!f.titulo.trim()) nuevos.titulo = 'Escribe el título.'
    if (!Number.isInteger(anio) || anio < 1950 || anio > ultimoAnio) nuevos.anio = `Escribe un año entre 1950 y ${ultimoAnio}.`
    if (enlace === null) nuevos.enlace = 'Escribe un enlace válido, por ejemplo https://repositorio.unal.edu.co/…'
    setErrores(nuevos)
    if (Object.keys(nuevos).length) return
    const datos: DatosTrabajo = {
      tipo: f.tipo,
      titulo: f.titulo,
      evento: f.evento,
      anio,
      enlace: enlace || undefined,
      autores: f.autores,
      publicarAutores: !!f.autores.trim() && f.publicarAutores,
    }
    setEnviando(true)
    const ok = await guardarTrabajo(s.id, datos, editando === 'nuevo' ? undefined : editando ?? undefined)
    setEnviando(false)
    if (ok) setEditando(null)
  }

  return (
    <section aria-labelledby="trabajos-dir" className="card mt-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="trabajos-dir" className="section-title">Ponencias y trabajos de los estudiantes</h2>
        {editando === null && (
          <button type="button" className="btn-outline" onClick={() => abrir()}>Agregar trabajo</button>
        )}
      </div>
      <p className="text-sm text-unal-gris-oscuro">
        Se muestran en la ficha pública. Usa enlaces (repositorio, memorias del evento): Atlas no guarda archivos.
      </p>

      {editando !== null && (
        <form onSubmit={guardar} className="space-y-3 rounded border p-4" aria-label={editando === 'nuevo' ? 'Nuevo trabajo' : 'Editar trabajo'}>
          <Campo label="Tipo" htmlFor="t-tipo">
            <select id="t-tipo" className="input" value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value as TipoTrabajo })}>
              {TIPOS_TRABAJO.map((t) => <option key={t}>{t}</option>)}
            </select>
          </Campo>
          <Campo label="Título" htmlFor="t-titulo" error={errores.titulo}>
            <input id="t-titulo" className="input" maxLength={300} value={f.titulo} onChange={(e) => setF({ ...f, titulo: e.target.value })} />
          </Campo>
          <Campo label="Evento o revista" htmlFor="t-evento" hint="Opcional. Ej.: Encuentro Nacional de Semilleros 2026">
            <input id="t-evento" className="input" maxLength={200} value={f.evento} onChange={(e) => setF({ ...f, evento: e.target.value })} />
          </Campo>
          <Campo label="Año" htmlFor="t-anio" error={errores.anio}>
            <input id="t-anio" className="input" inputMode="numeric" value={f.anio} onChange={(e) => setF({ ...f, anio: e.target.value })} />
          </Campo>
          <Campo label="Enlace" htmlFor="t-enlace" error={errores.enlace} hint="Opcional. Dirección pública del trabajo o de la ponencia.">
            <input id="t-enlace" className="input" maxLength={500} value={f.enlace} onChange={(e) => setF({ ...f, enlace: e.target.value })} />
          </Campo>
          <Campo label="Autores" htmlFor="t-autores" hint="Opcional. Solo nombres: no escribas correos ni otros datos personales.">
            <input
              id="t-autores"
              className="input"
              maxLength={500}
              value={f.autores}
              onChange={(e) => setF({ ...f, autores: e.target.value, publicarAutores: false })}
            />
          </Campo>
          <label className="flex cursor-pointer items-start gap-2 text-sm font-semibold">
            <input
              type="checkbox"
              className="mt-0.5 h-5 w-5 accent-unal-verde-oscuro"
              disabled={!f.autores.trim()}
              checked={!!f.autores.trim() && f.publicarAutores}
              onChange={(e) => setF({ ...f, publicarAutores: e.target.checked })}
            />
            Los autores autorizaron publicar su nombre
          </label>
          {f.autores.trim() && !f.publicarAutores && (
            <p className="text-sm text-unal-gris-oscuro">Sin esta autorización, los nombres no se muestran en la ficha pública.</p>
          )}
          <div className="flex gap-2">
            <button type="submit" className="btn-primary" disabled={enviando}>{editando === 'nuevo' ? 'Publicar trabajo' : 'Guardar cambios'}</button>
            <button type="button" className="btn-outline" onClick={() => setEditando(null)}>Cancelar</button>
          </div>
        </form>
      )}

      {trabajos.length > 0 ? (
        <ListaTrabajos
          trabajos={trabajos}
          acciones={(t) => (
            <div className="flex gap-2">
              <button type="button" className="btn-outline" onClick={() => abrir(t)} aria-label={`Editar «${t.titulo}»`}>Editar</button>
              <button type="button" className="btn-outline" onClick={() => setQuitar(t)} aria-label={`Quitar «${t.titulo}»`}>Quitar</button>
            </div>
          )}
        />
      ) : (
        editando === null && <p className="text-sm italic text-unal-gris-oscuro">Aún no has publicado ponencias ni trabajos.</p>
      )}

      {quitar && (
        <Dialog
          titulo="Quitar trabajo"
          onClose={() => setQuitar(null)}
          acciones={
            <>
              <button className="btn-outline" onClick={() => setQuitar(null)}>Cancelar</button>
              <button
                className="btn-primary"
                onClick={async () => {
                  const t = quitar
                  setQuitar(null)
                  await borrarTrabajo(s.id, t.id)
                }}
              >
                Quitar de la ficha
              </button>
            </>
          }
        >
          <p>«{quitar.titulo}» dejará de mostrarse en la ficha pública.</p>
        </Dialog>
      )}
    </section>
  )
}
