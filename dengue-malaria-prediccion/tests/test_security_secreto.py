"""security.py firma con la SECRET_KEY ya validada por get_settings() (NFR-005)."""

import pytest

from app.core import config
from app.core.security import crear_access_token


@pytest.fixture(autouse=True)
def _ajustes_limpios(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://nadie@127.0.0.1:1/no_se_usa")
    config.get_settings.cache_clear()
    yield
    monkeypatch.undo()
    config.get_settings.cache_clear()


@pytest.mark.parametrize("clave", ["corta", "cambiar-por-una-clave-larga-y-aleatoria", ""])
def test_en_produccion_no_firma_con_una_clave_debil(monkeypatch, clave):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", clave)
    with pytest.raises(Exception, match="SECRET_KEY"):
        crear_access_token(1, "admin")


@pytest.mark.parametrize("entorno", ["Production", "PRODUCTION", " production "])
def test_produccion_con_cualquier_mayuscula_rechaza_una_clave_corta(monkeypatch, entorno):
    monkeypatch.setenv("ENVIRONMENT", entorno)
    monkeypatch.setenv("SECRET_KEY", "corta")
    with pytest.raises(Exception, match="SECRET_KEY"):
        crear_access_token(1, "admin")


@pytest.mark.parametrize("entorno", ["Production", "PRODUCTION"])
def test_produccion_con_cualquier_mayuscula_acepta_una_clave_valida(monkeypatch, entorno):
    monkeypatch.setenv("ENVIRONMENT", entorno)
    monkeypatch.setenv("SECRET_KEY", "a" * 48)
    assert crear_access_token(1, "admin")


def test_en_produccion_firma_con_una_clave_robusta(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "a" * 48)
    assert crear_access_token(1, "admin")


def test_no_firma_con_una_clave_vacia(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("SECRET_KEY", "")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        crear_access_token(1, "admin")
