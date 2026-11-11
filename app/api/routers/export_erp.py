"""El export de asientos contables («Export ERP»): APAGADO desde el 11-11-2026.

Qué hacía. Bajaba un CSV «para cargar al ERP» con dos renglones por glosa: uno
a la cuenta 138505 y otro a la 419500, con el centro de costo «CARTERA-GLOSAS».

Por qué se apagó (prueba en vivo de «7 · Informes», punto 1):
- ponía como recuperado **todo lo glosado que no se había aceptado**, también
  lo pendiente, lo que nadie había contestado, lo ratificado, lo anulado y lo
  duplicado. En la prueba llevó a «recuperación» $ 2.158.237.151 cuando lo
  recuperado eran $ 950.000.000;
- nadie sabe de dónde salieron esas dos cuentas ni el centro de costo: no hay
  registro de que Contabilidad las haya dado. Decía ser para «SIIGO/Hélisa»;
- dejaba por fuera lo cargado el último día que se le pedía, y con las fechas
  al revés bajaba un archivo vacío diciendo «CSV listo»;
- lo podía bajar cualquier rol.

En el PC nunca se usó (ningún renglón EXPORT_ERP en el registro de actividad,
visto con Yesid el 11-11-2026), así que no hay nada que deshacer.

Yesid, ese día, sobre lo propuesto en P-190: «si algo me recomeindas hazlo de
la mejor manera». Lo propuesto era apagar el botón y la ruta.

Para volver a encenderlo hace falta que Contabilidad diga para qué sistema es,
con qué cuentas y con qué regla. Con eso se escribe de nuevo, sobre lo que la
entidad levantó de verdad (`valor_recuperado`), y con sus pruebas. Lo de antes
está en el historial del repositorio.
"""

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_usuario_actual
from app.models.db import UsuarioRecord

router = APIRouter(prefix="/export-erp", tags=["export-erp"])

MENSAJE_APAGADO = (
    "El «Export ERP» está apagado. Armaba asientos contables con plata que "
    "todavía no se había recuperado, y con cuentas que Contabilidad no ha "
    "confirmado. Lo recuperado de verdad está en Informes → Gestión."
)


@router.get("/recuperaciones")
def export_recuperaciones(current_user: UsuarioRecord = Depends(get_usuario_actual)):
    """Apagado: contesta por qué, y no arma ningún archivo."""
    raise HTTPException(status_code=409, detail=MENSAJE_APAGADO)
