# Experimento: predicción mensual de brotes de dengue con datos históricos

Predice, al cierre de un mes, si el mes siguiente será de brote en los 4
municipios piloto. Datos del SNIS (2005-2021) y clima de NASA POWER.

**No modifica el modelo semanal, la API ni la interfaz.**

El protocolo, los resultados, el cruce con la OPS y las limitaciones están en
un solo lugar: [docs/task_034_validacion_retrospectiva.md](../../../docs/task_034_validacion_retrospectiva.md).

## Qué hay aquí

| Archivo | Qué es |
|---|---|
| `preparar_datos.py` | Descarga casos y clima, arma `datos/panel_mensual.csv` |
| `experimento.py` | Canal endémico, reglas, XGBoost, AutoML, métricas y SHAP |
| `verificar.py` | 4 pruebas contra fuga de información (se corre a mano, no entra en la CI) |
| `cruce_ops.py` | Compara los casos del SNIS con lo reportado a la OPS |
| `resultados/` | Métricas en JSON, cruce en CSV y los dos gráficos |

## Reproducir

Desde esta carpeta, con el `.venv` del proyecto:

```powershell
$py = "..\..\..\.venv\Scripts\python.exe"
& $py preparar_datos.py                  # opcional: el panel ya está
& $py verificar.py -v
& $py experimento.py                     # serie principal, ~3-5 min
& $py experimento.py --solo-nuevo-2019   # sensibilidad
& $py cruce_ops.py                       # descarga ~55 MB
```
