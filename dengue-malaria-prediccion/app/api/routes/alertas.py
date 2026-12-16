"""`GET /alertas` (TASK-022, REQ-009). Cualquier rol autenticado."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.roles import ROLES_DETALLE_COMPLETO
from app.core.database import get_db
from app.models import Usuario
from app.schemas.alertas import AlertaOut
from app.services import alertas as servicio_alertas

router = APIRouter(tags=["alertas"])


@router.get("/alertas", response_model=list[AlertaOut])
def listar_alertas(
    municipio_id: int | None = Query(None, description="Zona (municipio)."),
    enfermedad_id: int | None = Query(None),
    desde: date | None = Query(None, description="Emision desde (YYYY-MM-DD)."),
    hasta: date | None = Query(None, description="Emision hasta (YYYY-MM-DD)."),
    limite: int = Query(
        servicio_alertas.LIMITE_POR_DEFECTO, ge=1, le=servicio_alertas.LIMITE_MAXIMO
    ),
    desplazamiento: int = Query(0, ge=0),
    solo_vigentes: bool = Query(
        False, description="Solo alertas de la última predicción municipal por enfermedad, con fecha objetivo no vencida (UTC). No indica atención o resolución."
    ),
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Alertas emitidas, las mas recientes primero, todas con justificacion
    (REQ-005). Solo epidemiologo y admin reciben las variables SHAP; al resto se
    le quitan aqui, de la lista y del texto (REQ-007)."""
    if desde is not None and hasta is not None and desde > hasta:
        raise HTTPException(status_code=422, detail="`desde` no puede ser posterior a `hasta`.")
    return servicio_alertas.listar_alertas(
        db,
        municipio_id=municipio_id,
        enfermedad_id=enfermedad_id,
        desde=desde,
        hasta=hasta,
        limite=limite,
        desplazamiento=desplazamiento,
        solo_vigentes=solo_vigentes,
        detalle_completo=usuario.rol.nombre in ROLES_DETALLE_COMPLETO,
    )
