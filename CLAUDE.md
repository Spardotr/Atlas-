# CLAUDE.md — Atlas

Atlas es el sistema para explorar los semilleros de investigación de la Facultad de Ingeniería (UNAL, sede Bogotá) y postularse a ellos. Este archivo guía la implementación de las 22 historias Must del MVP, más TH-01 y TH-02, la conexión del frontend con la API, el despliegue en Railway, el envío real de correos con Resend y, después, siete historias Should más TH-04 (fases 10 y 11).

La fuente de verdad del alcance es el backlog del Hito 1 (sección 4.4) y la arquitectura del Hito 2 (Módulo IV). Si algo aquí contradice esos documentos, pregunta antes de seguir. Lo que el equipo ya decidió está en [Decisiones del equipo](#decisiones-del-equipo).

## Reglas que no se negocian

- **Idioma:** código, tablas, columnas, rutas, claves JSON, ramas y commits en inglés. Textos de la interfaz y mensajes de error para el usuario en español.
- **Alcance:** las historias Must y las de las fases 10 y 11 (siete Should y TH-04). No implementes las demás Should (HU-11, HU-31 y TH-03) ni las Could, aunque parezcan fáciles. Si el prototipo muestra una función que la API no cubre, el frontend conectado la oculta; no la simula. Lo nuevo de las fases 10 y 11 solo cambia el modo API: el modo simulado, que es el prototipo de Vercel, se queda como está.
- **Sin ORM:** el acceso a datos es SQL explícito en los archivos `repository.py`. Las operaciones que tocan varias tablas en una transacción (enviar postulación, decidir, eliminar perfil) van en funciones SQL o en una transacción explícita del repositorio.
- **Fronteras entre módulos:** un módulo solo llama al `service.py` de otro módulo. Nunca importa el `repository.py` de otro ni consulta sus tablas.
- **Permisos en el servidor:** cada ruta verifica rol y propiedad en la capa de servicio. La interfaz puede ocultar botones, pero nunca es la única barrera.
- **Datos personales:** ningún campo sensible (salud, creencias, origen, etc.). No escribas nombres ni correos en logs. Los indicadores solo exponen cifras agregadas.
- **Secretos:** nunca en el repositorio, en este archivo, en issues ni en mensajes. Todo va por variables de entorno documentadas en `.env.example`, con valores vacíos. La API key de Resend solo existe en las variables del servicio `worker` de cada ambiente y en el `.env` local de quien la necesite. Si una key queda expuesta, se revoca en Resend y se crea otra.
- **Infraestructura:** todo se despliega en Railway: frontend, backend, worker y base de datos. No cambies servicios ni variables de Railway sin avisar al equipo. El prototipo del Hito 2 en Vercel (`atlas-sisinfo.vercel.app`) es una entrega evaluada: no lo borres ni cambies su configuración. El `vercel.json` de la raíz lo construye desde `frontend/` con datos simulados.
- **Datos de demostración:** mientras no haya datos reales, la base se llena con los datos ficticios del prototipo (`backend/seeds/`). Nunca los mezcles con datos reales. Con datos de demostración, los correos reales solo salen a destinatarios autorizados (ver [Envío de correos](#envío-de-correos)).

## Forma de trabajo

Todas las fases se desarrollan y se prueban en local con Docker Compose. Una fase termina cuando sus pruebas pasan con `docker compose run --rm backend pytest`. El despliegue en Railway es la última fase, cuando todo funciona en local. El envío real de correos (Fase 9) también se desarrolla en local, con Mailpit y pruebas que simulan a Resend, y se activa en Railway al final. Las fases 10 y 11 (historias Should) siguen la misma regla.

## Stack

| Capa | Tecnología | Dónde corre |
| --- | --- | --- |
| Frontend | React con Vite (ya existe en este repositorio) | Railway: Caddy sirve el build y reenvía `/api` al backend |
| Backend | Python 3.12, Flask, Gunicorn, psycopg 3 | Railway (contenedor Docker) |
| Base de datos | PostgreSQL 16 en local; 18 en Railway (su plantilla). Las pruebas pasan en ambas | Railway (servicio administrado) |
| Correo | Resend por API HTTPS en Pruebas y UAT; Mailpit (SMTP) en local | Resend; el `worker` de Railway lo llama |
| Autenticación | Google Workspace con OpenID Connect (Authlib) | — |

El frontend tiene dos fuentes de datos detrás de la misma interfaz `useStore()` (`frontend/src/storeContext.ts`). Con `npm run dev` y `npm run build` usa los datos simulados de `frontend/src/store.tsx`, que es lo que publica Vercel para el prototipo del Hito 2 y lo que usan las pruebas de flujos. Con `npm run dev:api` y `npm run build:api` (`frontend/.env.api` define `VITE_DATA_SOURCE=api`) usa la API a través de `frontend/src/api/`; es lo que se despliega en Railway.

## Estructura del repositorio

El frontend vive en `frontend/` y el backend en `backend/`. En la raíz quedan el `README.md` (su sección 2 es el manual de mantenimiento y operación), el informe del Hito 2 (`README-hito2.md`, `docs/`), `docker-compose.yml` y `vercel.json`. Las secciones 1, 3 y 4 del README las escribe el equipo; la 4 (reflexión del equipo) se escribe sin IA, según los acuerdos de trabajo: no la redactes ni la edites.

```text
.
├── docker-compose.yml             # local: la app completa (frontend, backend, worker, db, Mailpit) y los datos de demostración
├── .env.example
├── vercel.json                    # prototipo del Hito 2: construye frontend/ con datos simulados
├── bruno/                         # colección de Bruno: el flujo completo del MVP contra la app local
├── frontend/
│   ├── Dockerfile                 # Railway: build de Vite servido por Caddy
│   ├── Caddyfile                  # archivos estáticos + proxy de /api al backend
│   ├── .env.api                   # VITE_DATA_SOURCE=api para dev:api y build:api (sin secretos)
│   ├── package.json
│   └── src/                       # React; src/api/ habla con el backend, src/store.tsx es el modo simulado
└── backend/
    ├── Dockerfile
    ├── entrypoint.sh              # runs migrations, then gunicorn on $PORT
    ├── requirements.txt
    ├── wsgi.py
    ├── app/
    │   ├── __init__.py            # app factory and dependency wiring
    │   ├── config.py              # reads environment variables
    │   ├── shared/                # db pool, errors, auth decorators, clock
    │   ├── api_docs/              # openapi.yaml and Swagger UI (GET /api/v1/docs)
    │   └── modules/
    │       ├── identity/          # routes.py, service.py, repository.py, providers/
    │       ├── catalog/
    │       ├── calls/
    │       ├── applications/
    │       ├── privacy/
    │       ├── notifications/     # outbox, worker.py, senders/ (resend, smtp, console), templates/
    │       ├── metrics/
    │       └── imports/
    ├── migrations/                # 001_*.sql, 002_*.sql ... + migrate.py
    ├── seeds/                     # datos de demostración del prototipo
    └── tests/
```

Cada módulo tiene tres capas: `routes.py` traduce HTTP, `service.py` aplica reglas y permisos, `repository.py` ejecuta SQL.

## Comandos

```bash
docker compose up --build                                    # la app completa, como en Railway: http://localhost:8080
docker compose run --rm backend pytest                       # pruebas contra PostgreSQL real
docker compose run --rm backend python migrations/migrate.py # migraciones
docker compose down -v                                       # borra la base local; el siguiente up la vuelve a llenar
cd frontend && npm install && npm run dev:api               # frontend con recarga en caliente: http://localhost:5173
cd frontend && npm run dev                                   # frontend con datos simulados (prototipo)
cd frontend && npm test                                      # pruebas del frontend
cd bruno && npx @usebruno/cli@4.4.0 run -r --env local       # flujo completo del MVP contra la app local
```

- App: `http://localhost:8080`. Es la imagen del frontend que despliega Railway: Caddy sirve el build y reenvía `/api` al backend. Las cuentas de demostración están en el panel *Modo evaluación*.
- Datos de demostración: el servicio `seed` los carga en cada `up` si la base no tiene fichas (`python -m seeds.demo --if-empty`); nunca toca una base con datos.
- Swagger: `http://localhost:8080/api/v1/docs`, con `API_DOCS_ENABLED=true` (docker compose lo activa). Comparte la sesión con la app: entra con `POST /auth/dev-login` y prueba cualquier ruta.
- API directa: `http://localhost:8000/api/v1`. Vite reenvía `/api` desde el puerto 5173.
- Correos de prueba: `http://localhost:8025` (Mailpit). Los enlaces de los correos apuntan a la app (`PUBLIC_BASE_URL`). En local el `worker` usa `EMAIL_BACKEND=smtp` y no necesita API key.
- Resend a mano, si hace falta: pon tu propia key en `.env` (ignorado por git), define `EMAIL_BACKEND=resend` y envía solo a `delivered@resend.dev` o a tu propio correo. Nunca a las cuentas de demostración.
- Bruno: (solo en local) la colección de `bruno/` recorre el MVP de punta a punta (ambiente `local`) y revisa los criterios de aceptación, incluidos los correos en Mailpit. Cada corrida usa un estudiante nuevo, así que se puede repetir.
- En local, `DEV_LOGIN_ENABLED=true` permite entrar sin Google (`POST /auth/dev-login`). Solo acepta las cuentas de demostración, para que nadie entre como otra persona; docker compose define `DEV_LOGIN_EMAILS=*`, que acepta cualquier correo institucional y es solo para local. No se activa en UAT ni en ambientes con datos reales.

## Esquema de datos

Las migraciones son archivos SQL numerados en `backend/migrations/`. `migrate.py` los aplica en orden y registra cada uno en `schema_migrations` con su checksum. Nunca edites una migración ya aplicada: crea una nueva.

### Tablas del MVP

| Tabla | Columnas clave | Reglas |
| --- | --- | --- |
| `app_user` | `id`, `email` (unique), `full_name`, `program`, `semester`, `role`, `adult_declared_at`, `email_confirmed_at`, `deleted_at`, `created_at` | `role` en `student`, `director`, `vice_dean`. El correo no se edita. Al eliminar el perfil, la fila se anonimiza. |
| `seedbed` | `id`, `acronym`, `name`, `department`, `area`, `research_group`, `presentation`, `requirements`, `director_name`, `director_email`, `director_id` FK, `record_status`, `verified_at`, `updated_at`, `phone`, `phone_public`, `whatsapp`, `whatsapp_public`, `director_edited_fields`, `extra` JSONB | `record_status` en `preloaded`, `verified`. Un teléfono o WhatsApp solo se publica si su `*_public` es verdadero. `area` en la lista cerrada: las 10 áreas del prototipo más 5 que agrega la migración 008 (solo la versión conectada las ofrece). `kind` en `seedbed`: `seedbed` o `research_group` (migración 009); los grupos no abren convocatorias. |
| `research_line` | `id`, `seedbed_id` FK, `name` | — |
| `open_call` | `id`, `seedbed_id` FK, `term`, `status`, `closes_on`, `seats`, `opened_at`, `closed_at` | Índice único parcial: una sola convocatoria `open` por semillero. |
| `application` | `id`, `number` (unique, formato `ATL-2026-0001`), `call_id` FK, `student_id` FK, `consent_id` FK, `availability`, `motivation` (≤500), `status`, `submitted_at`, `decided_at`, `decided_by` FK | Índice único parcial por (`student_id`, `call_id`) sobre `submitted`, `in_review` y `accepted`: tras un retiro o un rechazo puede volver a postularse. `status` en `submitted`, `in_review`, `accepted`, `rejected`, `withdrawn`. |
| `consent` | `id`, `user_id` FK, `purpose`, `notice_version`, `granted_at`, `revoked_at` | `purpose` en `application`, `notices`. Una sola autorización vigente por usuario y finalidad. Nunca se borra: revocar llena `revoked_at`. |

### Tablas de soporte

| Tabla | Uso |
| --- | --- |
| `outbox_email` | Bandeja de salida: `recipient`, `template`, `purpose`, `payload` JSONB, `status`, `attempts`, `next_attempt_at`, `last_error`, `provider_message_id`, `created_at`, `sent_at`. `status` en `pending`, `sent`, `failed`, `skipped`, `cancelled`. Las columnas nuevas llegan en una migración nueva. |
| `audit_event` | Decisiones, revocaciones, eliminaciones y, desde la Fase 10, accesos de directores a postulaciones (TH-04): `actor_id`, `action`, `entity`, `entity_id`, `detail` JSONB, `occurred_at`. Solo inserciones. |
| `change_log` | Historial de cambios de `seedbed`, `open_call`, `application` y `product`, llenado por un trigger. Solo inserciones. Sin datos personales. |

### Cambios de las fases 10 y 11

Llegan en migraciones nuevas.

| Cambio | Detalle | Historias |
| --- | --- | --- |
| `call_alert` (tabla nueva, del módulo `calls`) | `id`, `user_id` FK, `seedbed_id` FK, `consent_id` FK, `created_at`, `notified_at`, `cancelled_at`. Índice único parcial por (`user_id`, `seedbed_id`) mientras `notified_at` y `cancelled_at` sean nulos: un solo aviso activo por estudiante y semillero. | HU-13, HU-14 |
| `application.status_changed_at` | Fecha del último cambio de estado. Para las filas existentes, la migración usa `coalesce(decided_at, submitted_at)`. | HU-23, HU-27 |
| `application.reminder_sent_at` | Cuándo se encoló el aviso de HU-22. Nula mientras no se encole. | HU-22 |
| Trigger en `audit_event` | Rechaza `UPDATE`, `DELETE` y `TRUNCATE`. Ya existía (migración 001). | TH-04 |
| Vista `analytics.application_response_time` | Postulaciones en plazo, tarde y medidas, por mes. | HU-27 |

### Tablas de extensión

Existen también `member`, `project`, `product` y `classification`, y en `seedbed` las columnas `col_code`, `un_status`, `scienti_status`, `address`, `group_email`, `gruplac_url`, `website_url`, `strategic_focus`, `research_priorities`, `interdisciplinary_view`. Sirven para extender el sistema sin migraciones; el MVP no las expone en la API. La excepción es `minciencias_category` (migración 010): los grupos de investigación la muestran en la ficha. Viene del CSV de carga, toma los valores `A1`, `A`, `B`, `C`, `recognized` o `not_applicable`, y `NULL` significa sin información. El director no la edita.

**Ponencias y trabajos (migración 011).** `product` sí se usa: guarda las ponencias y los trabajos de los estudiantes que el director publica en su ficha (`product_type` en `talk`, `poster`, `article`, `thesis`, `software`, `other`; título, `venue`, `year` y `url`, solo enlaces http o https). `authors` es un dato personal: solo se publica si el director marca `authors_public` («Los autores autorizaron publicar su nombre»), vuelve a `false` si cambian los nombres y nunca llega a `change_log`. Máximo 100 por ficha.

## Mapa de API

Todo bajo `/api/v1`, en JSON. Errores con la forma `{"code", "message", "field"}`: 401 sin sesión, 403 sin permiso, 404 no existe, 409 conflicto, 422 dato inválido.

| Método y ruta | Rol | Historias |
| --- | --- | --- |
| `GET /health` | Público | — |
| `GET /auth/options` | Público | HU-08 (qué métodos de ingreso ofrece el ambiente) |
| `GET /auth/login?next=` | Público | HU-08 |
| `GET /auth/callback` | Público | HU-08, HU-09, HU-10 |
| `POST /auth/dev-login` | Público, solo con `DEV_LOGIN_ENABLED` | Desarrollo |
| `GET /me` | Autenticado | HU-09 |
| `POST /auth/logout` | Autenticado | HU-08 |
| `GET /seedbeds?q=&area=&page=` | Público | HU-01, HU-02, HU-03 |
| `GET /areas` | Público | HU-03 |
| `GET /seedbeds/{id}` | Público | HU-04, HU-12 |
| `POST /seedbeds/{id}/verification` | Autenticado | HU-29 |
| `PATCH /seedbeds/{id}` | Director dueño | HU-30 |
| `POST /seedbeds/{id}/calls` | Director dueño | HU-32, HU-14 |
| `PATCH /calls/{id}` | Director dueño | HU-32 |
| `POST /seedbeds/{id}/products` | Director dueño | Ponencias y trabajos (fuera de las Must) |
| `PATCH /products/{id}` | Director dueño | Ponencias y trabajos |
| `DELETE /products/{id}` | Director dueño | Ponencias y trabajos |
| `POST /me/adult-declaration` | Estudiante | HU-15 |
| `POST /me/consents` | Estudiante | HU-16, HU-13 |
| `GET /me/call-alerts` | Estudiante | HU-13 |
| `PUT /me/call-alerts/{seedbed_id}` | Estudiante | HU-13 |
| `DELETE /me/call-alerts/{seedbed_id}` | Estudiante | HU-13 |
| `POST /calls/{id}/applications` | Estudiante | HU-17 |
| `GET /me/applications` | Estudiante | HU-21, HU-23 |
| `GET /seedbeds/{id}/applications` | Director dueño | HU-19, TH-04 |
| `GET /applications/{id}` | Director dueño | HU-19, TH-04 |
| `POST /applications/{id}/review` | Director dueño | HU-23 |
| `POST /applications/{id}/decision` | Director dueño | HU-19, HU-21 |
| `GET /me/data` | Estudiante | HU-33, HU-13 |
| `PATCH /me/data` | Estudiante | HU-34 |
| `POST /me/consents/{id}/revocation` | Estudiante | HU-36 |
| `DELETE /me` | Estudiante | HU-35 |
| `GET /metrics` | Vicedecanatura | HU-24, HU-25, HU-26, HU-27 |
| `POST /admin/seedbeds/import` | Vicedecanatura | TH-01 |

`PATCH` solo asigna valores (nunca incrementos), para que sea idempotente. Revocar, verificar y pasar a revisión son `POST` a un subrecurso: quedan explícitos, se auditan y conservan su historial. Pedir un aviso de convocatoria es `PUT`, porque el estudiante fija si el aviso existe: repetirlo no crea otro.

El contrato completo (cuerpos, respuestas y errores) está en `backend/app/api_docs/openapi.yaml`, que se ve en Swagger (`GET /docs`) cuando `API_DOCS_ENABLED=true`. `tests/test_api_docs.py` falla si una ruta del backend no está documentada ahí o si el documento no es OpenAPI válido.

## Envío de correos

Pruebas y UAT envían con Resend por su API HTTPS (`POST https://api.resend.com/emails`). Railway bloquea el SMTP saliente en los planes Free, Trial y Hobby, pero no el puerto 443. En local se sigue usando Mailpit.

### Flujo

1. El servicio que genera el correo (por ejemplo, `applications` al recibir una postulación) escribe una fila en `outbox_email` en la misma transacción que el cambio. Ningún módulo llama a Resend directamente.
2. El `worker` revisa la bandeja cada 15 segundos y toma las filas `pending` cuyo `next_attempt_at` ya pasó, con `FOR UPDATE SKIP LOCKED`, para que dos workers nunca envíen la misma fila.
3. El envío pasa por la interfaz `EmailSender` (`notifications/senders/`). `EMAIL_BACKEND` elige la implementación: `resend` en Pruebas y UAT, `smtp` en local (Mailpit) y `console` en las pruebas automáticas.
4. `ResendSender` llama a la API con un cliente HTTP (`httpx`, timeout de 10 s), no con el SDK, para controlar el encabezado `Idempotency-Key`, los reintentos y los códigos de error.
5. Si Resend acepta el correo, la fila queda `sent` y guarda el `id` de la respuesta en `provider_message_id`.

### Respuestas de Resend

| Respuesta | Qué hace el worker |
| --- | --- |
| 200 | `sent`, con `provider_message_id` |
| 429 `rate_limit_exceeded`, 5xx, 409 `concurrent_idempotent_requests` o error de red | Reintenta con espera exponencial (30 s, 90 s, 4,5 min… hasta 6 h) y respeta `retry-after`. Tras 8 intentos, `failed` |
| 429 `daily_quota_exceeded` | Reprograma la fila para después de la medianoche UTC, sin contar el intento |
| 429 `monthly_quota_exceeded` o 403 `email_above_quota` | Pausa los envíos del ambiente y deja las filas en `pending` hasta que el equipo amplíe la cuota |
| 400, 401, 403, 422 (datos, key o dominio inválidos) o 409 `invalid_idempotent_request` (la misma key con otro contenido: el correo ya se había enviado) | `failed`, con el código en `last_error`. No reintenta |
| Destinatario fuera de la lista autorizada | `skipped`, sin llamar a Resend |

### Reglas

- **Sin duplicados:** cada petición lleva `Idempotency-Key: outbox-<id>`. Si el worker se cae después de enviar y antes de guardar, el reintento dentro de las 24 horas siguientes no manda un segundo correo.
- **Ritmo:** Resend admite 10 peticiones por segundo por equipo, compartidas por todos los ambientes. El worker envía en serie y no pasa de 2 por segundo.
- **Plazo:** HU-18 y HU-21 exigen menos de 5 minutos entre el evento y el correo; HU-14, menos de 24 horas.
- **Plantillas:** en `notifications/templates/`, con versión HTML y de texto, en español. Los enlaces usan `PUBLIC_BASE_URL`. El correo al director (HU-18) no lleva datos personales del estudiante: solo el semillero y el enlace a la postulación.
- **Autorizaciones:** antes de enviar un correo de avisos (`purpose = notices`), el worker comprueba que la autorización siga vigente (HU-36).
- **Eliminación del perfil:** al eliminar un perfil (HU-35), sus correos pendientes pasan a `cancelled` y su dirección se borra de `outbox_email`.
- **Logs:** solo el id de la fila, la plantilla, el estado y `provider_message_id`. Nunca la dirección ni el contenido.
- **Tareas periódicas:** cada hora, el worker encola los avisos de HU-22 (ver [Fase 11](#fase-11-avisos-por-correo)). No hace falta otro servicio ni el cron de Railway.

### Destinatarios por ambiente

| Ambiente | `EMAIL_BACKEND` | `EMAIL_RECIPIENT_MODE` | Quién recibe |
| --- | --- | --- | --- |
| Local | `smtp` | — | Nadie: Mailpit captura todo |
| Pruebas | `resend` | `confirmed` | Quien haya entrado a Atlas con Google, más `EMAIL_ALLOWED_RECIPIENTS` |
| UAT | `resend` | `all` | Todos los destinatarios |

`EMAIL_RECIPIENT_MODE` vale `allowlist` por defecto y, con la lista vacía, no sale ningún correo. Así un error de configuración nunca escribe a los correos @unal.edu.co inventados de los datos de demostración, que podrían ser de personas reales. En Pruebas, `confirmed` deja que la demo le escriba a cualquier persona que haya entrado con su cuenta de Google (`app_user.email_confirmed_at`) y nunca a una dirección que nadie confirmó: ni las inventadas, ni las de una carga CSV, ni las del ingreso sin Google. Pruebas pasa a `all` solo cuando deje de tener datos de demostración.

### Remitente, dominio y keys

- **Sin dominio verificado:** el remitente es `Atlas <onboarding@resend.dev>` y Resend solo entrega al correo dueño de la cuenta de Resend; cualquier otro destinatario devuelve 403. En Pruebas, la lista autorizada contiene solo esa dirección.
- **Con dominio verificado:** se agregan en el DNS los registros SPF y DKIM que entrega Resend, y `EMAIL_FROM` usa una dirección de ese dominio. Ya está verificado `mail.atlasunal.co`; el remitente es `Atlas <no-reply@mail.atlasunal.co>`. UAT lo necesita para escribir a estudiantes y directores. Los dominios `*.up.railway.app` no sirven, porque el equipo no controla su DNS.
- **Keys:** una por ambiente, con permiso *Sending access* y, cuando haya dominio, restringida a él. Solo el servicio `worker` la tiene; el `backend` no la necesita, porque solo escribe en la bandeja.

### Pruebas de esta parte

- Ninguna prueba automática llama a la API real de Resend.
- `ResendSender` se prueba simulando respuestas HTTP: 200, 429 con `retry-after`, 500, 403 `validation_error`, `daily_quota_exceeded` y `monthly_quota_exceeded`.
- El worker se prueba con el sender `console`: lista autorizada, reintentos, encabezado de idempotencia, cancelación por HU-35 y revocación por HU-36.
- La colección de Bruno sigue revisando los correos en Mailpit.

## Historias a implementar, en orden

Implementa por fases, en local. Los criterios de aceptación son la especificación: cada uno debe tener al menos una prueba.

### Fase 0. Base

- Backend con `create_app`, pool de conexiones, manejo de errores y `GET /health` que consulta la base.
- `docker-compose.yml`, `Dockerfile`, `entrypoint.sh` y migración inicial con todas las tablas.
- Pruebas con pytest contra PostgreSQL real; cada prueba en una transacción que se revierte.

### Fase 1. Catálogo

**TH-01. Carga inicial de fichas (CSV).** `POST /admin/seedbeds/import`, y en consola `python -m app.modules.imports.cli archivo.csv`.
1. Cada semillero queda con nombre, área, grupo y correo del director.
2. Ninguna ficha queda con teléfono ni WhatsApp.
3. El 100 % queda en `preloaded`.
- Una nueva carga no sobrescribe campos que el director ya editó (`director_edited_fields`).
- Cada ficha trae al menos una línea de investigación (`research_lines` es obligatoria), a pedido de la Vicedecanatura.
- Si una fila es inválida, no se guarda nada y la respuesta indica la línea y el campo.

**HU-01. Explorar el catálogo sin sesión.**
1. Sin sesión, `GET /seedbeds` devuelve el 100 % de los semilleros publicados.
2. 20 por página, en orden alfabético.
3. Cada tarjeta trae nombre, área y estado de convocatoria.
4. Responde en ≤600 ms (P95) con carga normal.

**HU-02. Buscar por palabra clave.**
1. `q=robótica` devuelve solo semilleros cuyo nombre, descripción o línea la contienen.
2. Ignora mayúsculas y tildes (usa la extensión `unaccent` de PostgreSQL).
3. Funciona igual sin sesión.
4. Responde en ≤600 ms (P95).

**HU-04. Ficha completa.**
1. Muestra 7 campos: nombre, descripción, línea, director, correo del director, requisitos y estado de convocatoria.
2. Un campo vacío se muestra como "Sin información".
3. Muestra "Verificada" o "Precargada" y la fecha de actualización.
4. Un teléfono no confirmado por el director no se devuelve.

### Fase 2. Acceso y consentimiento

**HU-08. Iniciar sesión con correo @unal.edu.co.**
1. Al pulsar "Quiero unirme" sin sesión, se muestra el aviso de privacidad antes del inicio de sesión (frontend).
2. Con un correo @unal.edu.co, vuelve a la ficha en la que estaba (`next`, que solo acepta rutas relativas internas).
3. Con otro dominio, el servidor rechaza el acceso.
4. No se almacena ninguna contraseña.
5. En el primer ingreso, el perfil se identifica por el correo institucional.
- El servidor verifica la firma del token, `email_verified` y que `hd` sea `unal.edu.co`. El parámetro `hd` que se envía a Google no basta.
- El proveedor va detrás de la interfaz `IdentityProvider` (`providers/`): Google en los ambientes desplegados y un proveedor de desarrollo en local.
- Sesión en cookie HttpOnly, Secure y SameSite=Lax.

**HU-09. Reconocer al docente director.**
1. Si el correo coincide con el director de una ficha, `GET /me` devuelve rol `director` y el semillero.
2. Si no coincide, entra como estudiante y la interfaz muestra cómo pedir la asociación.
3. Un director no ve el panel de otros semilleros.

**TH-02. Registro de autorizaciones y revocaciones.**
1. Cada autorización o revocación guarda usuario, fecha y hora, versión del aviso y finalidad.
2. El historial de un usuario se recupera en menos de 1 minuto.
3. Una postulación sin autorización vigente no llega al director.

**HU-15. Declarar mayoría de edad.** Confirmada para el MVP.
1. Sin la declaración no se puede crear perfil ni postularse.
2. Sin la declaración se puede seguir explorando.
3. Queda registrada con fecha y hora.

**HU-16. Aceptar la autorización de datos.**
1. La casilla aparece sin marcar.
2. Sin marcarla, no se muestra el formulario ni se guardan datos.
3. Al marcarla, se registra antes de mostrar el formulario.

### Fase 3. Gestión del director

**HU-29. Reclamar la ficha precargada.** `POST /seedbeds/{id}/verification`.
1. Si el correo coincide con el de la ficha, pasa a `verified` con fecha.
2. Si no coincide, la respuesta indica cómo pedir la corrección a la Vicedecanatura.

**HU-30. Editar la ficha sin aprobación central.**
1. Un cambio guardado se ve de inmediato y actualiza `updated_at`.
2. Un teléfono o WhatsApp nuevo solo se publica si el director confirma "Autorizo publicar este dato" (`phone_public`, `whatsapp_public`).
3. Un director no edita fichas de otros.
- La ficha no puede quedar sin líneas de investigación: una lista vacía responde 422.

**HU-32. Abrir y cerrar convocatorias.**
1. Con una convocatoria abierta, los estudiantes pueden postularse.
2. Se cierra sola a las 23:59 (hora de Bogotá) de `closes_on`. Calcula el estado efectivo en la consulta; no dependas solo de un job.
3. Con los cupos llenos, el director puede cerrarla antes.

**HU-12. Saber si hay convocatoria abierta.**
1. Con convocatoria abierta, "Quiero unirme" lleva al formulario.
2. Con convocatoria cerrada, se ve "Este semillero no tiene convocatoria abierta" y no se ve el formulario.
3. Con convocatoria abierta, se ven la fecha de cierre y los cupos.

### Fase 4. Postulación

**HU-17. Enviar la postulación.**
1. Al enviar, responde "Postulación enviada" con un número.
2. Un campo obligatorio vacío devuelve 422 con `field` y no se guarda.
3. El mensaje libre tiene máximo 500 caracteres y advierte no incluir datos sensibles.
4. No hay campos sensibles en el formulario.
- La creación verifica, en la misma transacción, convocatoria abierta, autorización vigente y que el estudiante no tenga otra postulación activa en esa convocatoria (409 si se repite). Tras un retiro o un rechazo puede volver a postularse.

**HU-18. Notificar al director.**
1. El director recibe un correo con el enlace en menos de 5 minutos.
2. El correo no incluye datos personales del estudiante.
- El correo se escribe en `outbox_email` en la misma transacción que la postulación. Un worker lo envía (ver [Envío de correos](#envío-de-correos)).

**HU-19. Aceptar o rechazar postulaciones.**
1. El director ve solo los datos del formulario.
2. No abre postulaciones de otros semilleros.
3. El sistema no acepta, rechaza ni ordena postulaciones automáticamente.
4. La decisión queda registrada con fecha y hora (también en `audit_event`).

**HU-21. Recibir el resultado.**
1. El estudiante recibe un correo en menos de 5 minutos tras la decisión.
2. En Atlas ve el mismo resultado (`GET /me/applications`).

### Fase 5. Derechos del titular

Cada acción se completa en máximo 3 clics desde el menú del usuario.

**HU-33. Consultar datos y autorizaciones.**
1. "Mis datos" muestra los datos personales y las postulaciones.
2. Cada autorización muestra finalidad, fecha y versión del aviso.

**HU-34. Corregir datos.**
1. Un dato editado se refleja en las postulaciones abiertas (la bandeja lee de `app_user`, no copia datos).
2. El correo institucional no es editable.

**HU-35. Eliminar el perfil.**
1. Antes de confirmar, se muestra qué se borra y qué queda como registro legal.
2. Al confirmar, los datos se eliminan en menos de 24 h. Anonimiza `app_user` de inmediato y conserva `consent` sin datos de contacto.
3. Las postulaciones abiertas pasan a `withdrawn` y el director ve "Postulación retirada".

**HU-36. Revocar una autorización.** `POST /me/consents/{id}/revocation`.
1. Al revocar la de avisos, deja de recibir esos correos.
2. Al revocar la de postulación, sus postulaciones abiertas se retiran.
3. La revocación queda registrada con fecha y hora.

### Fase 6. Indicadores

Calcula los indicadores con vistas SQL en el esquema `analytics`. Ninguna vista expone nombres ni correos.

**HU-24. Crecimiento de postulaciones.**
1. Muestra postulaciones del semestre actual, del anterior y la variación en %.
2. Con variación menor al 30 %, aparece "Bajo la meta".
3. Ningún reporte muestra nombres ni correos.

**HU-25. Fichas verificadas.**
1. Muestra el % de fichas verificadas frente a la meta del 85 %.
2. Muestra cuántas fichas llevan más de 6 meses sin actualizar.

**HU-26. Postulaciones con autorización.**
1. Muestra el % frente a la meta del 100 %.
2. Si hay postulaciones sin autorización, el indicador sale en rojo con el número de casos.

### Fase 7. Frontend conectado

- `frontend/src/api/` habla con el backend y traduce las claves JSON en inglés a los tipos del frontend. Las pantallas no cambian de comportamiento.
- Los datos de demostración viven en PostgreSQL (`backend/seeds/`), no en el frontend.
- El inicio de sesión usa Google; en local, el panel de demostración entra con `POST /auth/dev-login`.
- Lo que la API del MVP no cubre (logo, sitio web, retirar postulación, marca de leída) se oculta en modo API.
- Las pruebas del frontend siguen pasando con `npm test`.

### Fase 8. Despliegue en Railway

Ver [Despliegue](#despliegue). Termina cuando los cuatro servicios están arriba en el ambiente de Pruebas, el healthcheck responde y el flujo completo funciona desde el dominio público.

### Fase 9. Envío real de correos

Ver [Envío de correos](#envío-de-correos). Termina cuando:

1. Con `EMAIL_BACKEND=resend`, una fila de `outbox_email` se entrega y queda `sent` con el id de Resend.
2. En Pruebas, una postulación nueva (HU-18) y una decisión (HU-21) llegan a un destinatario autorizado en menos de 5 minutos.
3. Un destinatario fuera de la lista queda `skipped` y Resend no recibe la petición.
4. Un reintento tras un 429 o un 5xx no produce un correo duplicado.
5. La API key solo está en las variables del `worker` de cada ambiente.

### Fase 10. Historias Should sin correos

Cinco historias que no envían correos, en este orden.

**TH-04. Registro inalterable de accesos a datos personales.** RNF-S04.
1. Cuando un director abre una postulación, se registra quién, cuándo y cuál.
2. Ningún usuario puede modificar ni borrar el registro.
- `GET /applications/{id}` escribe `application.viewed` en `audit_event`, con la postulación en `entity_id`. `GET /seedbeds/{id}/applications` escribe `application.listed`, con el semillero en `entity_id` y los ids listados en `detail`. Solo ids: ni nombres ni correos.
- El registro va en la misma transacción que la consulta. Si no se puede escribir, la respuesta falla: no hay acceso sin registro.
- El trigger que rechaza `UPDATE`, `DELETE` y `TRUNCATE` en `audit_event` existe desde la migración 001.
- `POST /applications/{id}/review` no devuelve los datos del formulario, y la pantalla de detalle pide siempre `GET /applications/{id}`: no hay forma de abrir una postulación sin que quede registro.
- No tiene ruta de consulta; el registro se revisa en la base.

**HU-23. Consultar el estado de mis postulaciones.**
1. Cada postulación muestra su estado: enviada, en revisión, aceptada o rechazada.
2. Cada una muestra la fecha del último cambio.
- `GET /me/applications` devuelve `status` y `status_changed_at`. La interfaz muestra "Enviada", "En revisión", "Aceptada", "Rechazada" o, para `withdrawn`, "Retirada", con la fecha en hora de Bogotá.
- Toda transición actualiza `status_changed_at` en la misma sentencia que cambia `status`: enviar, pasar a revisión, decidir y retirar (HU-35, HU-36).
- Al abrir el detalle, el frontend del director llama a `POST /applications/{id}/review`, que pasa la postulación de `submitted` a `in_review`. Si ya estaba en revisión o decidida, responde 200 sin cambiar nada. No se hace en el `GET`, porque un `GET` no debe cambiar lo que ve el estudiante.

**HU-27. Postulaciones respondidas en ≤48 h.** KPI-1 y KRI 1 del Hito 1.
1. El tablero muestra el % mensual frente a la meta del 90 %.
2. Si más del 15 % supera las 48 h, se activa la alerta del KRI 1.
- Vista `analytics.application_response_time`, por mes de `submitted_at` en hora de Bogotá, con los últimos 6 meses.
- **En plazo:** decidida (aceptada o rechazada) dentro de las 48 horas corridas siguientes a `submitted_at`.
- **Tarde:** decidida después de ese plazo, o sin decisión cuando ya pasó, incluidas las retiradas después de las 48 horas.
- **Fuera del cálculo:** las que aún no cumplen 48 horas y las retiradas antes de cumplirlas.
- `GET /metrics` agrega el bloque `response_time`: por mes, `on_time_pct`, `late_pct`, `measured` y `kri1_alert` (verdadero si `late_pct` > 15), más `goal_pct` = 90. Un mes sin postulaciones medidas muestra "Sin datos", no 0 %.

**HU-03. Salida clara cuando la búsqueda no tiene resultados.**
1. Si busco "xyz" sin coincidencias, veo "No encontramos semilleros para «xyz»".
2. El término sigue en el buscador.
3. "Ver todos los semilleros" vuelve al catálogo completo.
4. Las áreas temáticas aparecen como enlaces.
- `GET /areas` devuelve las áreas de la lista cerrada que tienen al menos un semillero publicado, para que ningún enlace lleve a otra búsqueda vacía.
- `GET /seedbeds` acepta `area`, combinable con `q`. Un área que no está en la lista devuelve 422 con `field: "area"`.
- El término se muestra como texto, nunca como HTML.

**HU-10. Instrucciones cuando falla el inicio de sesión.**
1. Con un correo de otro dominio, veo "Solo puedes entrar con tu correo @unal.edu.co".
2. Tras 3 fallos seguidos, veo un enlace de ayuda y la opción de volver al catálogo.
- Si el ingreso falla, `GET /auth/callback` redirige a la página de origen (`next`, o el catálogo) con `login_error=<código>`, y el frontend muestra el mensaje en un diálogo. El correo nunca va en la URL ni en los logs.

| Código | Cuándo | Mensaje |
| --- | --- | --- |
| `domain_not_allowed` | La cuenta no es @unal.edu.co verificada | "Solo puedes entrar con tu correo @unal.edu.co" |
| `access_denied` | La persona canceló en Google | "Cancelaste el inicio de sesión." |
| `login_failed` | Cualquier otro fallo | "No pudimos iniciar tu sesión. Intenta de nuevo." |

- El callback cuenta los fallos seguidos en la sesión y los reinicia al entrar. Desde el tercero agrega `login_help=1`, y el diálogo muestra el enlace a `/ayuda` y "Volver al catálogo". Al fallar no se borra la sesión, porque ahí está el contador.
- `/ayuda` es una página estática del frontend: cómo entrar con la cuenta @unal.edu.co y a quién escribir si no funciona.

### Fase 11. Avisos por correo

Usa la bandeja de salida y el `worker` (ver [Envío de correos](#envío-de-correos)). Se desarrolla en local con Mailpit; en Railway se despliega después de la Fase 9, porque sin el `worker` estos correos no salen.

**HU-13. Pedir un aviso cuando abra la convocatoria.**
1. Con la convocatoria cerrada, veo "Avisarme por correo" sin marcar.
2. Si no la marco, no se guarda ningún dato.
3. Si la marco, la autorización se registra aparte de la de postulación.
- Al marcarla, la interfaz muestra la autorización de avisos y, si el estudiante la acepta, llama a `POST /me/consents` con `purpose = notices` y después a `PUT /me/call-alerts/{seedbed_id}`. Si ya tiene esa autorización vigente, va directo al `PUT`. Sin sesión, primero pasa por el inicio de sesión (HU-08) y vuelve a la ficha.
- El `PUT` exige sesión de estudiante, la declaración de mayoría de edad (HU-15) y la autorización de avisos vigente. Si la convocatoria está abierta según el estado efectivo de HU-32, responde 409, porque el estudiante ya puede postularse.
- `GET /me/call-alerts` lista los avisos activos, para que la ficha muestre la casilla marcada, y `DELETE /me/call-alerts/{seedbed_id}` cancela uno.
- Un aviso vale para la próxima apertura del semillero; después de enviarse, hay que pedirlo otra vez.
- Los avisos son datos personales: salen en "Mis datos" (`GET /me/data`), revocar la autorización de avisos los cancela todos (HU-36) y eliminar el perfil los borra (HU-35).

**HU-14. Recibir el correo cuando abra la convocatoria.**
1. Si pedí el aviso, cuando el director abre la convocatoria recibo un correo en menos de 24 h.
2. Si no lo pedí, no recibo correo.
- En la misma transacción en que la convocatoria queda abierta (HU-32), se encola un correo `call_opened` (`purpose = notices`) por cada aviso activo del semillero y se llena su `notified_at`. Cerrar y volver a abrir no repite correos.
- El correo lleva el nombre del semillero, la fecha de cierre, los cupos, el enlace a la ficha y cómo revocar la autorización de avisos.

**HU-22. Aviso si la postulación lleva X días sin respuesta.**
1. Tras X días sin respuesta, el estudiante recibe un correo de "En revisión".
2. Si el director ya respondió, no lo recibe.
- X sale de `APPLICATION_REMINDER_DAYS` (5 días calendario por defecto).
- Cada hora, el `worker` llama a `applications.service.enqueue_pending_reminders(now)`. La función toma, con `FOR UPDATE SKIP LOCKED`, las postulaciones en `submitted` o `in_review` con más de X días desde `submitted_at` y sin `reminder_sent_at`, encola el correo `application_pending` y llena `reminder_sent_at` en la misma transacción. Sale un solo aviso por postulación, aunque corran dos workers.
- El correo dice que la postulación (número y semillero) sigue en revisión y enlaza a "Mis postulaciones".
- Es un correo de la postulación (`purpose = application`), no de avisos: no pide la autorización de avisos.
- Si la postulación se decide o se retira antes del envío, esa misma transacción pasa el correo pendiente a `cancelled`.
- `now` viene del reloj de `shared/`, para que las pruebas no tengan que esperar días.

La fase termina cuando, además, la colección de Bruno cubre el aviso de convocatoria de punta a punta: pedirlo, abrir la convocatoria y ver el correo en Mailpit.

### Fuera del código

SP-01 (validar con la DNED la autenticación y el acceso al directorio) es una investigación del equipo, no una tarea de código. No implementes HU-11 (directorio UNAL) hasta que SP-01 tenga una decisión escrita.

## Despliegue

Todo vive en un proyecto de Railway. Pruebas y UAT son dos *environments* del mismo proyecto, cada uno con su base y sus variables.

**Estado (4 de diciembre de 2026):** el proyecto `atlas` tiene el ambiente `pruebas` arriba, con dominio propio, con `postgres`, `backend`, `worker` y `frontend`, datos y cuentas de demostración, y Google. Las fases 9, 10 y 11 están desplegadas, los correos salen con Resend desde `mail.atlasunal.co` y la key del `worker` está sellada. El ambiente `production` que crea Railway está vacío; puede renombrarse a UAT.

| Servicio | Origen | Configuración |
| --- | --- | --- |
| `postgres` | Plantilla PostgreSQL de Railway | — |
| `backend` | Este repositorio, *Root Directory* `/backend` (Dockerfile) | Healthcheck `/api/v1/health`. Sin dominio público: solo lo alcanza el frontend por la red privada. |
| `worker` | Mismo repositorio y *Root Directory* que `backend` | Comando de inicio `python -m app.modules.notifications.worker`. Sin dominio público ni healthcheck HTTP; política de reinicio *On Failure*. Es el único servicio con la API key de Resend. |
| `frontend` | Este repositorio, *Root Directory* `/frontend` (`Dockerfile` y `Caddyfile`) | Dominio público. `BACKEND_URL=http://${{backend.RAILWAY_PRIVATE_DOMAIN}}:${{backend.PORT}}`. Caddy sirve el build y reenvía `/api/*`. Con `CANONICAL_HOST` (el dominio propio, sin `https://`), Caddy redirige a ese dominio las peticiones que llegan por cualquier otro, como el que genera Railway; los healthchecks de Railway no se redirigen. |

- **Puerto:** el backend escucha en `[::]:$PORT` (IPv4 e IPv6, necesario para la red privada de Railway). Nunca fijes el puerto en el código; en Railway define `PORT=8000` como variable del backend para que el frontend lo encuentre.
- **Migraciones:** corren en `entrypoint.sh`, al arrancar el backend. La red privada no está disponible durante el build.
- **Mismo dominio:** el navegador solo habla con el dominio del frontend. Caddy reenvía `/api/*` al backend, así no hace falta CORS y la cookie de sesión es del mismo dominio.
- **Google:** la URL de retorno es `https://<dominio-frontend>/api/v1/auth/callback`. El backend la arma con `PUBLIC_BASE_URL`, así que esa variable, en `backend` y en `worker`, debe ser el dominio que usan las personas; si no, Google las devuelve a otro dominio, donde no está su sesión, y el ingreso falla. Para cambiar de dominio, primero se agrega la nueva URL de retorno en el cliente OAuth de Google y después se cambian `PUBLIC_BASE_URL` y `CANONICAL_HOST`.
- **Variables del backend:** `DATABASE_URL=${{Postgres.DATABASE_URL}}`, `SECRET_KEY`, `PUBLIC_BASE_URL` (dominio del frontend), `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `ALLOWED_EMAIL_DOMAIN=unal.edu.co`, `VICE_DEAN_EMAILS`, `SESSION_COOKIE_SECURE=true`.
- **Variables del worker:** `DATABASE_URL=${{Postgres.DATABASE_URL}}`, `PUBLIC_BASE_URL`, `EMAIL_BACKEND=resend`, `RESEND_API_KEY` (como variable sellada de Railway, para que su valor no se vea en el panel), `EMAIL_FROM`, `EMAIL_RECIPIENT_MODE`, `EMAIL_ALLOWED_RECIPIENTS` (opcional) y, desde la Fase 11, `APPLICATION_REMINDER_DAYS` (opcional; 5 por defecto). Las variables `SMTP_*` solo se usan en local, con Mailpit.
- **Cómo se despliega:** `.github/workflows/ci.yml` corre las pruebas en cada PR. Al llegar a `main`, si pasan, despliega en Pruebas lo que cambió en `backend/` o `frontend/`, primero el backend, con el secreto `RAILWAY_TOKEN` (un token de proyecto que solo sirve para `pruebas`). El `worker` se despliega con el backend cuando la variable `RAILWAY_WORKER` del repositorio vale `true`; se activa al crear el servicio. A mano: Actions → CI → *Run workflow*, o `railway up ./backend --path-as-root --service backend` con la CLI.
- **Orden la primera vez:** backend antes que frontend. `BACKEND_URL` se resuelve al desplegar el frontend; si el backend todavía no existe queda `http://:8000` y Caddy responde 502. Se arregla con `railway service redeploy --service frontend`.
- **Healthcheck y comandos de inicio:** se fijan en el panel de Railway o con la API (`railway api`, mutación `serviceInstanceUpdate`). `railway environment edit --service-config` no los aplicó (CLI 5.77).
- **Datos de demostración en Pruebas:** `railway run` corre en tu máquina y no alcanza la base, que solo existe en la red privada. Se cargan con un servicio temporal: el mismo código de `backend`, `DATABASE_URL=${{Postgres.DATABASE_URL}}`, comando de inicio `python -m seeds.demo --if-empty` y sin reinicios. Cuando termina, se borra el servicio. Solo carga si la base no tiene fichas.
- **Correos:** Railway bloquea el SMTP saliente en Free, Trial y Hobby, así que Pruebas y UAT envían con Resend por HTTPS (ver [Envío de correos](#envío-de-correos)). Pruebas usa `EMAIL_RECIPIENT_MODE=confirmed`, porque los datos de demostración tienen correos @unal.edu.co inventados que podrían ser de personas reales; UAT usa `all`. Mientras el worker no esté arriba, los correos quedan en `outbox_email` y salen cuando arranque.
- **Cuentas de demostración:** en Pruebas conviven con Google (`DEV_LOGIN_ENABLED=true`) y son las únicas que entran sin él. Nunca en UAT.
- **Swagger:** `API_DOCS_ENABLED=true` es opcional en Pruebas y no se activa en UAT. La página carga Swagger UI desde `cdn.jsdelivr.net`, fijado a una versión y verificado con SRI.

## Definición de terminado

Una historia está terminada cuando:

1. Cada criterio de aceptación tiene al menos una prueba que pasa, nombrada con el ID (por ejemplo, `test_hu17_rejects_duplicate_application`). Los criterios que solo viven en la interfaz se prueban en el frontend, con `npm test`.
2. Los permisos se prueban también con un usuario sin rol y con un director de otro semillero.
3. Las migraciones nuevas corren sobre una base vacía y sobre la anterior.
4. Corre en local con `docker compose up` y el healthcheck responde.
5. El commit referencia la historia (`HU-17: ...`).
6. Las rutas nuevas o cambiadas están en `backend/app/api_docs/openapi.yaml`, y la colección de `bruno/` sigue pasando si la historia cambia el flujo.
7. Ninguna prueba llama a la API real de Resend ni necesita una API key.
8. El modo simulado del frontend (el prototipo de Vercel) se comporta igual que antes.

## Decisiones del equipo

Tomadas el 1, el 3 y el 9 de diciembre de 2026. Resuelven contradicciones entre este archivo y el Módulo IV.

- **Despliegue:** todo en Railway. Se desarrolla en local y se despliega al final.
- **Postulaciones repetidas:** se permite volver a postularse a la misma convocatoria tras un retiro o un rechazo (regla del Módulo IV).
- **HU-15:** entra al MVP.
- **Rutas:** se usan las del Módulo IV para verificar la ficha (`POST /seedbeds/{id}/verification`) y revocar autorizaciones (`POST /me/consents/{id}/revocation`).
- **Frontend:** se conecta a la API; los datos de demostración pasan a PostgreSQL.
- **Foto de perfil** (fuera de las historias Must, a prueba): si la cuenta de Google tiene foto, el encabezado se la muestra solo a su dueño. Vive en la sesión, no en la base, y nunca llega a directores, correos ni indicadores. Está detrás de `PROFILE_PICTURE_ENABLED`, apagada por defecto; antes de activarla en Pruebas o UAT hay que incluirla en el aviso de privacidad.
- **Ponencias y trabajos (9 de diciembre, fuera de las historias Must):** el director publica en su ficha, semillero o grupo, las ponencias y los trabajos de sus estudiantes, y la ficha pública los muestra. Solo enlaces, sin archivos. Los nombres de los autores se publican solo si el director confirma que los autores lo autorizaron. Solo en la versión conectada: el prototipo no cambia.
- **Correo (3 de diciembre):** Resend por API HTTPS, con envío real en Pruebas y en UAT. Para la demo, en Pruebas le llega a cualquier persona que haya entrado con su cuenta de la Universidad; mientras haya datos de demostración, no sale a direcciones sin confirmar.
- **Historias Should (3 de diciembre):** entran HU-03, HU-10, HU-23, HU-27 y TH-04 (Fase 10) y HU-13, HU-14 y HU-22 (Fase 11). Quedan fuera HU-11, porque depende de SP-01; HU-31, porque su criterio pide 6 meses sin cambios en una ficha, algo que no se alcanza a ver en un semestre; y TH-03, porque el periodo de conservación todavía no está aprobado (RNF-L08 propone un año).
- **Categoría Minciencias (9 de diciembre):** los grupos de investigación muestran su categoría (A1, A, B, C, Reconocido o «No aplica»), cargada por CSV (migración 010). Fuera de las historias Must.
- **Líneas de investigación (9 de diciembre, a pedido de la Vicedecanatura):** toda ficha tiene al menos una línea. La carga CSV la exige y el director no puede dejar su ficha sin líneas. HU-04 sigue mostrando «Sin información» si una ficha antigua no la tiene.

## Supuestos por confirmar

- **Rol de Vicedecanatura:** se asigna por una lista de correos en `VICE_DEAN_EMAILS`.
- **Cuota de Resend:** el plan gratuito permite 100 correos al día y 3.000 al mes por equipo de Resend, compartidos por Pruebas y UAT. Alcanza para el piloto; si UAT la supera, se pasa a un plan pago o se usa un equipo de Resend por ambiente. El correo de HU-14 sale a todos los suscritos de un semillero a la vez: si superan lo que queda de la cuota del día, el resto sale al día siguiente y puede pasar de las 24 horas.
- **Formato del CSV** de carga inicial (TH-01): el propuesto está documentado en `backend/app/modules/imports/`; se ajusta cuando la Vicedecanatura entregue el archivo real.
- **Google:** el inicio de sesión (Authlib) funciona en local y en Pruebas, con el dominio propio, con el cliente OAuth del proyecto de Google Cloud `atlas-sso-514522`; se probó con una cuenta @unal.edu.co real el 1 de diciembre de 2026 en local y el 4 de diciembre en Pruebas. Faltan la confirmación de la DNED (SP-01), probar con más cuentas del equipo, y, antes de UAT, pasar la app de «Prueba» a «En producción» o usar la audiencia Interna.
- **X de HU-22:** el backlog no lo fija. Se usan 5 días calendario (`APPLICATION_REMINDER_DAYS`) hasta que el equipo decida.
- **Respuesta en HU-27:** cuenta como respuesta la decisión (aceptar o rechazar), en horas corridas. Abrir la postulación no cuenta.
- **En revisión (HU-23):** la postulación pasa a `in_review` cuando el director abre su detalle.
- **Aviso de convocatoria (HU-13):** vale para una sola apertura; después hay que pedirlo otra vez.
- **Ayuda del inicio de sesión (HU-10):** falta el contacto de soporte para la página `/ayuda`.
- **Rol de base de datos (TH-04):** el trigger frena a la aplicación, pero un superusuario puede desactivarlo, y el `DATABASE_URL` de Railway usa uno. Para UAT conviene que el backend use un rol sin permisos de dueño sobre las tablas; eso obliga a correr las migraciones con otra conexión.