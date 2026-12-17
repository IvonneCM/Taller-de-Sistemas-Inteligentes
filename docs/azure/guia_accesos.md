# Accesos del equipo a Azure

Para **quien tiene la suscripción Azure for Students**. Toma unos 20 minutos.
Escrita el 2026-12-16; **todavía no se ejecutó**. Si algo no coincide con el
portal, manda una captura antes de improvisar.

**Solo hay que crear un grupo de recursos y dar acceso.** La base de datos, la
API y todo lo demás lo crea el equipo dentro de ese grupo.

**Terminado cuando:** los 5 integrantes entran a `rg-gatobyte-prod` desde su
propia cuenta.

Nadie más necesita activar Azure for Students ni poner tarjeta: cada uno entra
con su propia cuenta de Microsoft. Todo lo que se cree dentro del grupo gasta el
crédito de esta suscripción.

## 1. Ver las regiones permitidas

En <https://portal.azure.com>: **Policy** → **Assignments** → **Allowed resource
deployment regions**. Copia la lista de ubicaciones y mándala al equipo.

## 2. Registrar los proveedores

No crea nada ni cuesta. Solo se puede hacer con permisos sobre la suscripción,
así que el resto del equipo no podrá. Abre Cloud Shell (icono `>_`, modo Bash,
sesión sin cuenta de almacenamiento) y pega:

```bash
for p in Microsoft.App Microsoft.ContainerRegistry Microsoft.DBforPostgreSQL \
  Microsoft.KeyVault Microsoft.Web Microsoft.ManagedIdentity \
  Microsoft.OperationalInsights Microsoft.Insights Microsoft.AlertsManagement \
  Microsoft.Storage Microsoft.Network; do
  az provider register --namespace "$p"
done
```

Sin Cloud Shell: **Subscriptions** → la suscripción → **Resource providers** →
buscar cada uno → **Register**.

## 3. Crear el grupo de recursos

**Resource groups** → **Create** → nombre `rg-gatobyte-prod`, en una región de la
lista del paso 1 (Brazil South si está; si no, East US 2).

## 4. Dar acceso a los otros 4

En `rg-gatobyte-prod` → **Access control (IAM)** → **Add** → **Add role
assignment**:

1. **Role:** el de la tabla. **No se asigna Owner a los integrantes.**
2. **Members:** **Select members** → escribe el correo. Si no está en el
   directorio, eso lo invita y le llega un correo.
3. **Review + assign**.

Roles vigentes desde el 2026-12-17, según la tarea de cada uno:

| Integrante | Rol | Sobre qué |
|---|---|---|
| Ignacio (infraestructura) | Contributor | El grupo |
| Ignacio | Key Vault Secrets Officer | `kv-gatobyte-gb26` |
| Ivonne (despliegues) | Reader | El grupo |
| Ivonne | Container Apps Contributor | `ca-gatobyte-api` |
| Ivonne | AcrPush | `acrgatobytegb26` |
| Ivonne | Key Vault Secrets User | `kv-gatobyte-gb26` |
| Tania (datos) | Reader | El grupo |
| Tania | Contributor | `psql-gatobyte-gb26` |
| Adriana (demo y pruebas) | Reader | El grupo |

Dilan es Owner por ser el dueño de la suscripción. Los roles sobre un recurso se
asignan cuando ese recurso ya existe. Antes del 2026-12-17 los otros cuatro
tenían Owner del grupo.

Si el portal no deja invitar (algunas universidades lo bloquean), manda el
mensaje de error. No compartas tu contraseña.

## 5. Cada integrante: aceptar y comprobar

1. Abre el correo de invitación y acéptalo (revisa spam).
2. Entra a <https://portal.azure.com> con ese correo y configura la verificación
   en dos pasos (Azure la exige).
3. Si no ves el grupo: engranaje → **Directories + subscriptions** → cambia al
   directorio de la suscripción.
4. Abre `rg-gatobyte-prod` y manda una captura.

| Integrante | Ve el grupo |
|---|---|
| Ignacio | [x] |
| Tania | [x] |
| Ivonne | [x] |
| Adriana | [x] |
| Dilan | [x] |

Confirmado por Ignacio el 2026-12-16: los cinco acceden a `rg-gatobyte-prod`.
La región elegida es West US (East US 2 y West US 2 fueron rechazadas al crear; ver el
[contrato de infraestructura](contrato_infraestructura.md)).

## Al terminar el proyecto

Borrar `rg-gatobyte-prod` y quitar a los invitados.

## Referencias

- [Dar roles a usuarios externos](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-external-users)
- [Proveedores de recursos](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/resource-providers-and-types)
- [MFA obligatoria](https://learn.microsoft.com/en-us/entra/identity/authentication/concept-mandatory-multifactor-authentication)
