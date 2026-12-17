#!/usr/bin/env bash
# Abre y cierra la regla temporal de firewall de PostgreSQL para el ejecutor de
# GitHub (IGNACIO-6). La CLI de Azure cambio los nombres de los argumentos
# (el servidor paso de --name a --server-name), asi que se detectan leyendo la
# ayuda de la version instalada en vez de fijarlos.
#
#   firewall_postgres.sh abrir    # borra reglas gha-* viejas y crea gha-<run>-<intento>
#   firewall_postgres.sh cerrar   # borra la regla guardada en REGLA_FIREWALL
#
# Variables: AZURE_RESOURCE_GROUP, POSTGRES_SERVER; para cerrar, REGLA_FIREWALL.
set -euo pipefail

: "${AZURE_RESOURCE_GROUP:?Falta AZURE_RESOURCE_GROUP}"
: "${POSTGRES_SERVER:?Falta POSTGRES_SERVER}"
accion="${1:?Uso: firewall_postgres.sh abrir|cerrar}"

SRV_FLAG=--name
RULE_FLAG=--rule-name
flags() { # $1 = list|create|delete
  local ayuda
  ayuda=$(az postgres flexible-server firewall-rule "$1" --help 2>&1 || true)
  SRV_FLAG=--name
  RULE_FLAG=--rule-name
  if grep -q -- '--server-name' <<<"$ayuda"; then SRV_FLAG=--server-name; fi
  if ! grep -q -- '--rule-name' <<<"$ayuda"; then RULE_FLAG=--name; fi
}

borrar() { # $1 = nombre de la regla
  flags delete
  az postgres flexible-server firewall-rule delete -g "$AZURE_RESOURCE_GROUP" \
    "$SRV_FLAG" "$POSTGRES_SERVER" "$RULE_FLAG" "$1" --yes
}

case "$accion" in
  abrir)
    ip=$(curl -fsS -m 20 https://api.ipify.org)
    [[ "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || { echo "::error::No se pudo obtener la IP publica del runner."; exit 1; }
    # Restos de ejecuciones anteriores que no pudieron limpiar.
    flags list
    viejas=$(az postgres flexible-server firewall-rule list -g "$AZURE_RESOURCE_GROUP" \
      "$SRV_FLAG" "$POSTGRES_SERVER" --query "[?starts_with(name, 'gha-')].name" -o tsv)
    for vieja in $viejas; do borrar "$vieja"; done
    regla="gha-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}"
    flags create
    az postgres flexible-server firewall-rule create -g "$AZURE_RESOURCE_GROUP" \
      "$SRV_FLAG" "$POSTGRES_SERVER" "$RULE_FLAG" "$regla" \
      --start-ip-address "$ip" --end-ip-address "$ip" -o none
    echo "REGLA_FIREWALL=$regla" >> "${GITHUB_ENV:-/dev/null}"
    echo "Regla temporal abierta: $regla"
    ;;
  cerrar)
    : "${REGLA_FIREWALL:?No hay regla que cerrar}"
    borrar "$REGLA_FIREWALL"
    echo "Regla temporal borrada: $REGLA_FIREWALL"
    ;;
  *) echo "Uso: firewall_postgres.sh abrir|cerrar" >&2; exit 2 ;;
esac
