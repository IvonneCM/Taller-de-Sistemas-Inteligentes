# Datos en Azure, respaldo de la base y acceso a DVC

Guía de la capa de datos para el despliegue en Azure. Responsable: Tania.
Estado: **borrador sin probar contra Azure**, porque la base de datos de Azure aún no existe (la crea Ignacio). Los comandos de `seed_demo` y `alembic` sí están probados en local; lo que cambia es solo la cadena de conexión.

## 1. Qué se carga y con qué comando

Ya existe un único comando que deja la base lista (`app/etl/seed_demo.py`, idempotente):

| Paso | Qué hace |
|---|---|
| Catálogo | departamentos, enfermedades y municipios (con `--todos-los-municipios`: 42, de ellos 28 con dengue y 21 con malaria) |
| Usuarios demo | cinco usuarios `@demo.local`, uno por rol |
| Casos reales | dengue semanal y malaria acumulada del Boletín N.º 13, desde `data/processed/` |
| Modelo y predicciones | registra el modelo baseline y genera las predicciones con el pipeline real |

No inventa malaria predicha, brotes confirmados ni alertas (ver el encabezado de `seed_demo.py`).

## 2. Cargar la base de Azure (cuando Ignacio la entregue)

Requisitos que debe darme Ignacio: la cadena de conexión, una regla de firewall para mi IP y PostGIS habilitado (`azure.extensions` con `POSTGIS`, luego `CREATE EXTENSION postgis`).

```bash
cd dengue-malaria-prediccion
source .venv/bin/activate

# Azure exige TLS: la cadena termina en ?sslmode=require
export DATABASE_URL='postgresql://<usuario>:<clave>@<servidor>.postgres.database.azure.com:5432/dengue_malaria?sslmode=require'
export SECRET_KEY='<la misma que quedó en Key Vault>'
export SEED_DEMO_PASSWORD='<clave nueva de demo, distinta a la del repo>'

alembic upgrade head
python -m app.etl.seed_demo --todos-los-municipios --fecha 2026-03-30
```

Hay que correrlo **desde el repo clonado** y no dentro de la imagen Docker `ml`: esa imagen solo copia `app/` y no trae `data/processed/`, así que la ingesta de casos se omitiría (el propio script lo avisa).

Cómo se comprueba que quedó bien:

```bash
SMOKE_EMAIL=autoridad@demo.local SMOKE_PASSWORD="$SEED_DEMO_PASSWORD" \
  python scripts/smoke_test.py          # con la URL de la API de Azure
```

Resultado esperado: `alembic current` muestra `b8e4f2a6c913 (head)`, hay 13 tablas más la vista `brotes_simulados`, la zona de riesgo devuelve municipios con casos y la prueba de humo pasa.

Los valores `<...>` nunca se escriben en el repositorio ni en el chat.

## 3. Respaldo y restauración

Un respaldo de la base con la demo cargada, guardado fuera de Azure, es el Plan B si el servidor falla.

```bash
# Respaldo (formato custom, comprimido)
pg_dump "$DATABASE_URL" --format=custom --no-owner --file=respaldo_demo_$(date +%F).dump

# Restaurar en una base local con PostGIS
createdb dengue_malaria_restaurada
psql dengue_malaria_restaurada -c "CREATE EXTENSION IF NOT EXISTS postgis;"
pg_restore --no-owner -d dengue_malaria_restaurada respaldo_demo_YYYY-MM-DD.dump
```

- El archivo `.dump` contiene hashes de contraseñas de los usuarios demo: **no se sube a git**; se guarda en una carpeta compartida privada del equipo.
- Alternativa sin respaldo: como `seed_demo` es reproducible, una base vacía con `alembic upgrade head` + `seed_demo` queda igual en pocos minutos. El respaldo sirve cuando no hay tiempo de repetirlo.
- Criterio de listo: restaurar el `.dump` en una base local nueva y que `smoke_test.py` pase.

## 4. Acceso a DVC

El remoto `origin-s3` apunta al DagsHub de Adriana (`AdrianaRochaVedia/Proyecto-Taller-de-Sistemas-Inteligentes`). Sin credenciales, `dvc pull` falla con `Unable to locate credentials`.

Para el despliegue y la demo **no hace falta DVC**: los CSV procesados que usa `seed_demo` ya están en `data/processed/` dentro del repositorio. DVC solo hace falta para `data/raw/` (boletín en PDF y clima crudo de SENAMHI).

Para quien necesite `data/raw/`:
1. Adriana (dueña del repo en DagsHub) agrega a la persona como colaboradora o le comparte un token de acceso.
2. En la máquina de esa persona, **sin tocar archivos versionados**:
   ```bash
   dvc remote modify --local origin-s3 access_key_id '<usuario-dagshub>'
   dvc remote modify --local origin-s3 secret_access_key '<token-dagshub>'
   dvc pull -r origin-s3
   ```
   `--local` guarda las credenciales en `.dvc/config.local`, que git ignora.
3. Si no se consigue acceso, el boletín original se descarga de la página del Ministerio de Salud y el pipeline reutiliza los CSV ya validados (ver `docs/entorno_datos_iniciales.md`, §6.1).

Criterio de listo: una máquina nueva con `git clone` puede levantar la demo (sección 2) sin DVC, y quien tenga token puede hacer `dvc pull`.
