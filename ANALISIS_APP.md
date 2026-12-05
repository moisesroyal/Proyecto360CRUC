# Secretaría Virtual Académica — análisis completo de la aplicación

> Documento de contexto técnico y funcional generado a partir del código del repositorio.
> Objetivo: explicar qué es la aplicación, qué hace, cómo está organizada y cuáles son sus límites, para que otra persona o IA pueda entenderla sin revisar todo el código.

---

## 1. Qué es

Aplicación web de gestión académica universitaria para el contexto de **CRUC Coclé / Universidad Distribuida 360°**, en Panamá. Aunque vive dentro de una carpeta llamada `Django`, **no usa Django**: es una arquitectura separada con:

- **Backend:** FastAPI + SQLAlchemy + PostgreSQL.
- **Frontend:** NiceGUI, que consume la API por HTTP.
- **Base de datos:** PostgreSQL 16.
- **Infraestructura:** Docker Compose con frontend, backend, PostgreSQL y Nginx como balanceador.

La app permite administrar estudiantes, profesores, carreras, materias, grupos, matrículas, calificaciones, pagos, recibos PDF, auditoría y una capa académica que **simula** conceptos de bases de datos distribuidas: nodos, replicación, fragmentación, transacciones 2PC y concurrencia.

No es un sistema real de producción: es un proyecto académico/demostrativo. La parte distribuida está modelada lógicamente sobre **una sola base PostgreSQL**, no sobre varios servidores reales.

---

## 2. Arquitectura general

```text
Navegador
   ↓
Frontend NiceGUI :8080
   ↓ HTTP
Nginx :8000
   ↓ balanceo
Backend FastAPI :8000
   ↓ SQLAlchemy
PostgreSQL :5432
```

Componentes principales:

- `frontend/secretaria_ui`: interfaz web, login, layouts, navegación y páginas.
- `backend/secretaria_api`: API REST, modelos, reglas de negocio, servicios, seed y auditoría.
- `backend/alembic`: migraciones de base de datos.
- `docker-compose.yml`: PostgreSQL, backend, Nginx y frontend.
- `nginx.conf`: reverse proxy con reintentos y soporte para escalar el backend.
- `README.md`, `COMO_EJECUTAR.txt`, `.env.example`: documentación y configuración.

El backend se monta bajo el prefijo `/api`. El frontend abre en `http://localhost:8080`, la API directa en `http://localhost:8000` y Swagger en `http://localhost:8000/docs`.

---

## 3. Roles del sistema

Existen 6 roles:

| Rol | Uso |
|---|---|
| `admin` | Administrador general |
| `admin_facultad` | Administrador de facultad |
| `coordinador` | Coordinador de carrera |
| `secretaria` | Secretaría académica |
| `profesor` | Docente con carga académica |
| `estudiante` | Estudiante matriculado |

Agrupaciones internas:

- **Administrativos:** `admin`, `admin_facultad`, `coordinador`, `secretaria`.
- **Superadmin:** solo `admin`.
- **Staff:** administrativos + `profesor`.
- **Estudiante:** acceso limitado a sus propios datos.

Los permisos se modelan con una matriz de 10 módulos × 4 acciones:

- Módulos: `usuarios`, `estructura`, `planes`, `periodos`, `carga`, `matricula`, `calificaciones`, `pagos`, `auditoria`, `infraestructura`.
- Acciones: `C` crear, `L` leer, `A` actualizar, `B` borrar.
- Total: 40 permisos.

---

## 4. Funcionalidades principales

### 4.1 Autenticación

- Login mediante correo, cédula o nombre.
- Contraseñas con **PBKDF2-HMAC-SHA256**, 260.000 iteraciones.
- Tokens Bearer firmados con `itsdangerous`, no JWT.
- Duración por defecto: 480 minutos.
- Registro público de estudiantes.
- Recuperación de contraseña con código temporal de 15 minutos.
- El token de recuperación incluye una huella del hash actual: si la contraseña cambia, el código anterior deja de servir.
- En modo demostración, `forgot-password` devuelve el token directamente porque no hay envío real de correos.
- La sesión del frontend se guarda en `app.storage.tab`, por lo que **cada pestaña puede tener un usuario distinto**.

### 4.2 Dashboard

- **Dashboard administrativo:** estudiantes, profesores, carreras, materias, grupos, matrículas, pagos pendientes, nodos online, latencia promedio, matrículas recientes y distribución por carrera.
- **Dashboard del estudiante:** datos del expediente, carrera, plan, período, matrícula, créditos, asignaturas, horarios, calificaciones y pagos.

### 4.3 Estructura académica

Maneja:

- Sedes.
- Facultades.
- Escuelas.
- Carreras.
- Planes de estudio.
- Materias.
- Prerrequisitos.
- Períodos académicos.
- Aulas.
- Grupos.
- Horarios.

El catálogo base incluye 10 sedes/provincias, 6 carreras, 39 materias, 4 períodos, 14 aulas y oferta académica para `2026-II`.

Carreras del catálogo:

- Ingeniería Informática (`IS`).
- Administración de Empresas (`ADM`).
- Contaduría Pública (`CON`).
- Enfermería (`ENF`).
- Educación Primaria (`EDU`).
- Derecho (`DER`).

### 4.4 Matrícula

El estudiante selecciona una carrera y luego asignaturas ofertadas. El backend valida:

- Período con matrícula abierta.
- Estudiante activo.
- Grupo abierto y del mismo período.
- Cupos disponibles.
- Prerrequisitos aprobados con nota `>= 71`.
- Choques de horario por día y solapamiento de horas.
- Límite máximo de créditos del período.
- Que no se repita una materia ya inscrita.
- Que la matrícula confirmada no pueda modificarse.

La matrícula se crea en estado `pendiente`. Para confirmarla:

- El estudiante puede pagar y se confirma automáticamente al registrar el pago como `pagado`.
- Secretaría puede confirmarla manualmente.

La creación usa bloqueos `SELECT ... FOR UPDATE` sobre el estudiante y los grupos para evitar sobreventa y condiciones de carrera. Cada operación genera auditoría y evento de log.

### 4.5 Calificaciones

- El staff/profesor registra evaluaciones con nota y ponderación.
- La nota final del detalle se calcula como promedio ponderado.
- El índice académico se recalcula ponderando por créditos y escala sobre 3.00.
- Un profesor solo puede calificar grupos que tenga asignados.
- Solo `admin` y `secretaria` pueden eliminar calificaciones.
- Cada cambio genera auditoría.

### 4.6 Pagos

- Estados: `pendiente`, `pagado`, `anulado`.
- Arancel por defecto: `B/. 150.00`, configurable con `MATRICULA_FEE`.
- Se valida que el monto coincida con la tarifa esperada.
- Al registrar un pago como pagado, la matrícula pasa a `confirmada`.
- Administración puede cambiar el estado de un pago.
- Un estudiante solo puede pagar sus propias matrículas.

### 4.7 Recibos PDF

- Generados con ReportLab.
- Formato de número: `REC-2026-00056`.
- Incluyen datos del estudiante, carrera, plan, sede, período, asignaturas, horarios, docentes, créditos, pagos, arancel, abonos, saldo y estado.
- Disponibles como datos JSON o PDF descargable.
- Puede verlos/descargarlos el estudiante dueño o el staff.
- El PDF indica que es un documento de simulación y no fiscal.

### 4.8 Usuarios y permisos

- Listado y creación de usuarios.
- Activación/desactivación de cuentas.
- Listado de estudiantes y profesores.
- Matriz de permisos por rol.
- Al crear un estudiante se crea automáticamente su expediente.
- Al crear un profesor se crea automáticamente su registro docente.
- No se puede desactivar la propia cuenta.
- Solo el administrador general puede crear otros administradores.

### 4.9 Auditoría y logs

- Cada acción relevante crea un registro en `auditoria`.
- Los eventos operativos se guardan en `evento_log`.
- El panel administrativo muestra auditoría y logs de recuperación.
- Se registra IP, usuario, acción, entidad, detalle y fecha.

### 4.10 Infraestructura distribuida simulada

Módulo académico para demostrar conceptos de sistemas distribuidos:

- Nodos regionales con estado online/offline, latencia y porcentaje de replicación.
- Activación/desactivación de nodos.
- Enlaces de replicación simulados.
- Transacciones 2PC simuladas: `PREPARE`, `COMMIT`, `ROLLBACK`.
- Historial de transacciones.
- Consultas SQL de solo lectura, limitadas a `SELECT`/`WITH`, sin múltiples sentencias y con hasta 100 filas.
- Diccionario de datos generado desde SQLAlchemy.
- Fragmentación horizontal simulada por sede.
- Simulación de concurrencia y bloqueos.
- Mensajes explícitos indicando que **no hay replicación física real**.

### 4.11 Prueba de carga

- Endpoint administrativo: `POST /api/load-test/students`.
- Cantidad configurable entre 1 y 200; por defecto 100.
- Crea estudiantes ficticios de las 10 provincias.
- Los distribuye por carreras activas.
- Los matricula en grupos con cupo y sin prerrequisitos pendientes.
- Reutiliza estudiantes si ya existen y evita duplicar matrículas.
- Devuelve métricas: solicitados, creados, matriculados, omitidos, errores, provincias, período, duración y muestra.
- Se puede desactivar con `LOAD_TEST_ENABLED=false`.
- Los estudiantes generados usan contraseña `password123`.
- En la base local actual hay alrededor de 100 estudiantes ficticios de prueba.

---

## 5. Modelo de datos

La base maneja 29 tablas, agrupadas así:

### Personas y seguridad

- `rol`
- `permiso`
- `rol_permiso`
- `usuario`
- `estudiante`
- `profesor`
- `titulo_academico`
- `documento`

### Estructura académica

- `sede`
- `facultad`
- `escuela`
- `carrera`
- `plan_estudio`
- `materia`
- `plan_materia`
- `prerrequisito`
- `periodo_academico`
- `aula`
- `grupo`
- `horario`

### Matrícula y evaluación

- `matricula`
- `detalle_matricula`
- `calificacion`
- `pago`

### Infraestructura y trazabilidad

- `nodo`
- `transaccion_distribuida`
- `auditoria`
- `evento_log`

Relaciones importantes:

- Un `Usuario` puede ser `Estudiante`, `Profesor` o ninguno.
- Un `Estudiante` pertenece a una `Carrera` y opcionalmente a un `PlanEstudio`.
- Una `Carrera` tiene planes y materias mediante `PlanMateria`.
- Un `Grupo` pertenece a una materia, período, sede y opcionalmente profesor.
- Un `Grupo` tiene varios `Horario`.
- Una `Matricula` une estudiante y período.
- `DetalleMatricula` une una matrícula con un grupo.
- `Calificacion` pertenece a un detalle.
- `Pago` pertenece a una matrícula.

---

## 6. Frontend

El frontend está hecho con **NiceGUI 3.18**. No es una SPA React/Vue: es una interfaz generada desde Python, con componentes tipo tarjetas, tablas, KPIs, diálogos, formularios y navegación por secciones.

Rutas principales:

- `/login`: inicio de sesión, registro y recuperación.
- `/app/{section}`: portal protegido por sesión y rol.
- `/`: redirige a `/login`.
- `/health`: healthcheck del frontend.

Secciones administrativas:

- Dashboard.
- Estado de nodos.
- Red y replicación.
- Arquitectura y diccionario.
- Distribución de datos.
- Fragmentación.
- Monitor 2PC.
- Concurrencia y bloqueos.
- Consultas globales.
- Logs y fallos.
- Usuarios y permisos.
- Estructura académica.
- Períodos.
- Grupos y horarios.
- Matrículas.
- Prueba de carga.
- Calificaciones.
- Pagos.
- Auditoría.

Secciones del estudiante:

- Dashboard.
- Mi matrícula.
- Mis asignaturas.
- Calificaciones.
- Pagos.
- Mi perfil.

También tiene:

- Sesión independiente por pestaña.
- Barra lateral responsive con menú móvil.
- Tema visual institucional.
- Notificaciones y manejo de errores de API.

---

## 7. API REST

Routers principales:

| Prefijo | Función |
|---|---|
| `/api/auth` | Login, registro, recuperación, usuario actual, permisos |
| `/api/dashboard` | Resumen administrativo y dashboard del estudiante |
| `/api/academic` | Sedes, facultades, escuelas, carreras, planes, materias, períodos, aulas, grupos y ofertas |
| `/api/users` | Usuarios, roles, estudiantes, profesores y matriz de permisos |
| `/api/enrollments` | Crear, consultar, confirmar, anular y retirar matrículas |
| `/api/grades` | Detalles, calificaciones y cálculo de notas |
| `/api/payments` | Pagos y cambios de estado |
| `/api/receipts` | Datos y PDF del recibo |
| `/api/load-test` | Generación masiva de estudiantes ficticios |
| `/api/infrastructure` | Nodos, replicación, 2PC, logs, auditoría, SQL, diccionario, fragmentación y concurrencia |
| `/health` | Estado del backend |
| `/docs` | Swagger UI |

Los endpoints protegidos usan `Authorization: Bearer <token>`.

---

## 8. Datos de demostración

Credenciales base, todas con contraseña `password123`:

| Rol | Correo |
|---|---|
| Administrador | `admin@universidad.edu.pa` |
| Estudiante | `estudiante@universidad.edu.pa` |
| Secretaría | `secretaria@universidad.edu.pa` |
| Profesor | `ana.gomez@universidad.edu.pa` |
| Profesor | `luis.perez@universidad.edu.pa` |
| Estudiante | `juan.batista@universidad.edu.pa` |

Cédulas de acceso:

- Administrador: `ADMIN-01`.
- Estudiante: `8-888-8888`.

El seed es idempotente: se puede ejecutar varias veces sin duplicar los datos base.

---

## 9. Operación y despliegue

### Local

- Backend con Uvicorn en `:8000`.
- Frontend con Uvicorn en `:8080`.
- PostgreSQL local.
- Variables principales: `DATABASE_URL`, `SECRET_KEY`, `BACKEND_URL`, `MATRICULA_FEE`, `RATE_LIMIT_PER_MINUTE`, `LOAD_TEST_MAX_STUDENTS`.

### Docker

Servicios:

- `db`: PostgreSQL 16.
- `backend`: FastAPI; al iniciar ejecuta migraciones, seed y Uvicorn.
- `nginx`: balanceador hacia `backend:8000`.
- `frontend`: NiceGUI; llama a `http://nginx:8000`.

Para escalar el backend:

```bash
docker compose up --build --scale backend=3
```

Nginx reparte las peticiones y reintenta ante errores `502`, `503` o `504`.

### Protección y resiliencia

- Rate limit por IP: 600 peticiones/minuto por defecto.
- Pool de conexiones configurable: 10 conexiones base + 30 de overflow.
- Timeout de sentencia SQL: 30 segundos por defecto.
- Reintentos del frontend para GET ante fallos de red o `502/503/504`.
- Timeouts HTTP configurables.
- Nginx con `proxy_next_upstream`.

---

## 10. Estado actual y limitaciones

Fortalezas:

- Flujo completo de matrícula con validaciones reales.
- Recibo PDF funcional.
- Catálogo académico amplio y ficticio.
- Gestión de roles y permisos.
- Auditoría de acciones.
- Dashboard y panel administrativo.
- Simulación didáctica de infraestructura distribuida.
- Prueba de carga con 100 estudiantes.
- Preparado para réplicas del backend con Nginx.

Limitaciones:

- La “base distribuida” es una simulación sobre una única PostgreSQL.
- No hay replicación física, 2PC real ni fragmentación física.
- No hay envío real de correos; el código de recuperación se muestra en modo demo.
- No hay pasarela de pagos real.
- El rate limit es en memoria y por proceso; con varias réplicas cada una lleva su propio conteo.
- La prueba de carga es síncrona y administrativa.
- Algunos datos y credenciales son de demostración.
- No hay integración con sistemas externos de la universidad.
- No hay almacenamiento real de documentos, aunque existe el modelo `documento`.

---

## 11. Flujo funcional completo

1. El usuario entra a `/login`.
2. Se autentica con correo, cédula o nombre.
3. La sesión queda en la pestaña actual.
4. El portal muestra navegación según el rol.
5. El estudiante consulta su dashboard y su matrícula.
6. Entra a “Mi matrícula”, elige carrera y asignaturas ofertadas.
7. El backend valida cupos, prerrequisitos, horarios y créditos.
8. Se crea una matrícula `pendiente`.
9. El estudiante paga o Secretaría confirma.
10. La matrícula pasa a `confirmada`.
11. El estudiante o el staff descarga el recibo PDF.
12. El profesor/admin registra calificaciones.
13. El sistema recalcula nota final e índice.
14. Administración revisa matrículas, pagos, usuarios, auditoría y logs.
15. Un administrador puede generar 100 estudiantes ficticios para probar carga.
16. El módulo de infraestructura muestra nodos, replicación, 2PC, fragmentación y consultas como simulación académica.

---

## 12. Resumen ultracompacto para pegar en otra IA

> Este proyecto es una aplicación web académica llamada “Secretaría Virtual Académica — CRUC Coclé / Universidad Distribuida 360°”. Está construida con FastAPI, SQLAlchemy, PostgreSQL y NiceGUI. Permite autenticación por roles, gestión de sedes, facultades, carreras, materias, planes, períodos, aulas y grupos; matrícula estudiantil con validación de cupos, prerrequisitos, horarios y créditos; pagos; calificaciones; recibos PDF con ReportLab; usuarios y permisos; auditoría; y un módulo que simula bases de datos distribuidas con nodos, replicación, fragmentación, 2PC, concurrencia y consultas SQL de solo lectura. Tiene dashboards separados para administración y estudiantes, sesión por pestaña, rate limiting, pool de conexiones, reintentos HTTP, Docker Compose con Nginx y posibilidad de escalar el backend. Incluye un generador administrativo de hasta 200 estudiantes ficticios para pruebas de carga. No es un sistema real de producción: la capa distribuida es una simulación sobre una única base PostgreSQL y varias funciones, como el correo o los pagos, son demostrativas.
