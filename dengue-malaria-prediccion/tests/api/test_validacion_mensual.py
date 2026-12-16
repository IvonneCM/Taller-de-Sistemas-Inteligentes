"""Verificacion de TASK-050: `GET /modelo/validacion-mensual` (REQ-016)."""

import pytest
from sqlalchemy import func, select

from app.models import Alerta, Prediccion
from tests.api.helpers import cabeceras

URL = "/modelo/validacion-mensual"


@pytest.mark.parametrize("rol", ["autoridad", "sedes", "coordinador_municipal"])
def test_roles_no_tecnicos_reciben_403(client, rol):
    assert client.get(URL, headers=cabeceras(rol)).status_code == 403


def test_requiere_autenticacion(client):
    assert client.get(URL).status_code == 401


@pytest.mark.parametrize("rol", ["epidemiologo", "admin"])
def test_epidemiologo_y_admin_acceden(client, rol):
    assert client.get(URL, headers=cabeceras(rol)).status_code == 200


def test_cubre_los_4_municipios_piloto_de_2019_a_2021(client):
    filas = client.get(URL, headers=cabeceras()).json()["predicciones"]
    assert len(filas) == 4 * 36
    assert {f["municipio"] for f in filas} == {
        "GUAYARAMERIN", "IXIAMAS", "PALOS BLANCOS", "SAN BUENAVENTURA"}
    meses = {f["mes"] for f in filas}
    assert (min(meses), max(meses), len(meses)) == ("2019-01", "2021-12", 36)


def test_los_conteos_coinciden_con_el_reporte_de_la_task_034(client):
    filas = client.get(URL, headers=cabeceras()).json()["predicciones"]
    assert sum(f["brote"] for f in filas) == 47
    assert sum(f["alerta"] and f["brote"] for f in filas) == 36
    assert sum(f["alerta"] and not f["brote"] for f in filas) == 29


def test_la_etiqueta_de_brote_cumple_la_definicion_publicada(client):
    for f in client.get(URL, headers=cabeceras()).json()["predicciones"]:
        if f["brote"]:
            assert f["casos"] >= 5 and f["casos"] >= f["limite_normal"]


def test_consultar_no_crea_predicciones_ni_alertas(client, db_session):
    assert client.get(URL, headers=cabeceras()).status_code == 200
    assert db_session.scalar(select(func.count()).select_from(Prediccion)) == 0
    assert db_session.scalar(select(func.count()).select_from(Alerta)) == 0
