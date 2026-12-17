# Tiempo de `GET /zonas/riesgo` en Azure (DILAN-1, NFR-004)

Comando: `python scripts/prueba_carga_azure.py autoridad@demo.local`
25 usuarios simultáneos durante 60 s, desde una laptop del equipo (incluye el tiempo de red),
contra la API de Azure con los datos de demostración. Meta: p95 < 2 s sin errores.

| Momento | Commit en Azure | Peticiones ok | Errores | p50 | p95 | Máx. | Resultado |
|---|---|---|---|---|---|---|---|
| Antes, sin caché (2026-12-17, 00:14) | `ab6ed8e` | 954 | 0 | 1487 ms | 2448 ms | 5069 ms | No cumple |
| Después, con caché (2026-12-17) | `3d41e6f` | 1219 | 0 | 1194 ms | 1707 ms | 2110 ms | **Cumple** |

Es una corrida por momento: entre corridas puede haber variación por la red.
