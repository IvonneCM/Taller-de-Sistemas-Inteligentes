# Contrato de infraestructura en Azure

Nombres, direcciones y variables que usa todo el equipo para trabajar en
paralelo. Escrito el 2026-12-16. **Todavía no existe ningún recurso**: son los
nombres con los que se van a crear. Si uno cambia, se cambia aquí primero.

## Región

**Pendiente.** Depende de la política de la suscripción
([guía de accesos](guia_accesos.md), paso 1.5).

Regiones permitidas: _(pegar aquí la lista)_

Orden de preferencia: Brasil Sur (`brazilsouth`, la más cercana); si no está
permitida o le falta un servicio, East US 2 (`eastus2`). Comprobar que la región
tenga PostgreSQL Flexible B1ms y Container Apps. Static Web Apps solo se ofrece
en unas pocas regiones: si ninguna está permitida, hay que decidir otra forma de
publicar la interfaz antes del paso de la API.

## Recursos

Grupo de recursos: **`rg-gatobyte-prod`**

| Nombre | Qué es | Tamaño |
|---|---|---|
| `psql-gatobyte-gb26` | PostgreSQL 16 Flexible Server | Burstable B1ms, 32 GB, sin alta disponibilidad ni autocrecimiento |
| `dengue_malaria` | Base de datos dentro del servidor | |
| `acrgatobytegb26` | Container Registry | **Standard** (es el incluido gratis; Basic no) |
| `kv-gatobyte-gb26` | Key Vault | Standard, permisos por roles (RBAC) |
| `cae-gatobyte` | Entorno de Container Apps | Consumption |
| `ca-gatobyte-api` | API | 0,5 vCPU, 1 GiB, de 0 a 2 réplicas |
| `id-gatobyte-api` | Identidad con la que la API lee imagen y secretos | |
| `id-gatobyte-github` | Identidad con la que GitHub Actions despliega | |
| `swa-gatobyte-web` | Interfaz (Static Web Apps) | Free |
| `log-gatobyte` | Log Analytics | Tope diario 0,15 GB |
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
| API | `https://ca-gatobyte-api.<dominio-del-entorno>.<región>.azurecontainerapps.io` |
| Interfaz | `https://<nombre-aleatorio>.azurestaticapps.net` |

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
| `DATABASE_URL` | secreto | Predicción semanal (**hoy apunta a Neon**) |
| `SECRET_KEY` | secreto | Predicción semanal |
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
  migraciones no crean la extensión.

## Qué puede hacer cada persona desde ya

| Persona | Se apoya en | Avisos |
|---|---|---|
| Tania | Nombre y dirección de la base | Ensayar migración y carga en local con `docker compose` |
| Ivonne | Variables de la API | `seed_usuarios` se niega a correr con `ENVIRONMENT=production`: cargar usuarios desde una laptop, sin esa variable, con contraseñas nuevas |
| Adriana | `VITE_API_URL` | La interfaz usa `/api` si la variable no está |
| Dilan | `CORS_ORIGINS`, firewall | El código de CORS está en `origin/ivonne2` y **falta llevarlo a `main`** |
