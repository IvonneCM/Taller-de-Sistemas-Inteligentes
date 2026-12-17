"""CORS configurable por variable de entorno (NFR-005)."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import cors

WEB = "https://web.ejemplo.test"


def _cliente(valor: str) -> TestClient:
    app = FastAPI()
    cors.instalar(app, valor)

    @app.get("/x")
    def x():
        return {}

    return TestClient(app)


def _preflight(cliente, origen):
    return cliente.options("/x", headers={
        "Origin": origen,
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "Authorization,Content-Type",
    })


def test_dominio_permitido_acepta_authorization_y_content_type():
    respuesta = _preflight(_cliente(WEB), WEB)
    assert respuesta.status_code == 200
    assert respuesta.headers["access-control-allow-origin"] == WEB
    cabeceras = respuesta.headers["access-control-allow-headers"].lower()
    assert "authorization" in cabeceras and "content-type" in cabeceras


def test_otro_dominio_no_recibe_permiso():
    respuesta = _preflight(_cliente(WEB), "https://otro.ejemplo.test")
    assert "access-control-allow-origin" not in respuesta.headers


def test_sin_variable_no_se_habilita_cors():
    respuesta = _cliente("").get("/x", headers={"Origin": WEB})
    assert "access-control-allow-origin" not in respuesta.headers


def test_varios_dominios_con_espacios_y_barra_final():
    assert cors.origenes_permitidos(f" {WEB}/ , http://localhost:5173") == [WEB, "http://localhost:5173"]


def test_no_admite_comodin():
    with pytest.raises(ValueError):
        cors.origenes_permitidos("*")
