# Plan de apagado después de la defensa

Escrito el 2026-12-16 (IGNACIO-9). **Todavía no se ejecutó.** Los nombres salen del
[contrato de infraestructura](contrato_infraestructura.md). Responsable de ejecutarlo:
**Ignacio** (Contributor del grupo); si no está, **Dilan** (Owner por la suscripción).
Desde el 2026-12-17 los demás tienen solo los permisos de su tarea y no pueden borrar el
grupo (ver [guía de accesos](guia_accesos.md), §4).

**Terminado cuando:** `rg-gatobyte-prod` ya no existe y nada sigue cobrando crédito.

## Antes de apagar (obligatorio)

1. **Respaldo de la base.** Tania guarda un `pg_dump` con los datos de demostración
   **fuera de Azure** (TANIA-5). No se apaga nada hasta que exista y se haya probado
   restaurarlo.
2. **Material de la demo.** Adriana ya guardó las capturas y el video (ADRIANA-6).
3. **Etiqueta v1.0** creada en Git y que coincide con lo desplegado (TODOS-3).
4. **Pasar el sistema a modo mínimo**, si se quiere conservar unos días la demo:
   réplicas mínimas de la API en 0 y prueba de disponibilidad desactivada.

## Qué se detiene y qué se borra

| Recurso | Qué hacer | Por qué |
|---|---|---|
| `appi-gatobyte` (prueba de disponibilidad) | **Desactivar la prueba primero** | Cada consulta despierta la API y cobra |
| `ca-gatobyte-api`, `cae-gatobyte` | Borrar | Dejan de cobrar cómputo |
| `psql-gatobyte-gb26` | **Detener** (se vuelve a encender solo a los 7 días) o **borrar** | Es lo que más cuesta; detenido sigue cobrando el disco |
| `acrgatobytegb26` | Borrar | Se cobra por día aunque esté vacío |
| `kv-gatobyte-gb26` | Borrar (queda en borrado suave unos días) | Libera el nombre global |
| `swa-gatobyte-web` | Borrar | Es gratis, pero evita una interfaz huérfana |
| `log-gatobyte`, `ag-gatobyte`, `budget-gatobyte` | Borrar al final | Se necesitan hasta confirmar que no hay gasto |

**Lo más simple y seguro:** borrar el grupo completo; elimina todo lo de la tabla de
una vez y no deja nada cobrando.

## Pasos

Desde Cloud Shell (Bash), **después** de confirmar los respaldos:

```bash
# 1. Detener la base si solo se quiere pausar (no la borra)
az postgres flexible-server stop -g rg-gatobyte-prod -n psql-gatobyte-gb26

# 2. Bajar la API a cero réplicas (no cuesta, no borra)
az containerapp update -g rg-gatobyte-prod -n ca-gatobyte-api --min-replicas 0

# 3. Borrar todo el proyecto (NO tiene vuelta atrás)
az group delete -n rg-gatobyte-prod --yes
```

Equivalente en el portal: `rg-gatobyte-prod` → **Delete resource group** → escribir el
nombre para confirmar.

Después:

1. Quitar a los 4 integrantes que sigan como invitados en la suscripción (lo hace el
   dueño: Access control del grupo ya no existe, pero revisar **Users** del directorio).
2. Borrar de GitHub los secretos `AZURE_STATIC_WEB_APPS_API_TOKEN` y los de Azure, y las
   variables `AZURE_*`, `ACR_NAME`, `CONTAINERAPP_NAME`, `VITE_API_URL`.
3. Volver a apuntar el secreto `DATABASE_URL` de la predicción semanal a una base viva o
   **desactivar el workflow** `prediccion_semanal.yml`; si no, fallará cada lunes.
4. Revisar en el [Education Hub](https://portal.azure.com/#view/Microsoft_Azure_Education/EducationMenuBlade/~/overview)
   que el gasto del día siguiente sea cero y anotarlo en la tabla de §1.3 de
   [monitoreo_presupuesto.md](monitoreo_presupuesto.md).

## Qué no se puede recuperar

Borrar el grupo borra la base, los registros y los secretos. Lo único que sobrevive es lo
que está en Git, en el `pg_dump` y en el material de la demo.
