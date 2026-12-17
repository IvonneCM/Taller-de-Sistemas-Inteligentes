# Reentrenamiento y versión del modelo (IVONNE-6)

Qué modelo corre, cómo se reentrena y qué hay que hacer al pasar a Azure.
Escrito el 2026-12-16. Ese mismo día se comprobó en Azure que corre la v1; lo que
queda pendiente está sin marcar en la sección 4.

## 1. Qué modelo corre

Hay dos modelos de dengue y solo uno está en operación.

| | Semanal v1 | Semanal v2 (AutoML) | Mensual |
|---|---|---|---|
| Uso | **En operación** | Ninguno, no se promovió | Solo validación histórica |
| Qué predice | Al menos un caso en el municipio, a 3 semanas | Lo mismo | Brote según canal endémico |
| Dónde se ve | Mapa, alertas, campañas | No se ve | Pestaña «Validación» |
| Archivos | `app/ml/artifacts/baseline_dengue_t3_v1*.json` | `app/ml/artifacts/baseline_dengue_t3_v2*.json` | `app/ml/artifacts/validacion_mensual_dengue.json` (resultados) |
| Fila en `modelos` | Sí: `xgboost_baseline_dengue_t3`, `v1` | No debe usarse | No tiene |
| Detalle | [resultados_experimentales.md](resultados_experimentales.md) | [task_049_automl.md](task_049_automl.md) | [task_034_validacion_retrospectiva.md](task_034_validacion_retrospectiva.md) |

(Las rutas `app/...` son relativas a `dengue-malaria-prediccion/`.)

La versión en operación la define `MODEL_VERSION = "v1"` en
`app/ml/entrenamiento.py`. Existen también artefactos a 4 semanas (`t4`), pero el
job solo publica el horizonte de 3.

## 2. Qué es automático y qué no

| Paso | ¿Automático? |
|---|---|
| Generar predicciones con el modelo vigente | Sí, los lunes (`.github/workflows/prediccion_semanal.yml`) |
| Evaluar y emitir alertas | Sí, en el mismo job |
| Registrar la versión en la tabla `modelos` | Sí, la primera vez que el job ve ese nombre y versión |
| Incorporar casos nuevos a los datos del modelo | **No** |
| Reentrenar | **No** |
| Cambiar de versión | **No**, requiere editar el código |

Dos consecuencias:

- El job lee `data/processed/panel_semanal_dengue_clima.csv`, que está en el
  repositorio. **Un boletín subido desde la app («Cargar un boletín») se guarda en
  la base de datos, pero no llega a ese CSV ni cambia las predicciones.**
- Mientras el CSV no cambie, cada lunes salen **las mismas probabilidades con una
  fecha de generación nueva**. No debe presentarse como «se reentrena cada semana».

## 3. Cómo se reentrena

### Cuándo

Criterio propuesto por el equipo, no es un protocolo oficial:

- hay semanas epidemiológicas nuevas suficientes para evaluar con ellas, o
- cambiaron las variables o se corrigió un error en los datos (por ejemplo M-19,
  clima de Alto Beni).

No se reentrena solo porque pasó una semana.

### Pasos

1. Actualizar las fuentes y regenerar el panel, desde la raíz del repositorio:

   ```bash
   python scripts/pipeline_completo.py
   ```

   Ver [pipeline_de_datos.md](pipeline_de_datos.md).

2. **Antes de entrenar**, cambiar `MODEL_VERSION` en `app/ml/entrenamiento.py` a una
   versión nueva. La `v2` ya la ocupa AutoML, así que la siguiente es `v3`.

   Si se deja en `v1` pasan dos cosas: se sobrescriben los archivos de la v1, y el
   job encuentra que la v1 ya existe en `modelos` y no la vuelve a registrar. El
   sistema correría el modelo nuevo mostrando la fecha y las métricas del viejo, sin
   ningún error.

3. Entrenar y guardar, desde `dengue-malaria-prediccion/`:

   ```bash
   python -m app.ml.entrenamiento --todos --guardar
   ```

4. Comparar contra la v1 **y contra la regla simple**, en las mismas semanas. Si no
   mejora, no se promueve: se devuelve `MODEL_VERSION` a `v1` y se anota el
   resultado. Fue lo que se hizo con AutoML.

5. Si mejora: correr `pytest`, abrir un PR con el cambio de versión, los artefactos
   nuevos y las métricas. El job registra la versión nueva en su siguiente corrida.

### Cómo se vuelve atrás

Se devuelve `MODEL_VERSION` a la versión anterior y se hace merge. Sus archivos y su
fila en `modelos` siguen ahí. Las predicciones ya emitidas no se borran ni se editan
(NFR-009).

## 4. Qué hacer cuando exista Azure

En orden. La IVONNE-6 se cierra cuando esta lista esté completa.

- [x] **Decidir desde dónde corre el job** (decidido el 2026-12-16, IGNACIO-6: GitHub Actions). Lo más simple es dejarlo en GitHub
      Actions, que ya tiene el repositorio y por tanto el CSV. Si se quiere correr
      dentro de Azure con la imagen `ml`, antes hay que meterle
      `data/processed/panel_semanal_dengue_clima.csv`: **hoy el `Dockerfile` no lo
      copia y el job fallaría.**
- [ ] Comprobar que la base de Azure acepta conexiones desde donde corra el job
      (firewall de PostgreSQL). El workflow abre una regla temporal con la IP del runner y
      la borra al terminar; falta comprobarlo en una corrida real desde `main`.
- [x] Aplicar migraciones (`alembic upgrade head`) y cargar el catálogo
      (`python -m app.etl.seed_catalogo`) contra la base de Azure.
- [x] ~~Cambiar el secreto `DATABASE_URL` del repositorio por la cadena de Azure.~~
      **Ya no hace falta** (IGNACIO-6): el workflow inicia sesión en Azure y lee
      `database-url` y `secret-key` del Key Vault. Los secretos `DATABASE_URL` y
      `SECRET_KEY` de Neon que quedan en GitHub no se usan y pueden borrarse.
- [ ] Lanzar el workflow «Prediccion semanal» a mano (Actions → Run workflow) y
      revisar que termina bien.
- [x] Comprobar en la base de Azure qué versión quedó registrada:

      ```sql
      SELECT id, nombre, version, fecha_entrenamiento FROM modelos;
      ```

      Esperado: `xgboost_baseline_dengue_t3`, `v1`.
- [x] Comprobar que las predicciones salen de esa versión:

      ```sql
      SELECT m.version, count(*) AS predicciones, max(p.fecha_generacion) AS ultima
      FROM predicciones p JOIN modelos m ON m.id = p.modelo_id
      GROUP BY m.version;
      ```

- [x] Abrir la app de Azure y ver que el mapa de dengue muestra esas predicciones.
- [ ] Guardar la salida de las dos consultas como evidencia y marcar la IVONNE-6.

Ninguna contraseña ni cadena de conexión se escribe en este documento, en el código
ni en un commit: van en variables de entorno o en los secretos del servicio.
