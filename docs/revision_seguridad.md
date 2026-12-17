# Revisión de seguridad y cumplimiento (TASK-035)

Checklist con evidencia técnica **reproducible**. La TASK-035 pide que el equipo lo firme antes de la presentación. Este documento deja registrado lo que se pudo verificar y señala con honestidad lo que **no cumple** o depende del despliegue en Azure. No es una auditoría de seguridad profesional.

**Fecha de la revisión:** 2026-12-16 · **Versión revisada:** rama `adriii`, commit `520a1e8` (merge de `origin/ivonne2`; incluye la actualización de `vite` descrita abajo) · **Último CI:** commit `75046df`, 541 pruebas de backend y 217 de interfaz · **Herramientas:** gitleaks 8.30.1, pip-audit 2.10.1, npm audit (npm 10.9.9).

La revisión anterior (2026-10-26, despliegue en Render) se conserva en el [anexo](#anexo-revisión-anterior-2026-10-26-render).

## 1. Cómo repetirla

```bash
git fetch --all
# Secretos: archivos actuales y todo el historial de todas las ramas (locales y remotas).
# El reporte se guarda FUERA del repositorio; --redact evita imprimir los valores.
gitleaks git --log-opts="--all" --redact -f json -r <carpeta-fuera-del-repo>/historial.json .
gitleaks git --log-opts="--all -m" --redact -f json -r <carpeta-fuera-del-repo>/historial_merges.json .
gitleaks dir --redact -f json -r <carpeta-fuera-del-repo>/archivos.json .

# Dependencias (desde dengue-malaria-prediccion/)
pip-audit -r requirements-api.txt
pip-audit -r requirements-ml.txt
cd frontend && npm audit
```

## 2. Búsqueda de secretos (gitleaks 8.30.1)

- **Alcance:** 197 commits de todas las ramas locales y remotas (`origin` y `dagshub`), 127 commits normales y 70 merges. Se hizo una segunda pasada con `-m` para incluir el contenido de los merges y solo repitió, en los commits de merge, los mismos cinco sitios de la tabla. También se revisaron los archivos actuales del directorio. No apareció ningún secreto nuevo respecto de la revisión anterior.
- **Resultado:** **ningún secreto real versionado**. Nunca se versionó un archivo `.env` real; en el historial solo aparecen `dengue-malaria-prediccion/.env.example` y `dengue-malaria-prediccion/frontend/.env.example`. Tampoco aparecen archivos `*.pem`, `*.key`, `config.local`, `.netrc` ni `.npmrc`.
- **DVC/DagsHub:** `.dvc/config` solo contiene la URL del remoto y el `endpointurl`. Las credenciales viven en `.dvc/config.local`, que está ignorado por `.dvc/.gitignore:1` y nunca aparece en el historial. Las URL de los remotos de git no llevan credenciales.
- **MLflow/DagsHub:** ningún archivo versionado contiene `MLFLOW_TRACKING_PASSWORD` ni `DAGSHUB_TOKEN`.

Hallazgos de gitleaks. No se muestra ningún valor.

| Tipo | Archivo:línea | Commit | Clasificación |
|---|---|---|---|
| generic-api-key | `docs/guia_ejecucion_desde_cero.md:41` | `a0eef610`, `2cdbb06a` | **Ejemplo**: texto de relleno ("cambiar…") en la guía. |
| generic-api-key | `dengue-malaria-prediccion/tests/prevencion/test_integracion_prevencion.py:31` | `4df05b17` | **Ejemplo**: clave de prueba del test de integración. |
| aws-access-token | `dengue-malaria-prediccion/tests/test_revision_seguridad.py:140` | `fcd0b52d` | **Dudoso, probablemente ficticio**: dato de prueba del detector de secretos. Tiene forma de clave AWS, no lleva "EXAMPLE" y está pendiente de confirmar con su autor. |
| generic-api-key | `dengue-malaria-prediccion/tests/test_revision_seguridad.py:142` | `fcd0b52d` | **Dudoso, probablemente ficticio**: mismo caso. |
| generic-api-key | `graphify-out/cache/stat-index.json:1` | `5047cea3` | **Falso positivo**: hash de contenido del índice. |

En el directorio de trabajo gitleaks también marca claves de prueba dentro de librerías de terceros del entorno virtual. Ese entorno está ignorado por git, así que son falsos positivos. Las credenciales locales de DagsHub en `.dvc/config.local` son reales, pero no están versionadas.

## 3. Dependencias

| Herramienta | Alcance | Resultado |
|---|---|---|
| npm audit | `frontend/` | Había 1 aviso **crítico**: `vite 8.3.5`, GHSA-p4f5-76q4-ffq7, ejecución remota de código en el servidor de desarrollo expuesto a la red; afecta a `>=8.3.0 <8.3.7` y solo a dependencias de desarrollo. Se subió a **`vite 8.3.7`**, la mínima 8.x corregida, sin `npm audit fix --force`. Tras el cambio: **0 vulnerabilidades**; `npm test` y `npm run build` correctos; el último CI (commit `75046df`) registra 217 pruebas de interfaz y 541 de backend. |
| pip-audit 2.10.1 | `requirements-api.txt` | Sin vulnerabilidades conocidas. |
| pip-audit 2.10.1 | `requirements-ml.txt` | Sin vulnerabilidades conocidas. |

**Observación:** `passlib` ya no está: se quitó de `requirements-api.txt` y ningún `.py` la importa. `bcrypt==5.0.0` queda fijado en `dengue-malaria-prediccion/requirements-api.txt:17`.

## 4. Checklist

Estados: **CUMPLE**, **NO CUMPLE** o **PENDIENTE DE AZURE** (depende de la configuración del despliegue y no se puede verificar desde el repositorio).

| # | Control | Estado | Evidencia |
|---|---|---|---|
| 1 | Sin secretos reales en archivos ni historial | CUMPLE | Sección 2 (gitleaks). |
| 2 | `.env` real nunca versionado | CUMPLE | `git log --all`: solo `.env.example`. |
| 3 | Credenciales de DVC/DagsHub fuera de git | CUMPLE | `.dvc/.gitignore:1`, `.dvc/config`. |
| 4 | `.gitignore` cubre `.env`, claves y entornos virtuales | CUMPLE | `.gitignore:13-15`, `dengue-malaria-prediccion/.gitignore:11-13`, `dengue-malaria-prediccion/frontend/.gitignore:3-4`. |
| 5 | `.env.example` solo con marcadores | CUMPLE | `dengue-malaria-prediccion/.env.example:6,10,15,36`. |
| 6 | docker-compose sin secretos y con variables obligatorias | CUMPLE | `dengue-malaria-prediccion/docker-compose.yml:16,29-31`. |
| 7 | docker-compose: Postgres local publicado solo en `127.0.0.1` | NO CUMPLE (baja) | `dengue-malaria-prediccion/docker-compose.yml:33` publica `5433` en todas las interfaces. |
| 8 | Dockerfile sin secretos y con usuario sin privilegios | CUMPLE | `dengue-malaria-prediccion/Dockerfile:18,37`, `dengue-malaria-prediccion/.dockerignore:3`. |
| 9 | `X-Forwarded-For`: la API no se fía del valor que escribe el cliente | CUMPLE (en el código) | El `CMD` conserva `--forwarded-allow-ips='*'` (`dengue-malaria-prediccion/Dockerfile:46`), pero la IP del login ya no sale de `request.client`: `dengue-malaria-prediccion/app/core/ip_cliente.py:12-20` toma la entrada contada desde el final de la cabecera (la que agrega el proxy) y `dengue-malaria-prediccion/app/api/routes/auth.py:101` la usa. nginx agrega esa IP (`dengue-malaria-prediccion/frontend/nginx.conf:29`). Falta verificar en Azure que `PROXIES_DE_CONFIANZA` (`dengue-malaria-prediccion/app/core/config.py:42`, por defecto 1) coincida con los proxies reales. Ver H-8. |
| 10 | Workflows con permisos mínimos | CUMPLE | `.github/workflows/ci.yml:12-13`, `.github/workflows/frontend-swa.yml:8-9` (`contents: read`). `deploy-api.yml` y `prediccion_semanal.yml` suman `id-token: write`, necesario para iniciar sesión en Azure sin contraseña; la identidad `id-gatobyte-github` solo acepta la rama `main` de este repositorio. |
| 11 | Workflows: secretos solo vía `secrets.*` o el Key Vault | CUMPLE | `.github/workflows/frontend-swa.yml` usa `secrets.*`; `prediccion_semanal.yml` y `deploy-api.yml` no guardan secretos en GitHub: la primera lee `database-url` y `secret-key` del Key Vault y los enmascara. Las claves de `.github/workflows/ci.yml:27,38` y de `deploy-api.yml` (base de pruebas) son de un contenedor efímero. |
| 12 | Workflows: acciones fijadas por SHA | NO CUMPLE (baja) | Se fijan por etiqueta (`actions/checkout@v4`, `Azure/static-web-apps-deploy@v1`, …). |
| 13 | Sin contraseñas por defecto ni de demostración en producción | CUMPLE | `dengue-malaria-prediccion/app/etl/seed_usuarios.py:47-49` se niega a correr con `ENVIRONMENT=production`; `:72` exige 8 caracteres o más; no hay valor por defecto. |
| 14 | Clave JWT obligatoria, de 32 caracteres o más en producción y distinta del ejemplo | CUMPLE | `dengue-malaria-prediccion/app/core/config.py:54` normaliza `ENVIRONMENT` con `.strip().lower()` antes de comparar, y `dengue-malaria-prediccion/app/core/security.py:39-40` obtiene la clave de `get_settings()`. Pruebas en `dengue-malaria-prediccion/tests/test_security_secreto.py:18-39`: `production`, `Production`, `PRODUCTION` y ` production ` rechazan una clave corta; `Production` y `PRODUCTION` aceptan una de 48 caracteres. Resultado: 10 de 10 pasan. |
| 15 | Expiración del JWT, algoritmo fijo y rotación del refresh | CUMPLE | Access de 30 min y refresh de 7 días (`dengue-malaria-prediccion/app/core/config.py:26-27`); `exp` obligatorio (`dengue-malaria-prediccion/app/core/security.py:143`); solo HS256 (`:48-54`); refresh rotado y revocable (`dengue-malaria-prediccion/app/api/routes/auth.py:166`). |
| 16 | Sin modo debug | CUMPLE | No hay `debug=True`; `--reload` solo aparece en la configuración de VS Code para desarrollo. |
| 17 | `/docs`, `/redoc` y `/openapi.json` apagados en producción (código) | CUMPLE | `dengue-malaria-prediccion/app/main.py:17-24`. |
| 18 | `/docs` apagado en producción (configuración) | CUMPLE | Verificado el 2026-12-16 contra `https://ca-gatobyte-api.gentleglacier-0cd54cf6.westus.azurecontainerapps.io`: `/docs` responde 404 (`ENVIRONMENT=production`). Confirmado por Ignacio el 2026-12-16. |
| 19 | CORS con lista explícita, sin `*` y sin credenciales | CUMPLE | `dengue-malaria-prediccion/app/core/cors.py:15-16,23-28`. |
| 20 | CORS: `CORS_ORIGINS` con solo el dominio de la interfaz | CUMPLE | Verificado el 2026-12-16 por comportamiento: una petición `OPTIONS /auth/login` con `Origin: https://salmon-wave-0510b060f.5.azurestaticapps.net` responde 200 con `access-control-allow-origin` de ese dominio, y con otro origen responde 400 sin esa cabecera. El valor de la variable no se leyó directamente. Confirmado por Ignacio el 2026-12-16. |
| 21 | Límite de intentos en el login | CUMPLE (en el código) | Límite por correo y por IP (`dengue-malaria-prediccion/app/api/routes/auth.py:101-127`, `dengue-malaria-prediccion/app/core/limite_intentos.py`). Pruebas con IP falsa en `dengue-malaria-prediccion/tests/api/test_limite_login.py:166-185`: inventar la primera IP no evita el límite (429), clientes con distinta IP real no comparten el límite y con dos proxies se toma la penúltima. Dos límites siguen fuera del código: réplicas (control 22) y número de proxies en Azure (control 9). Las pruebas necesitan Postgres y no se corrieron en esta revisión; constan en el CI. |
| 22 | Límite de intentos con varias réplicas | CUMPLE | El contador vive en memoria (`dengue-malaria-prediccion/app/core/limite_intentos.py:8-9`). Hace falta 1 réplica o un almacén compartido. Antes la Container App tenía `maxReplicas: 2`. **Confirmado por Ignacio el 2026-12-16:** la Container App corre con 1 réplica, así que el contador es único; el costo es que la API no escala. **Verificado el 2026-12-17 en el portal de Azure (Adriana):** la Container App tiene un máximo de 1 réplica. |
| 23 | Sin URL `http://` fuera de localhost | CUMPLE | Solo aparecen `localhost` y `api:8000` (red interna de compose). `.github/workflows/frontend-swa.yml:39-41` exige `https://`. |
| 24 | Cabeceras de seguridad y CSP | CUMPLE | `dengue-malaria-prediccion/app/core/cabeceras_seguridad.py`, `dengue-malaria-prediccion/frontend/nginx.conf:17-22`, `dengue-malaria-prediccion/frontend/public/staticwebapp.config.json`. |
| 25 | npm audit sin avisos graves ni críticos | CUMPLE | Tras subir `vite` a 8.3.7 (`dengue-malaria-prediccion/frontend/package.json:25`): 0 vulnerabilidades. |
| 26 | pip-audit sin avisos | CUMPLE | `requirements-api.txt` y `requirements-ml.txt`: sin vulnerabilidades conocidas. |
| 27 | Postgres sin acceso abierto a internet | CUMPLE (con observación) | **Confirmado por Ignacio el 2026-12-16:** el firewall solo permite los servicios de Azure y las IP del equipo para desarrollo. **Observación:** después de la defensa hay que quitar las reglas por IP y revisar la regla de servicios de Azure (ver H-18). Reglas listadas el 2026-12-16 con `az postgres flexible-server firewall-rule list`: 4 reglas y ninguna abre el rango completo de internet. Una es «servicios de Azure» (`0.0.0.0`, la que usa la API; deja entrar a recursos de Azure de cualquier cliente, protegidos por contraseña y TLS) y tres son IP individuales de integrantes del equipo (no se anotan aquí). **Riesgo aceptado:** la regla de servicios de Azure. **Por hacer:** borrar las reglas por IP cuando terminen de cargar datos. |
| 28 | HTTPS en la API y la interfaz, con redirección desde HTTP | CUMPLE | Verificado el 2026-12-16: la API y la interfaz responden por HTTPS con certificado válido (`curl` sin `-k`); `http://` redirige con 301 a `https://` en ambas; la API envía `Strict-Transport-Security` (`max-age=31536000; includeSubDomains`) y la interfaz también (`max-age=31536000`). Confirmado por Ignacio el 2026-12-16. |
| 29 | Permisos mínimos (identidades, roles y usuario de base de datos) | NO CUMPLE | **Confirmado por Ignacio el 2026-12-16:** la API usa el usuario administrador de Postgres y los integrantes tenían rol Owner. **Actualizado el 2026-12-17 (Dilan):** los otros cuatro integrantes dejaron de ser Owner y quedaron con un rol según su tarea: Ignacio, Contributor del grupo; Ivonne, Reader del grupo, Container Apps Contributor en la API y AcrPush en el registro; Tania, Reader del grupo y Contributor solo sobre el servidor PostgreSQL; Adriana, Reader. Ignacio e Ivonne conservan sus roles de Key Vault, y Owner queda solo en la cuenta dueña de la suscripción. Corrección prevista después de la defensa: crear un usuario de base de datos con permisos mínimos para la API (ver H-17). Identidades de máquina acotadas: `id-gatobyte-api` (AcrPull y Key Vault Secrets User) e `id-gatobyte-github` (AcrPush, Contributor solo sobre la Container App, Key Vault Secrets User y un rol propio que solo crea y borra reglas de firewall de PostgreSQL). Abierto: la API usa la cuenta de administración de la base en lugar de un usuario con permisos limitados. |

## 5. Hallazgos abiertos

| # | Hallazgo | Gravedad | Responsable | Estado |
|---|---|---|---|---|
| H-8 | `--forwarded-allow-ips='*'` en el `CMD` (`dengue-malaria-prediccion/Dockerfile:46`) hacía que uvicorn usara el **primer** valor de `X-Forwarded-For`, que escribe el cliente, y permitía evadir el límite de login por IP. | Media | Ivonne | **Resuelto en el código**: la API cuenta desde el final de la cabecera (`dengue-malaria-prediccion/app/core/ip_cliente.py:12-20`, `dengue-malaria-prediccion/app/api/routes/auth.py:101`), nginx envía la cabecera (`dengue-malaria-prediccion/frontend/nginx.conf:29`) y hay pruebas con IP falsa (`dengue-malaria-prediccion/tests/api/test_limite_login.py:166-185`). **Pendiente de Azure:** comprobar cuántos proxies hay delante de la API y ajustar `PROXIES_DE_CONFIANZA`; con más de uno y el valor 1, todos los usuarios comparten IP y 20 fallos bloquean a todos. |
| H-10 | Límite de intentos en memoria: con varias réplicas, cada una cuenta por separado. | Media | Ignacio | **Resuelto con 1 réplica** (confirmado por Ignacio el 2026-12-16; ver control 22). Si se vuelve a escalar, hace falta un almacén compartido. |
| H-11 | Datos de prueba con forma de clave AWS y de `SECRET_KEY` (`dengue-malaria-prediccion/tests/test_revision_seguridad.py:140,142`) que disparan gitleaks. | Baja | Ivonne | **Abierto**: confirmar con el autor que son inventados y reemplazarlos por valores claramente ficticios. |
| H-12 | Postgres local publicado en todas las interfaces (`dengue-malaria-prediccion/docker-compose.yml:33`). | Baja | Ignacio | **Abierto**. |
| H-13 | Acciones de GitHub fijadas por etiqueta y no por SHA. | Baja | Ignacio | **Abierto**. |
| H-14 | Comentarios del código que todavía nombran Render (`dengue-malaria-prediccion/app/core/cabeceras_seguridad.py:4`, `dengue-malaria-prediccion/app/core/limite_intentos.py:8,13`). | Baja | Ivonne | **Resuelto** el 2026-12-16 (Ignacio, en IGNACIO-8): los comentarios nombran Azure Container Apps. |
| H-15 | La regla de 32 caracteres de `SECRET_KEY` no se aplicaba con `ENVIRONMENT=Production` (mayúscula) y la API arrancaba con una clave corta. | Media | Ivonne | **Resuelto**: `dengue-malaria-prediccion/app/core/config.py:54` normaliza con `.strip().lower()`; pruebas en `dengue-malaria-prediccion/tests/test_security_secreto.py:26-39`. También se quitó `passlib`, se fijó `bcrypt==5.0.0` y `security.py` usa `get_settings()`. |
| H-16 | `vite 8.3.5` con un aviso crítico (solo en desarrollo). | Media | Adriana | **Resuelto**: `vite 8.3.7`. |
| H-17 | La API usa el usuario administrador de Postgres y los integrantes tenían rol Owner (control 29). | Media | Ignacio | **Abierto en parte** (confirmado por Ignacio el 2026-12-16). Los roles de los integrantes se redujeron el 2026-12-17. Falta, después de la defensa, el usuario de base de datos con permisos mínimos. |
| H-18 | El firewall de Postgres permite las IP del equipo para desarrollo y la regla de servicios de Azure (control 27). | Baja | Ignacio | **Abierto** (confirmado por Ignacio el 2026-12-16). Después de la defensa: quitar las reglas por IP y revisar la regla de servicios de Azure. |

## 6. Límites de esta revisión

- No se hicieron pruebas de penetración ni de carga.
- La configuración real de Azure se revisó solo en parte y desde fuera, el 2026-12-16 (controles 18, 20, 27 y 28). El estado de los controles 18, 20, 22, 27, 28 y 29 lo confirmó Ignacio el 2026-12-16; la réplica única (22) se verificó además en el portal de Azure el 2026-12-17, y los permisos (29) no se verificaron de forma independiente. Sigue pendiente de verificar en Azure `PROXIES_DE_CONFIANZA` (control 9, H-8).
- No se escanearon imágenes de Docker en esta revisión.
- gitleaks detecta patrones conocidos: un secreto con un formato inusual podría no detectarse.

## 7. Firma del equipo

Solo firma quien haya leído la revisión completa. Firmar no significa que todo cumpla: la firma A deja constancia de lo que sigue abierto. Todas las firmas están en blanco.

### Firma A: código y repositorio

Cubre las secciones 2 a 6 salvo los controles PENDIENTE DE AZURE. Al firmar se deja constancia de que siguen **abiertos** los hallazgos H-11, H-12, H-13 y H-14, y de que H-10 depende de Azure. *(Nota de Ignacio, 2026-12-16, posterior a la firma de Adriana: H-14 se resolvió ese día.)* H-8 está resuelto en el código, con la comprobación de `PROXIES_DE_CONFIANZA` pendiente de Azure; H-15 y H-16 están resueltos.

| Integrante | Revisó | Fecha | Firma |
|---|---|---|---|
| Ignacio Retamozo Torrez | | | |
| Tania Pérez | | | |
| Ivonne Colque | Sí | 2026-12-17 | Ivonne Colque |
| Adriana Rocha Vedia | Sí | 2026-12-16 | Adriana Rocha Vedia |
| Dilan Mamani Pamuri | Sí | 2026-12-17 | Dilan Mamani Pamuri |

### Firma B: despliegue en Azure

Solo se firma cuando se verifiquen los controles PENDIENTE DE AZURE (18, 20, 22, 27, 28 y 29), se cierre H-10 y se compruebe `PROXIES_DE_CONFIANZA` (H-8, control 9).

*Estado al 2026-12-16 (nota de Ignacio, nadie ha firmado esta parte):* verificados 18, 20, 27 y 28; siguen abiertos 22 y 29, H-10 y la comprobación de `PROXIES_DE_CONFIANZA`.

*Nota del 2026-12-17, posterior a las firmas y sin cambiar el texto firmado:* H-10 quedó resuelto con 1 réplica (control 22, verificado en el portal de Azure). Siguen abiertos el control 29, H-17, H-18 y la verificación de `PROXIES_DE_CONFIANZA` (control 9, H-8).

| Integrante | Revisó | Fecha | Firma |
|---|---|---|---|
| Ignacio Retamozo Torrez | | | |
| Tania Pérez | | | |
| Ivonne Colque | | | |
| Adriana Rocha Vedia | | | |
| Dilan Mamani Pamuri | | | |

---

## Anexo: revisión anterior (2026-10-26, Render)

Se conserva como registro histórico. Describe el despliegue en Render/Neon, que ya no es el destino previsto. Sus firmas corresponden a esa revisión y no a la actual.

| # | Hallazgo | Gravedad | Estado en esa fecha |
|---|---|---|---|
| H-1 | `python-multipart 0.0.9`: DoS al leer formularios. | Media | Resuelto (`0.0.31`, `starlette 1.10.0`). |
| H-2 | `python-jose 3.3.0` con avisos sin corrección. | Baja | Resuelto (migración a PyJWT 2.15.1). |
| H-3 | Sin límite de intentos de login. | Media | Resuelto (`app/core/limite_intentos.py`: 5 por correo y 20 por IP en 15 min, respuesta 429). |
| H-4 | nginx sin cabeceras de seguridad. | Baja | Resuelto (`frontend/nginx.conf`). |
| H-5 | Refresh token en `sessionStorage`. | Baja | Aceptado (mitigado por la CSP, el access token solo en memoria y los refresh revocables). |
| H-6 | Predicciones y alertas inmutables solo en el código. | Baja | Aceptado (NFR-009 pide inmutabilidad de aplicación). |
| H-7 | Imágenes de Docker sin escanear. | Baja | Resuelto (Trivy: 0 graves o críticas tras pasar a `nginx:1.30-alpine`). |
| H-8 | `--forwarded-allow-ips='*'`. | Baja | Aceptado para Render. Reabierto en la revisión de 2026-12-16 y **resuelto en el código** (ver sección 5). |
| H-9 | Sin `Strict-Transport-Security`. | Baja | Resuelto y verificado en Render. |

Firmas de esa revisión (2026-10-26): Ignacio Retamozo Torrez, Tania Pérez, Ivonne Colque, Adriana Rocha Vedia y Dilan Mamani Pamuri.
