# Limitaciones del sistema

El sistema es un prototipo funcional de apoyo a la decisión, no una herramienta
validada, y no sustituye el juicio epidemiológico.

## Qué predice el modelo

La etiqueta es la presencia de **al menos un caso** de dengue en el municipio tres
o cuatro semanas después (t+3 y t+4). No es un brote ni mide cantidad o gravedad:
una probabilidad alta puede reflejar solo que el municipio notifica casos con
regularidad. Se requiere una definición de brote acordada con la autoridad
sanitaria.

**Malaria no tiene modelo predictivo.** La fuente entrega un único acumulado por
municipio para las semanas 1 a 13. Repartirlo entre semanas habría inventado
datos, por lo que el sistema muestra casos observados, nunca predicciones.

## Datos

**Historia corta.** El modelo de dengue usa 13 semanas de 2026 en 28 municipios.
Con menos de un trimestre no se observa el ciclo estacional y cualquier relación
con el clima corresponde a ese tramo. La validación es cronológica, con 4 orígenes
en t+3 y 2 en t+4, sin comparación entre años. La búsqueda automática de
hiperparámetros convergió a los árboles más simples posibles: el límite está en
los datos, no en el ajuste.

**Sesgo de vigilancia.** El sistema aprende de los casos notificados, no de los
ocurridos: las zonas con mejor vigilancia aparecen con más casos. Solo los 4
municipios piloto tienen estaciones meteorológicas observadas; el resto usa clima
modelado. No hay indicadores de población o capacidad de reporte para corregir o
cuantificar este sesgo.

**Alto Beni.** Su predicción no es confiable: su clima se tomó de coordenadas
equivocadas, en la ciudad de La Paz (M-19).

**Retraso de reporte.** En los boletines de las semanas 7 a 9, la semana más
reciente mostraba cerca del 39 % de sus casos finalmente notificados. El modelo puede subestimar el riesgo reciente.

**El modelo no se reentrena solo.** El proceso semanal repite el modelo vigente
sobre un CSV del repositorio; un boletín subido desde la app se guarda en la base
pero no cambia las predicciones.

## Desempeño frente a una regla simple

La referencia es la regla «casos recientes»: predice que seguirá ocurriendo lo que
ya ocurre. Valores promedio por origen de validación; en el Brier, menor es mejor.

| Horizonte | Métrica | Modelo XGBoost | Regla simple | Mejor |
|---|---|---:|---:|---|
| t+3 | F1 | 0,3322 | 0,4775 | Regla |
| t+3 | ROC-AUC | 0,6588 | 0,6913 | Regla |
| t+3 | Precisión | 0,3060 | 0,3734 | Regla |
| t+3 | Recall | 0,6041 | 0,8577 | Regla |
| t+3 | PR-AUC | 0,4178 | 0,3584 | Modelo |
| t+3 | Brier | 0,2780 | 0,4018 | Modelo |
| t+4 | F1 | 0,3785 | 0,3255 | Modelo |
| t+4 | ROC-AUC | 0,6268 | 0,6215 | Modelo (por 0,005) |
| t+4 | Precisión | 0,2812 | 0,2535 | Modelo |
| t+4 | Recall | 0,7084 | 0,8334 | Regla |
| t+4 | PR-AUC | 0,3435 | 0,2509 | Modelo |
| t+4 | Brier | 0,2533 | 0,5178 | Modelo |

En t+3, el único horizonte que el sistema publica de forma automática, el modelo **pierde** frente a la regla
en F1, ROC-AUC, precisión y recall. En t+4 supera a la regla en F1 (por 0,053), ROC-AUC (por
0,005), precisión y PR-AUC, y pierde en recall; con solo 2 orígenes de validación,
ninguna diferencia es concluyente. En Brier, una probabilidad constante igual a la
proporción de positivos del entrenamiento supera a ambos. Al agrupar todas las predicciones, el ROC-AUC del modelo
baja a 0,58 (t+3) y 0,57 (t+4), cerca del azar. No hay una ventaja demostrada
sobre observar los casos recientes.

La optimización automática de hiperparámetros tampoco mejoró: en t+3 empeoró la
PR-AUC (0,33 frente a 0,43) y no superó a la regla; en t+4 la reserva tenía un
solo positivo. Se conservó el modelo original.

## Validación retrospectiva

Sin registro de brotes confirmados por la autoridad, se validó un **modelo mensual
distinto del semanal que opera**, con brotes definidos por canal endémico (más
casos que el tercer cuartil del mismo mes en los siete años previos y al menos
cinco casos), con datos del SNIS de 2019-2021 en los 4 municipios piloto.

Detectó 36 de 47 brotes (sensibilidad 76,6 %) con una precisión del 55,4 %: 65
alertas y 29 falsas alarmas. **No alcanza la precisión mínima del 75 %** en el
conjunto ni en ningún municipio (entre 37,5 % y 70,4 %). La anticipación de dos
semanas no puede verificarse con datos mensuales. Su ventaja sobre las reglas
simples no es estadísticamente concluyente. Los brotes son calculados, los casos
incluyen sospechosos y la prueba abarca la epidemia atípica de 2020. El modelo
semanal sigue sin validación contra brotes.

Una pestaña de solo lectura muestra, mes a mes, qué habría avisado ese modelo y qué
ocurrió. Es una reconstrucción histórica, no una predicción actual, y su umbral de
alerta (21,6 %) difiere del umbral referencial del sistema semanal (70 %).

## Interpretación del mapa

**El orden de municipios no es confiable.** El modelo asignó 84 % a Santa Cruz de la
Sierra, con 9 casos en total, y 64 % a San Borja, con 140 casos y epicentro del
periodo. La confianza «alta» que acompaña esas cifras mide la completitud de los
datos climáticos, no el acierto.

**Geometría referencial.** Los municipios piloto y los de un único punto se dibujan
como un cuadrado de unos 5 km; los demás usan límites de OpenStreetMap. Ninguno es
oficial: no sirven para áreas ni distancias.

## Despliegue

La interfaz está publicada en Azure Static Web Apps, la API en Azure Container Apps
y la base en Azure Database for PostgreSQL. El 17 de diciembre de 2026 las pruebas de
humo pasaron contra ese entorno. Es un entorno de demostración, con una sola réplica
de la API y el crédito de una suscripción de prueba: no se garantiza disponibilidad.

## Trabajo futuro

Se requieren más años de datos semanales, series semanales de malaria, brotes
confirmados con fecha, una definición de brote y umbral acordada con la autoridad
sanitaria, indicadores de población y reporte y límites oficiales.
