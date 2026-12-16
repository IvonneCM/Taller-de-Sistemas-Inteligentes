"""Respuesta de `GET /modelo/validacion-mensual` (TASK-050, REQ-016)."""

from pydantic import BaseModel, ConfigDict


class PrediccionMensual(BaseModel):
    municipio: str
    mes: str
    probabilidad_pct: float
    alerta: bool
    brote: bool
    casos: int
    limite_normal: float


class ValidacionMensual(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    modelo: str
    enfermedad: str
    umbral_alerta_pct: float
    definicion_brote: str
    fuente: str
    predicciones: list[PrediccionMensual]
