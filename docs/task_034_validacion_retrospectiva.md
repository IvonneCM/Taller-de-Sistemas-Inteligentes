# TASK-034: Validación retrospectiva contra brotes en la zona piloto

Referencias: NFR-001 (precisión espacial), NFR-002 (anticipación), REQ-016.
Código y datos: [`dengue-malaria-prediccion/experimentos/dengue_mensual_snis/`](../dengue-malaria-prediccion/experimentos/dengue_mensual_snis/).

> Son resultados de un piloto en 4 municipios, sobre 2019-2021. No son
> garantías generales ni describen el desempeño en 2026.

## 1. Resumen

| Pregunta | Respuesta |
|---|---|
| ¿Se detectan brotes históricos? | Sí: **36 de 47** (sensibilidad 76,6 %) |
| ¿Se cumple NFR-001, precisión ≥ 75 %? | **No.** Precisión de **55,4 %** (36 aciertos en 65 alertas) |
| ¿Se cumple NFR-002, anticipación ≥ 2 semanas? | **No se puede afirmar** con datos mensuales (sección 6) |
| ¿Se avisan brotes que empiezan de cero? | **10 de 18** |
| ¿Supera a las reglas simples? | Mejores PR-AUC y F1, pero **la ventaja no es estadísticamente concluyente** |

## 2. Qué se validó

No existe en el proyecto un registro de brotes confirmados por la autoridad.
Por eso se define brote con un **canal endémico**: un municipio-mes es de brote
si tiene

1. más casos que el cuartil 3 de ese mismo mes en los 7 años anteriores, **y**
2. al menos 5 casos.

El modelo validado es un **XGBoost mensual nuevo**: al cierre del mes *t*
predice si *t+1* será de brote, con casos recientes, canal endémico, mes y
clima. **No es el modelo semanal que opera en la aplicación**, que sigue sin
validación contra brotes.

## 3. Datos

- **Casos:** SNIS, por municipio y mes, 2005-2021, recopilados en
  [mauforonda/vigilancia-epidemiologica](https://github.com/mauforonda/vigilancia-epidemiologica)
  (commit fijado en `datos/commit_snis.txt`). Son **casos reportados**, que
  incluyen sospechosos.
- **Clima:** NASA POWER (reanálisis), mensual.
- **Desarrollo:** 2012-2018, 336 municipio-meses, 68 brotes.
- **Prueba:** 2019-2021, 144 municipio-meses, 47 brotes. No se usó para elegir
  hiperparámetros ni umbrales.

### Cruce con la fuente oficial

Casos anuales del SNIS contra lo reportado por Bolivia a la OPS
([OpenDengue V1.4](https://opendengue.org/data.html)). Reproducible con
`cruce_ops.py`.

| Año | Beni SNIS | Beni OPS | Dif. | La Paz SNIS | La Paz OPS | Dif. |
|---|---:|---:|---:|---:|---:|---:|
| 2014 | 2 693 | 2 603 | +3,5 % | 515 | 506 | +1,8 % |
| 2015 | 4 566 | 4 566 | 0,0 % | 467 | 467 | 0,0 % |
| 2016 | 7 805 | 7 805 | 0,0 % | 1 911 | 1 911 | 0,0 % |
| 2017 | 3 597 | 3 616 | −0,5 % | 406 | 406 | 0,0 % |
| 2018 | 2 138 | 2 253 | −5,1 % | 1 089 | 1 131 | −3,7 % |
| 2019 | 4 148 | 4 300 | −3,5 % | 3 148 | 3 132 | +0,5 % |
| 2020 | 7 702 | 7 416 | +3,9 % | 2 195 | 2 169 | +1,2 % |
| 2021 | 2 453 | 2 159 | **+13,6 %** | 2 608 | 1 870 | **+39,5 %** |

La concordancia es buena salvo en 2021. El cruce es por departamento: no
verifica cada municipio. Antes de 2014 no se cruzó por departamento, y en el
total nacional hay años con diferencias grandes (por ejemplo 2008, 2011 y 2013).

En 2019 conviven dos sistemas de registro. **Se suman**, porque la suma
nacional (19 987) coincide con la cifra anual de la OPS.

## 4. Resultados en 2019-2021

| Modelo | PR-AUC | ROC-AUC | F1 | Precisión | Sensibilidad | Brotes detectados | Falsas alarmas |
|---|---:|---:|---:|---:|---:|---:|---:|
| Regla: hubo brote el mes pasado | 0,498 | 0,711 | 0,611 | **60,4 %** | 61,7 % | 29 de 47 | **19** |
| Regla: casos recientes | 0,543 | 0,755 | 0,633 | 47,8 % | **93,6 %** | **44 de 47** | 48 |
| Regla: casos recientes vs. canal | 0,638 | 0,785 | 0,612 | 58,8 % | 63,8 % | 30 de 47 | 21 |
| **XGBoost** | **0,661** | **0,786** | **0,643** | 55,4 % | 76,6 % | 36 de 47 | 29 |
| XGBoost con AutoML (Optuna) | 0,617 | 0,780 | 0,619 | 53,0 % | 74,5 % | 35 de 47 | 31 |

- XGBoost con hiperparámetros fijos tiene los mejores PR-AUC y F1.
- Intervalos del 95 % (bootstrap por mes) de XGBoost menos la mejor regla:
  PR-AUC [−0,07; +0,11], F1 [−0,09; +0,11]. **Ambos incluyen el cero.**
- AutoML tenía un criterio fijado antes de correrlo (superar a la mejor regla
  por ≥ 0,02 en PR-AUC y en F1). **No lo cumplió**, y se conserva el modelo
  más simple.

![Precisión y recall](../dengue-malaria-prediccion/experimentos/dengue_mensual_snis/resultados/precision_recall.png)

## 5. Precisión espacial por municipio (NFR-001)

Precisión = alertas acertadas / alertas emitidas, la misma definición que usa
`app/services/desempeno.py`. Modelo: XGBoost, 36 meses por municipio.

| Municipio | Brotes | Detectados | Alertas | Falsas alarmas | Precisión | Sensibilidad |
|---|---:|---:|---:|---:|---:|---:|
| Palos Blancos | 21 | 19 | 27 | 8 | 70,4 % | 90,5 % |
| Ixiamas | 8 | 5 | 10 | 5 | 50,0 % | 62,5 % |
| San Buenaventura | 7 | 6 | 12 | 6 | 50,0 % | 85,7 % |
| Guayaramerín | 11 | 6 | 16 | 10 | 37,5 % | 54,5 % |
| **Zona piloto** | **47** | **36** | **65** | **29** | **55,4 %** | **76,6 %** |

**NFR-001 no se cumple**, ni en el conjunto ni en ningún municipio por
separado. El desempeño es muy desigual: mejor en Palos Blancos y débil en
Guayaramerín. Con tan pocos brotes por municipio, cada porcentaje puede moverse
mucho con uno o dos casos.

## 6. Anticipación (NFR-002)

La predicción para un mes se emite al cierre del mes anterior. Pero los datos
son mensuales: **no se sabe qué día empezó ni qué día se confirmó cada brote**,
así que no es posible medir si el aviso llegó 2 semanas antes. Además se supone
que los casos del mes se conocen al cerrarlo; con retraso de reporte, la
anticipación real sería menor.

Lo que sí se puede medir es si el modelo avisa **antes de que haya brote** o
solo confirma uno que ya estaba en curso:

| Modelo | Brotes que empiezan (mes anterior sin brote) | Brotes que continúan | Falsas alarmas |
|---|---:|---:|---:|
| Regla: hubo brote el mes pasado | 0 de 18 | 29 de 29 | 19 |
| Regla: casos recientes | 15 de 18 | 29 de 29 | 48 |
| Regla: casos recientes vs. canal | 3 de 18 | 27 de 29 | 21 |
| **XGBoost** | **10 de 18** | 26 de 29 | 29 |
| XGBoost con AutoML | 9 de 18 | 26 de 29 | 31 |

XGBoost avisó 10 de los 18 inicios. La regla de casos recientes avisa más (15),
a costa de 19 falsas alarmas adicionales.

## 7. Qué usa el modelo (SHAP)

![SHAP del modelo XGBoost](../dengue-malaria-prediccion/experimentos/dengue_mensual_snis/resultados/shap.png)

Lo que más pesa es cuántos casos hay frente a lo normal. Después, el nivel
habitual del mes a predecir, los casos de los últimos 3 meses y la lluvia del
mes anterior. Son asociaciones que usa el modelo, no evidencia de causalidad.

## 8. Limitaciones

- Los brotes son **calculados**, no declarados por la autoridad. Otra
  definición de brote daría otras métricas.
- Los casos son **reportados** (incluyen sospechosos) y fueron recopilados por
  un tercero; no se vio una licencia de uso.
- **2021 concuerda peor** con la OPS y forma parte de la prueba.
- 4 municipios y 47 brotes de prueba: muestra pequeña.
- El periodo de prueba incluye la epidemia de 2020, atípica y coincidente con
  la pandemia de COVID-19.
- La serie termina en 2021.
- **Sobre el orden de las decisiones:** la definición de brote, los periodos y
  el criterio para AutoML se fijaron antes de correr el experimento. La
  decisión de sumar los dos sistemas de 2019 se tomó después, tras el cruce con
  la OPS. Sin sumarlos (`--solo-nuevo-2019`), XGBoost detecta 33 de 42 brotes
  con 30 falsas alarmas (PR-AUC 0,617, F1 0,629) y las conclusiones no cambian.

## 9. Conclusión

Con datos históricos es posible hacer la validación retrospectiva que estaba
bloqueada. El enfoque detecta la mayoría de los brotes y avisa algo más de la
mitad de los que empiezan de cero, pero **todavía no alcanza el 75 % de
precisión de NFR-001** y **NFR-002 queda sin verificar**. Para avanzar harían
falta datos semanales de varios años, fechas de confirmación de brotes y
validación de la definición de brote con personal de epidemiología.

## 10. Reproducción

Desde `dengue-malaria-prediccion/experimentos/dengue_mensual_snis/`:

```powershell
$py = "..\..\..\.venv\Scripts\python.exe"
& $py verificar.py -v                    # pruebas contra fuga de información
& $py experimento.py                     # resultados principales
& $py experimento.py --solo-nuevo-2019   # sensibilidad
& $py cruce_ops.py                       # cruce con la OPS (descarga ~55 MB)
```
