# Cómo cerrar DILAN-1 y DILAN-3

Todo está en la rama `ivonne2`. En orden:

1. **Secretos.** GitHub > Settings > Secrets and variables > Actions > New repository secret:
   `SMOKE_EMAIL` y `SMOKE_PASSWORD` (un usuario demo de Azure).
2. **Medir antes.** En una terminal, dentro de `dengue-malaria-prediccion/`:
   `python scripts/prueba_carga_azure.py CORREO_DEMO` y anotar el p95. Avisar antes al equipo.
3. **Desplegar.** PR de `ivonne2` a `main` y merge. En la pestaña Actions corre
   «Despliegue API - Azure»; esperar a que quede en verde.
4. **DILAN-3.** Al terminar ese despliegue corre solo «Humo - Azure». Verde = lista.
5. **Probar la demo a mano.** Entrar a la web con los 3 usuarios, abrir el mapa y una predicción.
6. **DILAN-1.** Repetir el comando del paso 2. Si dice CUMPLE = lista. Guardar los dos resultados.

## Si algo sale mal
- El despliegue falla: el workflow vuelve solo a la imagen anterior.
- El despliegue sale verde pero el mapa se ve mal: en GitHub, abrir el PR ya mergeado,
  botón **Revert**, y mergear ese PR. Eso vuelve a desplegar el código anterior.
