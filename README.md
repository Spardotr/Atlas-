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
| Aplicación (ambiente de Pruebas, con datos de demostración; las cuentas de prueba están en el panel *Modo evaluación*) | [atlasunal.co](https://atlasunal.co) |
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

Esta sección es para quien vaya a operar Atlas o a continuar su desarrollo. Explica qué herramientas se usaron y por qué, cómo está organizado el código, cómo se ejecuta y se prueba en local, cómo se despliega y qué hacer ante los problemas más comunes. Las reglas completas de implementación (alcance, criterios de aceptación, esquema de datos y mapa de API) están en [CLAUDE.md](CLAUDE.md), y el contrato de la API, en [openapi.yaml](backend/app/api_docs/openapi.yaml).

**Estado a diciembre de 2026.** En el ambiente de Pruebas están desplegadas las 22 historias Must, TH-01 y TH-02, siete historias Should (HU-03, HU-10, HU-13, HU-14, HU-22, HU-23 y HU-27) y TH-04. El ambiente de UAT todavía no existe; lo que falta está en [2.8](#28-cómo-continuar-el-proyecto).

| Apartado | Contenido |
| --- | --- |
| [2.1 Stack tecnológico y justificación final](#21-stack-tecnológico-y-justificación-final) | Herramientas, por qué se eligieron y qué cambió frente al plan del Hito 2 |
| [2.2 Arquitectura](#22-arquitectura) | Servicios, módulos, reglas de diseño, datos y estructura del repositorio |
| [2.3 Ejecución en local](#23-ejecución-en-local) | Cómo levantar la aplicación completa en un computador |
| [2.4 Pruebas](#24-pruebas) | Pruebas del backend, del frontend y de extremo a extremo |
| [2.5 Ambientes y despliegue](#25-ambientes-y-despliegue) | Ambientes, servicios de Railway, despliegue automático, variables y dominio |
| [2.6 Operación](#26-operación) | Salud del sistema, correos, tareas frecuentes y problemas conocidos |
| [2.7 Seguridad y datos personales](#27-seguridad-y-datos-personales) | Reglas que la operación no puede romper |
| [2.8 Cómo continuar el proyecto](#28-cómo-continuar-el-proyecto) | Convenciones, cómo agregar una funcionalidad y pendientes |

### 2.1 Stack tecnológico y justificación final

Las decisiones de arquitectura del Hito 2 ([Módulo IV](docs/modulo-4-persistencia.md#431-decisiones-y-compromisos)) se mantuvieron. Esta tabla recoge la elección final de cada herramienta, con lo que se aprendió al implementarla y desplegarla.

| Capa | Herramienta | Por qué se eligió | Costo o límite asumido |
| --- | --- | --- | --- |
| Interfaz | React 18, TypeScript 5, Vite 5, Tailwind CSS 3, React Router 6 y Recharts 2 | Se reutilizó el prototipo del Hito 2 sin reescribirlo. Las pantallas usan una sola interfaz de datos, `useStore()`, con dos fuentes: la simulada, que publica el prototipo en Vercel, y la API, que se despliega en Railway. | El catálogo se renderiza en el navegador: la carga inicial es más lenta y los buscadores lo indexan peor. |
| Servidor web | Caddy 2 | Sirve el build del frontend y reenvía `/api/*` al backend por la red privada. El navegador habla con un solo dominio: no hace falta CORS y la cookie de sesión es del mismo sitio. Con `CANONICAL_HOST` redirige cualquier otro dominio al oficial. Toda la configuración cabe en un archivo. | El TLS lo termina Railway; Caddy no administra certificados. |
| Backend | Python 3.12, Flask 3.1 y Gunicorn | Flask no impone ORM y permite un Blueprint por módulo; el equipo domina Python. Gunicorn atiende con 2 procesos de 4 hilos, ajustables con `WEB_CONCURRENCY` y `GUNICORN_THREADS`. | Sin panel de administración ni autenticación incluidos: se construyeron. |
| Acceso a datos | psycopg 3 con pool de conexiones y SQL explícito | Las operaciones críticas (enviar una postulación, decidirla, eliminar un perfil) son transacciones que validan reglas y escriben en varias tablas a la vez. Con el SQL a la vista se controla cada bloqueo e índice. | Más SQL escrito a mano; se compensa con pruebas contra PostgreSQL real. |
| Base de datos | PostgreSQL 16 en local y 18 en Railway | El dominio es relacional. Atlas usa índices únicos parciales (una convocatoria abierta por semillero, una postulación activa por estudiante y convocatoria), `unaccent` para buscar sin tildes, triggers (historial de cambios y auditoría inalterable), vistas para los indicadores, `FOR UPDATE SKIP LOCKED` para la bandeja de correos y JSONB para atributos sin estructura fija. | Respaldos y actualizaciones a cargo del equipo, aunque Railway administra el servicio. |
| Autenticación | Google Workspace con OpenID Connect (Authlib) | Atlas no guarda contraseñas y usa la cuenta institucional. El servidor verifica la firma del token, `email_verified` y que el dominio sea `unal.edu.co`. | Dependencia de Google. La aplicación OAuth debe salir del modo de prueba antes de UAT. |
| Correo | Resend por su API HTTPS (con httpx), plantillas Jinja2 y, en local, Mailpit | Railway bloquea el SMTP saliente en sus planes Free, Trial y Hobby, pero no el puerto 443. Resend acepta el encabezado `Idempotency-Key`, que evita correos duplicados al reintentar; se usa httpx en vez del SDK para controlar ese encabezado, los reintentos y los códigos de error. Mailpit atrapa todos los correos en local: el desarrollo nunca escribe a personas reales. | Plan gratuito de 100 correos al día y 3.000 al mes, compartidos por todos los ambientes. Necesita un dominio verificado (`mail.atlasunal.co`). |
| Tareas en segundo plano | Bandeja de salida (`outbox_email`) y un servicio `worker` propio | El correo se escribe en la misma transacción que el cambio que lo origina: si la operación falla no sale correo, y si se confirma, el correo no se pierde. El mismo worker corre la tarea horaria de HU-22. No hace falta Redis, RabbitMQ ni un cron externo. | El worker revisa la bandeja cada 15 s, así que un correo tarda unos segundos en salir. |
| Infraestructura | Railway y Docker | Los cuatro servicios (frontend, backend, worker y PostgreSQL) viven en un proyecto, con red privada y ambientes separados. Railway despliega los mismos contenedores que se prueban en local. | Dependencia de Railway y una instancia por servicio. Como todo corre en contenedores, se puede mudar a otra nube sin cambiar el código. |
| Desarrollo local | Docker Compose | Un comando levanta la aplicación completa, igual que en Railway: base de datos, Mailpit, backend, worker, carga de datos de demostración y frontend. | Requiere Docker. |
| Integración y despliegue | GitHub Actions y la CLI de Railway | Cada pull request corre las pruebas. Al llegar a `main`, despliega en Pruebas solo los servicios que cambiaron. | El token de Railway es un secreto del repositorio y solo sirve para Pruebas. |
| Pruebas | pytest 9 contra PostgreSQL real, Vitest 2 con Testing Library y Bruno | Las reglas viven en SQL (índices parciales, triggers, `unaccent`) y una base en memoria como SQLite no las reproduce. Bruno guarda la colección como texto dentro del repositorio y corre desde la consola, sin cuenta en la nube. | Las pruebas del backend necesitan Docker. |
| Documentación de la API | OpenAPI 3 y Swagger UI | El contrato vive junto al código, y una prueba falla si una ruta no está documentada. | Swagger UI se carga desde un CDN, fijado a una versión y verificado con SRI. |
| Prototipo | Vercel | Publica el prototipo del Hito 2 con datos simulados. Es una entrega evaluada y no se modifica. | Solo sirve el modo simulado. |

**Cambios frente al plan del Hito 2.**

- **Correo.** El Módulo IV no fijaba el proveedor. Al desplegar se encontró el bloqueo de SMTP en Railway, y se adoptó Resend por HTTPS, con Mailpit en local.
- **Indicadores.** Se habían planeado vistas que se refrescaran cada noche. Quedaron como vistas normales, que se calculan en cada consulta: el volumen del piloto es bajo y así siempre están al día. Si el volumen crece, pueden pasar a vistas materializadas.
- **TLS.** Lo termina el borde de Railway; Caddy corre sin HTTPS dentro de la red privada.
- **Protecciones para la demostración.** Los datos de demostración tienen correos @unal.edu.co inventados que podrían ser de personas reales. Por eso, en Pruebas el ingreso sin Google solo acepta las cuatro cuentas de demostración y los correos solo salen a cuentas que entraron con Google.
- **Dominio propio.** La aplicación responde en `atlasunal.co`; el dominio que genera Railway redirige a él.

### 2.2 Arquitectura

```mermaid
flowchart LR
    U["Navegador"] -->|HTTPS| E["Borde de Railway<br/>atlasunal.co"]
    E --> F["frontend<br/>Caddy: build de React<br/>y proxy de /api"]
    F -->|"/api por la red privada"| B["backend<br/>Flask y Gunicorn"]
    B --> D[("PostgreSQL")]
    B -->|OpenID Connect| G["Google Workspace"]
    W["worker<br/>correos y tareas horarias"] --> D
    W -->|HTTPS| R["Resend"]
```

Atlas es un monolito modular. El backend es un solo proceso dividido en ocho módulos de dominio, y el `worker` es el mismo código con otro comando de inicio. Cada módulo es dueño de sus tablas.

| Módulo | Responsabilidad | Historias |
| --- | --- | --- |
| `identity` | Inicio de sesión (Google o cuentas de demostración), sesión, roles y declaración de mayoría de edad | HU-08, HU-09, HU-10, HU-15 |
| `catalog` | Fichas, búsqueda, áreas, verificación y edición por el director | HU-01 a HU-04, HU-29, HU-30 |
| `calls` | Convocatorias, cierre automático y avisos de apertura | HU-12, HU-13, HU-14, HU-32 |
| `applications` | Postulaciones, revisión, decisión, registro de accesos y recordatorios | HU-17 a HU-19, HU-21 a HU-23, TH-04 |
| `privacy` | Autorizaciones, Mis datos, corrección, revocación y eliminación del perfil | HU-16, HU-33 a HU-36, TH-02 |
| `notifications` | Bandeja de salida, worker, envío (Resend, SMTP o consola) y plantillas | HU-14, HU-18, HU-21, HU-22 |
| `metrics` | Indicadores agregados desde el esquema `analytics` | HU-24 a HU-27 |
| `imports` | Carga inicial de fichas por CSV | TH-01 |

**Reglas de diseño.**

- **Tres capas por módulo.** `routes.py` traduce HTTP, `service.py` aplica reglas y permisos, y `repository.py` ejecuta el SQL.
- **Fronteras.** Un módulo solo llama al `service.py` de otro y nunca consulta tablas ajenas. `backend/tests/test_architecture.py` falla si un cambio rompe esta regla.
- **Permisos en el servidor.** Cada servicio verifica rol y propiedad. La interfaz oculta botones, pero nunca es la única barrera.
- **Transacciones.** Las operaciones que tocan varias tablas van en una transacción explícita, y el correo que generan entra a la bandeja en esa misma transacción.
- **Dependencias inyectadas.** `backend/app/container.py` arma los servicios con sus implementaciones: proveedor de identidad, forma de envío de correo y reloj. Las pruebas cambian Google por un proveedor de desarrollo, Resend por la consola y el reloj por uno fijo.
- **Errores.** Siempre en JSON con la forma `{"code", "message", "field"}`: 401 sin sesión, 403 sin permiso, 404 si no existe, 409 en conflicto y 422 si un dato es inválido.

**Frontend.** Las pantallas no saben de dónde vienen los datos. `frontend/src/store.tsx` es el modo simulado del prototipo. `frontend/src/api/` es el modo conectado: `client.ts` hace las peticiones y `mappers.ts` traduce las claves en inglés de la API a los tipos del frontend. `npm run dev` y `npm run build` usan el modo simulado; `npm run dev:api` y `npm run build:api` usan la API. Lo que la API no cubre (logo, sitio web, retirar una postulación, marcar como leída) se oculta en modo API.

**Datos.** Hay seis tablas del MVP (`app_user`, `seedbed`, `research_line`, `open_call`, `application` y `consent`), una de los avisos de convocatoria (`call_alert`) y tres de soporte: `outbox_email` (bandeja de correos), `audit_event` (auditoría; un trigger impide modificar o borrar sus filas) y `change_log` (historial de cambios, que llenan triggers). Los indicadores salen de vistas del esquema `analytics`, que no exponen nombres ni correos. Las tablas `member`, `project`, `product` y `classification` quedan listas para extensiones futuras. El detalle de columnas y reglas está en [CLAUDE.md](CLAUDE.md#esquema-de-datos).

**Migraciones.** Son archivos SQL numerados en `backend/migrations/` (hoy de `001` a `007`). Al arrancar, el backend ejecuta `migrate.py`, que aplica las pendientes en orden, cada una en su propia transacción, y guarda su checksum: si alguien edita una migración ya aplicada, el arranque falla. Un candado de PostgreSQL evita que dos réplicas migren a la vez. Una migración aplicada nunca se edita; se crea una nueva.

**Estructura del repositorio.**

```text
.
├── backend/
│   ├── app/
│   │   ├── modules/           # identity, catalog, calls, applications, privacy, notifications, metrics, imports
│   │   ├── shared/            # base de datos, errores, sesión y roles, reloj, auditoría
│   │   ├── api_docs/          # openapi.yaml y Swagger UI
│   │   ├── container.py       # arma los servicios y sus dependencias
│   │   └── config.py          # lee las variables de entorno
│   ├── migrations/            # SQL numerado y migrate.py
│   ├── seeds/                 # datos de demostración
│   ├── tests/
│   ├── Dockerfile
│   └── entrypoint.sh          # migra y arranca Gunicorn
├── frontend/
│   ├── src/api/               # modo conectado a la API
│   ├── src/store.tsx          # modo simulado (prototipo)
│   ├── Caddyfile
│   └── Dockerfile
├── bruno/                     # colección de extremo a extremo
├── docs/                      # informe del Hito 2
├── .github/workflows/ci.yml   # pruebas y despliegue
├── docker-compose.yml
├── .env.example               # todas las variables, sin valores secretos
└── vercel.json                # prototipo del Hito 2
```

### 2.3 Ejecución en local

Se necesita Docker con Docker Compose. Node.js 22 solo hace falta para trabajar el frontend con recarga en caliente.

```bash
git clone https://github.com/Spardotr/Atlas-.git
cd Atlas-
docker compose up --build
```

| Qué | Dónde |
| --- | --- |
| Aplicación, igual que en Railway | http://localhost:8080 |
| Swagger (documentación interactiva de la API) | http://localhost:8080/api/v1/docs |
| API directa | http://localhost:8000/api/v1 |
| Correos de prueba (Mailpit) | http://localhost:8025 |
| Frontend con recarga en caliente | http://localhost:5173, con `cd frontend && npm install && npm run dev:api` |
| Prototipo con datos simulados | http://localhost:5173, con `cd frontend && npm run dev` |

- **Datos de demostración.** El servicio `seed` los carga al levantar si la base no tiene fichas. Para empezar de cero: `docker compose down -v`.
- **Ingreso.** El panel *Modo evaluación* entra con las cuentas de demostración, sin Google. Para probar Google en local, basta un archivo `.env` en la raíz (git lo ignora) con `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`, y registrar `http://localhost:8080/api/v1/auth/callback` en el cliente OAuth. No pongas variables `SMTP_*` en ese archivo: en local los correos van a Mailpit.
- **Migraciones a mano:** `docker compose run --rm backend python migrations/migrate.py`.

### 2.4 Pruebas

| Nivel | Comando | Qué revisa |
| --- | --- | --- |
| Backend | `docker compose run --rm backend pytest` | Los criterios de aceptación, cada uno con el ID de su historia en el nombre de la prueba (por ejemplo, `test_hu17_rejects_duplicate_application`). También los permisos con usuarios sin rol y con directores de otro semillero, las migraciones, las fronteras entre módulos, el contrato OpenAPI y el envío de correos con respuestas de Resend simuladas. Corre contra PostgreSQL real, y cada prueba se revierte al terminar. |
| Frontend | `cd frontend && npm test` | Los flujos del prototipo, la traducción de los datos de la API, la accesibilidad y las pantallas de las historias Should. |
| Extremo a extremo | `cd bruno && npx @usebruno/cli@4.4.0 run -r --env local` | El MVP completo contra la aplicación local, incluidos los correos en Mailpit. Cada corrida usa un estudiante nuevo, así que se puede repetir. |

Ninguna prueba llama a la API real de Resend ni necesita claves. GitHub Actions corre las pruebas del backend y del frontend, y compila el frontend en modo API, en cada pull request.

### 2.5 Ambientes y despliegue

| | Local | Pruebas | UAT (pendiente) |
| --- | --- | --- | --- |
| Dirección | http://localhost:8080 | https://atlasunal.co | Por definir |
| Datos | De demostración | De demostración | Reales |
| Ingreso | Google, si se configura, y el panel de demostración con cualquier correo institucional | Google y las cuatro cuentas de demostración | Solo Google |
| Correos | Mailpit: no sale ninguno | Resend, solo a quien haya entrado con Google (`EMAIL_RECIPIENT_MODE=confirmed`) | Resend, a todos (`EMAIL_RECIPIENT_MODE=all`) |
| Swagger | Sí | Sí | No |

**Servicios en Railway.** Pruebas y UAT son dos ambientes del mismo proyecto, cada uno con su base y sus variables.

| Servicio | Origen | Configuración |
| --- | --- | --- |
| `frontend` | Carpeta `/frontend` (Dockerfile y Caddyfile) | Único servicio con dominio público. Railway le asigna `PORT`; además tiene `BACKEND_URL=http://${{backend.RAILWAY_PRIVATE_DOMAIN}}:${{backend.PORT}}` y `CANONICAL_HOST`. |
| `backend` | Carpeta `/backend` (Dockerfile) | Sin dominio público. Healthcheck en `/api/v1/health` y `PORT=8000`. Aplica las migraciones al arrancar. |
| `worker` | Carpeta `/backend`, con el comando de inicio `python -m app.modules.notifications.worker` | Sin dominio ni healthcheck; se reinicia si falla. Es el único servicio con la key de Resend. |
| `postgres` | Plantilla PostgreSQL de Railway | Solo accesible por la red privada. |

**Despliegue automático.**

1. Cada cambio va en una rama con su pull request. GitHub Actions corre las pruebas del backend y del frontend.
2. Al fusionar en `main`, si las pruebas pasan, el job `deploy` compara con la última corrida exitosa y sube solo lo que cambió: primero el `backend`, después el `worker` (mismo código) y al final el `frontend`. El script `.github/scripts/railway-deploy.sh` espera a que cada despliegue quede activo o falle.
3. El backend aplica las migraciones pendientes antes de empezar a atender.

Un cambio que solo toca documentación no despliega nada. Para desplegar a mano: en GitHub, Actions → CI → *Run workflow* (todo, solo backend o solo frontend), o con la CLI: `railway up ./backend --path-as-root --service backend`. La primera vez que se crea un ambiente, el backend va antes que el frontend, porque `BACKEND_URL` se resuelve al desplegar el frontend.

**Variables.** Ningún valor secreto vive en el repositorio. `.env.example` documenta todas las variables del backend y del worker, con valores vacíos.

| Variable | Servicio | Uso |
| --- | --- | --- |
| `DATABASE_URL` | backend, worker | `${{Postgres.DATABASE_URL}}` |
| `SECRET_KEY` | backend | Firma la cookie de sesión. Secreta y distinta por ambiente. |
| `PUBLIC_BASE_URL` | backend, worker | Dominio público. Con él se arman la URL de retorno de Google y los enlaces de los correos. |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | backend | Cliente OAuth de Google. El secreto es secreto. |
| `ALLOWED_EMAIL_DOMAIN` | backend | `unal.edu.co` |
| `VICE_DEAN_EMAILS` | backend | Correos con rol de Vicedecanatura, separados por comas. |
| `SESSION_COOKIE_SECURE` | backend | `true` en todo ambiente desplegado. |
| `DEV_LOGIN_ENABLED` | backend | Ingreso con las cuentas de demostración. Solo en local y en Pruebas; nunca en UAT. |
| `API_DOCS_ENABLED` | backend | Swagger. Opcional en Pruebas; apagado en UAT. |
| `EMAIL_BACKEND` | worker | `resend` en Pruebas y UAT. |
| `RESEND_API_KEY` | worker | Variable sellada de Railway: su valor no se puede leer. |
| `EMAIL_FROM` | worker | `Atlas <no-reply@mail.atlasunal.co>` |
| `EMAIL_RECIPIENT_MODE`, `EMAIL_ALLOWED_RECIPIENTS` | worker | A quién se puede escribir: `allowlist` (por defecto), `confirmed` o `all`. |
| `APPLICATION_REMINDER_DAYS` | worker | Días sin respuesta antes del aviso de HU-22. 5 por defecto. |
| `BACKEND_URL`, `CANONICAL_HOST` | frontend | Dirección privada del backend y dominio oficial. |
| `WEB_CONCURRENCY`, `GUNICORN_THREADS`, `DB_POOL_MIN_SIZE`, `DB_POOL_MAX_SIZE`, `LOG_LEVEL` | backend | Ajustes opcionales de capacidad y registro. |

**Dominio.** `atlasunal.co` está configurado como dominio propio del servicio `frontend`, con su registro en el DNS. El subdominio `mail.atlasunal.co` está verificado en Resend (registros SPF y DKIM) para enviar correos. Para cambiar el dominio de un ambiente, en este orden:

1. Agregar el dominio en Railway (servicio `frontend` → *Settings* → *Networking*) y su registro en el DNS.
2. Agregar `https://<dominio>/api/v1/auth/callback` en el cliente OAuth de Google.
3. Cambiar `PUBLIC_BASE_URL` en `backend` y `worker`, y `CANONICAL_HOST` en `frontend`.

Si se cambia el orden, el ingreso con Google falla mientras tanto: Google rechaza una URL de retorno que no conoce, y si `PUBLIC_BASE_URL` apunta a otro dominio, la persona vuelve a un sitio donde no está su sesión.

### 2.6 Operación

**Salud del sistema.**

- `GET https://atlasunal.co/api/v1/health` responde `{"status":"ok","database":"ok"}` cuando el backend y la base están bien. Railway lo usa como healthcheck: un despliegue nuevo que no responde no reemplaza al anterior.
- El estado de cada servicio se ve en el panel de Railway o con `railway service status --service <servicio>`.
- Los logs se ven con `railway logs --service backend` o `--service worker`. El backend registra método, ruta sin parámetros, estado, tamaño y duración de cada petición. El worker registra el id de la fila, la plantilla, el estado y el id de Resend. Ninguno registra nombres, correos ni el contenido de los mensajes.

**Correos.** Cada correo es una fila de `outbox_email` que pasa por estos estados:

| Estado | Significado |
| --- | --- |
| `pending` | Espera su envío o un reintento (`next_attempt_at`). |
| `sent` | Resend lo aceptó; `provider_message_id` guarda su id. |
| `failed` | Error definitivo, o 8 intentos fallidos. `last_error` dice por qué. |
| `skipped` | El destinatario no está autorizado en ese ambiente. No se llamó a Resend. |
| `cancelled` | El perfil se eliminó, se revocó la autorización de avisos o la postulación se decidió antes del recordatorio. |

Los errores temporales (429, 5xx o de red) se reintentan con espera creciente: 30 s, 90 s, 4,5 min… hasta 6 h. Si se agota la cuota diaria, la fila espera hasta la medianoche UTC; si se agota la mensual, el worker pausa los envíos. Cada petición lleva `Idempotency-Key: outbox-<id>`, así que un reintento nunca produce un correo repetido. El worker envía en serie, como máximo 2 correos por segundo.

Para revisar la bandeja, la pestaña *Data* del servicio `postgres` en Railway muestra la tabla `outbox_email`. Si la base tiene habilitado el acceso público, también sirve `railway connect postgres`. Estas consultas no muestran direcciones:

```sql
-- Resumen de la bandeja
SELECT status, count(*) FROM outbox_email GROUP BY status;

-- Últimos correos pendientes o fallidos
SELECT id, template, status, attempts, last_error, next_attempt_at
FROM outbox_email
WHERE status IN ('pending', 'failed')
ORDER BY created_at DESC
LIMIT 20;
```

**Tareas frecuentes.**

- **Dar el rol de Vicedecanatura.** Agregar el correo a `VICE_DEAN_EMAILS` en el backend. El rol se asigna al iniciar sesión, así que la persona debe salir y volver a entrar.
- **Cargar o actualizar fichas (TH-01).** El archivo es un CSV en UTF-8 con encabezado, separado por comas o punto y coma. Columnas obligatorias: `name`, `area`, `research_group` y `director_email`. Opcionales: `acronym`, `department`, `director_name`, `presentation`, `requirements`, `research_lines` (varias, separadas por `|`) y `col_code`. Se carga con `POST /api/v1/admin/seedbeds/import` (campo `file`) y una sesión de Vicedecanatura, por ejemplo desde Swagger. En local también sirve `python -m app.modules.imports.cli archivo.csv`. Si una fila es inválida no se guarda nada, y la respuesta indica la línea y el campo. Una carga nueva no sobrescribe lo que el director ya editó y nunca importa teléfonos. El docente cuyo correo queda en una ficha entra como director en su siguiente inicio de sesión.
- **Cargar los datos de demostración en un ambiente nuevo.** Como la base solo está en la red privada, se crea un servicio temporal con el código del backend, `DATABASE_URL=${{Postgres.DATABASE_URL}}`, el comando de inicio `python -m seeds.demo --if-empty` y sin reinicios. Cuando termina, se borra el servicio. Solo carga si la base no tiene fichas, y nunca se usa en un ambiente con datos reales.
- **Rotar secretos.**
  - *Key de Resend:* crear una nueva en Resend, con permiso *Sending access* y restringida al dominio; reemplazar `RESEND_API_KEY` en el worker desde el menú de la variable; revocar la anterior. Si una key se expone, se hace lo mismo de inmediato.
  - *`SECRET_KEY`:* generar una nueva con `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`. Al cambiarla se cierran todas las sesiones.
  - *Secreto de Google:* agregar uno nuevo en el cliente OAuth, actualizar `GOOGLE_CLIENT_SECRET` en el backend y después deshabilitar el anterior.
- **Revertir un despliegue.** En Railway, pestaña *Deployments* del servicio → menú ⋮ de un despliegue anterior → *Rollback*. No reconstruye la imagen; está disponible por 24 h en los planes Free y Trial y por 72 h en Hobby. Después se corrige en Git con un `git revert` y su pull request, porque el siguiente merge volvería a desplegar el error. Las migraciones no se revierten: si una causó el problema, se corrige con una migración nueva.
- **Agregar una migración.** Crear `backend/migrations/008_<descripcion>.sql`. Se aplica sola en el siguiente arranque del backend. Antes, probarla sobre una base vacía (`docker compose down -v`) y sobre la base existente.

**Problemas frecuentes.**

| Síntoma | Causa probable | Qué hacer |
| --- | --- | --- |
| El sitio carga, pero `/api` responde 502 | El backend está caído, o el frontend se desplegó antes que el backend y `BACKEND_URL` quedó vacío | Revisar el backend; después, `railway service redeploy --service frontend` |
| Google muestra `redirect_uri_mismatch` | La URL de retorno del dominio no está en el cliente OAuth | Agregar `https://<dominio>/api/v1/auth/callback` |
| El ingreso vuelve con `login_error=login_failed` justo después de un cambio de dominio | `PUBLIC_BASE_URL` apunta a otro dominio | Igualar `PUBLIC_BASE_URL` al dominio que usan las personas |
| Google bloquea el acceso porque la aplicación está en prueba | La aplicación OAuth está en modo de prueba y la persona no está en la lista de usuarios de prueba | Agregarla a esa lista, o publicar la aplicación |
| «Solo puedes entrar con tu correo @unal.edu.co» | La cuenta no es institucional o no está verificada | Entrar con la cuenta @unal.edu.co |
| Un correo queda `skipped` en Pruebas | El destinatario nunca entró con Google | Es lo esperado mientras haya datos de demostración |
| Los correos se quedan en `pending` | El worker está caído o se agotó la cuota mensual de Resend | Revisar el estado y los logs del worker; ampliar la cuota |
| Un correo queda `failed` con un error 403 | La key no es válida o el remitente no es del dominio verificado | Revisar `RESEND_API_KEY` y `EMAIL_FROM` |
| El backend no arranca por un checksum de migraciones | Alguien editó una migración ya aplicada | Restaurar el archivo y llevar el cambio a una migración nueva |
| `railway run` no alcanza la base | La base solo existe en la red privada | Usar un servicio temporal dentro del proyecto |
| El healthcheck o el comando de inicio no cambian desde la CLI | `railway environment edit --service-config` no los aplica (CLI 5.77) | Cambiarlos en el panel o con `railway api` (mutación `serviceInstanceUpdate`) |

### 2.7 Seguridad y datos personales

- **Secretos.** Solo en las variables de Railway o en el `.env` local, que git ignora. La key de Resend solo existe en el `worker`, sellada. Si una key queda expuesta, se revoca y se crea otra.
- **Sesión.** Cookie HttpOnly, Secure y SameSite=Lax, firmada con `SECRET_KEY`. Atlas no guarda contraseñas.
- **Permisos.** Cada ruta verifica rol y propiedad en el servicio. Las pruebas cubren usuarios sin rol y directores de otro semillero.
- **Datos mínimos.** No hay campos sensibles. Un teléfono o un WhatsApp solo se publica si el director lo autoriza. Los indicadores solo muestran cifras agregadas.
- **Trazabilidad.** Las decisiones, revocaciones, eliminaciones y accesos de directores a postulaciones quedan en `audit_event`, protegida por un trigger contra cambios y borrados. `change_log` guarda el historial de fichas, convocatorias y postulaciones.
- **Derechos del titular.** Al eliminar un perfil, el usuario se anonimiza de inmediato, sus postulaciones abiertas se retiran y sus correos pendientes se cancelan. Las autorizaciones se conservan como registro legal, sin datos de contacto.
- **Datos de demostración.** Mientras existan, el ingreso sin Google solo acepta las cuatro cuentas de demostración, y los correos solo salen a cuentas confirmadas con Google. En UAT no hay ingreso sin Google ni datos de demostración.
- **Logs.** Sin nombres, correos, parámetros de URL ni direcciones IP de los clientes.

### 2.8 Cómo continuar el proyecto

**Convenciones.**

- Código, tablas, columnas, rutas, claves JSON, ramas y commits en inglés; textos de la interfaz y mensajes de error para el usuario en español.
- Una rama y un pull request por cambio. El commit referencia la historia (`HU-17: ...`).
- Cada criterio de aceptación tiene al menos una prueba con el ID de la historia en el nombre.
- Toda ruta nueva o cambiada se documenta en `openapi.yaml`. Si cambia el flujo, se actualiza la colección de Bruno.
- El modo simulado del frontend, que es el prototipo de Vercel, no cambia.

**Para agregar una funcionalidad.**

1. Si cambia el esquema, crear una migración nueva.
2. Escribir el SQL en el `repository.py` del módulo dueño de las tablas.
3. Poner las reglas y los permisos en su `service.py`. Si necesita datos de otro módulo, llamar al `service.py` de ese módulo.
4. Exponer la ruta en `routes.py` y documentarla en `openapi.yaml`.
5. Escribir las pruebas en `backend/tests/`, con el ID de la historia.
6. En el frontend, agregar la llamada en `src/api/` y su traducción en `mappers.ts`, y probar con `npm test`.

**Pendientes.**

| Pendiente | Tipo | Detalle |
| --- | --- | --- |
| Ver llegar los correos reales de HU-18 y HU-21 desde Pruebas | Verificación | Cierra la fase de correos. HU-18 necesita un director que haya entrado con Google. |
| Sacar la aplicación de Google del modo de prueba | Configuración | Publicarla, o usar la audiencia Interna, para que entre cualquier cuenta institucional. |
| Correo real de la Vicedecanatura | Decisión del equipo | La interfaz muestra uno inventado donde un docente pide asociar su correo (HU-09) o corregir su ficha (HU-29). |
| Contacto de soporte en `/ayuda` | Decisión del equipo | HU-10. Hoy la página remite a la Vicedecanatura, sin un correo. |
| Días de espera de HU-22 | Decisión del equipo | `APPLICATION_REMINDER_DAYS`; hoy son 5 días calendario. |
| Rol de base de datos sin permisos de dueño | Desarrollo | Para que el backend no pueda desactivar el trigger de `audit_event` (TH-04). Obliga a correr las migraciones con otra conexión. |
| Ambiente UAT | Infraestructura | Sin datos ni cuentas de demostración y sin Swagger, con `EMAIL_RECIPIENT_MODE=all`, `SECRET_KEY` y key de Resend propias, los `VICE_DEAN_EMAILS` reales y su propio dominio. |
| CSV real de fichas | Datos | Ajustar el formato de TH-01 cuando la Vicedecanatura entregue el archivo. |
| SP-01 con la DNED | Investigación | Su decisión escrita habilita HU-11 (directorio UNAL). |
| Cuotas y costos | Operación | Resend gratuito: 100 correos al día y 3.000 al mes para todos los ambientes. Revisar el plan de Railway. |

Por decisión del equipo quedan fuera HU-31 (sus seis meses sin cambios no se alcanzan a observar en un semestre), TH-03 (falta aprobar el periodo de conservación de datos) y las historias Could.

**Escalabilidad.** Hoy cada servicio corre en una instancia. El primer ajuste es subir los procesos y los hilos de Gunicorn (`WEB_CONCURRENCY`, `GUNICORN_THREADS`) y el tamaño del pool (`DB_POOL_MAX_SIZE`). Las etapas siguientes están en el [Módulo IV](docs/modulo-4-persistencia.md#435-escalabilidad): una máquina más grande, una base dedicada, réplicas del backend y, al final, separar servicios, empezando por notificaciones. Las réplicas no necesitan cambios en el código: la sesión vive en una cookie firmada, las migraciones usan un candado y varios workers pueden compartir la bandeja gracias a `FOR UPDATE SKIP LOCKED`.

**Referencias.** [CLAUDE.md](CLAUDE.md) (alcance, reglas y criterios de aceptación), [openapi.yaml](backend/app/api_docs/openapi.yaml) (contrato de la API), [`backend/migrations/`](backend/migrations/) (esquema), [.env.example](.env.example) (variables) y el [Módulo IV](docs/modulo-4-persistencia.md) (arquitectura del Hito 2).

---

## 3. Business case (visión industrial)

> **Pendiente.** Sección a cargo del equipo.

---

## 4. Reflexión del equipo

> **Pendiente.** La escribe el equipo sin herramientas de IA, según los acuerdos de trabajo.
