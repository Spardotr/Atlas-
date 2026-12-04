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
| Aplicación (Pruebas, con datos de demostración) | [atlasunal.co](https://atlasunal.co) |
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

Esto es para quien le toque mantener Atlas o seguir construyéndolo. Hoy corre en Railway, en el ambiente de Pruebas, con las 22 historias Must, siete Should, TH-01, TH-02 y TH-04 funcionando. UAT todavía no existe. Los detalles finos (alcance, criterios de aceptación, esquema) están en [CLAUDE.md](CLAUDE.md), y el contrato de la API, en [openapi.yaml](backend/app/api_docs/openapi.yaml).

### 2.1 Stack tecnológico

| Herramienta | Por qué la usamos |
| --- | --- |
| React, TypeScript y Vite | Era el prototipo del Hito 2 y lo reutilizamos tal cual. Las pantallas no saben si los datos son simulados o vienen de la API. |
| Caddy | Sirve el frontend y le pasa `/api` al backend. Todo sale de un mismo dominio: sin CORS, y la cookie de sesión es del mismo sitio. |
| Flask y Gunicorn | Livianos, sin ORM impuesto, y el equipo ya sabía Python. |
| psycopg 3 y SQL a mano | Postularse, decidir o borrar un perfil tocan varias tablas. Queríamos ver cada transacción completa. |
| PostgreSQL | Los índices parciales, `unaccent`, los triggers y las vistas cargan buena parte de las reglas. |
| Google (OpenID Connect) | Se entra con la cuenta @unal.edu.co. Atlas nunca ve una contraseña. |
| Resend | Railway bloquea el SMTP saliente en sus planes más baratos. Resend va por HTTPS, y su `Idempotency-Key` evita correos repetidos. En local, Mailpit atrapa todo. |
| Bandeja de salida y worker | El correo se guarda en la misma transacción que el cambio: no se pierde ni sale de más. Sin Redis ni cron. |
| Railway y Docker | Los cuatro servicios viven en un proyecto con red privada, con los mismos contenedores que corren en local. |
| GitHub Actions | Prueba cada PR y despliega al fusionar en `main`. |
| pytest, Vitest y Bruno | Las reglas viven en SQL, así que el backend se prueba contra PostgreSQL real. Bruno recorre el flujo completo. |

A cambio dependemos de Railway, Google y Resend, y el plan gratis de Resend da 100 correos al día y 3.000 al mes.

Frente al [Módulo IV](docs/modulo-4-persistencia.md#431-decisiones-y-compromisos) cambió poco. El correo terminó en Resend por el bloqueo de SMTP. Los indicadores quedaron como vistas normales, sin refresco nocturno, porque el volumen es pequeño. Y le pusimos frenos a Pruebas: sin Google solo entran las cuentas de demostración, y los correos solo salen a quien ya entró con Google. Los datos de prueba traen correos @unal.edu.co inventados que podrían ser de alguien real.

### 2.2 Documentación técnica

<img src="./docs/img/deployment-architecture.png" alt="Arquitectura de despliegue de Atlas: frontend, backend, worker y PostgreSQL en Railway, con Google, Resend y GitHub Actions" width="760" />

Es un monolito modular. El backend tiene ocho módulos, cada uno con rutas, servicio y repositorio, y cada uno dueño de sus tablas. Entre módulos solo se habla por el servicio, y `backend/tests/test_architecture.py` avisa si alguien se salta esa regla. El worker es el mismo código del backend con otro comando de inicio. Los módulos están en `backend/app/modules/`, las migraciones en `backend/migrations/`, el frontend en `frontend/` y la colección de Bruno en `bruno/`.

**En local.**

```bash
docker compose up --build
```

Con eso queda la app en http://localhost:8080, igual que en Railway. Swagger está en `/api/v1/docs`, los correos caen en Mailpit (http://localhost:8025) y las cuentas de demostración aparecen en el panel *Modo evaluación*. Para el frontend con recarga en caliente, `npm install && npm run dev:api` dentro de `frontend/`. Google en local pide `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` en un `.env`, y la URL `http://localhost:8080/api/v1/auth/callback` registrada en el cliente OAuth. `docker compose down -v` borra la base si quieres empezar de cero.

**Pruebas.**

```bash
docker compose run --rm backend pytest                  # backend, contra PostgreSQL real
cd frontend && npm test                                 # frontend
cd bruno && npx @usebruno/cli@4.4.0 run -r --env local  # flujo completo, con la app arriba
```

Cada criterio de aceptación tiene su prueba, con el ID de la historia en el nombre. CI corre backend y frontend en cada PR, y ninguna prueba le habla a Resend de verdad.

**Despliegue.** En Railway viven cuatro servicios: `frontend` (el único público, en atlasunal.co), `backend`, `worker` y `postgres`. Cuando algo llega a `main` y las pruebas pasan, GitHub Actions sube solo lo que cambió, el backend primero. Las migraciones corren solas cuando arranca el backend. En local los correos se quedan en Mailpit, en Pruebas salen de verdad pero solo a quien entró con Google, y en UAT saldrán a todos.

Las variables del backend y del worker están explicadas en [.env.example](.env.example); las del frontend, en el [Caddyfile](frontend/Caddyfile). Tres no se pueden olvidar. `PUBLIC_BASE_URL` tiene que ser el dominio que usa la gente, porque con ella se arma la vuelta desde Google. `CANONICAL_HOST` manda cualquier otro dominio a ese. Y `RESEND_API_KEY` solo vive en el worker, sellada. Si un día cambia el dominio, primero va la nueva URL de retorno en Google y después esas variables; al revés, el ingreso se cae un rato.

**Día a día.** Para saber si está vivo, `https://atlasunal.co/api/v1/health` responde `{"status":"ok","database":"ok"}`. Los logs están en Railway (`railway logs --service backend`, o `worker`) y nunca guardan nombres ni correos. Cada correo es una fila en `outbox_email`, y su estado cuenta qué pasó. `skipped`, en Pruebas, es que el destinatario no ha entrado con Google. `failed` trae el motivo en `last_error`. Y un `pending` que no se mueve casi siempre es el worker caído o la cuota de Resend agotada.

El esquema cambia con una migración nueva en `backend/migrations/`, siempre por PR. Una migración que ya se aplicó no se edita, porque el backend deja de arrancar; se corrige con otra. Las fichas se cargan con el CSV de TH-01 ([formato](backend/app/modules/imports/__init__.py)) desde Swagger, con una cuenta de Vicedecanatura. Ese rol se da con `VICE_DEAN_EMAILS`, y la persona vuelve a entrar. Los datos reales van a UAT, nunca a Pruebas.

Los sustos más comunes son dos. Un 502 en `/api` es el backend caído o un frontend que se desplegó antes que él; `railway service redeploy --service frontend` lo arregla. Un `redirect_uri_mismatch` de Google es que falta la URL de retorno en el cliente OAuth. Si un despliegue sale mal, Railway deja volver a uno reciente con *Rollback*, pero las migraciones no se devuelven.

**Seguridad.** Los secretos viven en Railway o en tu `.env`, nunca en el repo, y si uno se filtra se revoca y se cambia. Nadie tiene contraseña en Atlas: se entra con Google, y cada ruta revisa rol y propiedad en el servidor. No guardamos datos sensibles, los indicadores son cifras agregadas y los accesos de directores a postulaciones quedan en `audit_event`, que no admite cambios ni borrados.

**Lo que sigue.** Una rama y un PR por cambio, commits que nombran la historia (`HU-17: ...`) y rutas nuevas documentadas en `openapi.yaml`. El modo simulado del prototipo no se toca. Si la carga crece, primero se suben `WEB_CONCURRENCY` y `GUNICORN_THREADS`; la API no guarda estado, así que replicarla no pide cambios.

Queda ver llegar desde Pruebas los correos de HU-18 y HU-21, sacar la app de Google del modo de prueba y montar UAT. El equipo aún tiene que definir el correo de la Vicedecanatura, el contacto de `/ayuda` y los días de espera de HU-22. Antes de UAT conviene un rol de base de datos que no pueda apagar el trigger de `audit_event`. HU-31, TH-03 y las Could quedaron fuera a propósito.

---

## 3. Business case (visión industrial)

> **Pendiente.** Sección a cargo del equipo.

---

## 4. Reflexión del equipo

> **Pendiente.** La escribe el equipo sin herramientas de IA, según los acuerdos de trabajo.
