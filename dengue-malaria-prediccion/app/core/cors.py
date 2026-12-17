"""CORS para la interfaz publicada en otro dominio (NFR-005).

Los dominios salen de la variable de entorno CORS_ORIGINS, separados por comas.
Sin la variable no se habilita ningun origen externo: en local y en Docker la
interfaz llega por el mismo origen (proxy de Vite o de nginx) y no lo necesita.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


def origenes_permitidos(valor: str) -> list[str]:
    # El navegador manda el origen sin barra final; se acepta que la traiga la variable.
    origenes = [o.strip().rstrip("/") for o in valor.split(",") if o.strip()]
    if "*" in origenes:
        raise ValueError("CORS_ORIGINS no admite '*': hay que listar los dominios.")
    return origenes


def instalar(app: FastAPI, valor: str) -> None:
    origenes = origenes_permitidos(valor)
    if origenes:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origenes,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        )
