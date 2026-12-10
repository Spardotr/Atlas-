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

Las fuentes de este capítulo son el informe del Hito 1 (proceso To-Be, sección 3.2; backlog, sección 4.4), el [informe del Hito 2](README-hito2.md) y el historial de commits, en el que cada cambio cita su historia (`HU-17: ...`).

### 1.1 Del BPMN To-Be al producto

El To-Be del Hito 1 definió seis momentos digitales. El Hito 2 diseñó una pantalla para cada uno, y el MVP conectó esas mismas pantallas a la API sin rediseñarlas: el prototipo y el producto comparten los componentes de React, y solo cambia la fuente de datos detrás de `useStore()`.

| Momento del To-Be (Hito 1) | Pantalla del prototipo (Hito 2) | En el producto final |
| --- | --- | --- |
| 1. Búsqueda en el catálogo | Explorar | Catálogo sin sesión, 20 fichas por página en orden alfabético y búsqueda que ignora mayúsculas y tildes. Las áreas temáticas van sobre el buscador, y semilleros y grupos están en pestañas separadas. |
| 2. Consulta de la convocatoria | Ficha del semillero | Estado, fecha de cierre y cupos. La convocatoria se cierra sola a las 23:59 (hora de Bogotá) del día de cierre. |
| 3. Aceptación del tratamiento de datos (Ley 1581) | Postulación, pasos 1 y 2 | Declaración de mayoría de edad y casilla de autorización sin marcar. Ambas se registran con fecha y versión del aviso antes de mostrar el formulario. |
| 4. Postulación directa | Postulación, paso 3, y comprobante | Número con formato `ATL-2026-0001`. La base de datos rechaza una segunda postulación activa a la misma convocatoria. |
| 5. Notificación automática | Correos simulados en el *Modo evaluación* | Correo real enviado con Resend desde la bandeja de salida (`outbox_email`), sin datos personales del estudiante. |
| 6. Respuesta del docente | Panel del director | Aceptar o rechazar, con registro en `audit_event`. El estudiante recibe el resultado por correo y lo ve en Atlas. |

La matriz de *golden threads* del Hito 1 (GT-05 y GT-06) advirtió que el To-Be no modelaba tres procesos: el del docente, la compuerta de edad y la gestión de los propios datos. El prototipo los diseñó como pantallas (*Verificar mi ficha*, *Editar ficha*, *Convocatoria* y *Mis datos*), y el producto los implementa con HU-29, HU-30, HU-32, HU-15 y HU-33 a HU-36.

### 1.2 Cambios frente al diseño inicial

#### Correcciones por la retroalimentación del docente

| Hito | Observación | Corrección | Evidencia |
| --- | --- | --- | --- |
| 1 | Los requerimientos no funcionales se apoyaban casi solo en la Ley 1581. | La matriz técnica (RNF-T01 a RNF-T09, basada en ISO/IEC 25010) se trató como requisito del producto. | Sección 1.4 |
| 2 | Depender menos de la IA. |Atendido en la [sección 4.2](#42-impacto-real-de-la-ia) | — |

#### Cambios por las pruebas con estudiantes (Hito 2)

La prueba RITE del Hito 2, con 10 estudiantes y 1 docente, dejó 8 hallazgos, de los cuales se aplicaron 7 ([Módulo III](docs/modulo-3-calidad.md#32-problema-detectado-vs-cambio-aplicado-en-el-prototipo)). Los tres que más cambiaron el producto:

| Hallazgo | Cambio | Historia |
| --- | --- | --- |
| La búsqueda por palabra clave no era clara como entrada principal (P02). | Las áreas temáticas van primero; la búsqueda queda debajo, con sugerencias mientras se escribe. | HU-02 |
| Una búsqueda sin coincidencias dejaba la pantalla vacía (P08). | Se sugieren hasta 4 semilleros relacionados y las áreas temáticas, y los filtros activos se muestran con un botón para quitar cada uno (P03). | HU-02 |
| El docente leyó «Reclamar ficha» como crear una ficha nueva (P05). | El botón dice «Verificar mi ficha» y la pantalla explica que la ficha se precargó desde Hermes. | HU-29 |

#### Cambios por las pruebas con directores y la Vicedecanatura (diciembre de 2026)

Sobre la versión conectada se probaron cuatro tareas con 3 directores de semillero y se entrevistó a la Vicedecanatura de Investigación y Extensión. Las grabaciones de las pruebas y las entrevistas están en [esta carpeta de Google Drive](https://drive.google.com/drive/folders/1zzHP633ZDwt_1zEWPy7KW0j9YW8DsSB1?usp=sharing).

| Tarea | P1 | P2 | P3 | Mediana | Piloto del Hito 2 (n = 1) |
| --- | --- | --- | --- | --- | --- |
| TD1 Verificar la ficha | 29 s | 34 s | 19 s | 29 s | 120 s, con ayuda |
| TD2 Editar la ficha | 59 s, con aclaración | 28 s | 17 s, no editó | 28 s | 40 s, con ayuda |
| TD3 Abrir la convocatoria | 58 s, dato errado | 46 s, instrucción repetida | 26 s | 46 s | 50 s, sin ayuda |
| TD4 Decidir una postulación | 28 s | 33 s | 26 s | 28 s | 30 s, sin ayuda |

Los tiempos van desde la instrucción hasta la confirmación del participante e incluyen al moderador hablando. La línea base del piloto es un solo director, así que la comparación indica una dirección y no tiene valor estadístico.

| Hallazgo | Cambio | Evidencia |
| --- | --- | --- |
| Los tres directores pensaron la convocatoria como una duración («dos semanas») y la convirtieron a fecha de memoria: uno puso 12 semanas y otro se desvió dos días. Fue la única tarea que no mejoró frente al piloto. | El director elige la duración (1 semana, 2 semanas, 1 mes u otra fecha) y el formulario dice cuándo cierra («se cierra en 14 días»). Una duración de más de 8 semanas pide confirmación. | HU-32, commit `5fa1fdc` |
| Tras aceptar, un director preguntó «¿a todos o solo?». | El diálogo de decisión explica que solo afecta a esa postulación, cuántas siguen pendientes, que aceptar no cierra la convocatoria y cuántos cupos quedan. | HU-19, commit `5fa1fdc` |
| El verde no comunicaba una categoría clara. | El verde solo significa «Convocatoria abierta»; el sello «Verificada» pasa a texto oscuro con su ícono. | Commit `5fa1fdc` |
| «Actualizar» no se entendió como «editar» (P1 y P3). | Se atribuyó al guion, que no decía qué cambiar, y no a la interfaz. La tarea se reescribe como una acción verificable («agrega "manejo de Python" a los requisitos»). | Guion de prueba |
| Un director dijo «verificar el catálogo» refiriéndose a su ficha. | Se registra como hallazgo menor, sin cambio. | — |
| La Vicedecanatura pidió que toda ficha tenga líneas de investigación. | La carga CSV las exige y el director no puede dejar su ficha sin líneas. | TH-01 y HU-30, commit `732040d` |
| La Vicedecanatura pidió mostrar la clasificación Minciencias de los grupos. | Los grupos muestran su categoría (A1, A, B, C, Reconocido o «No aplica»), cargada por CSV. El director no la edita. | TH-01, migración 010, commit `3cacb61` |
| La Vicedecanatura pidió un espacio para el trabajo de cada semillero. | El director publica en su ficha las ponencias y los trabajos de sus estudiantes, como enlaces. Los autores solo se publican si el director confirma que ellos lo autorizaron. | HU-30, migración 011, commit `58d5317` |

Los cambios de la convocatoria y del diálogo de decisión no se han vuelto a probar con directores.

#### Decisiones técnicas y de alcance

| Diseño inicial | Producto final | Motivo |
| --- | --- | --- |
| Next.js con Nginx (Módulo IV, primera versión) | React con Vite, servido por Caddy | Reutilizar el prototipo sin reescribirlo y no operar un servidor Node. |
| Alojamiento en el Proyecto TIC de la Facultad (Hito 1, sección 1.2.2) | Railway, con contenedores Docker | Decisión del equipo del 1 de diciembre de 2026. Los mismos contenedores pueden trasladarse a servidores de la Universidad (sección 2.6). |
| Correo por SMTP | Resend por HTTPS | Railway bloquea el SMTP saliente en sus planes de menor costo. |
| Una sola postulación por estudiante y convocatoria | Puede volver a postularse tras un retiro o un rechazo | Regla del Módulo IV, adoptada el 1 de diciembre de 2026. |
| HU-15 «sujeta a decisión» | HU-15 dentro del MVP | Decisión del equipo del 1 de diciembre de 2026 (riesgo legal R1 del Hito 1). |
| Solo semilleros, en 10 áreas | Semilleros y grupos de investigación, en 15 áreas | Los datos reales de la Facultad incluyen 60 grupos y 15 semilleros. Los grupos no abren convocatorias. |
| 22 historias Must, TH-01 y TH-02 | Además, 8 historias Should: HU-03, HU-10, HU-13, HU-14, HU-22, HU-23, HU-27 y TH-04 | Decisión del equipo del 3 de diciembre de 2026. Quedan fuera HU-11 (depende de SP-01), HU-31 (pide 6 meses sin cambios, que no se alcanzan a observar en un semestre) y TH-03 (falta aprobar el periodo de conservación). |
| Correos a cualquier destinatario | En Pruebas, solo a quienes entraron con su cuenta de Google | Los datos de demostración tienen direcciones @unal.edu.co ficticias que podrían pertenecer a personas reales. |
| 28 rutas en el mapa de API del Módulo IV | API documentada en [openapi.yaml](backend/app/api_docs/openapi.yaml) | No se construyeron el logo, el retiro de una postulación por el estudiante, la marca de leída, las sugerencias por servidor ni el comprobante por número. Se agregaron áreas, revisión de postulaciones, avisos de convocatoria y ponencias. |

#### Estado de los hallazgos abiertos del Hito 1

| Hallazgo del Hito 1 | Estado en el producto |
| --- | --- |
| GT-07: las fórmulas del cuadro de mando tenían numerador y denominador invertidos. | Corregido. El tablero calcula la variación como (actual − anterior) ÷ anterior × 100 y el indicador de 48 horas como postulaciones en plazo ÷ postulaciones medidas. Sin semestre anterior, la variación se muestra como 0 %. |
| GT-04: el SLA es de 48 horas, pero el aviso de postulación pendiente dice «X días». | Parcial. HU-27 mide el cumplimiento de las 48 horas, pero el recordatorio de HU-22 sale a los 5 días (`APPLICATION_REMINDER_DAYS`). La Vicedecanatura debe fijar ese plazo. |
| GT-03: la meta de reducir 3 pasos se contradecía con el To-Be y no tenía indicador. | Sin indicador. El tablero mide crecimiento, tiempo de respuesta, fichas verificadas y autorizaciones, pero no la cantidad de pasos. |
| GT-08: el OST incluía «Reemplazo total del sistema», contrario al alcance. | Resuelto en el producto: Atlas no reemplaza ni modifica Hermes, y el registro en Hermes lo hace el director. |

El registro completo de cambios, con fecha, motivo, commit y evidencia, está en el [CHANGELOG](CHANGELOG.md).

### 1.3 Trazabilidad final

Cada fila va del requerimiento del backlog del Hito 1 a la pantalla, la ruta de la API y las tablas que usa. La última columna indica el archivo de `backend/tests/` donde están sus pruebas, nombradas con el ID de la historia. Todas las rutas van bajo `/api/v1`.

| Requerimiento | To-Be o RNF | Pantalla (ruta) | Endpoint | Tablas | Pruebas |
| --- | --- | --- | --- | --- | --- |
| HU-01 Explorar sin sesión | Explorar los resultados; RNF-T01 | Explorar (`/`) | `GET /seedbeds` | `seedbed`, `open_call` | `test_catalog` |
| HU-02 Buscar por palabra clave | Hallar coincidencias; RNF-T01 | Explorar (`/`) | `GET /seedbeds?q=` | `seedbed`, `research_line` | `test_catalog` |
| HU-03 Búsqueda sin resultados (Should) | ¿Hay coincidencias? = No | Explorar (`/`) | `GET /areas`, `GET /seedbeds?area=` | `seedbed` | `test_catalog` |
| HU-04 Ficha completa | Leer y analizar la información; RNF-L10 | Ficha (`/semilleros/:id`) | `GET /seedbeds/{id}` | `seedbed`, `research_line`, `open_call` | `test_catalog` |
| HU-08 Ingresar con @unal.edu.co | Autenticar con cuenta institucional; RNF-S01 | Ingresar (`/ingresar`) | `GET /auth/login`, `GET /auth/callback`, `POST /auth/logout` | `app_user` | `test_identity` |
| HU-09 Reconocer al director | Proceso del docente; RNF-S02 | Panel del director (`/director`) | `GET /me` | `app_user`, `seedbed` | `test_identity` |
| HU-10 Ingreso fallido (Should) | Enviar mensaje de error | Ingresar y Ayuda (`/ayuda`) | `GET /auth/callback` | — | `test_identity` |
| HU-12 Convocatoria abierta | Evaluar si hay convocatorias abiertas | Ficha (`/semilleros/:id`) | `GET /seedbeds/{id}` | `open_call` | `test_calls` |
| HU-13 Pedir aviso de apertura (Should) | Solicitar permiso para notificar; RNF-L04 | Ficha (`/semilleros/:id`) | `PUT` y `DELETE /me/call-alerts/{seedbed_id}`, `GET /me/call-alerts` | `call_alert`, `consent` | `test_call_alerts` |
| HU-14 Correo al abrir (Should) | Notificación de apertura | Correo | `POST /seedbeds/{id}/calls` (encola el aviso) | `call_alert`, `outbox_email` | `test_call_alerts` |
| HU-15 Mayoría de edad | Compuerta de edad; RNF-L06 | Postular, paso 1 (`/postular/:id`) | `POST /me/adult-declaration` | `app_user` | `test_identity` |
| HU-16 Autorización de datos | ¿Autoriza el tratamiento?; RNF-L01 | Postular, paso 2 (`/postular/:id`) | `POST /me/consents` | `consent` | `test_privacy` |
| TH-02 Registro de autorizaciones | Registrar autorización; RNF-L02 | Mis datos (`/mi-cuenta`) | `POST /me/consents`, `POST /me/consents/{id}/revocation`, `GET /me/data` | `consent`, `audit_event` | `test_privacy` |
| HU-17 Enviar la postulación | Diligenciar campos; RNF-L05 | Postular, paso 3, y Confirmación (`/postulacion/:numero`) | `POST /calls/{id}/applications` | `application`, `consent`, `outbox_email` | `test_applications` |
| HU-18 Notificar al director | Notificación al docente director; RNF-S02 | Correo | Worker de notificaciones | `outbox_email` | `test_applications`, `test_worker` |
| HU-19 Aceptar o rechazar | Revisar postulación; RNF-E02 | Postulaciones (`/director/postulaciones`) y su detalle | `GET /seedbeds/{id}/applications`, `GET /applications/{id}`, `POST /applications/{id}/decision` | `application`, `audit_event`, `outbox_email` | `test_applications` |
| HU-21 Recibir el resultado | Notificación enviada; RNF-E03 | Mis datos (`/mi-cuenta`) y correo | `GET /me/applications` | `application`, `outbox_email` | `test_applications` |
| HU-22 Aviso de pendiente (Should) | Avisar estado pendiente | Correo | Worker (cada hora) | `application`, `outbox_email` | `test_reminders` |
| HU-23 Estado de mis postulaciones (Should) | Leer el estado de la postulación | Mis datos (`/mi-cuenta`) | `GET /me/applications`, `POST /applications/{id}/review` | `application` | `test_applications` |
| TH-04 Registro de accesos (Should) | Revisar postulación; RNF-S04 | Detalle de la postulación | `GET /applications/{id}` | `audit_event` | `test_applications` |
| HU-24 Crecimiento de postulaciones | BSC: crecimiento de solicitudes | Tablero (`/vicedecanatura/tablero`) | `GET /metrics` | Vista `analytics.application_fact` | `test_metrics` |
| HU-25 Fichas verificadas | BSC: autenticación docente; KRI 3 | Tablero (`/vicedecanatura/tablero`) | `GET /metrics` | Vista `analytics.seedbed_record` | `test_metrics` |
| HU-26 Postulaciones con autorización | BSC: privacidad | Tablero (`/vicedecanatura/tablero`) | `GET /metrics` | Vista `analytics.application_fact` | `test_metrics` |
| HU-27 Respuesta en 48 horas (Should) | BSC: SLA; KRI 1 | Tablero (`/vicedecanatura/tablero`) | `GET /metrics` | Vista `analytics.application_response_time` | `test_metrics` |
| HU-29 Verificar la ficha | Proceso del docente; RNF-L10 | Verificar mi ficha (`/director/ficha`) | `POST /seedbeds/{id}/verification` | `seedbed`, `audit_event` | `test_catalog` |
| HU-30 Editar la ficha | Proceso del docente; RL-09 | Editar ficha (`/director/ficha`) | `PATCH /seedbeds/{id}` | `seedbed`, `research_line`, `change_log` | `test_catalog` |
| HU-32 Abrir y cerrar convocatorias | Proceso del docente | Convocatoria (`/director/convocatoria`) | `POST /seedbeds/{id}/calls`, `PATCH /calls/{id}` | `open_call` | `test_calls` |
| HU-33 Consultar mis datos | Gestión de los propios datos; RNF-L07 | Mis datos (`/mi-cuenta`) | `GET /me/data` | `app_user`, `application`, `consent` | `test_privacy` |
| HU-34 Corregir mis datos | Gestión de los propios datos; RNF-L07 | Mis datos (`/mi-cuenta`) | `PATCH /me/data` | `app_user` | `test_privacy` |
| HU-35 Eliminar el perfil | Gestión de los propios datos; RNF-L07 | Mis datos (`/mi-cuenta`) | `DELETE /me` | `app_user`, `application`, `consent`, `audit_event` | `test_privacy` |
| HU-36 Revocar una autorización | Gestión de los propios datos; RNF-L04 | Mis datos (`/mi-cuenta`) | `POST /me/consents/{id}/revocation` | `consent`, `application`, `call_alert` | `test_privacy`, `test_call_alerts` |
| TH-01 Carga inicial de fichas | Modelo de propiedad del dato (Hito 1, sección 1.2.3.4) | Swagger (`/api/v1/docs`), cuenta de Vicedecanatura | `POST /admin/seedbeds/import` | `seedbed`, `research_line` | `test_imports` |
| Categoría Minciencias (extensión) | Pedido de la Vicedecanatura | Explorar y Ficha | `GET /seedbeds`, `GET /seedbeds/{id}` | `seedbed.minciencias_category` | `test_catalog`, `test_imports` |
| Ponencias y trabajos (extensión) | Pedido de la Vicedecanatura | Ficha y Editar ficha | `POST /seedbeds/{id}/products`, `PATCH` y `DELETE /products/{id}` | `product` | `test_products` |

SP-01 (validar con la DNED la autenticación) no tiene código: es una gestión del equipo. El ingreso con Google funciona en Pruebas, y la confirmación escrita de la DNED sigue pendiente.

### 1.4 Estado de los requerimientos no funcionales técnicos

| RNF del Hito 1 | Meta | Estado | Evidencia o pendiente |
| --- | --- | --- | --- |
| RNF-T01 Tiempo de respuesta | ≤ 600 ms en el P95 para catálogo y búsqueda | Cumple en local y en Pruebas | En local, `test_hu01_hu02_answer_within_600_ms_at_p95`, contra PostgreSQL real. En Pruebas (10 de diciembre de 2026), 60 consultas seguidas por ruta desde Bogotá a `/seedbeds`, `/seedbeds?q=robotica` y `/seedbeds?page=2`: P95 de 245 a 358 ms con la red incluida. Es un solo cliente; la carga la cubre RNF-T02 |
| RNF-T02 Concurrencia | 100 usuarios simultáneos con respuesta ≤ 1,2 s | Sin medir | Falta una prueba de carga en Pruebas |
| RNF-T03 Consumo de recursos | CPU y memoria ≤ 70 % | Sin medir | Railway muestra las métricas, pero nadie las ha revisado contra la meta |
| RNF-T04 Disponibilidad | 99,5 % | En medición | Monitor externo de UptimeRobot sobre `https://atlasunal.co` desde el 10 de diciembre de 2026, cada 5 minutos: 100 % y 0 incidentes hasta ahora, con 137 ms de respuesta promedio. Hacen falta al menos 30 días para concluir, y conviene un segundo monitor sobre `/api/v1/health`, que también revisa la base |
| RNF-T05 Respaldos | Diarios, con RPO de 24 h y RTO menor a 2 h | Sin documentar | Falta definir y probar la restauración de la base |
| RNF-T06 Cobertura de pruebas | ≥ 75 % | Sin medir | 334 pruebas de backend con el ID de su historia, pero la cobertura no se calcula |
| RNF-T07 Análisis estático | 0 vulnerabilidades altas o críticas en CI | No cumple | GitHub Actions ejecuta las pruebas, pero no un análisis estático |
| RNF-T08 Modularidad | Agregar historias sin refactorizar más del 10 % | Cumple | Las 8 historias Should y las dos extensiones entraron sin reorganizar módulos; `test_architecture.py` verifica las fronteras |
| RNF-T09 Documentación de la API | 100 % de las rutas en OpenAPI | Cumple | `test_api_docs.py` falla si una ruta no está documentada |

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

HU-31, TH-03 y las historias Could quedaron fuera del alcance por decisión del equipo. Los pendientes de operación están en la sección 2.5.

**Referencias.** Las reglas de implementación (alcance, criterios de aceptación y esquema) están en [CLAUDE.md](CLAUDE.md), y el contrato de la API, en [openapi.yaml](backend/app/api_docs/openapi.yaml).

### 2.3 Plan de actualización

**Cambio en la ley o en la política de datos.** La Ley 1581 de 2012, el Decreto 1074 de 2015 y la Resolución 207 de 2021 se aplican en el aviso de privacidad, en la autorización y en *Mis datos*. Si cambian:

1. Protección de Datos Personales de la Universidad define el alcance del cambio y valida el nuevo aviso (RL-13).
2. Se actualizan el texto y la versión del aviso: `NOTICE_VERSION` en `backend/app/modules/privacy/service.py` y `VERSION_AVISO` en `frontend/src/types.ts`. Las autorizaciones nuevas quedan con la nueva versión y las anteriores conservan la suya, porque `consent` no se edita ni se borra.
3. Si la norma obliga a volver a autorizar, la autorización vigente debe exigir también la versión actual del aviso. Hoy no la exige (sección 2.5).
4. Si cambian los datos que se pueden pedir, el esquema se modifica con una migración nueva y el formulario de postulación se ajusta en el mismo pull request.
5. El cambio se prueba en Pruebas y en UAT antes de llegar a los usuarios.

Si la Resolución 670 de 2020 cambia el trámite de vinculación, el cambio entra al backlog como una historia nueva. La integración con Hermes está en el roadmap (sección 3.4).

**Ajuste funcional.**

1. La Vicedecanatura, como Product Owner, prioriza la historia y sus criterios de aceptación en el backlog.
2. El cambio se trabaja en una rama, con commits que citan la historia.
3. Cada criterio tiene una prueba con el ID de la historia, y los permisos se prueban con un estudiante y con un director de otro semillero.
4. Un cambio de esquema va en una migración nueva. Una ruta nueva o modificada se documenta en `openapi.yaml`; `test_api_docs.py` falla si falta.
5. El pull request ejecuta las pruebas en GitHub Actions y, al fusionarse en `main`, se despliega en Pruebas.
6. Si cambia una pantalla, se prueba con usuarios antes de UAT, como se hizo con la convocatoria (sección 1.2).

**Dependencias.** Las versiones están fijas en `backend/requirements.txt` y `frontend/package-lock.json`, y Swagger UI se carga con una versión fija verificada con SRI. Se actualizan con un pull request, para que las pruebas las validen antes del despliegue.

### 2.4 Seguridad y protección de datos

Los controles se relacionan con el Anexo A de ISO/IEC 27001:2022 y con las restricciones legales del Hito 1 (RL-01 a RL-13).

| Control | Referencia | Implementación | Estado |
| --- | --- | --- | --- |
| Acceso solo con cuenta institucional | A.8.5; RL-01; RNF-S01 | Google OpenID Connect. El servidor verifica la firma del token, `email_verified` y que `hd` sea `unal.edu.co`. Atlas no guarda contraseñas. | Cumple |
| Control de acceso por rol y propiedad | A.5.15, A.8.3; RL-08; RNF-S02 | Cada ruta verifica el rol y la propiedad en la capa de servicio. Las pruebas usan un estudiante y un director de otro semillero. | Cumple |
| Sesión | A.8.5 | Cookie `HttpOnly`, `Secure` y `SameSite=Lax`, firmada con `SECRET_KEY`. | Cumple |
| Cifrado en tránsito | A.8.24; RNF-S03 | HTTPS en atlasunal.co. El servidor acepta TLS 1.2 y rechaza TLS 1.1. | Cumple |
| Cifrado en reposo | A.8.24; RNF-S03 | Depende del proveedor y no está confirmado por escrito. | Pendiente |
| Autorización previa y registrada | RL-02, RL-03; RNF-L01, RNF-L02 | Una postulación solo se crea con una autorización vigente, en la misma transacción. Cada autorización guarda usuario, fecha, versión del aviso y finalidad; revocarla no la borra. | Cumple |
| Minimización y datos sensibles | A.5.34; RL-06, RL-09; RNF-L05 | El formulario no tiene campos sensibles y el mensaje libre tiene 500 caracteres con advertencia. Teléfonos y autores solo se publican con la confirmación del director. | Cumple |
| Derechos del titular | RL-07; RNF-L07 | Consultar, corregir, eliminar y revocar desde *Mis datos*. | Cumple |
| Registro de eventos | A.8.15; RNF-S04 | `audit_event` y `change_log` solo admiten inserciones (triggers). Los logs no contienen nombres ni correos. | Cumple, salvo el rol de base de datos (sección 2.5) |
| Secretos | A.5.17, A.8.9 | Solo en variables de Railway o en el `.env` local. `RESEND_API_KEY` es una variable sellada del worker. | Cumple |
| Gestión de cambios | A.8.32 | Pull request, pruebas en CI y migraciones con checksum. | Cumple |
| Copias de seguridad | A.8.13; RNF-T05 | No hay política de respaldos ni prueba de restauración. | Pendiente |
| Proveedores | A.5.19, A.5.23; RL-11; RNF-L09 | Railway, Google y Resend. Falta el respaldo institucional de la transmisión de datos a Google (SP-01) y el registro de terceros. | Pendiente |
| Incidentes | A.5.24, A.5.26; RL-12; RNF-S05 | Falta el procedimiento acordado con el Proyecto TIC, con aviso al Oficial de Protección de Datos. | Pendiente |
| Conservación | RL-10; RNF-L08 | Un perfil eliminado se anonimiza de inmediato. Falta aprobar el periodo de conservación de las cuentas inactivas (TH-03). | Pendiente |
| Validación del aviso | RL-13 | Protección de Datos debe validar el aviso antes de cargar datos reales en UAT. | Pendiente |

### 2.5 Deuda técnica

| Deuda | Riesgo | Acción |
| --- | --- | --- |
| Respaldos sin política ni prueba de restauración (RNF-T05) | Pérdida de postulaciones y autorizaciones | Programar respaldos diarios y probar una restauración antes de UAT |
| La autorización vigente no exige la versión actual del aviso | Si la norma obliga a volver a autorizar, las postulaciones seguirían amparadas por el aviso anterior | Exigir la versión actual al crear la postulación, con su prueba |
| RNF-T02, RNF-T03, RNF-T04 y RNF-T06 sin medir | No se sabe si el sistema cumple las metas del Hito 1 | Prueba de carga con 100 usuarios, monitor externo de `/api/v1/health` y cobertura en CI |
| Sin análisis estático en CI (RNF-T07) | Vulnerabilidades sin detectar en el código o en las dependencias | Agregar un análisis de código y de dependencias al workflow |
| El rol de base de datos de la aplicación puede desactivar el trigger de `audit_event` | El registro de auditoría podría alterarse | Usar un rol sin ese permiso antes de UAT |
| Sin cabeceras HSTS ni Content-Security-Policy | Menor protección del navegador ante inyección de scripts o degradación a HTTP | Agregarlas en el `Caddyfile` |
| Dos fuentes de datos en el frontend (simulada y API) | Cada cambio de pantalla debe funcionar en ambos modos | Retirar el modo simulado cuando el prototipo de Vercel deje de ser necesario |
| Una instancia por servicio | Una caída del backend deja el sistema sin servicio | Réplicas del backend (sección 2.6) |
| Indicadores calculados en cada consulta | Consultas lentas si el volumen crece | Vistas materializadas o bodega de datos (sección 2.6) |
| Formato provisional del CSV de carga | La carga real puede exigir ajustes | Ajustarlo con el archivo de la Vicedecanatura |
| Cambios de la convocatoria y de la decisión sin volver a probar | No se sabe si resuelven los hallazgos de los directores | Repetir TD3 y TD4 con directores |
| Pendientes de operación | — | Verificar en Pruebas los correos de HU-18 y HU-21, sacar la aplicación de Google del modo de prueba, crear UAT y definir el correo de la Vicedecanatura, el contacto de `/ayuda` y el plazo de HU-22 (hoy 5 días, frente al SLA de 48 horas) |

Los pendientes normativos (cifrado en reposo, proveedores, incidentes, conservación y validación del aviso) están en la sección 2.4.

### 2.6 Escalabilidad

El business case estima entre 75 y 250 postulaciones al año sobre 75 fichas, un volumen que una sola instancia atiende. Si crece, el sistema escala por etapas, sin reescribirlo.

**En la nube (Railway).**

1. Aumentar `WEB_CONCURRENCY`, `GUNICORN_THREADS` y el tamaño de la máquina.
2. Replicar el backend. La API no guarda estado: la sesión viaja en una cookie firmada.
3. Ejecutar varios workers. Cada uno toma los correos con `FOR UPDATE SKIP LOCKED`, así que ninguno se envía dos veces.
4. Pasar los indicadores a vistas materializadas o a una bodega con el modelo estrella del [Módulo IV](docs/modulo-4-persistencia.md#411-capa-analítica).
5. Para otras facultades o sedes, agregar la facultad a la ficha con una migración y cargar un CSV por facultad.

**En servidores de la Universidad.** El Hito 1 asignó la custodia técnica al Proyecto TIC de la Facultad. Para trasladar el sistema:

- Se usan las mismas imágenes Docker de `frontend` y `backend`. El worker es la imagen del backend con otro comando de inicio.
- Se necesita PostgreSQL 16 con la extensión `unaccent`, y TLS en el dominio, con el mismo Caddy o con el proxy de la Universidad.
- Los datos se trasladan con `pg_dump` y `pg_restore`.
- El correo puede seguir con Resend, o pasar a un servidor SMTP institucional con `EMAIL_BACKEND=smtp`.
- Hay que registrar en Google la nueva URL de retorno antes de cambiar `PUBLIC_BASE_URL`.
- El script de despliegue de GitHub Actions (`.github/scripts/railway-deploy.sh`) es propio de Railway y debe reemplazarse.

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

#### 3.1.2 Evolución del Sistema: Cambios entre el Hito 2 (Prototipo) y la Versión Final

Entre el prototipo validado en el Hito 2 y la versión desplegada, el sistema evolucionó de una maqueta conceptual a una plataforma completa, incorporando ajustes arquitectónicos y funcionales derivados de la validación con usuarios:

* **Despliegue en entorno productivo y dominio institucional:** Se migró de entornos locales de prueba hacia una infraestructura en la nube sobre **Railway Pro** con servidor web **Caddy**, base de datos **PostgreSQL** persistente y el dominio propio, con cifrado HTTPS.
* **Autenticación institucional segura:** Se integró **Google OAuth** restringido al dominio institucional, eliminando registros externos no autorizados y asegurando la identidad tanto de estudiantes postulantes como de docentes directores.
* **Motor de notificaciones transaccionales:** Se incorporó **Resend** para automatizar el envío de alertas por correo electrónico ante cada nueva postulación (al director), su resultado (al estudiante), una postulación pendiente y la apertura de una convocatoria, resolviendo el vacío de retroalimentación identificado en el proceso *As-Is*.
* **Ciclo completo de gestión de convocatorias y postulaciones:** Se consolidó el flujo *To-Be* de extremo a extremo, permitiendo a los directores configurar cupos, fechas de cierre automático y requisitos específicos, y gestionar cada candidatura desde un panel unificado.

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

La primera fue no construir el recomendador por intereses (F1.3, HU-05 a
HU-07). El Hito 1 lo dejó como Could, fuera del MVP, para construirlo solo si
el piloto mostraba que los estudiantes no encontraban semilleros afines. En la
prueba, los diez estudiantes completaron las cuatro tareas sin ayuda, así que
el recomendador sigue fuera y el catálogo mantiene el orden neutral que pide
RNF-E01.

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
y el que más tiempo ahorró: en el piloto, verificar la ficha tomó 120 segundos
con ayuda, y en la prueba con directores de diciembre la mediana fue de 29
segundos.

En esa prueba con directores, la forma de abrir una convocatoria pasó de una
fecha a una duración, y la Vicedecanatura pidió líneas de investigación,
categoría Minciencias y un espacio para ponencias (sección 1.2).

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

### 4.1 fricción entre el diseño y la implementacion

Tuvimos muchos cambios sobre la marcha por una serie de situaciones, al principio habiamos acordado de hacerlo con Next.js con Nginx pero terminamos usando react para reutilizar el prototipo que nos dio V0 sin reescribirlo. Tambien habiamos dicho que el correo iba a ser por SMTP, gracias a que el Railway lo bloquea en sus planes economicos tuvimos que integrar el resend en HTTPS. 

Tambien habian cosas que tuvimos que cambiar porque no teniamos el conocimiento al inicio, separamos los semilleros de los grupos de investigacion ya que los grupos no abren convocatorias, tuvimos que sumar mas areas y al final agregar la categoria que tenian los grupos segun Minciencias, todo eso no lo teniamos presupuestado.

Las pruebas con los usuarios fueron muy utiles pero por eso mismo nos hizo replantearnos muchas cosas como que en la duracion para una convocatoria teniamos nosotros diseñado poner una fecha, cunado ellos piensan en duracion como "2 semanas" o "1 semana", la vicedecanatura pidio cosas que no estaban en el backlog como la categoria que anteriormente mencione de Minciencias y el espacio para ponencias. En conclusion hubo cosas que en la practica con usuarios reales fueron muy distintas a lo diseñado, y hubo cosas que al principio del semestre no sabiamos y conforme fuimos investigando y aprendiendo las fuimos implementando.

### 4.2 Impacto real de la IA

Este proyecto nos dejó muchos aprendizajes con respecto al uso de la IA. En cuanto a la planeación, aprendimos que la IA ayuda con tareas técnicas, pero, como no tiene todo el contexto, nosotros fuimos los que tomamos las decisiones sobre quién se encarga de qué, qué tiempos establecemos y cómo nos comunicamos.

Sí generó retrabajo: lo que entregaba cada persona tenía que revisarlo ella misma antes de subirlo al repositorio; después lo revisaba el QA cuando ya estaba en el repositorio, y también el PM. Como la IA se extiende en contenido (lo cual no es necesariamente malo), sí gastamos tiempo revisando y corrigiendo lo que nos daba. Aun así, **el tiempo que nos ahorró es mayor que el que gastamos revisando**, aunque no es que la IA nos quitara el trabajo. El profesor más que nadie sabe lo que nos pasó en el Hito 1 con la ley de protección de datos, en donde la IA se obsesionó y no revisamos correctamente qué había pasado.

En sí, la IA ayuda mucho, pero genera otro tipo de trabajo, que no es escribir sino revisar la base, que es el output que nos da la IA, y sobre ella cambiar y corregir lo que puede estar mal.

### 4.3 La interdisciplinariedad

En lo que respecta a la interdisciplinariedad manejada durante el curso, concluimos que esta experiencia permitió trabajar de la mano con otras áreas y entender cómo es la dinámica de los grupos con distintos perfiles y habilidades. De parte de los de sistemas, ellos muestran un pensamiento sistémico muy grande, además de muchas habilidades técnicas que logran pasar de una idea conceptual hasta un prototipo funcional usando herramientas tecnológicas, siendo muy estrictos con los entregables y con la rigurosidad necesaria. Por el lado de los industriales, lo más interesante de ellos es la visión gerencial y orientada a proyectos con la cual están formados, pues tienen la capacidad de alinear todos los aspectos de una organización para que el prototipo verdaderamente aporte valor y se enfoque en los objetivos de la misma, logrando convertir la genialidad técnica en un producto que sea usado por quienes lo necesitan. A pesar de que son perfiles distintos, fue muy valioso para cada uno de nosotros el poder convivir y trabajar con otras personas, pues muchos estamos acostumbrados a ver únicamente a los mismos compañeros durante todas las materias, y tener la oportunidad de trabajar con alguien que piensa diferente a mí, no solo nos abre a nuevas perspectivas sino que también nos introduce a la situación de la vida real, donde no somos todos iguales y debemos saber tratar con aquellos que tienen diferencias significativas conmigo. Esperamos poder tener alguna otra oportunidad en el futuro de trabajar en más proyectos interdisciplinarios.
