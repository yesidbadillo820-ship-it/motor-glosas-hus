"""Material de osteosíntesis: precio institucional y defensa lista para pegar.

La EPS objeta el valor del material diciendo que «no está pactado» o que el
dispositivo «no está soportado con factura de compra». La respuesta está en el
Anexo 09 de la **Resolución 100 del 6 de marzo de 2026** —1.175 códigos con su
precio— y hasta ahora había que buscarla a ojo en un PDF de 29 páginas.

Toda consulta acepta `fecha`: la del servicio o la de la factura. Importa
porque la Resolución 100 derogó a la 194 de 2025, y una atención anterior al 7
de marzo de 2026 se defiende con el anexo que regía ese día, no con el de hoy.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_usuario_actual
from app.models.db import UsuarioRecord
from app.services import maos as svc

router = APIRouter(prefix="/maos", tags=["maos"])

_FECHA = Query(
    None,
    description="Fecha del servicio o de la factura (aaaa-mm-dd o dd/mm/aaaa). "
    "Decide con qué resolución se responde.",
)

# 11-11-2026 (prueba y error de la Malla). El párrafo de «Defensa» decía
# siempre que la resolución «le fue comunicada a su entidad por correo el 10 de
# marzo de 2026». Desde el 03-11 el motor tiene la lista de quiénes recibieron
# ese correo, y 12 de los 21 pagadores de la malla no están. La pantalla pide
# ahora la entidad; sin ella, el párrafo no afirma el correo.
_EPS = Query(
    None,
    max_length=200,
    description="Entidad a la que se le contesta. De ella depende si el párrafo dice "
    "que la resolución se le comunicó por correo.",
)


def _con_la_entidad(codigo: str, fecha: str | None, eps: str | None) -> dict:
    """El párrafo y si afirma el correo, para esa entidad, con el porqué."""
    res = svc.resolucion_vigente(fecha)
    entidad = (eps or "").strip()
    if not entidad:
        por_que_no = "sin_entidad"
    elif res.get("numero") != svc.RES_100_2026["numero"]:
        por_que_no = "otra_resolucion"
    elif not svc.se_le_comunico(entidad, res):
        por_que_no = "no_es_destinataria"
    else:
        por_que_no = ""
    return {
        "defensa": svc.defensa_para(codigo, fecha, eps=entidad),
        "entidad": entidad,
        "comunicada": not por_que_no,
        "por_que_no": por_que_no,
        "fecha_del_correo": svc.NOTIFICACION["fecha_texto"],
    }


@router.get("")
def resumen_maos(
    fecha: str | None = _FECHA,
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Qué trae el catálogo y con qué norma se defiende."""
    return svc.resumen(fecha)


@router.get("/buscar")
def buscar_maos(
    q: str = Query(..., min_length=2, description="Código FMO o parte de la descripción"),
    fecha: str | None = _FECHA,
    eps: str | None = _EPS,
    limite: int = Query(20, ge=1, le=2000, description="Cuántos resultados devolver"),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Busca por código o por descripción.

    Por descripción porque es lo normal: la glosa de la EPS dice «tornillo
    cortical 3.5», no «FMO00482». `total` dice cuántos coinciden; `resultados`
    trae los primeros `limite`.
    """
    res = svc.resolucion_vigente(fecha)
    exacto = svc.buscar(q, fecha)
    if exacto:
        return {
            "encontrado": True,
            "por": "codigo",
            "resolucion": res["numero"],
            "resultados": [exacto],
            "total": 1,
            **_con_la_entidad(exacto["codigo"], fecha, eps),
        }
    todas = svc.coincidencias_por_texto(q, fecha=fecha)
    return {
        "encontrado": bool(todas),
        "por": "descripcion",
        "resolucion": res["numero"],
        "resultados": todas[:limite],
        "total": len(todas),
        "defensa": None,
        "mensaje": (
            ""
            if todas
            else f"Ningún material del Anexo 09 de la {res['numero']} coincide con «{q}». "
            "Pruebe con menos palabras o con el código FMO."
        ),
    }


@router.get("/por-valor")
def por_valor_maos(
    valor: float = Query(..., gt=0, description="Valor facturado del renglón, en pesos"),
    fecha: str | None = _FECHA,
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Qué material del anexo vale exactamente eso.

    Sirve cuando el renglón de la factura viene con el CUPS del procedimiento
    y no con el código del insumo. Si empatan dos o más, se devuelven todos:
    el auditor decide, el motor no adivina.
    """
    encontrados = svc.precio_por_valor(valor, fecha)
    return {
        "valor": valor,
        "resolucion": svc.resolucion_vigente(fecha)["numero"],
        "resultados": encontrados,
        "unico": len(encontrados) == 1,
        "mensaje": (
            ""
            if len(encontrados) == 1
            else (
                "Ningún material del anexo vale exactamente eso."
                if not encontrados
                else f"{len(encontrados)} materiales valen lo mismo: hay que "
                "desempatar con la descripción quirúrgica."
            )
        ),
    }


@router.get("/comparar/{codigo}")
def comparar_maos(
    codigo: str,
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Qué decía el anexo derogado y qué dice el vigente, para el mismo código.

    Para auditar respuestas ya radicadas: si el dictamen citó el precio de la
    Resolución 194 en un servicio de 2026, acá se ve la diferencia.
    """
    salida = svc.comparar_actos(codigo)
    if salida is None:
        raise HTTPException(404, f"El código '{codigo}' no está en ninguno de los dos anexos.")
    return salida


@router.get("/defensa/{codigo}")
def defensa_maos(
    codigo: str,
    fecha: str | None = _FECHA,
    eps: str | None = _EPS,
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """El párrafo listo para el dictamen, con el precio y su respaldo legal.

    Con `eps`, el párrafo dice que la resolución se le comunicó por correo solo
    si esa entidad está entre los destinatarios. Sin `eps` no lo afirma.
    """
    res = svc.resolucion_vigente(fecha)
    salida = _con_la_entidad(codigo, fecha, eps)
    if salida["defensa"] is None:
        raise HTTPException(
            404,
            f"El código «{codigo}» no está en el Anexo 09 de la {res['numero']}. "
            "Verifique el código: si es material de osteosíntesis que no figura en el "
            "anexo, el precio lo fija el parágrafo del artículo primero "
            "(P.V. = Costo / (1 – 0.20)), no la defensa por tarifa listada.",
        )
    return {
        "codigo": svc.normalizar_codigo(codigo),
        "ficha": svc.buscar(codigo, fecha),
        **salida,
    }
