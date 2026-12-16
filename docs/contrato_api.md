# Contrato: API REST (TASK-019 a TASK-023)

**Publica:** Dilan Mamani (API) · **Lo necesitan:** Tania y Adriana (dashboard y paneles), Ivonne (login/RBAC y motor de predicción)
**Verificado contra:** PostgreSQL 17 + PostGIS 3.6 locales; `pytest` y `scripts/smoke_test.py` (2026-10-26)
**Fuente de verdad:** `dengue-malaria-prediccion/app/api/routes/`, `app/schemas/` y `app/services/`. La documentación interactiva sale de FastAPI (`/docs`, `/openapi.json`).
**Relacionado:** `dengue-malaria-prediccion/design.md` §4 · [`contrato_esquema_bd.md`](./contrato_esquema_bd.md)

Estado: **implementados** los endpoints de abajo, el login con JWT y el control de acceso por rol. Sigue pendiente `GET /modelo/desempeno` (TASK-026). Los contratos de priorización y recursos (TASK-024 y 025, de Adriana) están en [`task_024_025_api.md`](./task_024_025_api.md); sus reglas son provisionales del MVP.

## Autenticación

Todas las rutas, salvo `/health`, `/health/ready` y `/auth/*`, exigen `Authorization: Bearer <access token>`. Sin token, o con uno inválido, vencido o de refresco → **401**. Con token válido pero sin permiso → **403**.

| Ruta | Qué hace |
|---|---|
| `POST /auth/login` | Formulario `username` (correo) y `password`. Devuelve `access_token`, `refresh_token`, `token_type` y `expires_in` (segundos) |
| `POST /auth/refresh` | Cuerpo JSON `{"refresh_token": "..."}`. Entrega un par nuevo y **revoca** el refresh usado |
| `POST /auth/logout` | Cuerpo JSON `{"refresh_token": "..."}`. Revoca el token; responde 204 aunque ya no fuera válido |

**Límite de intentos (TASK-035, H-3):** tras 5 intentos fallidos con el mismo correo, o 20 desde la misma IP, en 15 minutos, `POST /auth/login` responde **429** con `Retry-After` (segundos) y no compara la contraseña, aunque sea la correcta. Un login correcto borra el contador del correo. Las respuestas de `/auth/*` llevan `Cache-Control: no-store`, y toda respuesta lleva `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy` (en producción, además, HSTS y una CSP cerrada).

El rol sale de la base de datos en cada petición (`app/api/deps.py`: `get_current_user` y `require_role`), no del token: un cambio de rol rige de inmediato. Implementado por TASK-017 y 018.

**Cliente web:** el access token se guarda solo en memoria y el refresh token en `sessionStorage` para sobrevivir a una recarga (compromiso aceptado para el MVP, riesgo M-11 en `risk_register.md`). Ante un 401 se refresca una vez y se reintenta; si el refresco falla, se pide entrar de nuevo.

## Endpoints

| Método y ruta | Roles | Tarea / REQ |
|---|---|---|
| `GET /zonas/riesgo` | todos | TASK-019 · REQ-001, REQ-006 |
| `GET /zonas/{municipio_id}/prediccion` | todos (el contenido depende del rol) | TASK-020 · REQ-002/003/004/007 |
| `GET /zonas/{municipio_id}/historial` | `epidemiologo`, `admin` | TASK-021 · REQ-008 |
| `GET /alertas` | todos | TASK-022 · REQ-009 |
| `GET /modelo/desempeno` | `epidemiologo`, `admin` | TASK-026 · REQ-016 |
| `GET /modelo/validacion-mensual` | `epidemiologo`, `admin` | TASK-050 · REQ-016 |
| `POST /admin/umbrales` | `admin` | TASK-023 · REQ-010 |
| `GET /casos/resumen` | todos | TASK-047 · REQ-008, REQ-014 |
| `GET /panel/resumen` | todos | Pantalla de resumen · REQ-001, REQ-009 |
| `POST /admin/boletines/vista-previa` · `POST /admin/boletines` | `epidemiologo`, `admin` | Ingesta asistida · REQ-013, REQ-014, REQ-015 |
| `GET /campanas/priorizacion` | `sedes`, `coordinador_municipal` (solo su municipio) | TASK-024 · REQ-011 |
| `GET /municipios/{id}/recursos` | `coordinador_municipal` (solo el suyo), `admin` | TASK-025 · REQ-012 |
| `GET /health` · `GET /health/ready` | público | TASK-040 · NFR-003 |

`{municipio_id}` es el id del municipio (la zona base). Errores: 404 si la zona, enfermedad o departamento no existe; 422 si un parámetro es inválido (fecha mal escrita, `desde` posterior a `hasta`, número fuera de rango).

### `GET /zonas/riesgo`

Query opcional: `enfermedad_id`. Devuelve una fila por **zona y enfermedad** con su predicción vigente (la última generada), con el riesgo más alto primero y luego la mayor probabilidad. Una zona sin predicciones no aparece.

```json
{
  "municipio_id": 1, "municipio": "GUAYARAMERIN",
  "departamento_id": 1, "departamento": "Beni",
  "enfermedad_id": 1, "enfermedad": "dengue",
  "nivel_riesgo": "alto", "probabilidad_pct": 82.5, "nivel_confianza": "medio",
  "fecha_generacion": "2026-03-02T12:00:00Z", "fecha_estimada_riesgo": "2026-03-27",
  "centroide": {"lat": -10.83391, "lon": -65.34004},
  "geometria": {"type": "MultiPolygon", "coordinates": ["..."]}
}
```

`geometria` es GeoJSON EPSG:4326. En la zona piloto es un **cuadrado referencial** de ~5 km, no el límite oficial del INE. Para agrupar por departamento (selector de TASK-027), usar `departamento_id`.

### `GET /zonas/{municipio_id}/prediccion`

Query opcional: `enfermedad_id`. 404 si la zona aún no tiene predicciones. El campo `vista` indica qué recibió el usuario:

| `vista` | Roles | Campos por predicción |
|---|---|---|
| `completa` | `epidemiologo`, `admin` | `enfermedad_id`, `enfermedad`, `nivel_riesgo`, `probabilidad_pct`, `nivel_confianza`, `fecha_generacion`, `fecha_estimada_riesgo` **más** `prediccion_id`, `modelo_id`, `modelo_nombre`, `modelo_version` y `variables_explicativas` (`[{variable, peso}]`, ordenadas por influencia) |
| `resumida` | `autoridad`, `sedes`, `coordinador_municipal` | solo los 7 primeros campos |

El servidor no envía los campos técnicos a la vista resumida (ni siquiera en `null`). La probabilidad y la confianza van en ambas vistas porque REQ-003 las exige en toda predicción visible.

### `GET /zonas/{municipio_id}/historial`

Query opcional: `enfermedad_id`, `desde`, `hasta` (`YYYY-MM-DD`). Devuelve `predicciones` (en orden cronológico) y `brotes_confirmados`, más `ventana_correlacion_dias` (7).

Cada predicción trae `brote_confirmado` (bool), `brote_confirmado_id`, `fecha_brote_confirmado` y `anticipacion_dias` (días entre generar la predicción y confirmarse el brote). **Regla de correlación (referencial):** hay "brote confirmado" si existe uno de la misma enfermedad y zona a no más de 7 días de `fecha_estimada_riesgo`; si hay varios se toma el más cercano. Es una comparación descriptiva, no una métrica validada de precisión (NFR-001/002). `desde`/`hasta` filtran las predicciones por fecha de generación (UTC) y los brotes por fecha de confirmación; la correlación usa todos los brotes de la zona, así que un brote fuera del rango puede aparecer referenciado en una predicción sin estar en la lista.

### `GET /modelo/desempeno`

Query opcional: `enfermedad_id`, `desde`, `hasta` (sobre la fecha estimada de riesgo) y `nivel_minimo` (`bajo|medio|alto`, por defecto `medio`: desde qué nivel una predicción cuenta como positiva).

Devuelve conteos (`predicciones_positivas`, `aciertos`, `falsas_alarmas`, `brotes_confirmados`, `brotes_detectados`) y métricas: `precision_espacial_pct` (aciertos / predicciones positivas), `sensibilidad_pct` (brotes detectados / brotes confirmados) y `anticipacion_dias_media` / `_mediana`. Usa la misma ventana de ±7 días que el historial. `objetivos` repite las cifras de diseño (NFR-001: 75 %, NFR-002: 14 días), que **no son resultados validados**.

Sin predicciones o sin brotes confirmados las métricas son `null` y `estado` vale `sin_predicciones` o `sin_brotes_confirmados`: no se devuelve un 0 inventado. Con la demo actual (sin brotes) siempre responde así. Errores: 404 si la enfermedad no existe; 422 si `desde` es posterior a `hasta` o `nivel_minimo` es inválido.

### `GET /alertas`

> Solo `epidemiologo` y `admin` reciben `variables_explicativas` y la justificación completa. Para los demás roles `variables_explicativas` es `[]` y `justificacion` llega sin los factores SHAP (REQ-007).

Query opcional: `municipio_id`, `enfermedad_id`, `desde`, `hasta` (sobre la fecha de emisión, UTC), `limite` (1-500, por defecto 100), `desplazamiento` y `solo_vigentes` (booleano, por defecto `false`). Las más recientes primero. Cada alerta trae `justificacion`, `variables_explicativas` (REQ-005) y `fecha_estimada_riesgo` (`YYYY-MM-DD`, fecha objetivo de la predicción). Una alerta cuya predicción no tenga variables no se publica.

Con `solo_vigentes=false` u omitido se conserva la selección anterior. Con `true`, antes de paginar, se exige que la alerta corresponda a la última predicción del municipio y enfermedad entre **todas** las predicciones (generación descendente y desempate por ID descendente), que la fecha objetivo sea mayor o igual a hoy UTC, y que tenga justificación no vacía y explicaciones válidas. Cada explicación debe tener una variable de texto no vacía y un peso numérico; se admiten pesos negativos y cero. Una predicción nueva sin alerta también sustituye a la anterior. Los filtros de emisión no reactivan predicciones anteriores. No se restringe el horizonte.

Esta es vigencia **para planificación**: no significa pendiente de atención ni no resuelta. No se agrega un estado de resolución ni se modifica TASK-015. Se conserva el acceso autenticado de todos los roles existentes.

### `POST /admin/umbrales`

```json
{"enfermedad_id": 1, "departamento_id": null, "umbral_probabilidad_pct": 65.5}
```

`departamento_id: null` fija el umbral general de la enfermedad. Crea (**201**) o actualiza (**200**) el umbral de ese par, sin duplicar. El valor debe estar entre 0 y 100 y no se aceptan campos extra. El motor de alertas (TASK-015) debe leerlo con `app.services.umbrales.obtener_umbral(db, enfermedad_id, departamento_id)`: prioridad al umbral del departamento, luego el general, luego **70 %** (valor referencial tomado del ejemplo de REQ-009). Se consulta la BD en cada llamada, sin caché, así que un cambio rige desde la siguiente evaluación.

### `GET /casos/resumen`

Query opcional: `enfermedad_id`. Casos **observados** (no predichos) por municipio y enfermedad, con `geometria` y `centroide` para el mapa. Una fila por municipio y enfermedad:

| Campo | Significado |
|---|---|
| `granularidad` | `semanal` (una fila por semana; dengue) o `acumulado` (un total del periodo; malaria, ver ADR-005) |
| `total_casos`, `desde`, `hasta`, `registros` | Suma, rango de fechas y número de filas de la fuente |
| `fuente` | Boletín de origen |

Si hay serie semanal se usa solo esa; **nunca se suman filas semanales con acumuladas** de la misma enfermedad. Son conteos agregados: sin datos de pacientes.

### `GET /panel/resumen`

Indicadores de la pantalla de entrada en una sola llamada: alertas emitidas y vigentes, distribución del riesgo vigente de dengue y zonas de mayor probabilidad, serie semanal nacional de dengue (suma de los municipios cargados; `ultima_semana` es provisional), casos acumulados de malaria y los municipios con más casos. Sin datos devuelve ceros y listas vacías.

### `POST /admin/boletines/vista-previa` y `POST /admin/boletines`

Ingesta asistida: el sitio del Ministerio de Salud bloquea la descarga automática, así que una persona sube el Boletín Epidemiológico en PDF (`multipart/form-data`, campo `archivo`, máximo 20 MB). Las dos rutas leen y verifican igual; `vista-previa` no escribe nada y la otra guarda. El cliente envía el mismo archivo dos veces (el servidor no guarda archivos).

- **Qué se extrae:** la tabla «Dinámica semanal de casos de dengue por municipio» (semanas 1 a N del boletín N). La semana y el año salen de la portada. Malaria no se extrae (ADR-005).
- **Verificación:** cada fila contra su total impreso y cada columna contra la fila de totales. Si algo no cuadra, el boletín se rechaza entero.
- **Política de guardado:** cada municipio queda con una sola serie semanal, la del boletín más reciente. Un boletín nuevo reemplaza los valores del anterior (las correcciones se devuelven en `revisiones`) y agrega las semanas que faltaban. Un boletín igual o más viejo que el cargado no cambia nada. Los municipios fuera del catálogo se informan en `fuera_de_catalogo` y se omiten. `fuente` registra el número de boletín.
- **No cambia las predicciones:** el modelo usa el panel semanal del pipeline de datos (casos + clima), que se reconstruye aparte.

Errores: **400** con el motivo (no es PDF, no es un boletín, no trae la tabla, la tabla no cuadra), **413** si supera 20 MB, **401/403** sin sesión o sin rol. Boletines de 2026 probados: SE 3, 5, 7, 8, 9 y 13 se aceptan; SE 6 (tabla partida) y SE 21 (ya no trae la tabla municipal) se rechazan.

### `GET /health` y `GET /health/ready`

`/health` responde `{"status":"ok"}` si la API vive y no consulta nada. `/health/ready` además ejecuta `SELECT 1`: 200 `{"status":"ok","database":"ok"}` o **503** `{"status":"degraded","database":"unavailable"}` con `Retry-After: 5`. Es lo que usa `scripts/smoke_test.py`.

## Errores y diagnóstico (TASK-040)

| Código | Cuándo | Cuerpo |
|---|---|---|
| 401 / 403 | Sin sesión / sin permiso | `{"detail": "..."}` |
| 404 | La zona, enfermedad o departamento no existe | `{"detail": "..."}` |
| 422 | Entrada inválida | `{"detail": [{"loc","msg","type"}], "request_id"}`; **no** incluye el valor enviado (podría ser una contraseña) |
| 503 | Base de datos caída o consulta que excede el tiempo | `{"detail": "El servicio de datos no esta disponible...", "request_id"}` y `Retry-After: 5` |
| 500 | Error no previsto | `{"detail": "Error interno del servidor.", "request_id"}`; la traza queda solo en el log del servidor |

Cada respuesta lleva `X-Request-ID` (se acepta el del cliente si es `[A-Za-z0-9._-]{1,64}`; si no, se genera uno) y ese identificador aparece en todos los logs de la petición. Los logs registran método, ruta, estado y duración; **nunca** cabeceras, cuerpos ni cadenas de consulta. Tiempos: conexión 5 s, consulta 15 s y espera de conexión del pool 10 s (configurables).

## Lo que esta API todavía no hace

- No genera alertas: las crea el job `app/ml/evaluacion_alertas.py` (TASK-015) con el umbral vigente (`obtener_umbral`); la API solo las lista. Con el umbral por defecto (70 %) las predicciones actuales no alertan: un admin lo cambia con `POST /admin/umbrales` y se ejecuta `python -m app.ml.evaluacion_alertas`.
- No hay predicciones de malaria (no existe modelo; ADR-005) ni se cargan brotes confirmados (no hay fuente), así que el historial no muestra brotes.
- No expone la ingesta (`POST /datos/...` de `design.md` §4): los datos entran por comando (`python -m app.etl.seed_demo`).
- No restringe por `municipio_asignado_id`: un coordinador municipal ve todas las zonas; el diseño no lo pide.
- Los roles con vista completa de predicción (`epidemiologo`, `admin`) siguen el criterio de mínimo privilegio; ampliar la lista es cambiar `ROLES_DETALLE_COMPLETO` en `app/api/roles.py`.
