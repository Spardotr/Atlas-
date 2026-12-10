<div align="center">

<img src="./docs/img/escudo-unal-color.png" alt="Escudo de la Universidad Nacional de Colombia" width="160" />

# Atlas

*Tu mapa hacia la investigación*

Sistema para explorar los semilleros de investigación de la Facultad de Ingeniería y postularse a ellos

<br />

Diego Alberto Romero Olmos · Diego Enrique Molina Sánchez · Juan Pablo Zuluaga Galindo · Diego Fernando Fandiño Quintero · Jhonny Santiago Huerta Meicuaco · Samuel Ricardo Pardo Trujillo · Santiago Serrano González

<br />

**Presentado a:** Docente Jhon Alexander García Camargo

**Institución:** Universidad Nacional de Colombia – Sede Bogotá

Bogotá, Colombia

</div>

---

| Recurso | Enlace |
| --- | --- |
| Frontend en Pruebas (con datos de demostración) | [atlasunal.co](https://atlasunal.co) |
| Swagger de la API en Pruebas | [atlasunal.co/api/v1/docs](https://atlasunal.co/api/v1/docs) |
| Prototipo del Hito 2 (datos simulados) | [atlas-sisinfo.vercel.app](https://atlas-sisinfo.vercel.app) |
| Informe del Hito 2 | [README-hito2.md](README-hito2.md) |

## Contenido

1. [Consolidado de ingeniería recapitulativo](#1-consolidado-de-ingeniería-recapitulativo)
2. [Manual de mantenimiento y operación (DevOps Lite)](#2-manual-de-mantenimiento-y-operación-devops-lite)
3. [Business case (visión industrial)](#3-business-case-visión-industrial)
4. [Reflexión del equipo](#4-reflexión-del-equipo)

---

## 1. Consolidado de ingeniería recapitulativo

> **Pendiente.** Sección a cargo del equipo.

---

## 2. Manual de mantenimiento y operación (DevOps Lite)

### 2.1 Stack tecnológico

| Herramienta | Justificación |
| --- | --- |
| React, TypeScript y Vite | Permitieron reutilizar el prototipo del Hito 2 sin reescribirlo. Las pantallas consumen una sola interfaz de datos, con una fuente simulada y otra conectada a la API. |
| Caddy | Sirve el frontend y reenvía `/api` al backend. Al operar bajo un solo dominio, no se requiere CORS y la cookie de sesión es del mismo sitio. |
| Flask y Gunicorn | Flask es ligero y no impone un ORM, y el equipo ya dominaba Python. Gunicorn es el servidor de producción. |
| psycopg 3 con SQL explícito | Las operaciones críticas (postulación, decisión y eliminación de perfil) afectan varias tablas y requieren transacciones controladas. |
| PostgreSQL | Sus índices parciales, `unaccent`, triggers y vistas implementan buena parte de las reglas del negocio. |
| Google (OpenID Connect) | El acceso usa la cuenta institucional @unal.edu.co; Atlas no almacena contraseñas. |
| Resend | Railway bloquea el SMTP saliente en sus planes de menor costo. Resend opera por HTTPS y su `Idempotency-Key` evita envíos duplicados. En local se usa Mailpit. |
| Bandeja de salida y worker | El correo se registra en la misma transacción que el cambio que lo origina, por lo que no se pierde ni se duplica. No requiere Redis ni cron. |
| Railway y Docker | Los cuatro servicios comparten un proyecto con red privada y usan los mismos contenedores que el entorno local. |
| GitHub Actions | Ejecuta las pruebas en cada pull request y despliega al fusionar en `main`. |
| pytest, Vitest y Bruno | Las reglas residen en SQL, por lo que el backend se prueba contra PostgreSQL real. Bruno valida el flujo completo. |

Las dependencias asumidas son Railway, Google y Resend; el plan gratuito de Resend admite 100 correos diarios y 3.000 mensuales.

Respecto al [Módulo IV](docs/modulo-4-persistencia.md#431-decisiones-y-compromisos), los cambios fueron menores. El correo se envía con Resend debido al bloqueo de SMTP. Los indicadores se calculan con vistas convencionales, sin actualización nocturna, dado el bajo volumen. En Pruebas, el ingreso sin Google se limita a las cuentas de demostración y los correos solo se envían a usuarios que ingresaron con Google, porque los datos de demostración contienen direcciones @unal.edu.co ficticias que podrían pertenecer a personas reales.

### 2.2 Documentación técnica

<img src="./docs/img/deployment-architecture.png" alt="Arquitectura de despliegue de Atlas: frontend, backend, worker y PostgreSQL en Railway, con Google, Resend y GitHub Actions" width="760" />

Atlas es un monolito modular. El backend se compone de ocho módulos con tres capas (rutas, servicio y repositorio); cada módulo es dueño de sus tablas y solo se comunica con otros a través de su servicio, regla que verifica `backend/tests/test_architecture.py`. El worker comparte el código del backend y se ejecuta con otro comando de inicio. Los módulos están en `backend/app/modules/`, las migraciones en `backend/migrations/`, el frontend en `frontend/` y la colección de Bruno en `bruno/`.

**Entorno local.**

```bash
docker compose up --build
```

El comando levanta la aplicación en http://localhost:8080, de la misma forma que en Railway. Swagger está disponible en `/api/v1/docs`, los correos se capturan en Mailpit (http://localhost:8025) y las cuentas de demostración se encuentran en el panel *Modo evaluación*. El frontend con recarga en caliente se ejecuta con `npm install && npm run dev:api` en `frontend/`. Para usar Google en local se requieren `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` en un archivo `.env`, y la URL `http://localhost:8080/api/v1/auth/callback` registrada en el cliente OAuth. `docker compose down -v` elimina la base local.

**Pruebas.**

```bash
docker compose run --rm backend pytest                  # backend, contra PostgreSQL real
cd frontend && npm test                                 # frontend
cd bruno && npx @usebruno/cli@4.4.0 run -r --env local  # flujo completo, con la aplicación en ejecución
```

Cada criterio de aceptación tiene una prueba con el ID de la historia en su nombre. GitHub Actions ejecuta las pruebas del backend y del frontend en cada pull request, y ninguna prueba invoca la API real de Resend.

**Despliegue.** Railway aloja cuatro servicios: `frontend` (el único con dominio público, atlasunal.co), `backend`, `worker` y `postgres`. Al fusionar en `main`, si las pruebas pasan, GitHub Actions despliega solo los servicios modificados, comenzando por el backend. Las migraciones se aplican al arrancar el backend. Los correos se capturan en Mailpit en local, se envían en Pruebas solo a usuarios que ingresaron con Google y, en UAT, se enviarán a todos los destinatarios.

Las variables del backend y del worker se documentan en [.env.example](.env.example); las del frontend, en el [Caddyfile](frontend/Caddyfile). Tres son críticas: `PUBLIC_BASE_URL` debe coincidir con el dominio público, porque con ella se construye la URL de retorno de Google; `CANONICAL_HOST` redirige cualquier otro dominio al oficial, y `RESEND_API_KEY` existe solo en el worker, como variable sellada. Un cambio de dominio exige registrar primero la nueva URL de retorno en Google y luego actualizar esas variables; en el orden inverso, el inicio de sesión falla durante la transición.

**Operación.** El estado del sistema se verifica en `https://atlasunal.co/api/v1/health`, que responde `{"status":"ok","database":"ok"}`. Los logs se consultan en Railway (`railway logs --service backend` o `worker`) y no contienen nombres ni correos. Cada correo es una fila de `outbox_email` cuyo estado indica el resultado: `skipped`, en Pruebas, significa que el destinatario no ha ingresado con Google; `failed` registra el motivo en `last_error`, y un `pending` persistente suele indicar que el worker está detenido o que se agotó la cuota de Resend.

Los cambios de esquema se hacen con una migración nueva en `backend/migrations/`, siempre mediante pull request. Una migración aplicada no se modifica, porque el backend no arranca si cambia su checksum; las correcciones van en una migración nueva. Las fichas se cargan con el CSV de TH-01 ([formato](backend/app/modules/imports/__init__.py)) desde Swagger, con una cuenta de Vicedecanatura; ese rol se asigna con `VICE_DEAN_EMAILS` y se aplica en el siguiente inicio de sesión. Los datos reales se cargan en UAT, nunca en Pruebas.

Los incidentes más frecuentes son dos. Un error 502 en `/api` indica que el backend está detenido o que el frontend se desplegó antes que él; se resuelve con `railway service redeploy --service frontend`. Un `redirect_uri_mismatch` de Google indica que falta la URL de retorno en el cliente OAuth. Ante un despliegue defectuoso, Railway permite volver a uno reciente con *Rollback*; las migraciones no se revierten.

**Seguridad.** Los secretos se guardan solo en Railway o en el `.env` local, nunca en el repositorio; un secreto expuesto se revoca y se reemplaza. Atlas no gestiona contraseñas: el acceso es con Google y cada ruta verifica rol y propiedad en el servidor. El sistema no almacena datos sensibles, los indicadores solo muestran cifras agregadas y los accesos de directores a postulaciones quedan en `audit_event`, que no admite cambios ni borrados.

**Continuidad.** Cada cambio se trabaja en una rama con su pull request, con commits que referencian la historia (`HU-17: ...`) y rutas nuevas documentadas en `openapi.yaml`. El modo simulado del prototipo no se modifica. Ante una mayor carga, el primer ajuste es aumentar `WEB_CONCURRENCY` y `GUNICORN_THREADS`; la API no guarda estado, por lo que admite réplicas sin cambios de código.

Quedan pendientes la verificación en Pruebas de los correos de HU-18 y HU-21, la salida de la aplicación de Google del modo de prueba y la creación de UAT. El equipo debe definir el correo de la Vicedecanatura, el contacto de `/ayuda` y el plazo de HU-22. Antes de UAT se recomienda un rol de base de datos que no pueda desactivar el trigger de `audit_event`. HU-31, TH-03 y las historias Could quedaron fuera del alcance por decisión del equipo.

**Referencias.** Las reglas de implementación (alcance, criterios de aceptación y esquema) están en [CLAUDE.md](CLAUDE.md), y el contrato de la API, en [openapi.yaml](backend/app/api_docs/openapi.yaml).

---

## 3. Business case (visión industrial)

### 3.2 Impacto en el KPI principal

El Hito 1 definió como indicador principal el tiempo de respuesta a una
postulación, y Atlas lo implementa en HU-27: el porcentaje de postulaciones
que el director decide dentro de las 48 horas siguientes al envío. Es el
indicador principal porque mide justo lo que el proceso actual no puede
ofrecer. Hoy la postulación viaja por correo y nadie registra cuándo se
envió ni cuándo se respondió, de modo que la Facultad no puede exigir un
plazo que no observa.

| Campo | Definición |
| --- | --- |
| Indicador | Postulaciones respondidas en 48 horas o menos |
| Fórmula | Postulaciones en plazo ÷ postulaciones medidas, por mes de envío en hora de Bogotá |
| Línea base | No medible en el proceso actual |
| Meta | 90 % |
| Instrumento | Vista `analytics.application_response_time` → `GET /metrics` → tablero de la Vicedecanatura |
| Frecuencia | Mensual, con ventana móvil de seis meses |
| Umbral de alerta | KRI 1, cuando más del 15 % de las postulaciones del mes supera las 48 horas |
| Responsable | Vicedecanatura de Investigación y Extensión |

Cuenta como respuesta la decisión de aceptar o rechazar, en horas corridas.
Abrir la postulación no cuenta, porque el estudiante no percibe esa lectura y tampoco obtiene una respuesta.
Una postulación entra al cálculo solo cuando ya cumplió las 48 horas: las
retiradas antes de ese plazo quedan fuera y las retiradas después cuentan
como tardías. Un mes sin postulaciones medidas se muestra como «Sin datos»
y no como 0 %, para que la ausencia de actividad no se lea como
incumplimiento.

El proceso actual no tiene línea base, debido a que se. La
vinculación se tramitaba por correo entre el estudiante y el director, sin
registro de fechas ni plazo acordado, así que no existe una serie contra la
cual comparar. Esa ausencia es en sí misma el hallazgo del Hito 1: un proceso
sin instrumento de medición es un proceso que nadie puede exigir. La primera
medición real se toma en UAT, sobre postulaciones de estudiantes reales; el
tablero ya está construido para tomarla y las pruebas del indicador están en
`backend/tests/test_metrics.py`.

Tres indicadores secundarios acompañan al principal en el mismo tablero.
HU-24 sigue el crecimiento de postulaciones entre semestres y marca «Bajo la
meta» por debajo del 30 %. HU-25 muestra qué proporción de las fichas fue
verificada por su director, que es la condición para que el catálogo sea
confiable. HU-26 muestra qué proporción de las postulaciones tiene
autorización de tratamiento de datos registrada, y por diseño debería
mantenerse en el 100 %: cualquier cifra menor indica un defecto, no una
tendencia.

---

## 4. Reflexión del equipo

> **Pendiente.** La escribe el equipo sin herramientas de IA, según los acuerdos de trabajo.
