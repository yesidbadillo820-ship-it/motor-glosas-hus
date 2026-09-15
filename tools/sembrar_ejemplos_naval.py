"""sembrar_ejemplos_naval.py — Deja las respuestas del Hospital Naval como
ejemplo para la IA.

15-09-2026. La factura HUS0000551353 del HOSPITAL NAVAL NIVEL III DE CARTAGENA
(MECAR) llegó con diez renglones de glosa, ocho de ellos por MAYOR VALOR
COBRADO. Se respondieron haciendo la cuenta contra el Manual Tarifario SOAT
2026 (Decreto 2423 de 1996 + Circular 047 de 2025, UVB 2026 = $12.110), que es
lo que decide una glosa de tarifa. Esas respuestas quedan acá como plantillas
para que la IA las use cuando vuelva a llegar la misma causal de esa entidad.

POR QUÉ ASÍ Y NO EN EL BANCO GENÉRICO. El banco del HUS es por FAMILIA y sin
nombre de entidad: meterle un texto que nombra al Hospital Naval se lo
inyectaría a todas las demás. Estas van como plantillas del par exacto
(entidad + código), que es el primer lugar donde el motor busca ejemplos
(`obtener_few_shot` en app/api/routers/plantillas_gold.py) y no exige que la
plantilla se haya usado antes.

CORRE EN EL PC DEL MOTOR, con la sesión normal del auditor:

    venv\\Scripts\\python.exe tools\\sembrar_ejemplos_naval.py           (ver qué haría)
    venv\\Scripts\\python.exe tools\\sembrar_ejemplos_naval.py --aplicar (sembrar)

Es idempotente: si la plantilla ya existe, no la duplica.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ENTIDAD = "HOSPITAL NAVAL NIVEL III DE CARTAGENA"
ORIGEN = "curado-mesa-15-09-2026"

# Cada plantilla es la argumentación tal como se radicó, con la cuenta hecha.
# Nada de «corresponde exactamente» sin cifras: esa fue la lección de la mesa
# de pruebas del 14-09, donde diez dictámenes de dos tandas murieron por
# afirmar sin exhibir.
PLANTILLAS: tuple[dict, ...] = (
    {
        "codigo_glosa": "FA5801",
        "titulo": "MVC EN PROCEDIMIENTO QUIRURGICO - LA LIQUIDACION SOAT COMPLETA",
        "argumento": (
            "ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE MAYOR VALOR COBRADO EN PROCEDIMIENTO QUIRURGICO, POR CUANTO EL VALOR FACTURADO ES INFERIOR AL QUE ARROJA EL MANUAL TARIFARIO SOAT VIGENTE. A FALTA DE ACUERDO DE VOLUNTADES ENTRE LAS PARTES RIGEN DOS TARIFAS Y NO UNA: LA TARIFA SOAT PLENA, SIN DESCUENTO ALGUNO, PARA LOS SERVICIOS QUE EL MANUAL TARIFA (DECRETO 2423 DE 1996 Y CIRCULAR EXTERNA 047 DE 2025 DEL MINISTERIO DE SALUD, QUE FIJA LA UVB 2026 EN DOCE MIL CIENTO DIEZ PESOS -$12.110-), Y LA TARIFA INSTITUCIONAL DE LA ESE HOSPITAL UNIVERSITARIO DE SANTANDER (RESOLUCIONES 054 Y 124 DE 2026) PARA LOS QUE EL MANUAL NO TIENE TARIFADOS, POR MANDATO DEL ARTICULO 87 DEL DECRETO 2423 DE 1996. LA LIQUIDACION DEL PROCEDIMIENTO, POR SUS CINCO COMPONENTES DEL GRUPO QUIRURGICO CORRESPONDIENTE -DERECHOS DE SALA, HONORARIOS DEL ESPECIALISTA, AYUDANTIA QUIRURGICA, SERVICIOS DEL ANESTESIOLOGO Y MATERIALES, MEDICAMENTOS, OXIGENO Y GASES-, ARROJA UN VALOR SUPERIOR AL FACTURADO POR ESTA INSTITUCION. EN CONSECUENCIA NO EXISTE MAYOR VALOR QUE GLOSAR: LO FACTURADO ESTA POR DEBAJO DEL MANUAL. SE SOLICITA A LA ENTIDAD PAGADORA QUE, DE MANTENER LA OBJECION, PRECISE EL CODIGO SOAT APLICADO, EL NUMERO DE UVB RECONOCIDAS Y LOS COMPONENTES DEL GRUPO QUIRURGICO QUE ESTA EXCLUYENDO, POR SER CARGA DE QUIEN OBJETA MOTIVAR LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO INTEGRO DE LO FACTURADO."
        ),
    },
    {
        "codigo_glosa": "FA0801",
        "titulo": "LA ENTIDAD ACEPTA UN CODIGO QUE NO EXISTE EN EL MANUAL SOAT",
        "argumento": (
            "ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE DIFERENCIA EN CANTIDADES SOBRE APOYO DIAGNOSTICO, POR CUANTO LA OBJECION CARECE DE MOTIVACION VERIFICABLE: EL CODIGO SOAT QUE LA ENTIDAD PAGADORA DECLARA ACEPTAR NO CORRESPONDE A NINGUNA TARIFA DEL MANUAL TARIFARIO SOAT VIGENTE. NO ES POSIBLE ESTABLECER UNA DIFERENCIA CONTRA UN CODIGO INEXISTENTE. SE AGREGA QUE EL CODIGO INVOCADO DEBE CORRESPONDER AL PROCEDIMIENTO EFECTIVAMENTE PRESTADO Y NO A OTRO DISTINTO, PUES LA HOMOLOGACION ENTRE EL CUPS FACTURADO Y EL CODIGO SOAT DEBE HACERSE SOBRE EL MISMO SERVICIO. Y CUANDO EL SERVICIO PRESTADO NO SE ENCUENTRA TARIFADO EN EL MANUAL SOAT NO HAY DIFERENCIA TARIFARIA POSIBLE: SE RECONOCE POR LA TARIFA QUE TENGA DEFINIDA LA INSTITUCION. EL ARTICULO 87 DEL DECRETO 2423 DE 1996 DISPONE: «POR LAS CIRCUNSTANCIAS DE ORDEN TECNOLOGICO, CUANDO ALGUNA INSTITUCION PRESTADORA DE SERVICIOS DE SALUD REALICE UN PROCEDIMIENTO QUE NO SE ENCUENTRE DEFINIDO Y POR LO TANTO NO TENGA ASIGNADA TARIFA, ESTE SE RECONOCERA POR LA TARIFA QUE TENGA DEFINIDA LA INSTITUCION». LA TARIFA INSTITUCIONAL DE LA ESE HUS CONSTA EN LAS RESOLUCIONES 054 Y 124 DE 2026, ACTOS ADMINISTRATIVOS EN FIRME. SE SOLICITA A LA ENTIDAD QUE PRECISE EL CODIGO SOAT REAL Y SU VALOR EN UVB, O QUE LEVANTE LA GLOSA POR FALTA DE MOTIVACION. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO INTEGRO DE LO FACTURADO."
        ),
    },
    {
        "codigo_glosa": "FA0101",
        "titulo": "ESTANCIA - EL MANUAL SOAT NO TARIFA POR COMPLEJIDAD DEL PACIENTE",
        "argumento": (
            "ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE DIFERENCIA EN CANTIDADES SOBRE EL CARGO DE ESTANCIA, POR CUANTO EL CRITERIO INVOCADO POR LA ENTIDAD PAGADORA NO TIENE CORRELATO EN EL MANUAL TARIFARIO SOAT. LAS TARIFAS DE HABITACION DEL MANUAL SE DETERMINAN POR EL NIVEL DE LA INSTITUCION PRESTADORA Y POR EL NUMERO DE CAMAS DE LA HABITACION, NO POR LA COMPLEJIDAD CLINICA DEL PACIENTE. LA ESE HOSPITAL UNIVERSITARIO DE SANTANDER ES INSTITUCION DE TERCER NIVEL, Y EL PROPIO CODIGO QUE LA ENTIDAD DECLARA ACEPTAR PERTENECE A ESA MISMA CATEGORIA DE TERCER NIVEL, LO QUE CONFIRMA QUE LA DISCUSION NO ES DE COMPLEJIDAD SINO DE NUMERO DE CAMAS. A FALTA DE ACUERDO DE VOLUNTADES ENTRE LAS PARTES RIGEN DOS TARIFAS Y NO UNA: LA TARIFA SOAT PLENA, SIN DESCUENTO ALGUNO, PARA LOS SERVICIOS QUE EL MANUAL TARIFA (DECRETO 2423 DE 1996 Y CIRCULAR EXTERNA 047 DE 2025 DEL MINISTERIO DE SALUD, QUE FIJA LA UVB 2026 EN DOCE MIL CIENTO DIEZ PESOS -$12.110-), Y LA TARIFA INSTITUCIONAL DE LA ESE HOSPITAL UNIVERSITARIO DE SANTANDER (RESOLUCIONES 054 Y 124 DE 2026) PARA LOS QUE EL MANUAL NO TIENE TARIFADOS, POR MANDATO DEL ARTICULO 87 DEL DECRETO 2423 DE 1996. SE SOLICITA A LA ENTIDAD QUE PRECISE, PARA CADA DIA OBJETADO, EL CODIGO SOAT APLICADO Y SU VALOR EN UVB, Y QUE SUSTENTE DOCUMENTALMENTE LA RECLASIFICACION DE LA ESTANCIA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO INTEGRO DE LO FACTURADO."
        ),
    },
    {
        "codigo_glosa": "FA0206",
        "titulo": "CONSULTA DE URGENCIAS - VALORACION INICIAL, NO INTERCONSULTA",
        "argumento": (
            "ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE INTERCONSULTA QUE HABRIA ORIGINADO UN PROCEDIMIENTO DEL MISMO PRESTADOR, POR CUANTO EL SERVICIO FACTURADO NO ES UNA INTERCONSULTA SINO LA CONSULTA DE URGENCIAS DE VALORACION INICIAL, QUE ES LA QUE DETERMINA LA CONDUCTA Y EL INGRESO DE LA PACIENTE. LA CAUSAL INVOCADA EXIGE DOS SUPUESTOS CONCURRENTES: QUE EL CARGO CORRESPONDA A UNA INTERCONSULTA Y QUE ESA INTERCONSULTA HAYA ORIGINADO EL PROCEDIMIENTO. LA ATENCION INICIAL DE URGENCIAS ES UN SERVICIO AUTONOMO Y FACTURABLE, REGISTRADO EN LA HISTORIA CLINICA CON SU HORA DE ATENCION, ANTERIOR AL INGRESO A SALA. SE SOLICITA A LA ENTIDAD QUE PRECISE EN QUE REGISTRO DE LA HISTORIA CLINICA FUNDAMENTA LA CALIFICACION DE INTERCONSULTA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO INTEGRO DE LO FACTURADO."
        ),
    },
)


def sembrar(db, aplicar: bool) -> int:
    from app.models.db import PlantillaGoldRecord

    nuevas, existentes = 0, 0
    for p in PLANTILLAS:
        ya = (
            db.query(PlantillaGoldRecord)
            .filter(PlantillaGoldRecord.eps == ENTIDAD)
            .filter(PlantillaGoldRecord.codigo_glosa == p["codigo_glosa"])
            .filter(PlantillaGoldRecord.activa == 1)
            .filter(PlantillaGoldRecord.argumento.like(p["argumento"][:120] + "%"))
            .first()
        )
        if ya:
            existentes += 1
            print(f"  {p['codigo_glosa']}  ya estaba (plantilla #{ya.id})")
            continue
        nuevas += 1
        print(
            f"  {p['codigo_glosa']}  {'SEMBRADA' if aplicar else 'se sembraría'} — {p['titulo'][:52]}"
        )
        if aplicar:
            db.add(
                PlantillaGoldRecord(
                    eps=ENTIDAD,
                    codigo_glosa=p["codigo_glosa"],
                    tipo=p["codigo_glosa"][:2],
                    titulo=p["titulo"],
                    argumento=p["argumento"],
                    usos=0,
                    activa=1,
                    creado_por=ORIGEN,
                    notas=(
                        "Respuesta de la factura HUS0000551353 (10 renglones, "
                        "$665.410 objetados). Redactada haciendo la cuenta contra el "
                        "Manual SOAT 2026. Esta entidad NO tiene contrato: rige SOAT "
                        "pleno, sin descuento."
                    ),
                )
            )
    if aplicar:
        db.commit()
    print()
    print(f"Nuevas: {nuevas}   ·   Ya existían: {existentes}")
    if not aplicar and nuevas:
        print("\nNada se guardó. Para sembrarlas de verdad, vuelva a correr con --aplicar")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Siembra las respuestas del Hospital Naval como ejemplo para la IA."
    )
    ap.add_argument(
        "--aplicar", action="store_true", help="guardar de verdad (sin esto, solo muestra)"
    )
    args = ap.parse_args(argv)

    from app.database import SessionLocal

    db = SessionLocal()
    print("=" * 78)
    print(f" EJEMPLOS PARA LA IA — {ENTIDAD}")
    print("=" * 78)
    try:
        return sembrar(db, args.aplicar)
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
