# Limitaciones conocidas del sistema (TASK-036)

Texto consolidado para la sección de limitaciones del informe final, actualizado
el 16 de diciembre de 2026 con los resultados de TASK-034, TASK-049 y TASK-050.
**TASK-036 permanece abierta:** el informe vive fuera del repositorio y esta
sección debe ser revisada por el equipo e incorporada al documento entregado.

Se distinguen las limitaciones del MVP, las restricciones de datos y modelos,
los resultados de validación, los aspectos pendientes y las mejoras futuras. La
existencia de código o pruebas no acredita por sí sola disponibilidad en el
despliegue ni validez epidemiológica. Esta actualización documental no ejecuta
pruebas, auditorías ni comprobaciones remotas. Donde falta una fuente, el texto
lo indica con **[PENDIENTE: …]** en lugar de suponer un dato.

## A. Limitaciones conocidas del MVP

### A.1 Sesgo de vigilancia y representatividad
Los casos que el sistema ve son los que se **notifican**. Una zona con mejor
infraestructura de salud o mejor reporte aparece con más casos aunque no tenga más
enfermedad, y una zona con poco reporte puede parecer tranquila. El modelo aprende de
lo notificado, no de lo ocurrido, y puede reforzar esa desigualdad.

El sesgo también opera en la cobertura de las entradas. Solo los 4 municipios
piloto tienen cruce real de clima observado y casos (resultados experimentales,
§6); los demás municipios dependen de clima modelado. Las zonas con mejores
datos reciben, por tanto, predicciones con mejores entradas, y en la validación
retrospectiva el desempeño fue muy desigual entre ellas: precisión de 70,4 % en
Palos Blancos frente a 37,5 % en Guayaramerín (TASK-034, §5). Esa diferencia
**no se ha atribuido a una causa**; con 7 a 21 brotes por municipio puede ser
también azar.

- *Qué mitiga hoy:* nada del sesgo en sí. La interfaz presenta el riesgo como apoyo a
  la decisión humana, no como veredicto, y cada alerta muestra las variables que la
  explican para que un técnico pueda cuestionarla.
- *Qué no mitiga:* no hay corrección por capacidad de reporte ni por población.
- *Para reducirlo:* incorporar población y número de establecimientos por municipio.
- **[PENDIENTE: ningún archivo del repositorio cuantifica el sesgo de vigilancia
  (por ejemplo, casos por habitante o establecimientos por municipio); la
  afirmación es conceptual.]**

### A.2 Retraso de reporte
Los datos recientes son provisionales y pueden revisarse. En el análisis de
revisiones disponible (boletines SE 7 a 9), la semana más reciente de cada
boletín mostraba 41 de 104 casos finales, aproximadamente el 39 %
(`data/processed/dengue_revisiones_boletines.csv`); es un resultado del conjunto analizado,
no una tasa universal de completitud (M-07; [contrato de datos procesados](./contrato_esquema_datos_procesados.md)).
Tratar esos valores como definitivos puede subestimar el riesgo reciente.

- *Qué mitiga hoy:* el contrato documenta el carácter provisional de los datos.
  El horizonte de predicción no corrige la incompletitud de las entradas.
- *Qué no mitiga:* el modelo no corrige el retraso; trata las semanas recientes como
  llegan.
- *Para reducirlo:* modelar la curva de completitud del reporte con más semanas de historia.

La validación retrospectiva agrava este punto: supone que los casos del mes se
conocen al cerrarlo, por lo que con retraso de reporte la anticipación real sería
menor que la medida (TASK-034, §6).

### A.3 Cobertura climática irregular y calidad de las entradas
La cobertura SENAMHI documentada se limita a **4 estaciones**: Guayaramerín, Ixiamas,
Palos Blancos y San Buenaventura. Los conjuntos epidemiológicos municipales
iniciales incluyen 28 municipios con dengue y 21 con malaria (acumulado SE 1-13);
esa cobertura no implica disponer de estaciones observadas para todos ellos. El
panel de malaria por bloques cuenta 22 porque incluye a Filadelfia, que figura
con 0 casos solo en los boletines de SE 5 y SE 7 (véase §D). El panel de modelado
también utiliza NASA POWER. Las fuentes observada y modelada no son equivalentes
(M-12) ni garantizan la misma representatividad territorial.

- *Qué mitiga hoy:* el módulo de limpieza genera `es_dato_imputado` y el pipeline
  contempla reducir la confianza o no publicar según la proporción de datos
  climáticos faltantes o imputados. Véase la [cobertura climática](./municipios_sin_cobertura_climatica.md).
- *Límite de trazabilidad:* `app/ml/prediccion.py` advierte que el panel NASA POWER
  v2 no conserva la marca de imputación. La estimación automática basada en NaN
  no detecta valores previamente imputados; se requiere aportar el porcentaje
  real del proceso de calidad. No se garantiza identificar todas las imputaciones.
- *Qué no mitiga:* la confianza mide la completitud de los datos, **no** qué tan bien
  acierta el modelo (M-13).
- *Para reducirlo:* pedir las estaciones adicionales de esa lista.

**Alto Beni: la predicción no es confiable (M-19).** La primera geocodificación
(`data/reference/municipios_coordenadas.csv`, línea 15) ubicó a Alto Beni en la
ciudad de La Paz (-16,51; -68,16), a más de 3.600 m y unos 130 km de su ubicación
real en tierras bajas. El clima de NASA POWER y la predicción de ese municipio
usan esas coordenadas. El registro de riesgos lo mantiene como **Declarado**, es
decir, sin corregir ([risk_register.md](./risk_register.md), M-19). Corregirlo
exige regenerar el clima con `data/reference/municipios_ubicacion.csv` y
reentrenar, lo que cambia las métricas publicadas.

### A.4 Campañas, recursos y alertas

La priorización de campañas y las recomendaciones de recursos utilizan dengue a
t+3, excluyen predicciones vencidas y requieren metadatos y fechas coherentes.
La selección considera primero las predicciones elegibles y después la más
reciente por municipio. La exclusión por datos insuficientes no equivale a riesgo
bajo. Las recomendaciones no constituyen inventarios ni estiman cantidades de
medicamentos, personal o presupuesto.

Los umbrales de riesgo y las recomendaciones son decisiones provisionales del MVP.
No constituyen protocolos oficiales de SEDES ni sustituyen la evaluación epidemiológica.

TASK-015 genera alertas con explicación según umbrales configurables. El valor por
defecto de 70 % es referencial; la presencia o ausencia de alertas depende de los
datos, las probabilidades y la configuración de cada ejecución, no de una
incapacidad permanente para emitirlas.

En TASK-030, `GET /alertas?solo_vigentes=true` considera relevante para planificación
una alerta asociada a la última predicción del municipio y enfermedad entre
**todas** las predicciones, con fecha objetivo mayor o igual a hoy UTC,
justificación con contenido y variables explicativas válidas. Una nueva predicción
sin alerta sustituye a la anterior. El filtro se aplica antes de paginar;
`solo_vigentes=false` u omitido conserva la consulta de alertas emitidas.

Esta selección no restringe el horizonte y difiere de la selección t+3 elegible
de campañas y recursos. **Vigente no significa sin atender ni sin resolver**:
no existe un flujo de atención o resolución de alertas. La fecha objetivo expresa
el horizonte del modelo, no una fecha clínicamente confirmada de un brote.
Véanse [TASK-024/025](./task_024_025_api.md) y [TASK-029/030](./task_029_030_frontend.md).

### A.5 Visualización e interpretación de resultados

El historial muestra predicciones y brotes registrados en tablas independientes.
La correlación y anticipación siguen una regla descriptiva del backend; no son
pruebas de acierto ni validación estadística. La ausencia de brotes registrados
no demuestra que no hayan ocurrido. El contrato no proporciona una serie de
cantidades de casos confirmados para construir una comparación gráfica de conteos.

El panel de alertas utiliza paginación por desplazamiento, sin total ni indicador
de página siguiente; una página completa puede ir seguida de una vacía. Las
inserciones entre consultas pueden desplazar resultados. Los selectores dependen
de los municipios y enfermedades presentes en las respuestas utilizadas como
catálogo; no permiten descubrir registros ausentes de ambas fuentes.

### A.6 Seguridad y autenticación

El sistema dispone de JWT, hash bcrypt, control de acceso por rol, limitación de
intentos de login y cabeceras de seguridad en la API y nginx. La revisión del
26 de octubre de 2026 documenta actualizaciones de dependencias y sustitución de
`python-jose` por PyJWT; los defectos anteriores no se presentan como pendientes.
Los resultados de auditorías y escaneos corresponden a las versiones y fechas
registradas y no garantizan ausencia futura de vulnerabilidades.

Persisten límites documentados: el refresh token en `sessionStorage` es accesible
ante un XSS; los contadores de login residen en memoria por instancia y se pierden
al reiniciar; el bloqueo por correo puede impedir temporalmente el acceso legítimo.
El límite por IP ya no confía en el primer valor de `X-Forwarded-For`: la API
toma la IP que agrega el proxy, contando desde el final de la cabecera
(`app/core/ip_cliente.py`). Falta comprobar en Azure que `PROXIES_DE_CONFIANZA`
coincida con los proxies reales; si hay más de uno y el valor sigue en 1, todos
los usuarios compartirían IP y 20 fallos bloquearían a todos. La inmutabilidad de predicciones y alertas
se aplica en el código, no mediante un bloqueo de modificaciones en PostgreSQL.
Estos riesgos y sus mitigaciones se detallan en la [revisión de seguridad](./revision_seguridad.md).

### A.7 Despliegue y operación

**El sistema está desplegado en Azure ([ADR-008](./adr/ADR-008-despliegue-azure.md)).
Este documento no garantiza disponibilidad: el 2026-12-16 la API y la interfaz
respondieron por HTTPS, pero con un crédito limitado y una API que escala a cero.**

Lo que el repositorio documenta es lo siguiente:

- El flujo `.github/workflows/frontend-swa.yml` prepara un despliegue **manual**
  (`workflow_dispatch`) de la interfaz en Azure Static Web Apps. Requiere la
  variable `VITE_API_URL` y el secreto `AZURE_STATIC_WEB_APPS_API_TOKEN`.
  La interfaz está publicada en `https://salmon-wave-0510b060f.5.azurestaticapps.net` y apunta
  a la API de Azure (verificado el 2026-12-16).
- El destino en Azure de la API y de la base de datos está decidido en
  [ADR-008](./adr/ADR-008-despliegue-azure.md) y descrito en
  [`azure/contrato_infraestructura.md`](./azure/contrato_infraestructura.md).
  [ADR-006](./adr/ADR-006-despliegue-render-neon.md) (Render y Neon) queda como
  antecedente fechado del 26 de octubre de 2026.
- El [registro de riesgos](./risk_register.md) (M-10) declara el despliegue como
  parcial: falta el ensayo completo de la demostración en Azure y la API escala a
  cero (la primera petición tarda de 10 a 30 segundos).

Limitaciones del despliegue en Azure: la API escala a cero y la primera petición
tarda de 10 a 30 segundos; el proceso semanal requiere programación externa
(GitHub Actions); la suscripción tiene un crédito máximo de USD 100 y un
presupuesto solo avisa, no detiene el gasto; las copias de seguridad son las
automáticas de PostgreSQL (retención de 7 días) y el respaldo con datos de
demostración de TANIA-5. **No se garantiza el objetivo de disponibilidad (NFR-003).**

- *Para reducirlo:* ensayar la demostración en Azure dos veces seguidas, subir el
  mínimo de réplicas a 1 el día de la defensa y repetir la prueba de humo y la
  revisión de seguridad en Azure.

**El modelo no se reentrena solo y un boletín cargado no cambia las predicciones.**
El proceso semanal (`.github/workflows/prediccion_semanal.yml`, que ejecuta
`python -m app.ml.job_semanal`) genera predicciones con el modelo vigente a partir
de `data/processed/panel_semanal_dengue_clima.csv`, un archivo del repositorio
(`app/ml/features.py:26`). No incorpora casos nuevos, no reentrena ni cambia de
versión. Un boletín subido con «Cargar un boletín» (`POST /boletines`,
`app/api/routes/boletines.py:58-69`) se guarda en la base de datos y no llega a ese
CSV. Mientras el CSV no cambie, cada lunes salen las mismas probabilidades con una
fecha de generación nueva; no debe presentarse como un reentrenamiento semanal
([reentrenamiento_y_version_modelo.md](./reentrenamiento_y_version_modelo.md)).

## B. Restricciones de los datos y modelos

### B.1 Qué predice y qué no

**La etiqueta significa «1 caso o más», no un brote.** El modelo estima la
probabilidad de que la semana objetivo (t+3 o t+4) registre al menos un caso de
dengue en el municipio (`casos_dengue_t_mas_{3,4} > 0`). No es gravedad ni
cantidad de casos, y no corresponde a ninguna definición epidemiológica de
brote (M-04; `task_012_baseline.md`). Dos consecuencias:

- *Efecto en el resultado:* una probabilidad alta puede significar solo que el
  municipio suele notificar casos. Es una consecuencia de la definición (inferencia
  de este documento, no medida): un municipio con casos bajos pero constantes
  puede recibir una probabilidad alta sin que exista riesgo de brote.
- *A futuro:* acordar con SEDES una definición de brote y un umbral; la
  validación mensual de TASK-034 usa un canal endémico propio como sustituto
  (§C.3), no una definición de la autoridad.

El sistema publica solo t+3 de forma automática: `HORIZONTE_PUBLICADO = 3`
(`app/ml/prediccion.py:42`) lo usan el job semanal (`app/ml/job_semanal.py:104`)
y la carga de demostración (`app/etl/seed_demo.py:109`). La línea de comandos de
predicción acepta `--horizonte 4`, pero solo por ejecución manual
(`app/ml/prediccion.py:536-541`).

La base no incorpora una columna explícita de horizonte: campañas y recursos
verifican los metadatos del modelo y la coherencia temporal de 21 días.

**Malaria no tiene modelo predictivo.** La fuente entrega un único acumulado
por municipio para SE 1-13, sin semanas. Repartirlo habría inventado datos y
habría dado al modelo rezagos que no existen ([ADR-005](./adr/ADR-005-malaria-acumulado-en-bd.md)).
El sistema muestra casos observados, nunca predicciones de malaria. La base
guarda 3 filas de malaria en la zona piloto (Palos Blancos no figura en la tabla
de malaria). Existe un panel exploratorio por bloques de semanas, con 22
municipios y 101 bloques utilizables, que no es una serie semanal ni sustituye
un modelo operativo. Tampoco la validación retrospectiva (TASK-034) cubre
malaria.

- *Para resolverlo:* obtener de SEDES/SNIS casos semanales de malaria por
  municipio; bastaría ingerirlos con la misma estructura que dengue.
  **[PENDIENTE: no hay respuesta de SEDES registrada; ADR-005 indica que no
  respondió a la solicitud.]**

**Solo hay 13 semanas de historia (SE 1-13 de 2026).**

- *Estacionalidad:* con menos de un trimestre no se observa ningún ciclo anual.
  El modelo no puede aprender cuándo empieza ni termina la temporada de
  dengue, y el clima (lluvia, temperatura) solo se observa en una fracción del
  año. Cualquier relación clima-casos que encuentre es de ese tramo.
- *Generalización:* la validación es *walk-forward* con 4 orígenes en t+3 (112
  predicciones) y 2 en t+4 (56). No hay validación entre años. Un experimento
  previo de regresión clima-casos por municipio dio R² = 1,0 con 0 o −1 grados
  de libertad (sobreajuste), lo que justificó pedir series semanales
  (resultados experimentales, intento C).
- *Entrenamiento:* 224 filas efectivas en t+3 y 196 en t+4.
- *A futuro:* incorporar semanas y años anteriores. TASK-049 lo confirma: la
  búsqueda de hiperparámetros converge a árboles de profundidad 1 y concluye que
  el cuello de botella son los datos, no los hiperparámetros.

Otros límites de alcance:

| Limitación | Qué significa | Riesgo |
|---|---|---|
| **No hay brotes confirmados por la autoridad.** La tabla `brotes_confirmados` sigue sin fuente de carga. La validación vigente es la de TASK-034, con brotes calculados por canal endémico sobre un modelo mensual (§C.3). | `GET /modelo/desempeno` existe (`app/api/routes/modelo.py:42-62`), pero calcula contra `brotes_confirmados`; sin brotes devuelve métricas `null`. Ni ese endpoint ni TASK-034 acreditan NFR-001/NFR-002 para el modelo semanal. | M-08 |

- **Cobertura:** la zona piloto tiene 4 municipios (REQ-017) y el panel de
  dengue 28; la demostración con catálogo ampliado carga 42 municipios con casos
  en el Boletín N.º 13. Ninguno de esos alcances acredita representatividad ni
  generalización nacional (M-06).
- **Sin datos de pacientes:** todo es conteo agregado (REQ-020). Es una protección y también un
  límite: no hay detalle individual (M-14).
- **Reglas de campañas y recomendaciones provisionales:** los cortes (33,33 % y 66,67 %) y los
  textos son decisiones del MVP, no protocolos de SEDES (M-15).

### B.2 Geometría referencial de los municipios

Los municipios se dibujan con geometrías **referenciales**, no con el límite
oficial del INE. El código lo confirma:

- Los 4 municipios piloto son un **cuadrado de ~5 km de lado** (0,05 grados)
  centrado en la estación SENAMHI, marcado como referencial en el código
  (`app/etl/seed_catalogo.py`).
- En el catálogo ampliado, Santa Rosa (Beni) recibe también un cuadrado
  referencial; los otros 37 municipios usan el límite administrativo de
  OpenStreetMap, simplificado a ~110 m (`app/etl/ampliar_catalogo.py`). Esos
  límites tampoco son los oficiales (ADR-007).

*Efecto:* no deben usarse para calcular áreas, distancias entre límites ni
cualquier métrica que dependa de la forma real. Un cuadrado de 5 km puede
dejar fuera o incluir territorio que no corresponde al municipio. La interfaz
lo advierte (`MapaZonas.jsx`, `PanelMalaria.jsx`): solo algunos municipios usan
el cuadrado referencial y ninguna zona es el límite oficial.
*A futuro:* sustituir por polígonos oficiales del INE (M-05).

### B.3 Explicabilidad mediante SHAP

SHAP está implementado y existe [evidencia de ejecución con modelos reales](./evidencias/shap_alto_beni.md)
para ambos horizontes. Se explican las 24 variables en orden de entrenamiento y
se verifica que valor base más contribuciones coincida aproximadamente con el
margen del modelo. La escala es **log-odds**, no porcentajes ni probabilidad directa.

Las explicaciones describen el comportamiento del modelo, no relaciones causales
ni fiabilidad epidemiológica. Las variables correlacionadas pueden repartirse
la atribución. Un ranking local no equivale a importancia global; los resúmenes
agregados solo describen el subconjunto analizado. La demostración con artefactos
finales y filas del panel no constituye validación fuera de muestra ni reproduce
los modelos históricos de cada origen de evaluación.

XGBoost admite NaN, pero poder explicar una observación incompleta no acredita
datos suficientes para publicar una predicción. El contrato de alertas devuelve
variable y peso sin una escala ni identificación del modelo por alerta; la
interpretación log-odds corresponde al modelo actual y no debe extrapolarse a
otros modelos sin verificación. Las notas antiguas de integración pendiente en
[TASK-013](./task_013_explicabilidad.md) deben leerse junto con la evidencia posterior.
La evidencia SHAP corresponde al modelo v1; activar v2 exigiría regenerarla
(TASK-049).

## C. Resultados de validación y desempeño del modelo

Todos los resultados siguientes son de esos datos y de esos protocolos. No son
propiedades permanentes del algoritmo y **ninguno valida NFR-001 ni NFR-002 para
el modelo semanal que opera en la aplicación**.

### C.1 Desempeño frente a la regla simple, t+3 y t+4

La referencia es la regla «casos recientes» (predecir lo que ya está
ocurriendo). Promedio macro por origen (`task_012_baseline.md`):

| Horizonte | Métrica | XGBoost | Regla casos recientes | Quién gana |
|---|---|---:|---:|---|
| t+3 | F1 | 0,3322 | **0,4775** | Regla |
| t+3 | ROC-AUC | 0,6588 | **0,6913** | Regla |
| t+3 | Recall | 0,6041 | **0,8577** | Regla |
| t+3 | Precisión | 0,3060 | **0,3734** | Regla |
| t+3 | PR-AUC | **0,4178** | 0,3584 | XGBoost |
| t+3 | Brier (menor es mejor) | **0,2780** | 0,4018 | XGBoost |
| t+4 | F1 | **0,3785** | 0,3255 | XGBoost |
| t+4 | ROC-AUC | **0,6268** | 0,6215 | XGBoost (diferencia de 0,0053) |
| t+4 | Precisión | **0,2812** | 0,2535 | XGBoost |
| t+4 | Recall | 0,7084 | **0,8334** | Regla |
| t+4 | PR-AUC | **0,3435** | 0,2509 | XGBoost |
| t+4 | Brier (menor es mejor) | **0,2533** | 0,5178 | XGBoost |

- **En t+3 el modelo pierde con la regla simple en F1, ROC-AUC, recall y
  precisión**, es decir, en la capacidad de encontrar y acertar los casos.
  Solo gana en PR-AUC y en Brier (probabilidades menos extremas). En Brier, sin
  embargo, la línea base «clase mayoritaria» es mejor que ambos (0,2200 en t+3 y
  0,2194 en t+4). Esa línea base no predice siempre cero: asigna a todas las
  filas una probabilidad constante igual a la prevalencia del entrenamiento
  (`app/ml/entrenamiento.py:252-254`).
- **En t+4 el modelo supera a la regla** en F1 (por 0,053), ROC-AUC (por 0,005),
  precisión y PR-AUC, y pierde en recall. Con solo 2 orígenes de validación
  ninguna de esas diferencias es concluyente.
- Con métricas agrupadas (*pooled*), el ROC-AUC del modelo cae a 0,5762 en t+3
  y 0,5671 en t+4, cerca del azar (0,5) (`task_012_baseline.md`).
- Un ROC-AUC cercano a 0,6 indica poder de discriminación bajo. Con 13 semanas
  y 2 a 4 orígenes no se puede afirmar superioridad ni persistencia en otros
  años ([resultados experimentales](./resultados_experimentales.md)).

**Cómo se agregan las métricas.** El promedio macro calcula cada métrica en cada
origen y luego promedia esos valores (`app/ml/entrenamiento.py:285-298` y
`:372`). Por eso el F1 macro no es la media armónica de la precisión y el recall
macro publicados: con 0,3060 y 0,6041 esa media daría 0,4062, mientras que el
promedio de los F1 por origen (0,3333; 0,4286; 0,4000; 0,1667) es 0,3322. Lo
mismo ocurre en la regla (0,5203 frente a 0,4775). No es un error de cálculo;
son dos formas distintas de agregar. El origen 2026-03-02 baja mucho el F1 del
modelo: recall 1,0, pero precisión 0,0909 y F1 0,1667
(`docs/task_012_metricas.json`).

*Efecto:* el sistema no ofrece, hoy, una ventaja demostrada sobre mirar los
casos de las últimas semanas. *A futuro:* repetir con más años y con una
definición de brote antes de sostener que el modelo aporta algo adicional.

### C.2 TASK-049: AutoML (Optuna)

Búsqueda de hiperparámetros y umbral con 40 trials, orígenes de búsqueda
separados de los de reserva (`docs/task_049_automl.md`).

| Horizonte | Reserva | Resultado |
|---|---|---|
| t+3 | 56 predicciones, 13 positivos | v2 **no mejora a v1**: PR-AUC 0,3288 contra 0,4259; ROC-AUC 0,5886 contra 0,5850 (menos que el margen de 0,02); balanced accuracy 0,5948 contra 0,6020 de la regla simple |
| t+4 | 28 predicciones, **1 positivo** | ROC-AUC 0,963 de v2 contra 0,889 de v1 y 0,722 de la regla, pero depende de un único caso: **no concluyente** |

**Decisión: v2 no se promueve** y `MODEL_VERSION` sigue en `v1`. La búsqueda
converge a árboles de profundidad 1. El umbral optimizado tampoco es fiable
(con 13 positivos la mejora es ruido; en t+4 el método elige 0,85 y el recall
cae a 0) y el sistema no lo usa: los niveles salen de bandas fijas y las alertas
del umbral de la base de datos. Las métricas son exploratorias.

*Efecto:* el AutoML no corrige la limitación de fondo. *A futuro:* más historia,
no más búsqueda.

### C.3 TASK-034: validación retrospectiva mensual

No hay brotes confirmados por la autoridad; se definió brote con un **canal
endémico**: más casos que el cuartil 3 de ese mes en los 7 años anteriores y al
menos 5 casos. El modelo validado es un **XGBoost mensual distinto del modelo
semanal que opera en la aplicación**, entrenado con SNIS 2012-2018 y evaluado en
2019-2021 sobre los 4 municipios piloto (144 municipio-meses, 47 brotes)
(`docs/task_034_validacion_retrospectiva.md`).

| Indicador | Resultado | ¿Cumple? |
|---|---|---|
| Brotes detectados | 36 de 47 (sensibilidad 76,6 %) | — |
| Precisión (NFR-001, ≥ 75 %) | **55,4 %** (36 aciertos en 65 alertas; 29 falsas alarmas) | **No** |
| Anticipación (NFR-002, ≥ 2 semanas) | No medible: datos mensuales | **Sin verificar** |
| Brotes que empiezan de cero | 10 de 18 | — |
| Ventaja sobre las reglas simples | PR-AUC 0,661 y F1 0,643; los intervalos del 95 % de la diferencia con la mejor regla incluyen el cero (PR-AUC [−0,07; +0,11]; F1 [−0,09; +0,11]) | **No concluyente** |

- La regla «casos recientes» detecta 44 de 47 brotes y avisa 15 de los 18
  inicios, a costa de 48 falsas alarmas; XGBoost avisa 10 de 18 con 29. La regla
  «hubo brote el mes pasado» tiene mayor precisión (60,4 %) y menos falsas
  alarmas (19) que XGBoost (55,4 % y 29).
- NFR-001 **no se cumple ni en el conjunto ni en ningún municipio**: Palos
  Blancos 70,4 %, Ixiamas 50,0 %, San Buenaventura 50,0 %, Guayaramerín 37,5 %.
- Los brotes son calculados, no declarados. Los casos son reportados (incluyen
  sospechosos) y recopilados por un tercero sin licencia vista. 2021 concuerda
  peor con la OPS (+13,6 % en Beni, +39,5 % en La Paz). La prueba incluye la
  epidemia atípica de 2020 y la serie termina en 2021.
- AutoML mensual tampoco superó a XGBoost (PR-AUC 0,617; 35 de 47).
- Con 47 brotes y 4 municipios la muestra es pequeña: cada porcentaje por
  municipio se mueve mucho con uno o dos casos.

*Efecto:* el modelo semanal que opera sigue **sin validación contra brotes**.
*A futuro:* datos semanales de varios años, fechas de confirmación de brotes y
validación de la definición con epidemiología.

### C.4 TASK-050: pestaña «Validación»

La pestaña muestra, para epidemiólogo y administrador y en solo lectura, qué
habría avisado el modelo mensual de TASK-034 cada mes y qué ocurrió
(`GET /modelo/validacion-mensual`). Los datos salen de un archivo versionado
(`app/ml/artifacts/validacion_mensual_dengue.json`: 144 predicciones, 65
alertas, 47 brotes, 36 aciertos, es decir, 29 falsas alarmas y 11 brotes no
detectados). No escribe en `predicciones` ni en `alertas`.

Límites que debe conocer quien la lea:

- Es una **reconstrucción histórica**, no una predicción actual; no corresponde
  al modelo semanal.
- Su umbral de alerta es 21,6 % (en el archivo), distinto del 70 % referencial
  del sistema semanal; no son el mismo punto de operación.
- Mostrar «Acertó» o «Falsa alarma» no vuelve confirmados los brotes: son los
  calculados por el canal endémico, como la interfaz indica.
- Verificada la lectura y la interfaz con pruebas (`tasks.md`); eso no equivale
  a validez epidemiológica.

### C.5 El ranking municipal no es confiable (M-20)

Con 13 semanas, el modelo asigna 84 % (83,7 % en ADR-007) a Santa Cruz de la
Sierra, con 9 casos en total, y 64 % (63,8 %) a San Borja, con 140 casos y
epicentro del periodo. Esas alertas salen con confianza «alta», pero esa
confianza mide la completitud de los datos climáticos, no el acierto (M-13).

*Efecto:* el orden de municipios no debe usarse para decidir dónde actuar
primero. Es una salida de una línea base exploratoria (M-01) con una etiqueta
que no es un brote (M-04). *A futuro:* revisar con más semanas, una definición
de brote y una revisión de lo que comunica la etiqueta de confianza.

### C.6 Rendimiento

La prueba local de carga con 350 municipios simulados registró p95 de 423 ms con
un usuario y 4 229 ms con diez (M-18). Señala un riesgo de rendimiento bajo esas
condiciones; no fija una capacidad universal ni describe el rendimiento actual
de ningún servicio desplegado. Requiere repetirse cuando cambien infraestructura,
volumen, geometrías o concurrencia.

En Azure, el 17 de diciembre de 2026, con los datos de demostración (no 350
municipios), una réplica y la red de por medio, el p95 quedó entre 1 433 ms y
1 690 ms con 1 a 25 usuarios; con 25 usuarios hubo respuestas cortadas (0,3 % y
0,1 %) de causa no determinada. No es comparable con la prueba local ni acredita
NFR-004 para 350 municipios ([medición en Azure](../dengue-malaria-prediccion/docs/medicion_zonas_riesgo_azure.md)).

## D. Aspectos pendientes de validación final

- Definir la plataforma y ejecutar el despliegue (§A.7), y luego repetir el flujo
  integrado: autenticación, permisos, historial, alertas con `solo_vigentes`,
  campañas y recursos. La ausencia temporal de usuarios o registros en una
  instancia es una condición de integración o de datos, no evidencia de falta de
  implementación.
- Verificar procedencia y suficiencia de brotes confirmados. Sin evidencia
  epidemiológica suficiente no declarar cumplimiento de NFR-001/NFR-002 ni
  eficacia sanitaria.
- Comprobar la trazabilidad de imputaciones y la calidad real entregada al pipeline,
  así como compatibilidad de versiones ML en el entorno de ejecución final.
- Repetir HTTPS, salud de API/base, programación semanal, recuperación de datos
  y rendimiento en el entorno final, registrando entorno y fecha.
- Seguridad: la [revisión](./revision_seguridad.md) registra la firma del equipo
  del 26 de octubre de 2026 (`tasks.md`, TASK-035). La evidencia histórica no es
  una auditoría de penetración ni sustituye nuevas verificaciones tras cambios de
  dependencias o de despliegue.
- Validar con especialistas los umbrales, la interpretación del riesgo y las
  recomendaciones antes de cualquier uso operativo sanitario.

**Coherencia documental.** Se encontraron discrepancias entre fuentes que no se
resuelven aquí y requieren decisión del equipo:

1. *Plataforma de despliegue:* ADR-006 (Aceptado) fija Render y Neon; el flujo
   `frontend-swa.yml` y esta actualización asumen Azure. Ningún ADR documenta el
   cambio.
2. *Municipios con malaria (aclarado):* 21 en el acumulado SE 1-13
   (`data/processed/malaria_municipal_validado.csv`); 22 en los bloques
   (`malaria_municipal_bloques.csv` y `panel_bloques_malaria_clima.csv`), que
   suman a Filadelfia, con 0 casos y presente solo en los boletines de SE 5 y
   SE 7. `ADR-007:11` dice «22 con malaria», lo que es impreciso: Filadelfia no
   tiene casos.
3. *M-08 desactualizado:* el registro de riesgos dice que la validación
   retrospectiva (TASK-034) queda sin evidencia por falta de brotes. Este
   documento toma TASK-034 como fuente vigente: se cerró con brotes definidos por
   canal endémico.
4. *Brier en t+4:* `task_012_baseline.md:77-78` y `resultados_experimentales.md:39`
   afirman que el modelo «pierde en Brier», pero sus tablas muestran 0,2533 para
   XGBoost y 0,5178 para la regla (menor es mejor). Este documento usa las cifras
   de las tablas.
5. *M-10:* conserva una referencia a despliegue incompleto fechada el 26 de
   octubre; no se actualizó.
6. *Estado de `GET /modelo/desempeno`:* `contrato_api.md:8` lo da como pendiente
   (TASK-026), pero el endpoint existe en `app/api/routes/modelo.py:42-62`.

## E. Mejoras futuras

Ampliar la historia y la cobertura observada, obtener series semanales de
malaria, incorporar indicadores de capacidad de reporte y población, modelar el
retraso de notificación y sustituir geometrías referenciales por límites
oficiales. La validación epidemiológica y temporal adicional debe preceder a
afirmaciones de utilidad sanitaria.

En el plano técnico se propone evaluar cookies `HttpOnly` con las protecciones
correspondientes, contadores de login compartidos, metadatos de explicabilidad
por alerta, paginación estable, optimización de geometrías, respaldo y restauración.
Un eventual flujo de atención y resolución de alertas requiere requisitos propios;
no debe inferirse a partir de `solo_vigentes`. Estas propuestas no se presentan
como funcionalidades implementadas ni como compromisos ya aprobados.

## Lectura y condición de cierre de TASK-036

Es un **prototipo funcional de apoyo a la decisión**: integra datos, dispone de
modelos explicables de dengue a 3 y 4 semanas, publica por defecto t+3 y genera
alertas con justificación. **No** es un sistema validado ni sustituye el juicio
epidemiológico: en t+3 pierde frente a una regla simple en F1, ROC-AUC, recall y
precisión, y el único modelo validado contra brotes (mensual, distinto) no cumple
NFR-001. Pasar de prototipo a herramienta de uso real requiere, como mínimo: más
años de datos, una fuente de brotes confirmados, una definición de brote y de
umbral acordada con SEDES, y un despliegue verificado.

**TASK-036 no está terminada.** Falta la revisión del equipo de esta
consolidación, resolver las discrepancias de la sección D e incorporar la
sección al informe final entregado. Esta actualización no modifica el backlog.
