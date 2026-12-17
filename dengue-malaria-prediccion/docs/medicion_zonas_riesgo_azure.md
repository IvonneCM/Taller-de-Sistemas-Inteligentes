# Tiempo de `GET /zonas/riesgo` en Azure (DILAN-1, NFR-004)

Comando: `python scripts/prueba_carga_azure.py autoridad@demo.local`
25 usuarios simultáneos durante 60 s, desde una laptop del equipo (incluye el tiempo de red),
contra la API de Azure con los datos de demostración. Meta: p95 < 2 s sin errores.

| Momento | Commit en Azure | Peticiones ok | Errores | p50 | p95 | Máx. | Resultado |
|---|---|---|---|---|---|---|---|
| Antes, sin caché (2026-12-17, 00:14) | `ab6ed8e` | 954 | 0 | 1487 ms | 2448 ms | 5069 ms | No cumple |
| Después, con caché (2026-12-17) | `3d41e6f` | 1219 | 0 | 1194 ms | 1707 ms | 2110 ms | **Cumple** |

Es una corrida por momento: entre corridas puede haber variación por la red.

## Prueba por niveles de usuarios (TASK-033, Adriana, 2026-12-17)

Condiciones: 2026-12-17, entre 09:34 y 09:53 (hora de Bolivia); `GET /zonas/riesgo`;
60 s por nivel; desde la computadora de Adriana en Bolivia (incluye el tiempo de
red); API en West US con mínimo 1 y máximo 1 réplica; script
`scripts/prueba_carga_azure.py`. Datos: los de demostración; la app en Azure
mostraba 28 zonas con predicción el 2026-12-16.

La 1.ª corrida con 25 usuarios usó la versión anterior del script, que no
capturaba `IncompleteRead`, y cayó. La 2.ª y la 3.ª usaron la versión que cuenta
`IncompleteRead` como error y sigue midiendo.

| Usuarios | Peticiones ok | p50 | p95 | Máx. | Errores |
|---|---|---|---|---|---|
| 1 | 47 | 1218 ms | 1446 ms | 1532 ms | 0 |
| 5 | 238 | 1207 ms | 1433 ms | 1535 ms | 0 |
| 10 | 465 | 1263 ms | 1474 ms | 1844 ms | 0 |
| 25 (1.ª corrida) | No terminó: una respuesta cortada hizo caer el script | | | | |
| 25 (2.ª corrida) | 1120 | 1378 ms | 1564 ms | 3150 ms | 3 `IncompleteRead` (0,3 %) |
| 25 (3.ª corrida) | 1097 | 1390 ms | 1690 ms | 4064 ms | 1 `IncompleteRead` (0,1 %) |

**Conclusión.** El p95 queda por debajo de 2 s en todos los niveles que
terminaron. Con 25 usuarios **hubo errores**: respuestas cortadas
(`IncompleteRead`) en el 0,3 % y el 0,1 % de las peticiones de la 2.ª y 3.ª
corrida, y la 1.ª corrida no terminó por la misma causa. No se determinó el
origen: puede ser la red del cliente o la API. Con 1, 5 y 10 usuarios no hubo
errores.

**Alcance frente a NFR-004.** NFR-004 pide p95 < 2 s en consultas de mapas de
calor y listados de riesgo "para conjuntos de hasta 350 municipios". Esta prueba
mide solo `GET /zonas/riesgo` y con los datos de demostración cargados en Azure,
no con 350 municipios. Cumple la cifra de p95 en esas condiciones; no demuestra
el comportamiento con 350 municipios.

**No se compara directamente con la medición de octubre** (TASK-033, 2026-10-26):
aquella fue local, con 350 municipios simulados de ~300 vértices y sin red de
por medio. Cambian a la vez los datos, la infraestructura y la red, y en
diciembre la API ya tiene la caché de DILAN-1.
