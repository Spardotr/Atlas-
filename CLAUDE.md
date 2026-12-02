# CLAUDE.md — Atlas

Atlas es el sistema para explorar los semilleros de investigación de la Facultad de Ingeniería (UNAL, sede Bogotá) y postularse a ellos. Este archivo guía la implementación de las 22 historias Must del MVP, más TH-01 y TH-02, la conexión del frontend con la API y el despliegue en Railway.

La fuente de verdad del alcance es el backlog del Hito 1 (sección 4.4) y la arquitectura del Hito 2 (Módulo IV). Si algo aquí contradice esos documentos, pregunta antes de seguir. Lo que el equipo ya decidió está en [Decisiones del equipo](#decisiones-del-equipo).

## Reglas que no se negocian

- **Idioma:** código, tablas, columnas, rutas, claves JSON, ramas y commits en inglés. Textos de la interfaz y mensajes de error para el usuario en español.
- **Alcance:** solo historias Must. No implementes historias Should ni Could aunque parezcan fáciles. Si el prototipo muestra una función que la API del MVP no cubre, el frontend conectado la oculta; no la simula.
- **Sin ORM:** el acceso a datos es SQL explícito en los archivos `repository.py`. Las operaciones que tocan varias tablas en una transacción (enviar postulación, decidir, eliminar perfil) van en funciones SQL o en una transacción explícita del repositorio.
- **Fronteras entre módulos:** un módulo solo llama al `service.py` de otro módulo. Nunca importa el `repository.py` de otro ni consulta sus tablas.
- **Permisos en el servidor:** cada ruta verifica rol y propiedad en la capa de servicio. La interfaz puede ocultar botones, pero nunca es la única barrera.
- **Datos personales:** ningún campo sensible (salud, creencias, origen, etc.). No escribas nombres ni correos en logs. Los indicadores solo exponen cifras agregadas.
- **Secretos:** nunca en el repositorio. Todo va por variables de entorno documentadas en `.env.example`.
- **Infraestructura:** todo se despliega en Railway: frontend, backend, worker y base de datos. No cambies servicios ni variables de Railway sin avisar al equipo. El prototipo del Hito 2 en Vercel (`atlas-sisinfo.vercel.app`) es una entrega evaluada: no lo borres ni cambies su configuración. El `vercel.json` de la raíz lo construye desde `frontend/` con datos simulados.
- **Datos de demostración:** mientras no haya datos reales, la base se llena con los datos ficticios del prototipo (`backend/seeds/`). Nunca los mezcles con datos reales.

## Forma de trabajo

Todas las fases se desarrollan y se prueban en local con Docker Compose. Una fase termina cuando sus pruebas pasan con `docker compose run --rm backend pytest`. El despliegue en Railway es la última fase, cuando todo funciona en local.

## Stack

| Capa | Tecnología | Dónde corre |
| --- | --- | --- |
| Frontend | React con Vite (ya existe en este repositorio) | Railway: Caddy sirve el build y reenvía `/api` al backend |
| Backend | Python 3.12, Flask, Gunicorn, psycopg 3 | Railway (contenedor Docker) |
| Base de datos | PostgreSQL 16 | Railway (servicio administrado) |
| Correo | SMTP; en local, Mailpit | Proveedor por definir |
| Autenticación | Google Workspace con OpenID Connect (Authlib) | — |

El frontend tiene dos fuentes de datos detrás de la misma interfaz `useStore()` (`frontend/src/storeContext.ts`). Con `npm run dev` y `npm run build` usa los datos simulados de `frontend/src/store.tsx`, que es lo que publica Vercel para el prototipo del Hito 2 y lo que usan las pruebas de flujos. Con `npm run dev:api` y `npm run build:api` (`frontend/.env.api` define `VITE_DATA_SOURCE=api`) usa la API a través de `frontend/src/api/`; es lo que se despliega en Railway.

## Estructura del repositorio

El frontend vive en `frontend/` y el backend en `backend/`. En la raíz quedan el informe del Hito 2 (`README.md`, `docs/`), `docker-compose.yml` y `vercel.json`.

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
    │       ├── notifications/     # outbox + worker.py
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
- Correos de prueba: `http://localhost:8025` (Mailpit). Los enlaces de los correos apuntan a la app (`PUBLIC_BASE_URL`).
- Bruno: la colección de `bruno/` recorre el MVP de punta a punta (ambiente `local`) y revisa los criterios de aceptación, incluidos los correos en Mailpit. Cada corrida usa un estudiante nuevo, así que se puede repetir.
- En local, `DEV_LOGIN_ENABLED=true` permite entrar con las cuentas de demostración sin Google (`POST /auth/dev-login`). No se activa en UAT ni en ambientes con datos reales.

## Esquema de datos

Las migraciones son archivos SQL numerados en `backend/migrations/`. `migrate.py` los aplica en orden y registra cada uno en `schema_migrations` con su checksum. Nunca edites una migración ya aplicada: crea una nueva.

### Tablas del MVP

| Tabla | Columnas clave | Reglas |
| --- | --- | --- |
| `app_user` | `id`, `email` (unique), `full_name`, `program`, `semester`, `role`, `adult_declared_at`, `deleted_at`, `created_at` | `role` en `student`, `director`, `vice_dean`. El correo no se edita. Al eliminar el perfil, la fila se anonimiza. |
| `seedbed` | `id`, `acronym`, `name`, `department`, `area`, `research_group`, `presentation`, `requirements`, `director_name`, `director_email`, `director_id` FK, `record_status`, `verified_at`, `updated_at`, `phone`, `phone_public`, `whatsapp`, `whatsapp_public`, `director_edited_fields`, `extra` JSONB | `record_status` en `preloaded`, `verified`. Un teléfono o WhatsApp solo se publica si su `*_public` es verdadero. `area` en la lista cerrada de 10 áreas del prototipo. |
| `research_line` | `id`, `seedbed_id` FK, `name` | — |
| `open_call` | `id`, `seedbed_id` FK, `term`, `status`, `closes_on`, `seats`, `opened_at`, `closed_at` | Índice único parcial: una sola convocatoria `open` por semillero. |
| `application` | `id`, `number` (unique, formato `ATL-2026-0001`), `call_id` FK, `student_id` FK, `consent_id` FK, `availability`, `motivation` (≤500), `status`, `submitted_at`, `decided_at`, `decided_by` FK | Índice único parcial por (`student_id`, `call_id`) sobre `submitted`, `in_review` y `accepted`: tras un retiro o un rechazo puede volver a postularse. `status` en `submitted`, `in_review`, `accepted`, `rejected`, `withdrawn`. |
| `consent` | `id`, `user_id` FK, `purpose`, `notice_version`, `granted_at`, `revoked_at` | `purpose` en `application`, `notices`. Una sola autorización vigente por usuario y finalidad. Nunca se borra: revocar llena `revoked_at`. |

### Tablas de soporte

| Tabla | Uso |
| --- | --- |
| `outbox_email` | Correos pendientes: `recipient`, `template`, `payload` JSONB, `status`, `created_at`, `sent_at`, `attempts` |
| `audit_event` | Decisiones, revocaciones y eliminaciones: `actor_id`, `action`, `entity`, `entity_id`, `detail` JSONB, `occurred_at`. Solo inserciones. |
| `change_log` | Historial de cambios de `seedbed`, `open_call` y `application`, llenado por un trigger. Solo inserciones. Sin datos personales. |

### Tablas de extensión

Existen también `member`, `project`, `product` y `classification`, y en `seedbed` las columnas `col_code`, `un_status`, `scienti_status`, `minciencias_category`, `address`, `group_email`, `gruplac_url`, `website_url`, `strategic_focus`, `research_priorities`, `interdisciplinary_view`. Sirven para extender el sistema sin migraciones; el MVP no las expone en la API.

## Mapa de API

Todo bajo `/api/v1`, en JSON. Errores con la forma `{"code", "message", "field"}`: 401 sin sesión, 403 sin permiso, 404 no existe, 409 conflicto, 422 dato inválido.

| Método y ruta | Rol | Historias |
| --- | --- | --- |
| `GET /health` | Público | — |
| `GET /auth/options` | Público | HU-08 (qué métodos de ingreso ofrece el ambiente) |
| `GET /auth/login?next=` | Público | HU-08 |
| `GET /auth/callback` | Público | HU-08, HU-09 |
| `POST /auth/dev-login` | Público, solo con `DEV_LOGIN_ENABLED` | Desarrollo |
| `GET /me` | Autenticado | HU-09 |
| `POST /auth/logout` | Autenticado | HU-08 |
| `GET /seedbeds?q=&page=` | Público | HU-01, HU-02 |
| `GET /seedbeds/{id}` | Público | HU-04, HU-12 |
| `POST /seedbeds/{id}/verification` | Autenticado | HU-29 |
| `PATCH /seedbeds/{id}` | Director dueño | HU-30 |
| `POST /seedbeds/{id}/calls` | Director dueño | HU-32 |
| `PATCH /calls/{id}` | Director dueño | HU-32 |
| `POST /me/adult-declaration` | Estudiante | HU-15 |
| `POST /me/consents` | Estudiante | HU-16 |
| `POST /calls/{id}/applications` | Estudiante | HU-17 |
| `GET /me/applications` | Estudiante | HU-21 |
| `GET /seedbeds/{id}/applications` | Director dueño | HU-19 |
| `GET /applications/{id}` | Director dueño | HU-19 |
| `POST /applications/{id}/decision` | Director dueño | HU-19, HU-21 |
| `GET /me/data` | Estudiante | HU-33 |
| `PATCH /me/data` | Estudiante | HU-34 |
| `POST /me/consents/{id}/revocation` | Estudiante | HU-36 |
| `DELETE /me` | Estudiante | HU-35 |
| `GET /metrics` | Vicedecanatura | HU-24, HU-25, HU-26 |
| `POST /admin/seedbeds/import` | Vicedecanatura | TH-01 |

`PATCH` solo asigna valores (nunca incrementos), para que sea idempotente. Revocar y verificar son `POST` a un subrecurso: quedan explícitos, se auditan y conservan su historial.

El contrato completo (cuerpos, respuestas y errores) está en `backend/app/api_docs/openapi.yaml`, que se ve en Swagger (`GET /docs`) cuando `API_DOCS_ENABLED=true`. `tests/test_api_docs.py` falla si una ruta del backend no está documentada ahí o si el documento no es OpenAPI válido.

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
- El correo se escribe en `outbox_email` en la misma transacción que la postulación. Un worker lo envía.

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

### Fuera del código

SP-01 (validar con la DNED la autenticación y el acceso al directorio) es una investigación del equipo, no una tarea de código. No implementes HU-11 (directorio UNAL) hasta que SP-01 tenga una decisión escrita.

## Despliegue

Todo vive en un proyecto de Railway. Pruebas y UAT son dos *environments* del mismo proyecto, cada uno con su base y sus variables.

| Servicio | Origen | Configuración |
| --- | --- | --- |
| `postgres` | Plantilla PostgreSQL de Railway | — |
| `backend` | Este repositorio, *Root Directory* `/backend` (Dockerfile) | Healthcheck `/api/v1/health`. Sin dominio público: solo lo alcanza el frontend por la red privada. |
| `worker` | Mismo repositorio y *Root Directory* que `backend` | Comando de inicio `python -m app.modules.notifications.worker`. Necesita `SMTP_HOST` y `SMTP_FROM`. |
| `frontend` | Este repositorio, *Root Directory* `/frontend` (`Dockerfile` y `Caddyfile`) | Dominio público. `BACKEND_URL=http://${{backend.RAILWAY_PRIVATE_DOMAIN}}:${{backend.PORT}}`. Caddy sirve el build y reenvía `/api/*`. |

- **Puerto:** el backend escucha en `[::]:$PORT` (IPv4 e IPv6, necesario para la red privada de Railway). Nunca fijes el puerto en el código; en Railway define `PORT=8000` como variable del backend para que el frontend lo encuentre.
- **Migraciones:** corren en `entrypoint.sh`, al arrancar el backend. La red privada no está disponible durante el build.
- **Mismo dominio:** el navegador solo habla con el dominio del frontend. Caddy reenvía `/api/*` al backend, así no hace falta CORS y la cookie de sesión es del mismo dominio.
- **Google:** la URL de retorno es `https://<dominio-frontend>/api/v1/auth/callback`.
- **Variables del backend y del worker:** `DATABASE_URL=${{Postgres.DATABASE_URL}}`, `SECRET_KEY`, `PUBLIC_BASE_URL` (dominio del frontend), `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `ALLOWED_EMAIL_DOMAIN=unal.edu.co`, `VICE_DEAN_EMAILS`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SESSION_COOKIE_SECURE=true`.
- **Datos de demostración en Pruebas:** `railway run --service backend python -m seeds.demo`, solo sobre una base vacía.
- **Sin Google todavía:** en Pruebas, y solo con datos de demostración, `DEV_LOGIN_ENABLED=true` permite entrar con las cuentas de demostración. Nunca en UAT.
- **Swagger:** `API_DOCS_ENABLED=true` es opcional en Pruebas y no se activa en UAT. La página carga Swagger UI desde `cdn.jsdelivr.net`, fijado a una versión y verificado con SRI.

## Definición de terminado

Una historia está terminada cuando:

1. Cada criterio de aceptación tiene al menos una prueba que pasa, nombrada con el ID (por ejemplo, `test_hu17_rejects_duplicate_application`).
2. Los permisos se prueban también con un usuario sin rol y con un director de otro semillero.
3. Las migraciones nuevas corren sobre una base vacía y sobre la anterior.
4. Corre en local con `docker compose up` y el healthcheck responde.
5. El commit referencia la historia (`HU-17: ...`).
6. Las rutas nuevas o cambiadas están en `backend/app/api_docs/openapi.yaml`, y la colección de `bruno/` sigue pasando si la historia cambia el flujo.

## Decisiones del equipo

Tomadas el 1 de diciembre de 2026. Resuelven contradicciones entre este archivo y el Módulo IV.

- **Despliegue:** todo en Railway. Se desarrolla en local y se despliega al final.
- **Postulaciones repetidas:** se permite volver a postularse a la misma convocatoria tras un retiro o un rechazo (regla del Módulo IV).
- **HU-15:** entra al MVP.
- **Rutas:** se usan las del Módulo IV para verificar la ficha (`POST /seedbeds/{id}/verification`) y revocar autorizaciones (`POST /me/consents/{id}/revocation`).
- **Frontend:** se conecta a la API; los datos de demostración pasan a PostgreSQL.
- **Foto de perfil** (fuera de las historias Must, a prueba): si la cuenta de Google tiene foto, el encabezado se la muestra solo a su dueño. Vive en la sesión, no en la base, y nunca llega a directores, correos ni indicadores. Está detrás de `PROFILE_PICTURE_ENABLED`, apagada por defecto; antes de activarla en Pruebas o UAT hay que incluirla en el aviso de privacidad.

## Supuestos por confirmar

- **Rol de Vicedecanatura:** se asigna por una lista de correos en `VICE_DEAN_EMAILS`.
- **Proveedor de correo** para Pruebas y UAT.
- **Formato del CSV** de carga inicial (TH-01): el propuesto está documentado en `backend/app/modules/imports/`; se ajusta cuando la Vicedecanatura entregue el archivo real.
- **Google:** el inicio de sesión (Authlib) funciona en local con el cliente OAuth del proyecto de Google Cloud `atlas-sso-514522`; se probó el 1 de diciembre de 2026 con una cuenta @unal.edu.co real. Faltan la confirmación de la DNED (SP-01), probar con más cuentas del equipo, agregar al cliente la URL de retorno de Railway (`https://<dominio-frontend>/api/v1/auth/callback`) y, antes de UAT, pasar la app de «Prueba» a «En producción» o usar la audiencia Interna.
