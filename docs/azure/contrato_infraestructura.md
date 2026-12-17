# Contrato de infraestructura en Azure

Nombres, direcciones y variables que usa todo el equipo para trabajar en
paralelo. Escrito el 2026-12-16. **Todavía no existe ningún recurso**: son los
nombres con los que se van a crear. Si uno cambia, se cambia aquí primero.

## Región

**West US (`westus`)**, decidida el 2026-12-16. Era la elegida East US 2, pero la
suscripción respondió «no se puede aprovisionar en East US 2» al crear
PostgreSQL; lo mismo en West US 2. West US es la única que aceptó. La lista del
desplegable de regiones no es la lista de las que la suscripción deja usar:
la restricción solo aparece al crear. Cada recurso nuevo puede tener la
suya: si falla, anotarlo aquí.

Static Web Apps no se ofrece en West US: la interfaz irá en otra región
(West US 2, Central US, East US 2, West Europe o East Asia) y hay que probar
cuál acepta la suscripción.

Comparación de precios que se hizo antes de saber esto. Precios de lista del
2026-12-16, sin cupos gratuitos (West US: PostgreSQL B1ms USD 0,022 por hora,
unos USD 16 al mes; Container Apps 0,000024 por vCPU-s):

| Región | PostgreSQL B1ms por hora | Container Apps (vCPU-s activo) |
|---|---|---|
| East US 2 | USD 0,017 | 0,000024 |
| Spain Central | USD 0,0199 | 0,000034 |
| Chile Central | USD 0,0238 | 0,000034 |
| Brazil South | USD 0,035 | 0,000024 |

Container Registry cuesta lo mismo en las cuatro. Static Web Apps no se ofrece en
Brazil, Chile ni España; en East US 2 sí.

Regiones que el portal ofrece al crear PostgreSQL (la política exacta no es
visible con Owner solo sobre el grupo): incluyen Brazil South, Chile Central,
East US 2, Spain Central, UAE North, UK South, UK West, West Central US, West
Europe, West US y West US 2. La lista completa no se copió.

## Recursos

Grupo de recursos: **`rg-gatobyte-prod`**

| Nombre | Qué es | Tamaño |
|---|---|---|
| `psql-gatobyte-gb26` | PostgreSQL 16 Flexible Server | Burstable B1ms, 32 GB, sin alta disponibilidad ni autocrecimiento |
| `dengue_malaria` | Base de datos dentro del servidor | |
| `acrgatobytegb26` | Container Registry | **Basic** (unos USD 5 al mes, estimado; Standard cuesta unos USD 20 y solo era gratis con el cupo de estudiantes). Creado el 2026-12-16 |
| `kv-gatobyte-gb26` | Key Vault | Standard, permisos por roles (RBAC) |
| `cae-gatobyte` | Entorno de Container Apps | Consumption |
| `ca-gatobyte-api` | API | 0,5 vCPU, 1 GiB, de 0 a 2 réplicas |
| `id-gatobyte-api` | Identidad con la que la API lee imagen y secretos | |
| `id-gatobyte-github` | Identidad con la que GitHub Actions despliega | |
| `swa-gatobyte-web` | Interfaz (Static Web Apps) | Free |
| `log-gatobyte` | Log Analytics | Tope diario 0,20 GB (se puso 0,20 en vez de 0,15; ~6 GB al mes si llegara al tope todos los días) |
| `appi-gatobyte` | Application Insights | Solo prueba de disponibilidad |
| `ag-gatobyte` | Grupo de acción (correos de alerta) | |
| `budget-gatobyte` | Presupuesto del grupo de recursos | USD 10 al mes |

Los nombres con `gb26` son globales en Azure. El 2026-12-16 no tenían registro
DNS, lo que sugiere que están libres, pero solo se confirma al crearlos.

## Direcciones

| Qué | Dirección |
|---|---|
| Base de datos | `psql-gatobyte-gb26.postgres.database.azure.com:5432` |
| Registro de imágenes | `acrgatobytegb26.azurecr.io` |
| Key Vault | `https://kv-gatobyte-gb26.vault.azure.net` |
| API | `https://ca-gatobyte-api.gentleglacier-0cd54cf6.westus.azurecontainerapps.io` (creada el 2026-12-16; `/health` y `/health/ready` responden 200) |
| Interfaz | `https://salmon-wave-0510b060f.5.azurestaticapps.net` (creada por Adriana el 2026-12-16; falta publicar la web) |

Las dos últimas **no se pueden conocer antes de crear los recursos**: Azure
genera una parte. Se completan aquí el día que se creen. Mientras tanto, se
desarrolla en local (`http://localhost:8000` y el proxy `/api`).

## Variables de entorno

La plantilla está en
[`.env.example`](../../dengue-malaria-prediccion/.env.example). Ningún valor
secreto va en el repositorio, en este documento ni en el chat del equipo.

### API (`ca-gatobyte-api`)

| Variable | Valor | ¿Secreto? |
|---|---|---|
| `DATABASE_URL` | secreto `database-url` del Key Vault | Sí |
| `SECRET_KEY` | secreto `secret-key` del Key Vault, 32 caracteres o más | Sí |
| `ENVIRONMENT` | `production` | No |
| `ALGORITHM` | `HS256` | No |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | No |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | No |
| `JWT_ISSUER` | `dengue-malaria-api` | No |
| `CORS_ORIGINS` | dirección de la interfaz, sin barra final | No |
| `RUN_MIGRATIONS` | `1` (aplica migraciones al arrancar; alarga algo el arranque) | No |
| `LOG_LEVEL` | `INFO` | No |

Formato de `DATABASE_URL`:

```
postgresql://USUARIO:CONTRASEÑA@psql-gatobyte-gb26.postgres.database.azure.com:5432/dengue_malaria?sslmode=require
```

Usar una contraseña larga de **solo letras y números**: otros símbolos hay que
codificarlos dentro de la dirección.

### GitHub Actions (Settings → Secrets and variables → Actions)

Cualquier colaborador del repositorio puede crearlos.

| Nombre | Tipo | Para qué |
|---|---|---|
| `DATABASE_URL` | secreto | **Ya no se usa** (IGNACIO-6): la predicción semanal lee `database-url` del Key Vault. Hoy apunta a Neon; borrar al cambiar a Azure |
| `SECRET_KEY` | secreto | **Ya no se usa**: se lee `secret-key` del Key Vault |
| `KEYVAULT_NAME`, `POSTGRES_SERVER` | variable (opcional) | Solo si cambian los nombres `kv-gatobyte-gb26` y `psql-gatobyte-gb26` |
| `AZURE_STATIC_WEB_APPS_API_TOKEN` | secreto | Publicar la interfaz |
| `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` | variable | Iniciar sesión en Azure sin contraseña |
| `AZURE_RESOURCE_GROUP` | variable | `rg-gatobyte-prod` |
| `ACR_NAME` | variable | `acrgatobytegb26` |
| `CONTAINERAPP_NAME` | variable | `ca-gatobyte-api` |
| `VITE_API_URL` | variable | Dirección de la API que se compila en la interfaz, sin barra final |

## Acceso a la base de datos

- Acceso público con firewall, **sin red privada** (cuesta más).
- Regla permanente «permitir servicios de Azure», para que la API llegue a la
  base. Deja pasar tráfico desde recursos de Azure de **cualquier cliente**; la
  protección es la contraseña y TLS.
- Regla temporal con la IP de quien migre o cargue datos, y con la del ejecutor
  de GitHub durante la predicción semanal. Se borra al terminar.
- PostGIS: agregar `POSTGIS` al parámetro `azure.extensions` y ejecutar
  `CREATE EXTENSION postgis;` **antes** de `alembic upgrade head`; las
  migraciones no crean la extensión. La extensión es **por base de datos**.

**Estado (2026-12-16):** el servidor `psql-gatobyte-gb26` existe en West US y
`CREATE EXTENSION postgis;` funcionó en la base `postgres` (prueba de que Azure
la permite). **Todavía falta** crear la base `dengue_malaria` y ejecutar ahí
`CREATE EXTENSION postgis;` antes de la migración (Tania, TANIA-1).

## Qué puede hacer cada persona desde ya

| Persona | Se apoya en | Avisos |
|---|---|---|
| Tania | Nombre y dirección de la base | Ensayar migración y carga en local con `docker compose` |
| Ivonne | Variables de la API | `seed_usuarios` se niega a correr con `ENVIRONMENT=production`: cargar usuarios desde una laptop, sin esa variable, con contraseñas nuevas |
| Adriana | `VITE_API_URL` | La interfaz usa `/api` si la variable no está |
| Dilan | `CORS_ORIGINS`, firewall | El código de CORS está en `origin/ivonne2` y **falta llevarlo a `main`** |
