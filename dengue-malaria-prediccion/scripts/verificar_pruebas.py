"""Pruebas y cobertura del proyecto en un solo comando (TASK-032, NFR-010).

Uso, desde dengue-malaria-prediccion/:

    python scripts/verificar_pruebas.py todo        # backend y frontend (por defecto)
    python scripts/verificar_pruebas.py backend
    python scripts/verificar_pruebas.py frontend

Funciona igual en Windows, Linux y Mac (solo usa la biblioteca estándar; la
parte de backend necesita además el entorno de requirements.txt).

Backend
    Corre toda la suite de pytest una sola vez midiendo la cobertura de app/ y
    exige un mínimo de 70 % en app/etl + app/ml (ingesta, limpieza y predicción,
    NFR-010). La cobertura de todo app/ se informa aparte, sin mínimo.

    Las pruebas ejecutan DELETE sobre las tablas de datos y ALTER TABLE dentro de
    una transacción que se revierte (tests/conftest.py). Aunque hoy no dejan
    cambios, sí modifican la base mientras corren, así que el script solo acepta
    bases de PRUEBA locales y distintas de la de desarrollo:

      DATABASE_URL                 base de pruebas (definida en el entorno, no en .env)
      GATOBYTE_TEST_DATABASE_URL   base exclusiva y vacía para tests/prevencion y
                                   tests/alertas_vigentes

    Las dos deben estar en localhost, tener "test" en el nombre, ser distintas
    entre sí y distintas de la DATABASE_URL del archivo .env (la de desarrollo).
    El script las migra con `alembic upgrade head` y corre `alembic check`.

Frontend
    `npm ci` y `npm run test:cov` (vitest con cobertura de todo src/ y un mínimo
    de 70 % en sentencias y líneas, definido en frontend/vite.config.js).

Resultado
    Imprime un resumen (pruebas que pasan, fallan y se omiten, y cobertura) y lo
    agrega a $GITHUB_STEP_SUMMARY si existe (CI). Los reportes quedan en
    reportes/ (no se versiona). Sale con código 0 solo si todo pasa.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parent.parent          # dengue-malaria-prediccion/
FRONTEND = RAIZ / "frontend"
REPORTES = RAIZ / "reportes"
MINIMO = 70.0
HOSTS_LOCALES = {"localhost", "127.0.0.1", "::1"}
ALCANCE_NFR010 = "app/etl/*,app/ml/*"


class ErrorDeConfiguracion(Exception):
    """Falta algo antes de correr las pruebas; el mensaje dice qué hacer."""


@dataclass
class Resultado:
    parte: str
    ok: bool = False
    pruebas: dict[str, int] = field(default_factory=dict)
    cobertura: list[tuple[str, float | None, float | None]] = field(default_factory=list)
    notas: list[str] = field(default_factory=list)


# --------------------------------------------------------------------- utilidades

def _correr(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> int:
    print(f"\n$ {' '.join(cmd)}", flush=True)
    return subprocess.run(cmd, cwd=cwd, env=env).returncode


def _leer_env_archivo(ruta: Path) -> dict[str, str]:
    valores: dict[str, str] = {}
    if not ruta.is_file():
        return valores
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        valores[clave.strip()] = valor.strip().strip('"').strip("'")
    return valores


def _identidad_bd(url: str) -> tuple[str, int, str]:
    partes = urlsplit(url)
    host = (partes.hostname or "").lower()
    if host in HOSTS_LOCALES:  # localhost, 127.0.0.1 y ::1 son el mismo servidor
        host = "localhost"
    return host, partes.port or 5432, partes.path.lstrip("/")


def _sin_clave(url: str) -> str:
    partes = urlsplit(url)
    if partes.password is None:
        return url
    return url.replace(f":{partes.password}@", ":***@", 1)


def _contar_junit(ruta: Path) -> dict[str, int]:
    raiz = ET.parse(ruta).getroot()
    suites = [raiz] if raiz.tag == "testsuite" else list(raiz.iter("testsuite"))
    total = sum(int(s.get("tests", 0)) for s in suites)
    fallan = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    omitidas = sum(int(s.get("skipped", 0)) for s in suites)
    return {"total": total, "pasan": total - fallan - omitidas, "fallan": fallan, "omitidas": omitidas}


# ------------------------------------------------------------------------ backend

def validar_bases_de_prueba(entorno: dict[str, str], env_archivo: dict[str, str]) -> tuple[str, str]:
    """Devuelve (DATABASE_URL, GATOBYTE_TEST_DATABASE_URL) o lanza un error claro."""
    if entorno.get("ENVIRONMENT", env_archivo.get("ENVIRONMENT", "")).lower() == "production":
        raise ErrorDeConfiguracion("ENVIRONMENT=production: las pruebas nunca se corren en producción.")

    url = entorno.get("DATABASE_URL", "")
    url_excl = entorno.get("GATOBYTE_TEST_DATABASE_URL", "")
    ayuda = (
        "\nCree dos bases de PRUEBA locales (no use la de desarrollo) y defínalas en el entorno:\n"
        "  CREATE DATABASE dengue_malaria_test;        -- y: CREATE EXTENSION postgis;\n"
        "  CREATE DATABASE gatobyte_task024025_test;   -- y: CREATE EXTENSION postgis;\n"
        "  DATABASE_URL=postgresql://USUARIO:CLAVE@localhost:5433/dengue_malaria_test\n"
        "  GATOBYTE_TEST_DATABASE_URL=postgresql://USUARIO:CLAVE@localhost:5433/gatobyte_task024025_test\n"
        "Detalle en docs/guia_ejecucion_desde_cero.md, sección 6."
    )
    if not url:
        raise ErrorDeConfiguracion(
            "Falta DATABASE_URL en el entorno. El script no usa la del archivo .env, "
            "que es la base de desarrollo: las pruebas borran (dentro de una transacción) "
            "todas las tablas de datos." + ayuda
        )
    if not url_excl:
        raise ErrorDeConfiguracion("Falta GATOBYTE_TEST_DATABASE_URL en el entorno; sin ella se omiten "
                                   "45 pruebas y la cifra no es completa." + ayuda)

    desarrollo = env_archivo.get("DATABASE_URL")
    for nombre, valor in (("DATABASE_URL", url), ("GATOBYTE_TEST_DATABASE_URL", url_excl)):
        host, puerto, base = _identidad_bd(valor)
        if host not in HOSTS_LOCALES:
            raise ErrorDeConfiguracion(
                f"{nombre} apunta a '{host}', que no es local. Solo se aceptan bases de prueba en "
                f"{', '.join(sorted(HOSTS_LOCALES))}." + ayuda)
        if "test" not in base.lower():
            raise ErrorDeConfiguracion(
                f"{nombre} usa la base '{base}'. El nombre debe contener 'test' para dejar claro que es "
                "una base de pruebas y no la de desarrollo." + ayuda)
        if desarrollo and _identidad_bd(desarrollo) == (host, puerto, base):
            raise ErrorDeConfiguracion(
                f"{nombre} es la misma base que DATABASE_URL del archivo .env (desarrollo): "
                f"{host}:{puerto}/{base}. Use una base de pruebas distinta." + ayuda)
    if _identidad_bd(url) == _identidad_bd(url_excl):
        raise ErrorDeConfiguracion(
            "DATABASE_URL y GATOBYTE_TEST_DATABASE_URL son la misma base. La segunda debe ser exclusiva "
            "y estar vacía (tests/prevencion la exige así)." + ayuda)
    return url, url_excl


def _comprobar_conexion(url: str, nombre: str) -> None:
    try:
        from sqlalchemy import create_engine, text
    except ImportError as exc:  # entorno sin requirements.txt
        raise ErrorDeConfiguracion(
            f"No se puede importar SQLAlchemy ({exc}). Active el entorno del backend: "
            "pip install -r requirements.txt") from exc
    motor = create_engine(url, connect_args={"connect_timeout": 5})
    try:
        with motor.connect() as conexion:
            conexion.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 - se informa el motivo tal cual
        primera = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
        raise ErrorDeConfiguracion(
            f"No se pudo conectar a {nombre} ({_sin_clave(url)}): {primera}\n"
            "¿Está encendido PostgreSQL y la base existe?") from exc
    finally:
        motor.dispose()


def correr_backend() -> Resultado:
    r = Resultado("Backend")
    entorno = dict(os.environ)
    url, url_excl = validar_bases_de_prueba(entorno, _leer_env_archivo(RAIZ / ".env"))
    _comprobar_conexion(url, "DATABASE_URL")
    _comprobar_conexion(url_excl, "GATOBYTE_TEST_DATABASE_URL")

    REPORTES.mkdir(exist_ok=True)
    py = sys.executable
    env = {**entorno, "COVERAGE_FILE": str(REPORTES / ".coverage")}

    for destino in (url, url_excl):
        if _correr([py, "-m", "alembic", "upgrade", "head"], RAIZ, {**env, "DATABASE_URL": destino}) != 0:
            r.notas.append(f"`alembic upgrade head` falló en {_sin_clave(destino)}.")
            return r
    if _correr([py, "-m", "alembic", "check"], RAIZ, env) != 0:
        r.notas.append("`alembic check`: los modelos no coinciden con las migraciones.")
        return r

    junit = REPORTES / "pytest.xml"
    codigo = _correr([py, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rfEs",
                      "--cov=app", "--cov-report=", f"--junitxml={junit}"], RAIZ, env)
    if junit.is_file():
        r.pruebas = _contar_junit(junit)
    if codigo != 0:
        r.notas.append(f"pytest terminó con código {codigo}.")

    # Un solo registro de cobertura, dos lecturas: el alcance de NFR-010 (con mínimo)
    # y todo app/ (informativo). --include solo elige el alcance; no excluye nada de él.
    for alcance, json_salida, incluir in (("app/etl + app/ml", "cobertura_nfr010.json", ALCANCE_NFR010),
                                          ("todo app/", "cobertura_app.json", None)):
        cmd = [py, "-m", "coverage", "json", "-q", "-o", str(REPORTES / json_salida)]
        if incluir:
            cmd.insert(4, f"--include={incluir}")
        if _correr(cmd, RAIZ, env) != 0:
            r.notas.append(f"No se pudo leer la cobertura de {alcance}.")
            continue
        pct = json.loads((REPORTES / json_salida).read_text(encoding="utf-8"))["totals"]["percent_covered"]
        r.cobertura.append((alcance, round(pct, 2), MINIMO if incluir else None))
    _correr([py, "-m", "coverage", "report", f"--include={ALCANCE_NFR010}"], RAIZ, env)

    cumple = all(p is not None and p >= m for _, p, m in r.cobertura if m is not None) and len(r.cobertura) == 2
    if not cumple:
        r.notas.append(f"La cobertura de app/etl + app/ml no llega al mínimo de {MINIMO:g} %.")
    r.ok = codigo == 0 and cumple
    return r


# ----------------------------------------------------------------------- frontend

def correr_frontend() -> Resultado:
    r = Resultado("Frontend")
    npm = shutil.which("npm")
    if not npm:
        raise ErrorDeConfiguracion("No se encontró npm. Instale Node.js 22.12 o superior.")
    REPORTES.mkdir(exist_ok=True)
    if _correr([npm, "ci"], FRONTEND) != 0:
        r.notas.append("`npm ci` falló.")
        return r

    junit = REPORTES / "vitest.xml"
    resumen = FRONTEND / "coverage" / "coverage-summary.json"
    resumen.unlink(missing_ok=True)
    codigo = _correr([npm, "run", "test:cov", "--", "--reporter=default", "--reporter=junit",
                      f"--outputFile.junit={junit}"], FRONTEND)
    if junit.is_file():
        r.pruebas = _contar_junit(junit)
    if codigo != 0:
        r.notas.append(f"vitest terminó con código {codigo} (prueba fallida o cobertura bajo el mínimo).")
    if resumen.is_file():
        totales = json.loads(resumen.read_text(encoding="utf-8"))["total"]
        r.cobertura.append(("src/ (sentencias)", float(totales["statements"]["pct"]), MINIMO))
        r.cobertura.append(("src/ (líneas)", float(totales["lines"]["pct"]), MINIMO))
    else:
        r.notas.append("vitest no generó coverage/coverage-summary.json.")
    r.ok = codigo == 0 and bool(r.cobertura) and all(p >= m for _, p, m in r.cobertura)
    return r


# ------------------------------------------------------------------------ resumen

def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "desconocido"


def resumen_markdown(resultados: list[Resultado]) -> str:
    fecha = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lineas = [f"## Pruebas y cobertura ({fecha}, commit `{_commit()}`, {platform.system()})", "",
              "| Parte | Estado | Pasan | Fallan | Omitidas | Cobertura | Mínimo |",
              "|---|---|---|---|---|---|---|"]
    for r in resultados:
        p = r.pruebas
        cobertura = "; ".join(f"{a}: {v:.2f} %" if v is not None else f"{a}: —" for a, v, _ in r.cobertura) or "—"
        minimos = "; ".join(f"{a}: {m:g} %" for a, _, m in r.cobertura if m is not None) or "—"
        lineas.append(f"| {r.parte} | {'OK' if r.ok else 'FALLA'} | {p.get('pasan', '—')} | "
                      f"{p.get('fallan', '—')} | {p.get('omitidas', '—')} | {cobertura} | {minimos} |")
    for r in resultados:
        lineas += [f"- {r.parte}: {n}" for n in r.notas]
    return "\n".join(lineas) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pruebas y cobertura de backend y frontend (TASK-032).")
    parser.add_argument("parte", nargs="?", default="todo", choices=["backend", "frontend", "todo"])
    args = parser.parse_args(argv)
    for flujo in (sys.stdout, sys.stderr):  # consola de Windows (cp1252): acentos legibles
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")

    pasos = {"backend": [correr_backend], "frontend": [correr_frontend],
             "todo": [correr_backend, correr_frontend]}[args.parte]
    resultados: list[Resultado] = []
    for paso in pasos:
        try:
            resultados.append(paso())
        except ErrorDeConfiguracion as exc:
            parte = "Backend" if paso is correr_backend else "Frontend"
            print(f"\nERROR ({parte}): {exc}", file=sys.stderr)
            resultados.append(Resultado(parte, notas=[f"No se ejecutó: {str(exc).splitlines()[0]}"]))

    texto = resumen_markdown(resultados)
    print("\n" + texto)
    REPORTES.mkdir(exist_ok=True)
    (REPORTES / f"resumen_{args.parte}.md").write_text(texto, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto)
    return 0 if resultados and all(r.ok for r in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
