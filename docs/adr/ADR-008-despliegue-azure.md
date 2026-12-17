# ADR-008: Azure como plataforma de despliegue

- **Estado:** Propuesto. Pasa a Aceptado cuando `GET /health` responda 200 desde la
  API en Azure (IGNACIO-4) y el equipo lo apruebe.
- **Fecha:** 2026-12-16
- **Decisores:** Ignacio (infraestructura). Pendiente de comunicar al equipo.
- **Reemplaza a:** [ADR-006](./ADR-006-despliegue-render-neon.md) (Render + Neon), **cuando
  Azure esté en operación**. Hasta entonces ADR-006 sigue siendo el despliegue vigente.
- **Relacionado:** `docs/azure/contrato_infraestructura.md`,
  `docs/azure/monitoreo_presupuesto.md`, `docs/azure/guia_accesos.md`,
  `docs/azure/plan_apagado.md`, `docs/reentrenamiento_y_version_modelo.md` §4, ADR-001.

## Contexto

El equipo decidió llevar el sistema completo a Azure para la defensa. Condiciones:

- La suscripción es **Azure for Students** de un solo integrante, con un crédito
  máximo de **USD 100** para todo el proyecto. Ese integrante solo creó el grupo de
  recursos `rg-gatobyte-prod` y dio rol Owner sobre el grupo a los otros cuatro; el
  resto de los recursos los crea el equipo dentro del grupo.
- Hay que ser austero: cada recurso cuenta contra ese crédito.
- La suscripción **rechaza** crear recursos en algunas regiones aunque el portal las
  ofrezca. PostgreSQL se rechazó en East US 2 y West US 2; West US fue la única que
  aceptó. Cada recurso nuevo puede tener la suya.
- Se mantiene ADR-001 (PostgreSQL 16 + PostGIS) y las tres imágenes del `Dockerfile`.

## Alternativas consideradas

1. **Quedarse en Render + Neon (ADR-006).** Es gratis, pero la API se duerme y Neon
   gratuito es muy pequeño y se suspende. No cumple el objetivo del equipo de cerrar el
   despliegue en Azure.
2. **Máquina virtual con `docker compose`.** Replica lo local, pero exige mantener el
   sistema operativo y los parches, y cobra por hora aunque nadie use el sistema.
3. **App Service.** Más simple que contenedores, pero el plan de pago está siempre
   encendido; no se consultó su precio exacto porque no ofrece escala a cero.
4. **AKS (Kubernetes).** Demasiado para un proyecto universitario y con un costo base
   que no cabe en el crédito.
5. **Container Apps + PostgreSQL Flexible Server + Static Web Apps (elegida).**

## Decisión

Todo dentro de `rg-gatobyte-prod`, región **West US** salvo que un servicio no se
ofrezca ahí (la interfaz):

| Pieza | Servicio |
|---|---|
| Base de datos | PostgreSQL 16 Flexible Server, Burstable B1ms, 32 GB, con PostGIS, acceso público con firewall |
| API | Azure Container Apps (Consumption), escala de 0 a 2 réplicas |
| Imágenes | Container Registry (SKU Basic) |
| Secretos | Key Vault con permisos por roles (RBAC), leídos por identidad administrada |
| Interfaz | Static Web Apps, plan Free, en la región que la suscripción acepte |
| Predicción semanal | GitHub Actions (como en ADR-006), contra la base de Azure |
| Despliegue | GitHub Actions con inicio de sesión sin contraseña (identidad federada) |
| Monitoreo | Log Analytics con tope diario, grupo de acción por correo, presupuesto de USD 10 al mes |

Nombres, variables y direcciones están en `docs/azure/contrato_infraestructura.md`; si
algo cambia, se cambia allí primero.

## Justificación

- **Escala a cero.** La API solo cobra cómputo cuando recibe tráfico; coincide con un
  sistema que se usa en demostraciones y una predicción semanal.
- **Misma imagen que en local y en Render.** No hay archivos propios del proveedor; el
  `CMD` del `Dockerfile` ya migra con `RUN_MIGRATIONS=1`.
- **Los modelos van dentro de la imagen `api`** (el `Dockerfile` copia `app/`, que
  incluye `app/ml/artifacts`), así que no hace falta almacenamiento aparte.
- **Sin secretos en el repositorio.** La API los lee del Key Vault con una identidad
  que solo tiene los roles AcrPull y Key Vault Secrets User.

## Consecuencias

- **Costo (estimado, a verificar con el gasto real).** La base B1ms en West US cuesta
  USD 0,022 por hora de lista, unos USD 16 al mes, más disco y copias. El registro Basic
  se estima en unos USD 5 al mes. Estos dos son lo que más pesa; el límite que fijó el
  equipo es USD 10 al mes y USD 25 en total, y el crédito del curso es USD 100. La base
  sola puede pasar el límite mensual: se revisa el gasto cada lunes
  (`monitoreo_presupuesto.md`, §1.3) y se detiene o se borra lo que sobre.
- **Un presupuesto solo avisa, no detiene nada.**
- **Arranque en frío.** La primera petición tras un rato sin uso tarda más. El día de
  la defensa se sube el mínimo de réplicas a 1 y se baja al terminar.
- **Acceso a la base.** Acceso público con firewall y una regla que permite servicios
  de Azure (de cualquier cliente); la protección es la contraseña y TLS. Se acepta para
  un proyecto con datos agregados y sin pacientes (REQ-020). Debe constar en la revisión
  de seguridad (DILAN-4).
- **Roles.** Los cinco integrantes son Owner del grupo. Entre ellos IAM no separa nada;
  lo que sí se acota son las identidades de máquina.
- **La interfaz puede quedar en otra región** que la API: Static Web Apps no se ofrece
  en West US. No cambia el diseño, pero hay que encontrar una región aceptada.
- **Tareas ajenas a la infraestructura que dependen de esto:** `DATABASE_URL` del
  repositorio apunta hoy a Neon y la imagen `ml` no incluye el CSV que lee el job semanal
  (ver `reentrenamiento_y_version_modelo.md` §4).
- **Dónde está cada cosa de ADR-006 hasta el cambio.** Render y Neon siguen
  funcionando y son el despliegue vigente hasta que la demostración en Azure esté
  ensayada dos veces (TODOS-1).

## Qué hay que actualizar cuando Azure pase a ser el despliegue vigente

IGNACIO-8 se cierra con este cambio. Hasta entonces los documentos siguen describiendo
Render + Neon, que es lo cierto hoy:

- ADR-006: estado «Reemplazado por ADR-008»; índice de `docs/adr/README.md`.
- `README.md` (líneas «Despliegue»), `design.md` §1, §6, §8 y §10, `tasks.md`.
- `docs/arquitectura_actual.md`, `docs/controles_seguridad.md`, `docs/revision_seguridad.md`,
  `docs/guion_demo_y_plan_b.md`, `docs/risk_register.md`, `docs/limitaciones_informe_final.md`.
- Diagramas C4 en `docs/c4/` (las imágenes `.svg` y `.png`) y su `README.md`.
- `docs/guia_despliegue_render_neon.md`: dejar un aviso al inicio, como se hizo con la
  de Railway.
- `.github/workflows/prediccion_semanal.yml`: secreto `DATABASE_URL`.
- `CLAUDE.md` y `.github/copilot-instructions.md`: línea «Despliegue».

## Pendiente de decisión del equipo

- **ADR-007** (catálogo ampliado) sigue en estado *Propuesto*, pero la demostración ya
  lo usa (`seed_demo --todos-los-municipios`) y TANIA-2 lo pide. Hay que aceptarlo o
  rechazarlo de forma explícita antes de la defensa.
