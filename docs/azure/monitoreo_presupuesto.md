# Monitoreo y presupuesto en Azure

Diseño del 2026-12-16 (NFR-003). **Todavía no se ejecutó.** Los nombres salen del
[contrato de infraestructura](contrato_infraestructura.md).

**Terminado cuando:** llega un aviso de prueba al correo del equipo.

## Parte 1: antes de crear cualquier otro recurso

Requiere solo el acceso a `rg-gatobyte-prod`
([guía de accesos](guia_accesos.md)).

### 1.1 Grupo de acción (quién recibe los avisos)

1. **Monitor** → **Alerts** → **Action groups** → **Create**.
2. Grupo de recursos `rg-gatobyte-prod`, nombre `ag-gatobyte`, nombre corto
   `gatobyte`.
3. **Notifications:** tipo *Email*, una fila por integrante.
4. Guardar. Cada persona recibe un código y debe **verificar su correo en los 30
   minutos siguientes**; si no, no le llegarán avisos. Hacerlo con el equipo
   conectado.
5. Abrir el grupo → **Test**. Llega un correo con «Test» en el asunto. Guardar
   una captura como evidencia.

### 1.2 Presupuesto

`rg-gatobyte-prod` → **Budgets** → **Add**, con el grupo como alcance (no hace falta
permiso sobre la suscripción):

- Nombre `budget-gatobyte`, USD **10**, reinicio mensual.
- Avisos con gasto real al 50 %, 80 % y 100 %, y previsto al 100 %.
- Destinatarios: `ag-gatobyte`.

**Puede que no funcione.** La
[documentación de Cost Management](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/understand-cost-mgt-data)
pone Azure for Students entre las ofertas **no** admitidas, mientras que la del
[Education Hub](https://learn.microsoft.com/en-us/azure/education-hub/navigate-costs)
dice que los estudiantes pueden crear presupuestos. Hay que probarlo y anotar
aquí el resultado.

**Resultado (2026-12-16, Ignacio):** `ag-gatobyte` y `budget-gatobyte` se crearon
sin error en `rg-gatobyte-prod`, y llegó el correo. El botón **Test** del grupo
de acción falló con `{"code":"Conflict","message":"Free subscription not
supported"}`: no se pudo usar para la evidencia. La causa no está verificada en
la documentación de Microsoft; se supone una limitación de las suscripciones
gratuitas. Como sustituto, usar un aviso real (por ejemplo, el del presupuesto o
una regla de alerta sobre el registro de actividad).

Aunque funcione, **un presupuesto solo avisa: no detiene nada**. Se evalúa una
vez al día y los datos de costo pueden llegar con retraso.

### 1.3 Revisión manual (siempre, funcione o no el presupuesto)

Cada lunes, quien tiene la suscripción mira lo gastado en el
[Education Hub](https://portal.azure.com/#view/Microsoft_Azure_Education/EducationMenuBlade/~/overview)
y se lo pasa a Ignacio, que lo anota.

| Fecha | Gastado (USD) | Observación |
|---|---|---|
| | | |

Si el mes pasa de USD 10 o el total de USD 25, se busca la causa y se apaga o
borra lo que sobre antes de seguir.

## Parte 2: cuando la API exista

### 2.1 Registros

`log-gatobyte` con **tope diario de 0,20 GB** (se había diseñado 0,15), para no
pasar de los 5 GB gratuitos al mes; solo se supera si llega al tope todos los días. `ca-gatobyte-api` envía allí su salida; la API ya registra cada
petición con un identificador y sin datos sensibles. No hace falta cambiar
código.

### 2.2 Alertas permanentes (no despiertan la API)

Métricas de `ca-gatobyte-api`, con `ag-gatobyte` como destino:

| Alerta | Condición |
|---|---|
| Errores del servidor | *Requests* con código 5xx, más de 5 en 5 minutos |
| Reinicios | *Replica Restart Count* mayor que 3 |

Solo detectan fallos cuando alguien usa la API o el contenedor se cae al
arrancar. Las alertas por métrica tienen 10 series gratis al mes.

### 2.3 Prueba de disponibilidad (solo la semana de la defensa)

En `appi-gatobyte` (basado en `log-gatobyte`) → **Availability** → **Add Standard
test**:

- URL: `<dirección de la API>/health/ready` (responde 503 si la base no
  contesta).
- **Una** ubicación y el intervalo más largo que ofrezca el portal.
- Abrir la regla de alerta creada y asignarle `ag-gatobyte`; sin ese paso solo
  avisa dentro del portal.

Microsoft recomienda 5 ubicaciones; se usa 1 para ahorrar, aceptando algún aviso
falso. La API no lleva el SDK de Application Insights: este recurso solo hace la
prueba desde fuera.

**Probar la alerta:** editar la prueba para que apunte a `/health-prueba`, esperar
el correo y volver a `/health/ready`. Al terminar la semana, desactivar la prueba.

**Por qué no dejarla siempre:** cada consulta despierta la API, que tarda unos
minutos en volver a apagarse. Estimación con una consulta cada 15 minutos durante
todo un mes: hasta unos USD 9 (casi todo cómputo que supera el cupo gratuito).
Una sola semana cuesta menos de USD 1.

## Cuánto debería costar

Cupos gratuitos según la
[página de Azure for Students](https://azure.microsoft.com/en-us/free/students).
Los marcados «12 meses» cuentan desde que se activó la cuenta.

| Recurso | Gratis | Precio fuera del cupo (East US 2) |
|---|---|---|
| PostgreSQL B1ms | 750 h al mes y 32 GB, 12 meses | USD 0,017 por hora (Brasil Sur: 0,035) |
| Container Registry Standard | 100 GB, 12 meses | unos USD 20 al mes |
| Container Apps | 180.000 vCPU-s y 360.000 GiB-s al mes (unas 100 h activas con 0,5 vCPU y 1 GiB) | USD 0,000024 por vCPU-s y 0,000003 por GiB-s |
| Static Web Apps Free | Siempre | |
| Registros | 5 GB al mes | |
| Prueba de disponibilidad | No | USD 0,0005 por ejecución (Brasil Sur: 0,001) |

Precios consultados en la
[lista oficial de precios](https://prices.azure.com/api/retail/prices) el
2026-12-16. Los USD 10 y 25 de esta página son límites que fija el equipo, no
de Azure.

**El día de la defensa:** poner el mínimo de réplicas en 1 para evitar la demora
del primer acceso, y volver a 0 al terminar.
