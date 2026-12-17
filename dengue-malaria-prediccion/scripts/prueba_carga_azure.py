"""Prueba de carga de GET /zonas/riesgo contra la API desplegada (DILAN-1, NFR-004).

Solo lee. Hace un login y despues pide el mapa con N usuarios simultaneos.
Solo libreria estandar. La contrasena se pide por consola y no se guarda.

    python scripts/prueba_carga_azure.py correo@del.usuario
    python scripts/prueba_carga_azure.py correo@del.usuario --usuarios 25 --segundos 60
"""

import argparse
import getpass
import http.client
import json
import os
import statistics
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

API = "https://ca-gatobyte-api.gentleglacier-0cd54cf6.westus.azurecontainerapps.io"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("email")
    ap.add_argument("--url", default=API)
    ap.add_argument("--usuarios", type=int, default=25)
    ap.add_argument("--segundos", type=float, default=60)
    args = ap.parse_args()

    clave = os.environ.get("SMOKE_PASSWORD") or getpass.getpass("Contrasena (no se ve al escribir): ")
    datos = urllib.parse.urlencode({"username": args.email, "password": clave}).encode()
    with urllib.request.urlopen(args.url + "/auth/login", data=datos, timeout=60) as r:
        token = json.load(r)["access_token"]

    def pedir() -> float:
        peticion = urllib.request.Request(
            args.url + "/zonas/riesgo", headers={"Authorization": f"Bearer {token}"}
        )
        t0 = time.perf_counter()
        with urllib.request.urlopen(peticion, timeout=30) as r:
            r.read()
        return time.perf_counter() - t0

    pedir()  # calentamiento
    fin = time.perf_counter() + args.segundos

    def usuario(_):
        tiempos, errores = [], Counter()
        while time.perf_counter() < fin:
            try:
                tiempos.append(pedir())
            except (OSError, http.client.HTTPException) as e:
                errores[type(e).__name__] += 1
                time.sleep(0.5)
        return tiempos, errores

    print(f"{args.usuarios} usuarios durante {args.segundos:.0f} s contra {args.url} ...")
    with ThreadPoolExecutor(args.usuarios) as pool:
        partes = list(pool.map(usuario, range(args.usuarios)))
    tiempos = sorted(t for p in partes for t in p[0])
    por_tipo = sum((p[1] for p in partes), Counter())
    errores = sum(por_tipo.values())
    if por_tipo:
        print("errores por tipo: " + ", ".join(f"{k}={v}" for k, v in por_tipo.most_common()))
    if not tiempos:
        print(f"Ninguna peticion respondio bien ({errores} errores).")
        return 1
    p95 = tiempos[round(0.95 * (len(tiempos) - 1))]
    print(f"peticiones ok: {len(tiempos)} | errores: {errores}")
    print(f"p50: {statistics.median(tiempos) * 1000:.0f} ms | p95: {p95 * 1000:.0f} ms | max: {tiempos[-1] * 1000:.0f} ms")
    cumple = p95 < 2 and errores == 0
    print("CUMPLE (p95 < 2 s, sin errores)" if cumple else "NO CUMPLE")
    return 0 if cumple else 1


if __name__ == "__main__":
    sys.exit(main())
