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
### 3.1 Análisis de Costos
#### 3.1.1 Justificación Estratégica: ¿Por qué es necesario construir Atlas?

En la Facultad de Ingeniería de la Universidad Nacional de Colombia operan **75 unidades de investigación** (60 grupos y 15 semilleros) que constituyen el núcleo de la formación investigativa estudiantil. Sin embargo, el diagnóstico del proceso actual (*As-Is*) evidenció que el ecosistema institucional presenta una fragmentación crítica entre la información oficial y la operación cotidiana:

* **Invisibilidad operativa y deserción temprana:** El sistema institucional *Hermes* funciona como un repositorio administrativo estático que no gestiona convocatorias abiertas ni postulaciones estudiantiles. Como consecuencia, los estudiantes desconocen qué grupos tienen cupos activos, qué perfiles buscan o cómo vincularse, generando una barrera de entrada que frena el crecimiento de los semilleros.
* **Sobrecarga administrativa a los docentes:** Al no existir un canal estructurado de postulación, los directores de grupo y coordinadores de semillero deben atender solicitudes informales vía correo electrónico, solicitar reiteradamente información básica incompleta (programa curricular, avance, intereses) y depurar manualmente cada candidatura.
* **Pérdida de trazabilidad institucional:** La ausencia de un flujo centralizado impide a la Vicedecanatura de Investigación y Extensión medir indicadores clave como la tasa de conversión de postulantes, los tiempos de respuesta docente o la demanda real por áreas de conocimiento.

Construir **Atlas** no responde únicamente a una mejora estética de interfaz, sino a la necesidad de cerrar la brecha operativa entre la oferta investigativa de la Facultad y el estudiantado, alineando la operación diaria con los objetivos del *Balanced Scorecard* institucional: incrementar en un **30% semestral** las postulaciones efectivas, alcanzar una **adopción docente del 85%** y garantizar **tiempos de respuesta inferiores a 48 horas**.

---

#### 3.1.2 Evolución del Sistema: Cambios entre el Hito 1 (Prototipo) y la Versión Final

Entre el prototipo validado en el Hito 1 y la versión desplegada, el sistema evolucionó de una maqueta conceptual a una plataforma completa, incorporando ajustes arquitectónicos y funcionales derivados de la validación con usuarios:

* **Despliegue en entorno productivo y dominio institucional:** Se migró de entornos locales de prueba hacia una infraestructura en la nube sobre **Railway Pro** con servidor web **Caddy**, base de datos **PostgreSQL** persistente y el dominio propio, garantizando disponibilidad continua y cifrado HTTPS.
* **Autenticación institucional segura:** Se integró **Google OAuth** restringido al dominio institucional, eliminando registros externos no autorizados y asegurando la identidad tanto de estudiantes postulantes como de docentes directores.
* **Motor de notificaciones transaccionales:** Se incorporó **Resend** para automatizar el envío de alertas por correo electrónico ante cambios de estado en las postulaciones (recepción, preselección, aceptación o rechazo), resolviendo el vacío de retroalimentación identificado en el proceso *As-Is*.
* **Ciclo completo de gestión de convocatorias y postulaciones:** Se consolidó el flujo *To-Be* de extremo a extremo, permitiendo a los directores configurar cupos, fechas de cierre automático y requisitos específicos, y gestionar cada candidatura desde un panel unificado con un solo clic.

---

#### 3.1.3 Supuestos Metodológicos y Estructura de Costos (CAPEX y OPEX)

Para evaluar la viabilidad económica del proyecto bajo estándares del sector público colombiano, se adoptaron los siguientes parámetros de referencia:

* **Tasa de Cambio (TRM):** `$3.523,00 COP/USD` (Banco de la República / SFC, referencia diciembre de 2026). Los valores de servicios en la nube no incluyen IVA ni comisiones bancarias internacionales.
* **Tasa Social de Descuento:** `9,0% Efectivo Anual (E.A.)`, establecida oficialmente por el Departamento Nacional de Planeación (DNP) mediante la Resolución 1092 de 2022 para la evaluación de proyectos de inversión del sector público general.
* **Valoración del Talento Humano:**
  1. **Hora de ingeniería de desarrollo (CAPEX):** `$31.925 COP/hora` (referencia mercado desarrollador junior en Colombia, Indeed).
  2. **Hora de soporte y mantenimiento TIC (OPEX):** `$18.095 COP/hora` (equivalente a una asignación mensual de `$3.800.000 COP / 210 horas laborales`).
  3. **Hora docente investigador UNAL:** `$62.056 COP/hora` (equivalente a un salario promedio de docente de planta de `$13.031.657 COP / 210 horas laborales`).
* **Parámetros de Eficiencia Operativa (Prueba Piloto):** Se parte de un tiempo promedio *As-Is* de **25 minutos** por postulación gestionada por correo frente a **5 minutos** en Atlas, más un ahorro estimado de **4 horas/año** por unidad activa en difusión y depuración de dudas frecuentes (2 horas por semestre).

#### A. Inversión Inicial (CAPEX)

El modelo distingue entre el **CAPEX Valorizado** (costo de oportunidad del desarrollo realizado por el equipo académico) y el **CAPEX Desembolsable UNAL** (erogación efectiva requerida por la Universidad para recibir y operar el sistema):

| Rubro CAPEX | Cantidad | Costo Unitario (COP) | Total (COP) | Naturaleza del Costo |
| :--- | :--- | :--- | :--- | :--- |
| Ingeniería y Desarrollo MVP (7 integrantes) | 900 horas | $31.925 | $28.732.500 | Costo hundido académico (Equipo) |
| Puesta en marcha y capacitación a Facultad | 40 horas | $18.095 | $723.810 | Costo hundido académico (Equipo) |
| Licencias de IA usadas en desarrollo | 1 global | $50.000 | $50.000 | Costo hundido académico (Equipo) |
| Registro inicial dominio `atlasunal.co` (Año 1) | 1 año (US$5) | $17.615 | $17.615 | Desembolso real institucional (UNAL) |
| **TOTAL CAPEX VALORIZADO** | — | — | **$29.523.925** | **Inversión equivalente completa** |
| **TOTAL CAPEX DESEMBOLSABLE UNAL** | — | — | **$17.615** | **Inversión efectiva de la Facultad** |

#### B. Costos Operativos Recurrentes (OPEX)

El funcionamiento anual contempla alojamiento en la nube, renovación del dominio a partir del segundo año y horas de soporte técnico del Proyecto TIC de la Facultad:

| Componente OPEX | Tarifa Base | Costo Mensual (COP) | Costo Anual (COP) | Detalle Operativo |
| :--- | :--- | :--- | :--- | :--- |
| Railway Pro (Servidores y BD PostgreSQL) | US$24 / mes | $84.552 | $1.014.624 | Ambientes de Pruebas, UAT y Producción |
| Resend Plan Gratis / Pro (Correo transaccional) | US$0 / US$20 mes | $0 / $70.460 | $0 / $845.520 | Gratis hasta 3.000 correos/mes; Pro en Esc. Optimista |
| Google OAuth y Stack (React, Flask, Caddy) | US$0 / mes | $0 | $0 | Software libre y autenticación institucional |
| Renovación dominio `atlasunal.co` (Años 2 y 3) | US$30 / US$35 año | $8.808 / $10.275 | $105.690 / $123.305 | Namecheap estándar (mínimo Base / máximo Opt.) |
| Mantenimiento técnico recurrente | 8 horas / mes | $144.762 | $1.737.143 | 96 horas/año (Proyecto TIC Facultad) |
| Soporte a usuarios recurrente | 4 horas / mes | $72.381 | $868.571 | 48 horas/año (Proyecto TIC Facultad) |
| **TOTAL OPEX (Escenarios Pesimista y Base)** | — | **$310.502** | **$3.726.028** | **Plan Resend gratis + dominio mínimo** |
| **TOTAL OPEX (Escenario Optimista)** | — | **$382.430** | **$4.589.163** | **Incluye Resend Pro + dominio máximo** |

---

### 3.1.4 Análisis de Escenarios, ROI y Valor Presente Neto (VPN a 3 Años)

Se modelaron tres escenarios operativos a un horizonte de 3 años variando el nivel de adopción docente (sobre las 75 unidades) y el volumen anual de postulaciones:

| Indicador Financiero | Escenario Pesimista (25% adop.) | Escenario Base (50% adop.) | Escenario Optimista (80% adop.) |
| :--- | :--- | :--- | :--- |
| Unidades activas en Atlas (Grupos/Semilleros) | 19 unidades | 38 unidades | 60 unidades |
| Postulaciones gestionadas (Año 1 / Crec. anual) | 75 (+10%/año) | 175 (+15%/año) | 250 (+20%/año) |
| Horas docentes liberadas en Año 1 | 101 horas | 210 horas | 323 horas |
| Valor Económico del Tiempo Liberado (Año 1) | $6.267.606 | $13.031.657 | $20.043.930 |
| Costo Operativo Anual (OPEX) | $3.726.028 | $3.726.028 | $4.589.163 |
| Flujo Neto Operativo Año 1 (Beneficio - OPEX) | +$2.541.578 | +$9.305.629 | +$15.454.766 |
| ROI Operativo Anual (Flujo Neto / OPEX) | 68,2% | 249,7% | 336,8% |
| Payback sobre CAPEX Valorizado | 139,4 meses | 38,1 meses | 22,9 meses |
| Payback sobre Desembolso UNAL ($17.615) | < 1 mes (0,08 m) | < 1 mes (0,02 m) | < 1 mes (0,01 m) |
| **VPN a 3 Años (Sobre CAPEX Valorizado, 9%)** | **-$22.679.622** | **-$4.538.756** | **+$12.257.543** |
| **VPN a 3 Años (Sobre Desembolso UNAL, 9%)** | **+$6.826.687** | **+$24.967.554** | **+$41.763.852** |

---

### 3.1.5 Flujo de Caja Real vs. Capacidad Docente Liberada

Para una correcta toma de decisiones por parte de la dirección de la Facultad, es fundamental distinguir entre el impacto presupuestal directo y el beneficio económico institucional:

1. **Naturaleza no monetaria del ahorro:** Los beneficios cuantificados (`$13,03 millones COP` en el Escenario Base) no constituyen ingresos financieros ni reducción de nómina, sino el costo de oportunidad del tiempo docente liberado. En el proceso actual, la Universidad remunera tarifas de investigador altamente calificado para ejecutar tareas administrativas repetitivas. Atlas reasigna **210 horas anuales** (más de cinco semanas laborales completas de un investigador) hacia actividades misionales de formulación de proyectos, dirección de trabajos de grado y producción científica.
2. **Punto de equilibrio operativo mínimo:** Mantener Atlas en producción requiere un desembolso efectivo de `$310.502 COP/mes`, lo que equivale al costo de apenas **5,0 horas mensuales** de tiempo docente en toda la Facultad (`$310.502 / $62.056`). En el Escenario Base (38 unidades activas), basta con que la plataforma le ahorre **8 minutos al mes** a cada director para cubrir íntegramente su costo operativo.
3. **Sostenibilidad y creación de valor neto:** Dado que el desarrollo del software (`$29,52 millones COP`) es transferido sin costo a la Universidad como resultado del proyecto académico, el desembolso inicial real de la Facultad se limita a `$17.615 COP`. Bajo esta óptica institucional, Atlas genera un Valor Presente Neto positivo en los tres escenarios evaluados (desde `+$6,83M COP` en el escenario más conservador hasta `+$41,76M COP` en el optimista), demostrando ser una solución fiscalmente ligera, escalable y de alto retorno académico.

> **Conclusión y recomendación:** Financieramente, Atlas no es un proyecto que genere retorno monetario directo ni resulta rentable en el corto plazo si se tuviera que asumir su costo completo de desarrollo (`$29,5M COP`), dado que bajo una adopción moderada (50%) el punto de equilibrio supera los 3 años. Sin embargo, dado que la Facultad recibe el software ya construido sin desembolso de desarrollo (`$17.615 COP` iniciales) y su operación cuesta apenas `$310.502 COP/mes`, se recomienda su adopción condicionada a una estrategia activa de gestión del cambio: el éxito del proyecto no depende de la infraestructura tecnológica, sino de lograr que al menos la mitad de los directores migren sus convocatorias a la plataforma para que el tiempo administrativo liberado justifique el mantenimiento recurrente.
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

El proceso actual no tiene línea base, debido a que todo el proceso de postulación e ingreso a semillero se ha venido llevando a cabo de forma completamente manual y empírica, la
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

### 3.3 Del prototipo al MVP, y por qué construir Atlas

Entre el prototipo del Hito 2 y el MVP final, tres decisiones de producto
cambiaron por efecto de lo que hicieron los usuarios y no de lo que el equipo
había planeado.

La primera fue retirar el recomendador. La versión inicial incluía un
cuestionario que sugería semilleros al estudiante antes de dejarlo explorar.
Las sesiones mostraron que los participantes iban directo al buscador o a las
áreas temáticas, y que el cuestionario se percibía como un paso previo
obligatorio. El flujo de postulación quedó entonces sin cuestionario ni
recomendación, y lo que era un error de «cuestionario incompleto» pasó a ser
un formulario de postulación incompleto.

La segunda fue rehacer el buscador. Cinco de los diez estudiantes tuvieron
hallazgos en la tarea de búsqueda, y las frases recogidas en la ficha RITE
apuntaban todas al mismo lugar: la consulta anterior quedaba en el campo, una
búsqueda sin coincidencia exacta mostraba una pantalla vacía y la barra pesaba
más que las áreas temáticas. La versión final subió las áreas por encima del
campo de texto, agregó sugerencias mientras se escribe, filtros activos
removibles y semilleros relacionados cuando no hay coincidencias. El análisis
cuantitativo respalda la dirección del cambio: la correlación entre el número
de clics y la facilidad de uso percibida fue de -0,74 (p = 0,014), es decir,
cada clic de más costaba percepción de facilidad.

La tercera fue de lenguaje. El botón con el que un director tomaba posesión de
su ficha decía «Reclamar ficha», y el único docente del piloto lo interpretó
como crear una ficha nueva. Hoy dice «Verificar mi ficha» y la pantalla explica
que la ficha fue precargada desde Hermes. Es el cambio más barato de los tres
y el que más tiempo ahorra, porque la tarea de verificar la ficha fue la única
del piloto que requirió ayuda en 120 segundos.

¿Por qué vale la pena construirlo? El trámite ya existe y ya se ejecuta: los
estudiantes se vinculan a semilleros todos los semestres, por correo o por
conversaciones de pasillo. Lo que no existe es el control. Nadie sabe cuántos
estudiantes se quedaron sin respuesta, cuánto tardó la que sí llegó, ni con
qué autorización se trataron sus datos personales. La universidad ya está
pagando el costo de ese proceso en abandono y en trabajo repetido de los
directores; lo que no está recibiendo a cambio es información para
gestionarlo. Atlas no agrega un trámite nuevo: le pone registro, plazo y
responsable a uno que la Resolución 670 ya obliga y que hoy ocurre fuera de
todo sistema. Si no se construye, las 75 fichas de semilleros y grupos de la
Facultad siguen siendo información que existe pero que el estudiante no
encuentra, y el director sigue siendo el único canal de un proceso que lo
desborda.

### 3.4 Roadmap y alineación institucional

| Horizonte | Qué | Disparador | Soporte |
| --- | --- | --- | --- |
| Ahora | Crear el ambiente UAT, sacar la aplicación de Google del modo de prueba, verificar en Pruebas los correos de HU-18 y HU-21, crear un rol de base de datos sin permiso para desactivar el trigger de `audit_event`, y definir el correo de la Vicedecanatura, el contacto de `/ayuda` y el plazo de HU-22 | Que la Vicedecanatura autorice la carga de fichas reales con una cuenta con rol asignado en `VICE_DEAN_EMAILS` | README §2 |
| Siguiente | Integrar con Hermes para eliminar la digitación manual que hoy hace el director después de aceptar a un estudiante | Que la dependencia que administra Hermes habilite una interfaz de escritura | Resolución 670, art. 9 |
| 1 a 3 años | Generalizar la carga inicial más allá de un CSV por facultad, para otras sedes, y pasar de cuatro indicadores puntuales a series históricas | Que el volumen supere lo que sostienen las vistas calculadas al vuelo | README §2 |

Los horizontes se disparan por condiciones y no por fechas, porque ninguna de
las tres depende del equipo que construyó el sistema. El trabajo del primer
horizonte está declarado en el manual de mantenimiento desde antes de esta
entrega, no se descubrió al escribir este capítulo.

La integración con Hermes merece una aclaración de alcance. El artículo 9 de
la Resolución 670 establece que el trámite de vinculación se realiza a través
de Hermes, y Atlas no se integra con ese sistema: solo consulta su información
pública para la carga inicial de fichas. En consecuencia, el proceso To-Be de
Atlas termina en la decisión del director, y el registro formal lo hace él
mismo en Hermes. Esa digitación aparece explícitamente en el diagrama To-Be
como tarea manual fuera del alcance del MVP. Fue una decisión, no un olvido:
integrarse con Hermes exige una interfaz de escritura que hoy no existe y una
autorización que no depende de la Facultad.

En cuanto a la alineación institucional, el Plan de Acción de la Sede Bogotá
2025-2027 menciona los semilleros de investigación en su Eje 1 dentro de una
enumeración de capacidades de la Sede, pero no les asigna una meta ni un
proyecto propio. El vínculo de Atlas con el plan es más preciso en otro lugar.
El Eje 5, «Administración al servicio de la vida académica», plantea
«modernizar sistemas informáticos y garantizar interoperabilidad» (p. 35) e
incluye la iniciativa «Simplificación y Automatización de Procesos» (p. 38);
Atlas toma un trámite que ocurría en correos personales y lo convierte en un
proceso con registro, plazo y autorización de datos, que es exactamente esa
descripción. El vínculo secundario está en el Eje 4, cuya estrategia busca
«fortalecer, fomentar, divulgar y apoyar procesos investigativos y de
extensión» (p. 30): la divulgación es la primera de las cuatro y es la que
Atlas atiende de forma directa.


---

## 4. Reflexión del equipo

### 4.3 La interdisciplinariedad

En lo que respecta a la interdisciplinariedad manejada durante el curso, concluimos que esta experiencia permitió trabajar de la mano con otras áreas y entender cómo es la dinámica de los grupos con distintos perfiles y habilidades. De parte de los de sistemas, ellos muestran un pensamiento sistémico muy grande, además de muchas habilidades técnicas que logran pasar de una idea conceptual hasta un prototipo funcional usando herramientas tecnológicas, siendo muy estrictos con los entregables y con la rigurosidad necesaria. Por el lado de los industriales, lo más interesante de ellos es la visión gerencial y orientada a proyectos con la cual están formados, pues tienen la capacidad de alinear todos los aspectos de una organización para que el prototipo verdaderamente aporte valor y se enfoque en los objetivos de la misma, logrando convertir la genialidad técnica en un producto que sea usado por quienes lo necesitan. A pesar de que son perfiles distintos, fue muy valioso para cada uno de nosotros el poder convivir y trabajar con otras personas, pues muchos estamos acostumbrados a ver únicamente a los mismos compañeros durante todas las materias, y tener la oportunidad de trabajar con alguien que piensa diferente a mí, no solo nos abre a nuevas perspectivas sino que también nos introduce a la situación de la vida real, donde no somos todos iguales y debemos saber tratar con aquellos que tienen diferencias significativas conmigo. Esperamos poder tener alguna otra oportunidad en el futuro de trabajar en más proyectos interdisciplinarios.
