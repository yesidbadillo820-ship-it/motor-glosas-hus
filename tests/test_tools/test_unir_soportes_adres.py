"""El bot que une los soportes de cada factura en un solo PDF.

Lo que se cuida: que el orden sea EXACTAMENTE el que pide el área (respuesta a
glosa, epicrisis, historia clínica, ayudas, medicamentos, enfermería, insumos,
otros), que ningún archivo se pierda por no reconocerse, que el detallado no se
cuele en el PDF y que sin `--aplicar` no se escriba nada.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import unir_soportes_adres as org  # noqa: E402

pypdf = pytest.importorskip("pypdf")


def _pdf(ruta: Path, paginas: int = 1) -> Path:
    """Un PDF mínimo pero de verdad, para que el motor lo pueda unir."""
    escritor = pypdf.PdfWriter()
    for _ in range(paginas):
        escritor.add_blank_page(width=200, height=200)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "wb") as fh:
        escritor.write(fh)
    return ruta


# ─── Clasificación por el nombre del archivo ─────────────────────────────────


@pytest.mark.parametrize(
    ("nombre", "clave"),
    [
        ("HUS383283 RESPUESTA A GLOSA.pdf", "RESPUESTA"),
        ("680010079201_HUS349166_EPICRIS.pdf", "EPICRISIS"),
        ("HUS1 - EPI.pdf", "EPICRISIS"),
        ("HUS1 CONSULTA DE URGENCIAS.pdf", "URGENCIAS"),
        ("HUS1 TERAPIAS RESPIRATORIAS.pdf", "TERAPIAS"),
        ("HUS1-CURACIONES.pdf", "CURACIONES"),
        ("HUS1 EVOLUCIONES MEDICAS.pdf", "EVOLUCIONES"),
        ("HUS1 DESCRIPCION QUIRURGICA.pdf", "PROCEDIMIENTOS"),
        ("HUS1 HISTORIA CLINICA.pdf", "HISTORIA"),
        ("HUS400387 ANGIOTOMOGRAFIA.pdf", "AYUDAS"),
        ("HUS392861-MEDICAMENTOS.pdf", "MEDICAMENTOS"),
        ("HUS1 NOTAS DE ENFERMERIA.pdf", "ENFERMERIA"),
        ("HUS1 GASTOS QUIROFANO.pdf", "INSUMOS"),
        ("REPS.pdf", "OTROS"),
        ("cualquier cosa.pdf", "OTROS"),
        # El equipo nombra los archivos con la abreviatura sola.
        ("EPI.pdf", "EPICRISIS"),
        ("HC.pdf", "HISTORIA"),
        ("HC (2).pdf", "HISTORIA"),
        ("DX.pdf", "AYUDAS"),
        ("MED.pdf", "MEDICAMENTOS"),
        ("NTE.pdf", "ENFERMERIA"),
        ("INS.pdf", "INSUMOS"),
        ("OTROS.pdf", "OTROS"),
        # Y los exámenes, con el nombre con que salen en el detallado.
        ("GLUCOMETRIA 1.pdf", "AYUDAS"),
        ("GASES ARTERIALES.pdf", "AYUDAS"),
        ("LACTATO.pdf", "AYUDAS"),
    ],
)
def test_clasificar(nombre, clave):
    assert org.clasificar(nombre).clave == clave


def test_otros_con_nombre_propio_cuenta_como_reconocido():
    """«OTROS.pdf» es el grupo OTROS a propósito, no un archivo que nadie supo
    clasificar: no puede salir en la lista de «revisar». «papel raro.pdf» sí."""
    for nombre in ("OTROS.pdf", "OTROS (2).pdf", "REPS.pdf", "CERTIFICACION SOAT.pdf"):
        grupo, reconocido = org.clasificar_con_marca(nombre)
        assert grupo.clave == "OTROS" and reconocido, nombre
    grupo, reconocido = org.clasificar_con_marca("papel raro.pdf")
    assert grupo.clave == "OTROS" and not reconocido


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        ("DETALLADO HUS1.xlsx", True),
        ("HUS1 detallado de factura.pdf", True),
        ("HUS1 EPICRISIS.pdf", False),
    ],
)
def test_es_detallado(nombre, esperado):
    assert org.es_detallado(nombre) is esperado


@pytest.mark.parametrize(
    ("carpeta", "factura"),
    [
        ("HUS383283", "HUS383283"),
        ("HUS379477_PEND. CARTA CORONEL", "HUS379477"),
        ("HUS367368 ACEPTADO", "HUS367368"),
        ("HUS0000352890", "HUS352890"),
        ("SIN NUMERO", "SIN NUMERO"),
    ],
)
def test_factura_de_carpeta(carpeta, factura):
    assert org._factura_de_carpeta(Path(carpeta)) == factura


# ─── El orden, que es lo que pidió el área ───────────────────────────────────


def _carpeta_completa(tmp_path: Path) -> Path:
    raiz = tmp_path / "CAROLINA"
    fac = raiz / "HUS383283"
    # A propósito en desorden: el bot tiene que ordenarlos.
    for nombre in (
        "HUS383283 SOPORTE RARO.pdf",
        "HUS383283 INSUMOS.pdf",
        "HUS383283 NOTAS DE ENFERMERIA.pdf",
        "HUS383283 MEDICAMENTOS.pdf",
        "HUS383283 AYUDAS DIAGNOSTICAS.pdf",
        "HUS383283 PROCEDIMIENTOS.pdf",
        "HUS383283 EVOLUCIONES.pdf",
        "HUS383283 CURACIONES.pdf",
        "HUS383283 TERAPIAS.pdf",
        "HUS383283 CONSULTA DE URGENCIAS.pdf",
        "HUS383283 EPICRISIS.pdf",
        "HUS383283 RESPUESTA A GLOSA.pdf",
    ):
        _pdf(fac / nombre)
    return raiz


def test_el_orden_es_el_de_la_lista_del_area(tmp_path):
    plan = org.planificar(_carpeta_completa(tmp_path))
    assert len(plan) == 1
    assert [s.grupo.clave for s in plan[0].soportes] == [
        "RESPUESTA",
        "EPICRISIS",
        "URGENCIAS",
        "TERAPIAS",
        "CURACIONES",
        "EVOLUCIONES",
        "PROCEDIMIENTOS",
        "AYUDAS",
        "MEDICAMENTOS",
        "ENFERMERIA",
        "INSUMOS",
        "OTROS",
    ]


def test_dentro_de_un_grupo_manda_el_orden_natural(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    for n in (10, 2, 1):
        _pdf(fac / f"HUS1 EVOLUCIONES {n}.pdf")
    orden = [s.ruta.name for s in org.planificar(raiz)[0].soportes]
    assert orden == ["HUS1 EVOLUCIONES 1.pdf", "HUS1 EVOLUCIONES 2.pdf", "HUS1 EVOLUCIONES 10.pdf"]


def test_el_detallado_no_entra_al_pdf(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HUS1 EPICRISIS.pdf")
    _pdf(fac / "HUS1 DETALLADO DE FACTURA.pdf")
    (fac / "DETALLADO HUS1.xlsx").write_bytes(b"x")
    plan = org.planificar(raiz)[0]
    assert [s.ruta.name for s in plan.soportes] == ["HUS1 EPICRISIS.pdf"]
    assert sorted(d.name for d in plan.detallados) == [
        "DETALLADO HUS1.xlsx",
        "HUS1 DETALLADO DE FACTURA.pdf",
    ]


def test_ningun_archivo_se_pierde(tmp_path):
    """Lo que no se reconoce va a OTROS, pero va: no se queda por fuera."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    for nombre in ("HUS1 EPICRISIS.pdf", "papel suelto.pdf", "documento sin nombre.pdf"):
        _pdf(fac / nombre)
    plan = org.planificar(raiz)[0]
    assert len(plan.soportes) == 3
    assert sum(1 for s in plan.soportes if not s.reconocido) == 2


def test_avisa_los_soportes_obligatorios_que_faltan(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS1" / "HUS1 MEDICAMENTOS.pdf")
    assert org.planificar(raiz)[0].faltantes() == ["RESPUESTA A GLOSA", "EPICRISIS"]


def test_la_lista_de_facturas_filtra(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS1" / "a EPICRISIS.pdf")
    _pdf(raiz / "HUS2" / "b EPICRISIS.pdf")
    plan = org.planificar(raiz, facturas={"HUS2"})
    assert [f.factura for f in plan] == ["HUS2"]


# ─── Escritura ───────────────────────────────────────────────────────────────


def test_sin_aplicar_no_escribe_nada(tmp_path):
    raiz = _carpeta_completa(tmp_path)
    plan = org.unir(raiz, aplicar=False)
    assert plan[0].estado == org.ESTADO_SIMULADO
    assert not (raiz / "HUS383283" / "HUS383283_SOPORTES.pdf").exists()


def test_con_aplicar_une_en_orden(tmp_path):
    raiz = _carpeta_completa(tmp_path)
    plan = org.unir(raiz, aplicar=True)
    destino = raiz / "HUS383283" / "HUS383283_SOPORTES.pdf"
    assert destino.exists()
    assert plan[0].estado == org.ESTADO_UNIDO
    assert plan[0].paginas == 12  # una página por soporte
    assert len(pypdf.PdfReader(str(destino)).pages) == 12


def test_no_se_come_su_propio_consolidado(tmp_path):
    """Se puede correr dos veces sin que el PDF unido se anide dentro de sí mismo."""
    raiz = _carpeta_completa(tmp_path)
    org.unir(raiz, aplicar=True)
    plan = org.unir(raiz, aplicar=True)
    assert plan[0].paginas == 12
    assert all(not s.ruta.stem.upper().endswith(org.SUFIJO_UNIDO) for s in plan[0].soportes)


def test_una_carpeta_sin_pdf_no_revienta(tmp_path):
    raiz = tmp_path / "G"
    (raiz / "HUS1").mkdir(parents=True)
    plan = org.unir(raiz, aplicar=True)
    assert plan[0].estado == org.ESTADO_SIN_PDF


def test_un_pdf_dañado_no_tumba_el_lote(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HUS1 EPICRISIS.pdf")
    (fac / "HUS1 MEDICAMENTOS.pdf").write_bytes(b"esto no es un PDF")
    plan = org.unir(raiz, aplicar=True)
    assert plan[0].estado == org.ESTADO_UNIDO
    assert plan[0].paginas == 1
    assert plan[0].omitidos  # el dañado queda anotado


def test_reporte_csv(tmp_path):
    raiz = _carpeta_completa(tmp_path)
    plan = org.unir(raiz, aplicar=False)
    ruta = tmp_path / "reporte.csv"
    org.escribir_reporte(ruta, plan)
    texto = ruta.read_text(encoding="utf-8-sig")
    assert "FACTURA;ORDEN;GRUPO" in texto
    assert "RESPUESTA A GLOSA" in texto
    # El «OTRO SOPORTE RARO» no se reconoce: tiene que quedar marcado.
    assert "NO - revisar" in texto


def test_leer_facturas(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    for fila in ([None], ["HUS311371"], ["HUS0000352890"], ["texto cualquiera"], [None]):
        ws.append(fila)
    ruta = tmp_path / "facturas.xlsx"
    wb.save(str(ruta))
    assert org.leer_facturas(ruta) == {"HUS311371", "HUS352890"}


def test_main_de_punta_a_punta(tmp_path):
    raiz = _carpeta_completa(tmp_path)
    reporte = tmp_path / "r.csv"
    assert org.main(["--carpeta", str(raiz), "--aplicar", "--reporte-csv", str(reporte)]) == 0
    assert (raiz / "HUS383283" / "HUS383283_SOPORTES.pdf").exists()
    assert reporte.exists()


def test_main_avisa_si_la_carpeta_no_existe(tmp_path):
    assert org.main(["--carpeta", str(tmp_path / "no-existe")]) == 1


# ─── Nombres con las palabras pegadas ────────────────────────────────────────


def test_palabras_pegadas_sin_separador():
    """`RegistroEnfermeria.pdf` no trae guion ni espacio entre las dos palabras.

    Sin cortar donde cambia de minúscula a mayúscula quedaba
    «REGISTROENFERMERIA», donde ENFERMERIA ya no es una palabra suelta, y el
    archivo se iba a OTROS (caso real de la HUS389652).
    """
    assert org.clasificar("RegistroEnfermeria.pdf").clave == "ENFERMERIA"
    assert org.clasificar("NotasEnfermeria.pdf").clave == "ENFERMERIA"
    assert org.clasificar("HistoriaClinica.pdf").clave == "HISTORIA"
    assert org.clasificar("AyudasDiagnosticas.pdf").clave == "AYUDAS"
    # Lo que ya venía en mayúsculas sigue igual.
    assert org.clasificar("HUS400387 ANGIOTOMOGRAFIA.pdf").clave == "AYUDAS"
    assert org.clasificar("NTE-C.pdf").clave == "ENFERMERIA"


def test_lo_que_de_verdad_no_dice_nada_sigue_a_revisar():
    """`HUS390378-folio 7.pdf` no dice de qué es: tiene que salir a revisar."""
    grupo, reconocido = org.clasificar_con_marca("HUS390378-folio 7.pdf")
    assert grupo.clave == "OTROS" and not reconocido


# ─── Renombrado numerado dentro del folio ────────────────────────────────────


def test_nombre_numerado():
    grupo = next(g for g in org.GRUPOS if g.clave == "RESPUESTA")
    assert org.nombre_numerado(1, grupo) == "1 RESPUESTA A GLOSA.pdf"
    assert org.nombre_numerado(12, grupo, ".PDF") == "12 RESPUESTA A GLOSA.PDF"


def test_nombre_numerado_sin_caracteres_que_windows_rechaza():
    """Los títulos con «/» o «:» no pueden llegar tal cual a un nombre de archivo."""
    grupo = org.Grupo(99, "X", 'A/B:C"D', ())
    assert org.nombre_numerado(1, grupo) == "1 A B C D.pdf"


def test_renombrar_deja_los_soportes_como_los_nombra_el_area(tmp_path):
    """`📁 HUS179983 OK / 1 RESPUESTA A GLOSA / 2 HISTORIA CLINICA / 3 OTRO`."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS352904"
    for nombre in ("RTA_ADRES_HUS352904.pdf", "HC.pdf", "OTROS.pdf", "DX.pdf"):
        _pdf(fac / nombre)
    org.renombrar_en_orden(org.planificar(raiz)[0], aplicar=True)
    assert sorted(p.name for p in fac.iterdir()) == [
        "1 RESPUESTA A GLOSA.pdf",
        "2 HISTORIA CLINICA.pdf",
        "3 AYUDAS DIAGNOSTICAS.pdf",
        "4 OTROS.pdf",
    ]


def test_renombrar_no_pisa_cuando_el_nombre_nuevo_es_el_de_otro(tmp_path):
    """El nombre que le toca a un archivo puede ser el que todavía tiene otro.

    Renombrando de una, uno pisaría al otro: por eso se hace en dos vueltas.
    """
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    # «2 HISTORIA CLINICA.pdf» ya existe, pero le toca ser el 3.
    for nombre in ("1 RESPUESTA A GLOSA.pdf", "2 HISTORIA CLINICA.pdf", "DX.pdf"):
        _pdf(fac / nombre)
    org.renombrar_en_orden(org.planificar(raiz)[0], aplicar=True)
    nombres = sorted(p.name for p in fac.iterdir())
    assert nombres == [
        "1 RESPUESTA A GLOSA.pdf",
        "2 HISTORIA CLINICA.pdf",
        "3 AYUDAS DIAGNOSTICAS.pdf",
    ]
    assert len(nombres) == 3  # no se perdió ni se duplicó ninguno


def test_renombrar_dos_veces_deja_lo_mismo(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    for nombre in ("RTA_ADRES_HUS1.pdf", "HC.pdf"):
        _pdf(fac / nombre)
    for _ in range(2):
        org.renombrar_en_orden(org.planificar(raiz)[0], aplicar=True)
    assert sorted(p.name for p in fac.iterdir()) == [
        "1 RESPUESTA A GLOSA.pdf",
        "2 HISTORIA CLINICA.pdf",
    ]


def test_renombrar_sin_aplicar_no_toca_nada(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HC.pdf")
    plan = org.renombrar_en_orden(org.planificar(raiz)[0], aplicar=False)
    assert plan == [(fac / "HC.pdf", "1 HISTORIA CLINICA.pdf")]
    assert (fac / "HC.pdf").exists()


def test_main_renombrar(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    for nombre in ("RTA_ADRES_HUS1.pdf", "HC.pdf"):
        _pdf(fac / nombre)
    assert org.main(["--carpeta", str(raiz), "--renombrar", "--aplicar"]) == 0
    assert (fac / "1 RESPUESTA A GLOSA.pdf").exists()
    # En modo renombrar NO se arma el PDF unido.
    assert not (fac / "HUS1_SOPORTES.pdf").exists()


# ─── Los dos folios de cada factura ──────────────────────────────────────────


@pytest.mark.parametrize(
    ("nombre", "clave"),
    [
        ("680010079201_HUS311736_FACTURA.pdf", "FACTURA"),
        ("1 FACTURA.pdf", "FACTURA"),
        ("HUS1 DETALLADO DE FACTURA.pdf", "DETALLADO"),
        ("2 DETALLADO.pdf", "DETALLADO"),
        ("3 REPRESENTACION GRAFICA DIAN.pdf", "DIAN"),
        ("HUS1 representacion grafica.pdf", "DIAN"),
        ("4 NOTAS CREDITO.pdf", "NOTAS"),
        ("HUS1 NOTA CREDITO 123.pdf", "NOTAS"),
    ],
)
def test_clasificar_el_folio_de_la_factura(nombre, clave):
    grupo = org.clasificar(nombre)
    assert grupo.clave == clave
    assert grupo.folio == org.FOLIO_FACTURA


def test_los_soportes_clinicos_siguen_en_su_folio():
    """Agregar los grupos de la factura no puede mover a los de siempre."""
    for nombre in ("HC.pdf", "DX.pdf", "RTA_ADRES_HUS1.pdf", "680010079201_HUS1_EPICRIS.pdf"):
        assert org.clasificar(nombre).folio == org.FOLIO_EPICRIS, nombre


def _carpeta_con_los_dos_folios(tmp_path: Path) -> Path:
    raiz = tmp_path / "CAROLINA"
    fac = raiz / "HUS352904"
    for nombre in (
        "RTA_ADRES_HUS352904.pdf",
        "680010079201_HUS352904_EPICRIS.pdf",
        "HC.pdf",
        "DX.pdf",
        "OTROS.pdf",
        "680010079201_HUS352904_FACTURA.pdf",
        "HUS352904 DETALLADO.pdf",
    ):
        _pdf(fac / nombre)
    return raiz


def test_planificar_reparte_los_dos_folios(tmp_path):
    plan = org.planificar(_carpeta_con_los_dos_folios(tmp_path))[0]
    assert [s.grupo.clave for s in plan.soportes] == [
        "RESPUESTA",
        "EPICRISIS",
        "HISTORIA",
        "AYUDAS",
        "OTROS",
    ]
    assert [s.grupo.clave for s in plan.soportes_factura] == ["FACTURA", "DETALLADO"]


@pytest.mark.parametrize(
    ("nombre", "factura", "esperado"),
    [
        ("680010079201_HUS352904_EPICRIS", "HUS352904", "680010079201"),
        ("680010079201_HUS352904_FACTURA.pdf", "HUS352904", "680010079201"),
        # El número que sigue es de OTRA factura: no es el NIT de esta.
        ("680010079201_HUS999999_EPICRIS", "HUS352904", ""),
        ("HC", "HUS352904", ""),
        ("2 EPICRISIS", "HUS352904", ""),
    ],
)
def test_prefijo_del_nombre(nombre, factura, esperado):
    assert org.prefijo_del_nombre(nombre, factura) == esperado


def test_nombre_folio():
    assert (
        org.nombre_folio("680010079201", "HUS352904", org.SUFIJO_EPICRIS)
        == "680010079201_HUS352904_EPICRIS.pdf"
    )
    # Sin NIT no se inventa ninguno: queda el número de factura solo.
    assert org.nombre_folio("", "HUS352904", org.SUFIJO_FACTURA) == "HUS352904_FACTURA.pdf"


def test_armar_folios_deja_los_dos_pdf_con_su_nombre(tmp_path):
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    fac = raiz / "HUS352904"
    plan = org.armar_folios(raiz, aplicar=True)[0]

    assert sorted(p.name for p in fac.iterdir()) == [
        "1 FACTURA.pdf",
        "1 RESPUESTA A GLOSA.pdf",
        "2 DETALLADO.pdf",
        "2 EPICRISIS.pdf",
        "3 HISTORIA CLINICA.pdf",
        "4 AYUDAS DIAGNOSTICAS.pdf",
        "5 OTROS.pdf",
        "680010079201_HUS352904_EPICRIS.pdf",
        "680010079201_HUS352904_FACTURA.pdf",
    ]
    # +1 en cada uno: la carátula que abre el folio.
    assert plan.paginas == 1 + 5 and plan.paginas_factura == 2
    assert plan.estado == org.ESTADO_UNIDO and plan.estado_factura == org.ESTADO_UNIDO


def test_el_folio_lleva_los_soportes_en_orden(tmp_path):
    """El nombre del folio es el que traía la epicrisis: numerar primero es lo
    que lo deja libre."""
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    plan = org.armar_folios(raiz, aplicar=True)[0]
    assert [s.ruta.name for s in plan.soportes] == [
        "1 RESPUESTA A GLOSA.pdf",
        "2 EPICRISIS.pdf",
        "3 HISTORIA CLINICA.pdf",
        "4 AYUDAS DIAGNOSTICAS.pdf",
        "5 OTROS.pdf",
    ]
    assert [s.ruta.name for s in plan.soportes_factura] == ["1 FACTURA.pdf", "2 DETALLADO.pdf"]


def test_armar_folios_dos_veces_deja_lo_mismo(tmp_path):
    """El folio no puede volver a meterse dentro de sí mismo."""
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    fac = raiz / "HUS352904"
    org.armar_folios(raiz, aplicar=True)
    antes = sorted(p.name for p in fac.iterdir())
    plan = org.armar_folios(raiz, aplicar=True)[0]
    assert sorted(p.name for p in fac.iterdir()) == antes
    assert plan.paginas == 1 + 5 and plan.paginas_factura == 2
    assert len(pypdf.PdfReader(str(fac / "680010079201_HUS352904_EPICRIS.pdf")).pages) == 1 + 5
    assert [p.name for p in plan.folios_previos] == [
        "680010079201_HUS352904_EPICRIS.pdf",
        "680010079201_HUS352904_FACTURA.pdf",
    ]


def test_sin_aplicar_no_arma_ningun_folio(tmp_path):
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    fac = raiz / "HUS352904"
    antes = sorted(p.name for p in fac.iterdir())
    plan = org.armar_folios(raiz, aplicar=False)[0]
    assert sorted(p.name for p in fac.iterdir()) == antes
    assert plan.estado == org.ESTADO_SIMULADO and plan.estado_factura == org.ESTADO_SIMULADO


def test_sin_nit_el_folio_queda_con_el_numero_de_factura(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HC.pdf")
    plan = org.armar_folios(raiz, aplicar=True)[0]
    assert plan.prefijo == ""
    assert (fac / "HUS1_EPICRIS.pdf").exists()


def test_el_prefijo_por_argumento_solo_llena_lo_que_falta(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS1" / "HC.pdf")
    _pdf(raiz / "HUS2" / "680010079201_HUS2_EPICRIS.pdf")
    plan = org.armar_folios(raiz, aplicar=True, prefijo="900123456")
    assert (raiz / "HUS1" / "900123456_HUS1_EPICRIS.pdf").exists()
    # La HUS2 ya traía su NIT en los archivos: ese manda.
    assert (raiz / "HUS2" / "680010079201_HUS2_EPICRIS.pdf").exists()
    assert [f.prefijo for f in plan] == ["900123456", "680010079201"]


# ─── Las notas crédito, que todavía no existen ───────────────────────────────


def test_las_notas_credito_quedan_pendientes_y_no_son_una_falta(tmp_path):
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    plan = org.planificar(raiz)[0]
    assert plan.notas_pendientes() is True
    assert "NOTAS CREDITO" not in plan.faltantes_factura()


def test_cuando_lleguen_las_notas_entran_de_cuartas(tmp_path):
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    fac = raiz / "HUS352904"
    org.armar_folios(raiz, aplicar=True)
    _pdf(fac / "HUS352904 NOTA CREDITO 88.pdf")
    plan = org.armar_folios(raiz, aplicar=True)[0]
    assert plan.notas_pendientes() is False
    assert [s.ruta.name for s in plan.soportes_factura] == [
        "1 FACTURA.pdf",
        "2 DETALLADO.pdf",
        "3 NOTAS CREDITO.pdf",
    ]
    assert plan.paginas_factura == 3


def test_avisa_los_renglones_que_le_faltan_al_folio_de_la_factura(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS1" / "680010079201_HUS1_FACTURA.pdf")
    plan = org.planificar(raiz)[0]
    assert plan.faltantes_factura() == ["DETALLADO", "REPRESENTACION GRAFICA DIAN"]


# ─── La factura, que vive en la carpeta del XML ──────────────────────────────


def test_indice_facturas(tmp_path):
    xml = tmp_path / "XML"
    _pdf(xml / "680010079201_HUS311736_FACTURA.pdf")
    _pdf(xml / "680010079201_HUS352904_FACTURA.pdf")
    (xml / "680010079201_HUS311736_FACTURA.xml").write_text("<x/>", encoding="utf-8")
    assert sorted(org.indice_facturas(xml)) == ["HUS311736", "HUS352904"]


def test_copiar_facturas_trae_la_factura_a_su_carpeta(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS311736" / "HC.pdf")
    _pdf(raiz / "HUS999" / "HC.pdf")
    xml = tmp_path / "XML"
    _pdf(xml / "680010079201_HUS311736_FACTURA.pdf")

    plan = org.planificar(raiz)
    copias = org.copiar_facturas(plan, org.indice_facturas(xml), aplicar=True)
    assert [(c.factura, c.estado) for c in copias] == [
        ("HUS311736", org.ESTADO_COPIADA),
        ("HUS999", org.ESTADO_SIN_FACTURA),
    ]
    assert (raiz / "HUS311736" / "680010079201_HUS311736_FACTURA.pdf").exists()
    # Y el NIT de la factura copiada ya sirve para nombrar los dos folios.
    assert plan[0].prefijo == "680010079201"
    org.aplicar_folios(plan, aplicar=True)
    assert (raiz / "HUS311736" / "680010079201_HUS311736_EPICRIS.pdf").exists()
    assert (raiz / "HUS311736" / "1 FACTURA.pdf").exists()


def test_copiar_facturas_no_pisa_la_que_ya_esta(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS311736" / "680010079201_HUS311736_FACTURA.pdf", paginas=7)
    xml = tmp_path / "XML"
    _pdf(xml / "680010079201_HUS311736_FACTURA.pdf", paginas=1)
    plan = org.planificar(raiz)
    copias = org.copiar_facturas(plan, org.indice_facturas(xml), aplicar=True)
    assert copias[0].estado == org.ESTADO_YA_ESTABA
    ruta = raiz / "HUS311736" / "680010079201_HUS311736_FACTURA.pdf"
    assert len(pypdf.PdfReader(str(ruta)).pages) == 7


def test_copiar_facturas_sin_aplicar_no_copia(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS311736" / "HC.pdf")
    xml = tmp_path / "XML"
    _pdf(xml / "680010079201_HUS311736_FACTURA.pdf")
    copias = org.copiar_facturas(org.planificar(raiz), org.indice_facturas(xml), aplicar=False)
    assert copias[0].estado == org.ESTADO_SE_COPIARIA
    assert not (raiz / "HUS311736" / "680010079201_HUS311736_FACTURA.pdf").exists()


# ─── El detallado, que sale en Excel ─────────────────────────────────────────


def test_avisa_el_detallado_que_todavia_esta_en_excel(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HC.pdf")
    (fac / "DETALLADO HUS1.xlsx").write_bytes(b"x")
    plan = org.planificar(raiz)[0]
    assert [d.name for d in plan.detallados_sin_pdf] == ["DETALLADO HUS1.xlsx"]
    assert "DETALLADO" in plan.faltantes_factura()


def test_si_el_detallado_ya_esta_en_pdf_no_hay_nada_que_convertir(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HUS1 DETALLADO.pdf")
    (fac / "DETALLADO HUS1.xlsx").write_bytes(b"x")
    plan = org.planificar(raiz)[0]
    assert plan.detallados_sin_pdf == []
    assert org.convertir_detallados([plan], aplicar=False) == []


def test_convertir_detallados_simulando(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HC.pdf")
    (fac / "DETALLADO HUS1.xlsx").write_bytes(b"x")
    hechos = org.convertir_detallados(org.planificar(raiz), aplicar=False)
    assert [(f, r.name, e) for f, r, e in hechos] == [
        ("HUS1", "DETALLADO HUS1.xlsx", org.ESTADO_SE_PASARIA)
    ]
    assert not (fac / "DETALLADO HUS1.pdf").exists()


def test_sin_excel_ni_libreoffice_no_revienta(tmp_path, monkeypatch):
    """En un equipo sin Excel ni LibreOffice el bot avisa, no se cae."""
    import excel_a_pdf

    def _sin_motor(pedido, ruta):
        raise SystemExit("No hay con qué convertir")

    monkeypatch.setattr(excel_a_pdf, "elegir_motor", _sin_motor)
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HC.pdf")
    (fac / "DETALLADO HUS1.xlsx").write_bytes(b"x")
    hechos = org.convertir_detallados(org.planificar(raiz), aplicar=True)
    assert hechos and hechos[0][2].startswith(org.ESTADO_ERROR)


# ─── Reporte y CLI del modo folio ────────────────────────────────────────────


def test_reporte_csv_de_los_dos_folios(tmp_path):
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    plan = org.armar_folios(raiz, aplicar=False)
    ruta = tmp_path / "folios.csv"
    org.escribir_reporte(ruta, plan)
    texto = ruta.read_text(encoding="utf-8-sig")
    assert "OBSERVACION;FOLIO" in texto
    assert f"REPRESENTACION GRAFICA DIAN;;NO;{raiz / 'HUS352904'}" in texto
    assert "PENDIENTE: las notas crédito" in texto
    assert org.FOLIO_FACTURA in texto


def test_main_folio_de_punta_a_punta(tmp_path):
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    xml = tmp_path / "XML"
    _pdf(xml / "680010079201_HUS352904_FACTURA.pdf")
    reporte = tmp_path / "r.csv"
    assert (
        org.main(
            [
                "--carpeta",
                str(raiz),
                "--folio",
                "--carpeta-facturas",
                str(xml),
                "--aplicar",
                "--reporte-csv",
                str(reporte),
            ]
        )
        == 0
    )
    fac = raiz / "HUS352904"
    assert (fac / "680010079201_HUS352904_EPICRIS.pdf").exists()
    assert (fac / "680010079201_HUS352904_FACTURA.pdf").exists()
    assert reporte.exists()
    # El consolidado viejo NO se arma en modo folio.
    assert not (fac / "HUS352904_SOPORTES.pdf").exists()


def test_main_folio_avisa_si_la_carpeta_de_facturas_no_existe(tmp_path):
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    assert (
        org.main(
            ["--carpeta", str(raiz), "--folio", "--carpeta-facturas", str(tmp_path / "no-existe")]
        )
        == 1
    )


def test_main_folio_sin_aplicar_no_escribe(tmp_path):
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    fac = raiz / "HUS352904"
    antes = sorted(p.name for p in fac.iterdir())
    assert org.main(["--carpeta", str(raiz), "--folio"]) == 0
    assert sorted(p.name for p in fac.iterdir()) == antes


def test_una_carpeta_vacia_no_revienta_en_modo_folio(tmp_path):
    raiz = tmp_path / "G"
    (raiz / "HUS1").mkdir(parents=True)
    plan = org.armar_folios(raiz, aplicar=True)[0]
    assert plan.estado == org.ESTADO_SIN_PDF and plan.estado_factura == org.ESTADO_SIN_PDF


def test_un_pdf_dañado_no_tumba_el_folio_de_la_factura(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "680010079201_HUS1_FACTURA.pdf")
    (fac / "HUS1 DETALLADO.pdf").write_bytes(b"esto no es un PDF")
    plan = org.armar_folios(raiz, aplicar=True)[0]
    assert plan.estado_factura == org.ESTADO_UNIDO
    assert plan.paginas_factura == 1
    assert plan.omitidos


def test_renombrar_lista_deja_la_ruta_nueva_en_el_soporte(tmp_path):
    """El folio se arma con los nombres YA numerados: si la ruta no se
    actualiza, se uniría un archivo que ya no existe."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HC.pdf")
    plan = org.planificar(raiz)[0]
    org.renombrar_lista(plan.soportes, aplicar=True)
    assert plan.soportes[0].ruta == fac / "1 HISTORIA CLINICA.pdf"
    assert plan.soportes[0].ruta.exists()


def test_la_simulacion_muestra_el_folio_como_va_a_quedar(tmp_path):
    """La simulación no copia ni convierte, pero sí tiene que mostrar el folio
    completo: si no, el auditor ve «falta la FACTURA» donde no falta."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS311736"
    _pdf(fac / "HC.pdf")
    (fac / "DETALLADO HUS311736.xlsx").write_bytes(b"x")
    xml = tmp_path / "XML"
    _pdf(xml / "680010079201_HUS311736_FACTURA.pdf")

    plan = org.planificar(raiz)
    org.copiar_facturas(plan, org.indice_facturas(xml), aplicar=False)
    org.convertir_detallados(plan, aplicar=False)
    assert [s.grupo.clave for s in plan[0].soportes_factura] == ["FACTURA", "DETALLADO"]
    assert plan[0].faltantes_factura() == ["REPRESENTACION GRAFICA DIAN"]
    # …pero en el disco no se tocó nada.
    assert sorted(p.name for p in fac.iterdir()) == ["DETALLADO HUS311736.xlsx", "HC.pdf"]
    assert plan[0].destino_epicris.name == "680010079201_HUS311736_EPICRIS.pdf"


def test_renombrar_no_se_cae_si_el_archivo_ya_no_esta(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HC.pdf")
    plan = org.planificar(raiz)[0]
    plan.soportes.append(org.Soporte(ruta=fac / "se lo llevaron.pdf", grupo=org.GRUPO_OTROS))
    org.renombrar_lista(plan.soportes, aplicar=True)
    assert (fac / "1 HISTORIA CLINICA.pdf").exists()


def test_el_folio_no_se_anida_aunque_falte_ese_soporte(tmp_path):
    """El caso que se escapó en la prueba real: la HUS311736 no tiene epicrisis.

    El folio `..._EPICRIS.pdf` de la primera corrida se colaba como si fuera una
    epicrisis y en la segunda corrida el folio crecía metido dentro de sí mismo.
    """
    raiz = tmp_path / "G"
    fac = raiz / "HUS311736"
    _pdf(fac / "RTA_ADRES_HUS311736.pdf")
    _pdf(fac / "HC.pdf")
    _pdf(fac / "680010079201_HUS311736_FACTURA.pdf")
    org.armar_folios(raiz, aplicar=True)
    antes = sorted(p.name for p in fac.iterdir())
    plan = org.armar_folios(raiz, aplicar=True)[0]
    assert sorted(p.name for p in fac.iterdir()) == antes
    assert plan.paginas == 1 + 2  # carátula + la respuesta y la historia clínica
    assert len(pypdf.PdfReader(str(fac / "680010079201_HUS311736_EPICRIS.pdf")).pages) == 1 + 2


def test_una_epicrisis_sin_firma_es_un_soporte_no_un_folio(tmp_path):
    """LA REGRESIÓN QUE MÁS IMPORTA.

    La epicrisis del ADRES viene llamada `680010079201_HUS######_EPICRIS.pdf`,
    que es exactamente como se llamará el folio. Antes el bot decidía por el
    nombre y por si la carpeta traía archivos numerados: en una carpeta donde el
    auditor ya había numerado algo a mano, tomaba la epicrisis DE VERDAD por un
    folio viejo, la dejaba fuera del folio y acto seguido la pisaba. La epicrisis
    se perdía para siempre y el folio subía al ADRES sin ella.
    """
    raiz = tmp_path / "G"
    fac = raiz / "HUS352904"
    _pdf(fac / "1 RESPUESTA A GLOSA.pdf", paginas=1)  # numerado a mano
    epicrisis = _pdf(fac / "680010079201_HUS352904_EPICRIS.pdf", paginas=5)
    _pdf(fac / "HC.pdf", paginas=3)

    plan = org.armar_folios(raiz, aplicar=True)[0]

    # La epicrisis entró al folio, no se perdió.
    assert plan.folios_previos == []
    assert [s.grupo.clave for s in plan.soportes] == ["RESPUESTA", "EPICRISIS", "HISTORIA"]
    assert plan.paginas == 1 + 9  # carátula + 1 + 5 + 3: la epicrisis está
    # La epicrisis se renombró (no se borró): sus 5 páginas siguen ahí.
    assert len(pypdf.PdfReader(str(fac / "2 EPICRISIS.pdf")).pages) == 5
    # Y esa ruta ahora la ocupa el folio, con las 9 páginas.
    assert len(pypdf.PdfReader(str(epicrisis)).pages) == 1 + 9
    assert org.es_folio_nuestro(epicrisis)


def test_el_folio_queda_firmado_y_se_reconoce_en_la_corrida_siguiente(tmp_path):
    raiz = _carpeta_con_los_dos_folios(tmp_path)
    org.armar_folios(raiz, aplicar=True)
    fac = raiz / "HUS352904"
    assert org.es_folio_nuestro(fac / "680010079201_HUS352904_EPICRIS.pdf")
    assert org.es_folio_nuestro(fac / "680010079201_HUS352904_FACTURA.pdf")
    # Un soporte cualquiera NO lleva la firma.
    assert not org.es_folio_nuestro(fac / "1 RESPUESTA A GLOSA.pdf")
    plan = org.planificar(raiz)[0]
    assert sorted(p.name for p in plan.folios_previos) == [
        "680010079201_HUS352904_EPICRIS.pdf",
        "680010079201_HUS352904_FACTURA.pdf",
    ]


def test_no_pisa_un_archivo_que_no_escribio_el_bot(tmp_path):
    """Si en la ruta del folio hay algo sin firma, no se arma nada: no se pisa."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "1 RESPUESTA A GLOSA.pdf")
    # Un archivo ajeno, justo donde iría el folio, que el renombrado no libera.
    ajeno = _pdf(fac / "HUS1_EPICRIS.pdf", paginas=7)
    ajeno.chmod(0o444)
    plan = org.planificar(raiz)[0]
    plan.soportes = [s for s in plan.soportes if s.ruta != ajeno]  # se quedó fuera
    org.aplicar_folios([plan], aplicar=True)
    assert plan.estado == org.ESTADO_NO_PISA
    assert len(pypdf.PdfReader(str(ajeno)).pages) == 7  # intacto
    assert plan.omitidos and "no lo escribió este bot" in plan.omitidos[0]


def test_una_factura_bloqueada_no_tumba_las_demas(tmp_path, monkeypatch):
    """En el share del hospital son 324 facturas. Un archivo abierto en Acrobat
    —o el share que se cae— no puede dejar sin folio a las otras 323."""
    raiz = tmp_path / "G"
    for numero in ("HUS1", "HUS2", "HUS3"):
        _pdf(raiz / numero / "HC.pdf")

    original = Path.rename

    def _rename(self, destino):
        if "HUS2" in str(self):
            raise PermissionError(13, "El archivo está abierto en otro programa")
        return original(self, destino)

    monkeypatch.setattr(Path, "rename", _rename)
    plan = org.armar_folios(raiz, aplicar=True)

    assert (raiz / "HUS1" / "HUS1_EPICRIS.pdf").exists()
    assert (raiz / "HUS3" / "HUS3_EPICRIS.pdf").exists()
    malas = [f for f in plan if f.estado == org.ESTADO_ERROR]
    assert [f.factura for f in malas] == ["HUS2"]
    assert malas[0].omitidos and "no pude renombrar" in malas[0].omitidos[0]


# ─── La factura que ya viene con el folio armado adentro ─────────────────────


def _pdf_con_texto(ruta: Path, paginas: list[str]) -> Path:
    """Un PDF con texto de verdad, para probar lo que el bot lee adentro."""
    reportlab = pytest.importorskip("reportlab")
    from reportlab.pdfgen import canvas  # noqa: PLC0415

    ruta.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(ruta))
    for texto in paginas:
        c.drawString(40, 700, texto)
        c.showPage()
    c.save()
    assert reportlab
    return ruta


# Así viene de verdad el 680010079201_HUS311736_FACTURA.pdf del paquete 31068:
# 19 páginas con los cuatro renglones del folio ya pegados.
PAGINAS_FACTURA_REAL = (
    ["FACTURA ELECTRONICA DE VENTA HUS311736 CUFE 67811444d5d4"] * 7
    + ["DETALLADO FACTURA ELECTRONICA HUS311736"] * 2
    + ["Representacion Grafica Codigo Unico de Factura - CUFE :"]
    + ["Datos Totales Total Bruto Factura"] * 8
    + ["NOTA Credito N 253292 GLOSA VIG ANTERIOR"]
)


def test_ve_los_renglones_que_la_factura_ya_trae_pegados(tmp_path):
    ruta = _pdf_con_texto(tmp_path / "680010079201_HUS311736_FACTURA.pdf", PAGINAS_FACTURA_REAL)
    assert org.renglones_que_trae(ruta) == {"DETALLADO", "DIAN", "NOTAS"}


def test_una_factura_sola_no_trae_nada_pegado(tmp_path):
    ruta = _pdf_con_texto(
        tmp_path / "680010079201_HUS1_FACTURA.pdf",
        ["FACTURA ELECTRONICA DE VENTA HUS1"] * 3,
    )
    assert org.renglones_que_trae(ruta) == set()


def test_un_pdf_ilegible_no_afirma_nada(tmp_path):
    ruta = tmp_path / "roto.pdf"
    ruta.write_bytes(b"esto no es un PDF")
    assert org.renglones_que_trae(ruta) == set()


def test_no_le_pega_otro_detallado_a_la_factura_que_ya_lo_trae(tmp_path):
    """El defecto que se evitó: el folio subiría al ADRES con el detallado DOS
    veces, porque el ..._FACTURA.pdf del XML ya lo trae adentro."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS311736"
    _pdf(fac / "HC.pdf")
    _pdf_con_texto(fac / "680010079201_HUS311736_FACTURA.pdf", PAGINAS_FACTURA_REAL)
    (fac / "DETALLADO HUS311736.xlsx").write_bytes(b"x")

    plan = org.planificar(raiz)
    assert [d.name for d in plan[0].detallados_sin_pdf] == ["DETALLADO HUS311736.xlsx"]

    org.revisar_facturas(plan)
    assert plan[0].trae_la_factura == {"DETALLADO", "DIAN", "NOTAS"}
    # Ya no se convierte ni se agrega: el detallado está dentro de la factura.
    assert org.convertir_detallados(plan, aplicar=False) == []
    assert [s.grupo.clave for s in plan[0].soportes_factura] == ["FACTURA"]


def test_lo_que_la_factura_ya_trae_no_sale_como_faltante(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS311736"
    _pdf_con_texto(fac / "680010079201_HUS311736_FACTURA.pdf", PAGINAS_FACTURA_REAL)
    plan = org.planificar(raiz)
    # Sin mirar adentro, el bot creería que faltan dos renglones.
    assert plan[0].faltantes_factura() == ["DETALLADO", "REPRESENTACION GRAFICA DIAN"]
    assert plan[0].notas_pendientes() is True
    org.revisar_facturas(plan)
    assert plan[0].faltantes_factura() == []
    assert plan[0].notas_pendientes() is False


def test_revisar_facturas_mira_la_carpeta_del_xml_en_simulacion(tmp_path):
    """En simulación la factura todavía no se copió: hay que mirarla en su carpeta."""
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS311736" / "HC.pdf")
    xml = tmp_path / "XML"
    _pdf_con_texto(xml / "680010079201_HUS311736_FACTURA.pdf", PAGINAS_FACTURA_REAL)

    plan = org.planificar(raiz)
    indice = org.indice_facturas(xml)
    org.copiar_facturas(plan, indice, aplicar=False)
    org.revisar_facturas(plan, indice)
    assert plan[0].trae_la_factura == {"DETALLADO", "DIAN", "NOTAS"}


# ─── Lo que encontró la revisión adversarial ─────────────────────────────────


@pytest.mark.parametrize(
    "nombre",
    ["NC_263272_HUS352904.pdf", "NC 253292.pdf", "NC_311561_HUS311736.pdf"],
)
def test_las_notas_credito_con_el_nombre_del_hospital(nombre):
    """El hospital las nombra `NC_<numero>_HUS<factura>.pdf`.

    Antes caían en OTROS del folio CLÍNICO y el reporte seguía diciendo que las
    notas crédito faltaban.
    """
    grupo = org.clasificar(nombre)
    assert grupo.clave == "NOTAS" and grupo.folio == org.FOLIO_FACTURA


@pytest.mark.parametrize(
    "nombre", ["HC.pdf", "RESONANCIA.pdf", "INCAPACIDAD.pdf", "NTE-C.pdf", "CONSENTIMIENTO.pdf"]
)
def test_la_abreviatura_NC_no_dispara_falsos_positivos(nombre):
    assert org.clasificar(nombre).clave != "NOTAS"


@pytest.mark.parametrize(
    "clave", ["URGENCIAS", "TERAPIAS", "CURACIONES", "EVOLUCIONES", "PROCEDIMIENTOS", "HISTORIA"]
)
def test_el_nombre_que_escribe_el_bot_se_relee_en_el_mismo_grupo(clave):
    """`3 HISTORIA CLINICA - TERAPIAS.pdf` se releía como HISTORIA a secas.

    En la segunda corrida el soporte cambiaba de grupo, se renumeraba, y el
    folio salía con las páginas en otro orden. HISTORIA CLINICA es genérico:
    cualquier grupo más preciso le gana.
    """
    grupo = next(g for g in org.GRUPOS if g.clave == clave)
    assert org.clasificar(org.nombre_numerado(3, grupo)).clave == clave


def test_el_orden_del_folio_no_cambia_entre_corridas(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    for nombre in ("RTA_ADRES_HUS1.pdf", "EPI.pdf", "TERAPIAS.pdf", "CURACIONES.pdf", "HC.pdf"):
        _pdf(fac / nombre)
    primera = [s.grupo.clave for s in org.armar_folios(raiz, aplicar=True)[0].soportes]
    segunda = [s.grupo.clave for s in org.armar_folios(raiz, aplicar=True)[0].soportes]
    assert (
        primera
        == segunda
        == [
            "RESPUESTA",
            "EPICRISIS",
            "TERAPIAS",
            "CURACIONES",
            "HISTORIA",
        ]
    )


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        # Así lo deja `dividir_detallado_por_factura.py`: el número y nada más.
        ("HUS352904.xlsx", True),
        ("HUS0000352890.xlsx", True),
        ("DETALLADO HUS1.xlsx", True),
        # Un PDF con ese nombre no es el detallado.
        ("HUS352904.pdf", False),
        ("HUS352904 EPICRISIS.pdf", False),
    ],
)
def test_reconoce_el_detallado_que_deja_el_bot_hermano(nombre, esperado):
    assert org.es_detallado(nombre) is esperado


def test_avisa_el_soporte_que_no_entro_al_folio(tmp_path, caplog):
    """Un PDF dañado se omite y el folio SÍ se arma. No puede pasar en silencio:
    al ADRES subiría un folio al que le falta una hoja."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf")
    (fac / "HUS1 EPICRISIS.pdf").write_bytes(b"esto no es un PDF")
    with caplog.at_level(logging.INFO, logger="unir_soportes_adres"):
        assert org.main(["--carpeta", str(raiz), "--folio", "--aplicar"]) == 0
    salida = caplog.text
    assert "NO entraron al folio" in salida
    # Con el nombre que TIENE ahora en la carpeta, que es el que el auditor va
    # a buscar: para entonces ya quedó numerado.
    assert "2 EPICRISIS.pdf" in salida


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        ("680010079201_HUS352904_EPICRIS", "680010079201"),
        ("680010079201_HUS352904_FACTURA", "680010079201"),
        # Una FECHA o un número de ingreso NO son el NIT.
        ("20240913_HUS352904 EVOLUCION", ""),
        ("13092024 HUS352904 HC", ""),
        ("190029_HUS352904_ingreso", ""),
        # Ni el NIT de otra factura.
        ("680010079201_HUS999999_EPICRIS", ""),
    ],
)
def test_una_fecha_no_puede_pasar_por_NIT(nombre, esperado):
    """Con «números al principio y esta factura después» bastaba, y el folio
    salía llamándose `20240913_HUS352904_EPICRIS.pdf`."""
    assert org.prefijo_del_nombre(nombre, "HUS352904") == esperado


def test_en_el_mapa_de_nombres_tambien_gana_la_palabra_mas_larga():
    """El resultado no puede depender del orden en que estén las líneas del JSON."""
    for mapa in (
        {"TAC": "AYUDAS", "TAC DE TORAX": "OTROS"},
        {"TAC DE TORAX": "OTROS", "TAC": "AYUDAS"},
    ):
        assert org.clasificar("HUS1 TAC DE TORAX.pdf", mapa).clave == "OTROS"


def test_el_reporte_abierto_en_excel_no_tumba_la_corrida(tmp_path, monkeypatch, caplog):
    """En Windows un CSV abierto en Excel no se deja escribir. El trabajo ya
    está hecho: no se pierde por no poder dejar el listado."""
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS1" / "RTA_ADRES_HUS1.pdf")

    def _bloqueado(ruta, plan):
        raise PermissionError(13, "El archivo está abierto en otro programa")

    monkeypatch.setattr(org, "escribir_reporte", _bloqueado)
    with caplog.at_level(logging.INFO, logger="unir_soportes_adres"):
        codigo = org.main(
            [
                "--carpeta",
                str(raiz),
                "--folio",
                "--aplicar",
                "--reporte-csv",
                str(tmp_path / "r.csv"),
            ]
        )
    assert codigo == 0
    assert (raiz / "HUS1" / "HUS1_EPICRIS.pdf").exists()  # el folio sí se armó
    assert "abierto en Excel" in caplog.text


def test_renombrar_tambien_numera_el_folio_de_la_factura(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf")
    _pdf(fac / "680010079201_HUS1_FACTURA.pdf")
    assert org.main(["--carpeta", str(raiz), "--renombrar", "--aplicar"]) == 0
    assert sorted(p.name for p in fac.iterdir()) == ["1 FACTURA.pdf", "1 RESPUESTA A GLOSA.pdf"]


def test_avisa_las_banderas_que_no_hacen_nada_sin_folio(tmp_path, caplog):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS1" / "HC.pdf")
    with caplog.at_level(logging.WARNING, logger="unir_soportes_adres"):
        org.main(["--carpeta", str(raiz), "--prefijo", "900123456", "--convertir-detallado"])
    assert "--prefijo" in caplog.text and "--convertir-detallado" in caplog.text
    assert "solo funciona" in caplog.text


def test_avisa_los_archivos_que_no_son_pdf(tmp_path, caplog):
    """Una epicrisis en Word o una radiografía en JPG no entran al folio.
    No pueden desaparecer sin que el auditor se entere."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf")
    (fac / "EPICRISIS.docx").write_bytes(b"x")
    (fac / "RADIOGRAFIA.jpg").write_bytes(b"x")
    (fac / "Thumbs.db").write_bytes(b"x")  # basura de Windows: esta no se avisa
    plan = org.planificar(raiz)[0]
    assert sorted(p.name for p in plan.no_son_pdf) == ["EPICRISIS.docx", "RADIOGRAFIA.jpg"]
    with caplog.at_level(logging.INFO, logger="unir_soportes_adres"):
        org.main(["--carpeta", str(raiz), "--folio"])
    assert "NO son PDF" in caplog.text and "EPICRISIS.docx" in caplog.text


# ─── Lo que deja una corrida que se cayó a mitad ─────────────────────────────


def test_un_huerfano_a_medio_renombrar_no_se_pierde(tmp_path):
    """Un `~renombrando~HC.pdf` colgado no es basura: es la historia clínica con
    el nombre a medio cambiar. Antes, la corrida siguiente lo PISABA."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HC.pdf", paginas=3)
    _pdf(fac / f"{org.PREFIJO_TEMPORAL}HC.pdf", paginas=7)
    org.armar_folios(raiz, aplicar=True)
    paginas = sorted(len(pypdf.PdfReader(str(p)).pages) for p in fac.glob("? HISTORIA*.pdf"))
    assert paginas == [3, 7]  # los dos siguen ahí
    assert len(pypdf.PdfReader(str(fac / "HUS1_EPICRIS.pdf")).pages) == 1 + 10


def test_si_el_renombrado_revienta_a_mitad_se_deshace(tmp_path, monkeypatch):
    """Antes quedaban archivos «~renombrando~…» para siempre y la factura sin folio."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS2"
    for nombre in ("RTA_ADRES_HUS2.pdf", "HC.pdf", "DX.pdf"):
        _pdf(fac / nombre)

    original = Path.rename
    veces = {"n": 0}

    def _revienta(self, destino):
        if org.PREFIJO_TEMPORAL in str(self):
            veces["n"] += 1
            if veces["n"] == 2:
                raise PermissionError(13, "se cayó el share")
        return original(self, destino)

    monkeypatch.setattr(Path, "rename", _revienta)
    org.armar_folios(raiz, aplicar=True)
    monkeypatch.undo()

    # Todo volvió a su nombre: ni un «~renombrando~» colgado.
    assert sorted(p.name for p in fac.iterdir()) == [
        "1 RESPUESTA A GLOSA.pdf",
        "DX.pdf",
        "HC.pdf",
    ]
    # Y la corrida siguiente lo arma sin ayuda.
    plan = org.armar_folios(raiz, aplicar=True)[0]
    assert plan.estado == org.ESTADO_UNIDO and plan.paginas == 1 + 3


def test_los_huerfanos_se_avisan_en_simulacion(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / f"{org.PREFIJO_TEMPORAL}HC.pdf")
    plan = org.planificar(raiz)[0]
    assert [p.name for p in plan.temporales_colgados] == [f"{org.PREFIJO_TEMPORAL}HC.pdf"]
    assert plan.soportes == []  # con ese nombre no entra al folio
    ruta = tmp_path / "r.csv"
    org.escribir_reporte(ruta, [plan])
    assert "a medio renombrar" in ruta.read_text(encoding="utf-8-sig")


def test_renombrar_avisa_que_se_pierde_el_NIT(tmp_path, caplog):
    """Al numerar, el nombre que traía el NIT desaparece: después no hay de
    dónde sacarlo para nombrar los folios."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS311736"
    _pdf(fac / "680010079201_HUS311736_EPICRIS.pdf")
    _pdf(fac / "HC.pdf")
    with caplog.at_level(logging.WARNING, logger="unir_soportes_adres"):
        assert org.main(["--carpeta", str(raiz), "--renombrar", "--aplicar"]) == 0
    assert "se pierde el NIT" in caplog.text
    assert "--prefijo 680010079201" in caplog.text


def test_el_folio_es_estable_con_carpetas_de_nombre_raro(tmp_path):
    """`HUS379477_PEND. CARTA CORONEL` tiene punto y espacios."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS379477_PEND. CARTA CORONEL"
    _pdf(fac / "RTA_ADRES_HUS379477.pdf", paginas=1)
    _pdf(fac / "EPI.pdf", paginas=4)
    _pdf(fac / "HC.pdf", paginas=2)
    paginas = {org.armar_folios(raiz, aplicar=True)[0].paginas for _ in range(3)}
    assert paginas == {1 + 7}  # las tres corridas dejan lo mismo


def test_las_copias_de_windows_van_en_su_orden():
    """`HC.pdf`, `HC (2).pdf`, `HC (3).pdf` es como Windows nombra los repetidos.

    Con el orden natural a secas el ORIGINAL quedaba de último —«HC (2)» va
    antes que «HC.» porque el espacio pesa menos que el punto— y la historia
    clínica salía al revés dentro del folio. Caso real de la HUS311371.
    """
    nombres = ["HC (10).pdf", "HC.pdf", "HC (3).pdf", "HC (2).pdf"]
    assert sorted(nombres, key=org.clave_orden) == [
        "HC.pdf",
        "HC (2).pdf",
        "HC (3).pdf",
        "HC (10).pdf",
    ]
    # Y el orden natural de siempre sigue igual.
    assert sorted(["EVOLUCIONES 10.pdf", "EVOLUCIONES 2.pdf"], key=org.clave_orden) == [
        "EVOLUCIONES 2.pdf",
        "EVOLUCIONES 10.pdf",
    ]


def test_el_folio_pone_la_historia_clinica_en_orden(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS311371"
    _pdf(fac / "RTA_ADRES_HUS311371.pdf", paginas=1)
    _pdf(fac / "HC.pdf", paginas=2)
    _pdf(fac / "HC (2).pdf", paginas=3)
    plan = org.planificar(raiz)[0]
    assert [s.ruta.name for s in plan.soportes] == [
        "RTA_ADRES_HUS311371.pdf",
        "HC.pdf",
        "HC (2).pdf",
    ]


def test_el_numero_es_del_renglon_no_del_archivo(tmp_path):
    """Caso real de la HUS311371, tal como lo pidió el área: dos historias
    clínicas son las dos el renglón 2. En la carátula del folio hay un solo
    «2. HISTORIA CLINICA», no un 2 y un 3.
    """
    raiz = tmp_path / "G"
    fac = raiz / "HUS311371"
    _pdf(fac / "RTA_ADRES_HUS311371.pdf", paginas=1)
    _pdf(fac / "HC.pdf", paginas=2)
    _pdf(fac / "HC (2).pdf", paginas=3)
    org.armar_folios(raiz, aplicar=True)
    assert sorted(p.name for p in fac.iterdir()) == [
        "1 RESPUESTA A GLOSA.pdf",
        "2 HISTORIA CLINICA (2).pdf",
        "2 HISTORIA CLINICA.pdf",
        "HUS311371_EPICRIS.pdf",
    ]
    # Y las tres van adentro, en su orden: 1 + 2 + 3.
    assert len(pypdf.PdfReader(str(fac / "HUS311371_EPICRIS.pdf")).pages) == 1 + 6


def test_los_renglones_repetidos_son_estables_entre_corridas(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf")
    _pdf(fac / "HC.pdf")
    _pdf(fac / "HC (2).pdf")
    _pdf(fac / "HC (3).pdf")
    org.armar_folios(raiz, aplicar=True)
    antes = sorted(p.name for p in fac.iterdir())
    org.armar_folios(raiz, aplicar=True)
    assert sorted(p.name for p in fac.iterdir()) == antes
    assert "2 HISTORIA CLINICA (3).pdf" in antes


# ─── La carátula: el índice que abre el folio ────────────────────────────────


def test_la_caratula_dice_en_que_pagina_empieza_cada_renglon(tmp_path):
    """Como la pidió el área: un renglón por línea, con su página.

    El número tiene que ser la página EXACTA del folio ya armado — un índice
    que miente es peor que no tener índice.
    """
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf", paginas=68)  # 1 RESPUESTA A GLOSA
    _pdf(fac / "HC.pdf", paginas=100)  # 2 HISTORIA CLINICA
    _pdf(fac / "HC (2).pdf", paginas=67)  # …el mismo renglón 2
    _pdf(fac / "DX.pdf", paginas=14)  # 3 AYUDAS DIAGNOSTICAS
    _pdf(fac / "MED.pdf", paginas=18)  # 4 MEDICAMENTOS
    _pdf(fac / "INS.pdf", paginas=5)  # 5 INSUMOS

    plan = org.armar_folios(raiz, aplicar=True)[0]
    folio = fac / "HUS1_EPICRIS.pdf"
    lector = pypdf.PdfReader(str(folio))
    assert len(lector.pages) == 1 + 68 + 100 + 67 + 14 + 18 + 5
    assert plan.paginas == len(lector.pages)

    texto = lector.pages[0].extract_text() or ""
    # Las cinco líneas, con la página donde de verdad empieza cada renglón.
    for renglon, pagina in (
        ("1.RESPUESTA A GLOSA", 2),
        ("2.HISTORIA CLINICA", 70),
        ("3.AYUDAS DIAGNOSTICAS", 237),
        ("4.MEDICAMENTOS", 251),
        ("5.INSUMOS", 269),
    ):
        assert renglon in texto, renglon
        assert str(pagina) in texto, f"{renglon} → {pagina}"


def test_las_dos_historias_clinicas_son_UNA_linea_de_la_caratula(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf", paginas=2)
    _pdf(fac / "HC.pdf", paginas=3)
    _pdf(fac / "HC (2).pdf", paginas=4)
    plan = org.planificar(raiz)[0]
    paginas = {s.ruta: n for s, n in zip(plan.soportes, (2, 3, 4))}
    assert org.entradas_de_caratula(plan.soportes, paginas) == [
        ("1.RESPUESTA A GLOSA", 2),
        ("2.HISTORIA CLINICA", 4),
    ]


def test_el_soporte_que_no_entro_no_figura_en_la_caratula(tmp_path):
    """Un PDF dañado se omite del folio; si igual saliera en el índice, todas
    las páginas de abajo quedarían corridas."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf", paginas=2)
    _pdf(fac / "HC.pdf", paginas=3)
    plan = org.planificar(raiz)[0]
    # La historia clínica no entró (0 páginas).
    paginas = {plan.soportes[0].ruta: 2}
    assert org.entradas_de_caratula(plan.soportes, paginas) == [("1.RESPUESTA A GLOSA", 2)]


def test_sin_caratula_el_folio_se_arma_igual(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf", paginas=2)
    plan = org.armar_folios(raiz, aplicar=True, caratula=False)[0]
    assert plan.paginas == 2  # sin la página del índice
    assert len(pypdf.PdfReader(str(fac / "HUS1_EPICRIS.pdf")).pages) == 2


def test_la_caratula_no_deja_archivos_temporales(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf", paginas=2)
    _pdf(fac / "HC.pdf", paginas=3)
    org.armar_folios(raiz, aplicar=True)
    assert not [p.name for p in fac.iterdir() if ".tmp" in p.name]


@pytest.mark.parametrize(
    ("origen", "esperado"),
    [
        # Así los deja `dividir_detallado_por_factura.py`: el número y nada más.
        ("HUS352904.xlsx", "HUS352904 DETALLADO.pdf"),
        # Si el nombre ya dice qué es, no se le agrega nada.
        ("DETALLADO HUS1.xlsx", "DETALLADO HUS1.pdf"),
        ("HUS352904 DETALLADO.xlsx", "HUS352904 DETALLADO.pdf"),
    ],
)
def test_el_detallado_convertido_conserva_un_nombre_reconocible(origen, esperado):
    """`HUS352904.xlsx` pasado a `HUS352904.pdf` a secas ya no se sabe qué es:
    en la corrida siguiente se iba a OTROS del folio CLÍNICO."""
    destino = org.nombre_detallado_pdf(Path(origen))
    assert destino.name == esperado
    assert org.es_detallado(destino.name)
    assert org.clasificar(destino.name).clave == "DETALLADO"


def test_el_no_reconocido_se_avisa_con_el_nombre_con_que_llego(tmp_path, caplog):
    """El caso real de CLAUDIA: 11 archivos avisados como «3 OTROS.pdf».

    Ese es el nombre que el bot les acaba de poner; el de verdad —el que le
    diría al auditor qué archivo es— ya no está en el disco. Hay que decirle
    con cuál llegó.
    """
    raiz = tmp_path / "G"
    fac = raiz / "HUS378523"
    _pdf(fac / "RTA_ADRES_HUS378523.pdf")
    _pdf(fac / "HC.pdf")
    _pdf(fac / "FACOSTE.pdf")  # no se reconoce: va a OTROS

    with caplog.at_level(logging.INFO, logger="unir_soportes_adres"):
        assert org.main(["--carpeta", str(raiz), "--folio", "--aplicar"]) == 0

    assert (fac / "3 OTROS.pdf").exists()  # quedó renombrado
    assert "llegó como «FACOSTE.pdf»" in caplog.text


def test_el_reporte_guarda_el_nombre_con_que_llego(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf")
    _pdf(fac / "FACOSTE.pdf")
    plan = org.armar_folios(raiz, aplicar=True)
    ruta = tmp_path / "r.csv"
    org.escribir_reporte(ruta, plan)
    texto = ruta.read_text(encoding="utf-8-sig")
    assert "LLEGO COMO" in texto
    assert "FACOSTE.pdf" in texto


def test_el_nombre_original_se_conserva_entre_corridas(tmp_path):
    """En la segunda corrida el archivo ya llegó numerado: ese ES su nombre."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf")
    org.armar_folios(raiz, aplicar=True)
    plan = org.planificar(raiz)[0]
    assert plan.soportes[0].como_llego == "1 RESPUESTA A GLOSA.pdf"


# ─── El orden dentro del folio de la FACTURA ─────────────────────────────────


def _factura_pegada(ruta: Path, paginas: list[str]) -> Path:
    """Un `..._FACTURA.pdf` como el que viene con el XML: varios renglones
    pegados, cada uno con su marca en la primera página."""
    return _pdf_con_texto(ruta, paginas)


def test_partes_de_la_factura_encuentra_cada_pedazo(tmp_path):
    ruta = _factura_pegada(
        tmp_path / "680010079201_HUS311736_FACTURA.pdf",
        ["FACTURA ELECTRONICA DE VENTA HUS311736 CUFE"] * 7
        + ["DETALLADO FACTURA ELECTRONICA HUS311736"] * 2
        + ["Representacion Grafica Codigo Unico de Factura CUFE"]
        + ["Datos Totales"] * 8
        + ["NOTA Credito N 253292"],
    )
    assert org.partes_de_la_factura(ruta) == {
        "FACTURA": (1, 7),
        "DETALLADO": (8, 9),
        "DIAN": (10, 18),
        "NOTAS": (19, 19),
    }


def test_el_detallado_va_de_SEGUNDO_aunque_llegue_aparte(tmp_path):
    """El caso que reportó el área.

    El `..._FACTURA.pdf` del XML trae la factura y la representación gráfica
    PEGADAS. Si el detallado llega aparte y solo se le pone detrás, queda de
    tercero: factura → representación gráfica → detallado. El área lo quiere de
    segundo, así que hay que partir el PDF y meterlo en la mitad.
    """
    raiz = tmp_path / "G"
    fac = raiz / "HUS311371"
    _pdf(fac / "RTA_ADRES_HUS311371.pdf", paginas=2)
    _factura_pegada(
        fac / "680010079201_HUS311371_FACTURA.pdf",
        ["FACTURA ELECTRONICA DE VENTA HUS311371"] * 4
        + ["Representacion Grafica Codigo Unico de Factura CUFE"]
        + ["Datos Totales"] * 5,
    )
    _pdf_con_texto(fac / "HUS311371 DETALLADO.pdf", ["EL DETALLADO"] * 3)

    plan = org.armar_folios(raiz, aplicar=True)[0]
    folio = pypdf.PdfReader(str(fac / "680010079201_HUS311371_FACTURA.pdf"))
    assert plan.paginas_factura == 4 + 3 + 6  # sin carátula: el área no la quiere

    texto = [(p.extract_text() or "") for p in folio.pages]
    assert "FACTURA ELECTRONICA DE VENTA" in texto[0]  # 1. la factura
    assert "EL DETALLADO" in texto[4]  # 2. el detallado, en la mitad
    assert "Representacion Grafica" in texto[7]  # 3. la representación gráfica


def test_la_factura_que_ya_trae_todo_en_orden_no_se_parte(tmp_path):
    """Si el PDF del XML ya trae los renglones en su orden, se deja entero:
    partirlo y volverlo a pegar no aporta nada y sí puede dañar algo."""
    raiz = tmp_path / "G"
    fac = raiz / "HUS311736"
    _pdf(fac / "RTA_ADRES_HUS311736.pdf", paginas=2)
    _factura_pegada(
        fac / "680010079201_HUS311736_FACTURA.pdf",
        ["FACTURA ELECTRONICA DE VENTA HUS311736"] * 7
        + ["DETALLADO FACTURA ELECTRONICA HUS311736"] * 2
        + ["Representacion Grafica Codigo Unico de Factura CUFE"]
        + ["Datos Totales"] * 9,
    )
    plan = org.armar_folios(raiz, aplicar=True)[0]
    assert plan.paginas_factura == 19  # entero, tal como venía


def test_el_folio_de_la_factura_NO_lleva_caratula(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf", paginas=2)
    _pdf(fac / "680010079201_HUS1_FACTURA.pdf", paginas=5)
    plan = org.armar_folios(raiz, aplicar=True)[0]
    assert plan.paginas == 1 + 2  # el clínico SÍ la lleva
    assert plan.paginas_factura == 5  # el de la factura NO


def test_partir_la_factura_no_deja_basura(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "RTA_ADRES_HUS1.pdf", paginas=1)
    _factura_pegada(
        fac / "680010079201_HUS1_FACTURA.pdf",
        ["FACTURA ELECTRONICA DE VENTA HUS1"] * 2
        + ["Representacion Grafica Codigo Unico de Factura CUFE"] * 2,
    )
    _pdf_con_texto(fac / "HUS1 DETALLADO.pdf", ["EL DETALLADO"])
    org.armar_folios(raiz, aplicar=True)
    assert not [p.name for p in fac.iterdir() if ".tmp" in p.name]


def test_sanar_temporales_barre_la_basura_de_una_corrida_caida(tmp_path):
    raiz = tmp_path / "G"
    fac = raiz / "HUS1"
    _pdf(fac / "HC.pdf")
    (fac / "680010079201_HUS1_FACTURA.1FACTURA.tmp.pdf").write_bytes(b"basura")
    (fac / "680010079201_HUS1_EPICRIS.cuerpo.tmp.pdf").write_bytes(b"basura")
    org.sanar_temporales(raiz)
    assert not [p.name for p in fac.iterdir() if ".tmp" in p.name]
    assert (fac / "HC.pdf").exists()  # lo del auditor no se toca


def test_sanar_temporales_barre_tambien_el_pdf_tmp(tmp_path):
    """El `..._FACTURA.pdf.tmp` que deja un destino bloqueado también es basura.

    Del paquete 31068: `sanar_temporales` barría `*.tmp.pdf*` (los pedazos del
    armado) pero NO el `*.pdf.tmp` de la escritura atómica, así que el archivo
    regado se quedaba ahí corrida tras corrida.
    """
    carpeta = tmp_path / "HUS311371"
    carpeta.mkdir()
    basura = carpeta / "680010079201_HUS311371_FACTURA.pdf.tmp"
    basura.write_bytes(b"%PDF-1.4 a medias")
    pedazo = carpeta / "680010079201_HUS311371_FACTURA.1FACTURA.tmp.pdf"
    pedazo.write_bytes(b"%PDF-1.4 pedazo")
    bueno = carpeta / "1 FACTURA.pdf"
    bueno.write_bytes(b"%PDF-1.4 de verdad")

    org.sanar_temporales(tmp_path)

    assert not basura.exists(), "no barrió el .pdf.tmp"
    assert not pedazo.exists(), "no barrió el .tmp.pdf"
    assert bueno.exists(), "se llevó por delante un soporte de verdad"


def test_el_acceso_denegado_se_explica_en_cristiano():
    """«[WinError 5] Acceso denegado: <ruta larga> -> <ruta larga>» no le sirve al auditor.

    Tiene que decirle QUÉ archivo y QUÉ hacer: casi siempre está abierto en un
    visor de PDF.
    """
    e = PermissionError(
        5,
        "Acceso denegado",
        r"\\Prime\...\680010079201_HUS311371_FACTURA.pdf.tmp",
        5,
        r"\\Prime\...\680010079201_HUS311371_FACTURA.pdf",
    )
    dicho = org.explicar_error(e)

    assert "680010079201_HUS311371_FACTURA.pdf" in dicho, "no dice cuál archivo"
    assert "abierto" in dicho.lower(), "no dice qué hacer"
    assert "WinError" not in dicho


def test_explicar_error_deja_pasar_los_demas_errores():
    assert org.explicar_error(ValueError("el PDF no abre")) == "el PDF no abre"


def _abiertos(ruta: Path) -> int:
    """Cuántos descriptores del proceso apuntan a este archivo (solo Linux)."""
    fds = Path("/proc/self/fd")
    if not fds.is_dir():
        pytest.skip("sin /proc: no se puede contar descriptores abiertos")
    n = 0
    for fd in fds.iterdir():
        try:
            if fd.resolve() == ruta.resolve():
                n += 1
        except OSError:
            continue
    return n


def test_leerle_la_firma_a_un_folio_no_lo_deja_abierto(tmp_path):
    """Leer la firma no puede dejar el archivo abierto.

    Guarda de Windows: allá un archivo abierto no se deja reemplazar y
    `os.replace` responde «Acceso denegado». Hoy pypdf cierra solo, pero en
    Linux —donde corren las pruebas— sí se puede pisar un archivo abierto, así
    que sin esta guarda una fuga de este tipo pasaría de largo hasta que
    reventara en el servidor de cartera.
    """
    pdf = tmp_path / "680010079201_HUS311371_EPICRIS.pdf"
    _pdf(pdf, 2)

    assert org.es_folio_nuestro(pdf) is False
    assert _abiertos(pdf) == 0, "quedó abierto tras leerle la firma"


def test_mirar_las_partes_de_la_factura_no_la_deja_abierta(tmp_path):
    pdf = tmp_path / "1 FACTURA.pdf"
    _pdf(pdf, 3)

    org.partes_de_la_factura(pdf)

    assert _abiertos(pdf) == 0, "quedó abierta tras mirarle las partes"


# ─── El folio de las facturas que solo tienen la respuesta ───────────────────


def test_la_respuesta_sola_queda_como_folio_con_indice(tmp_path):
    """Hay facturas sin carpeta de soportes: su folio es solo la respuesta.

    Del paquete 31068: el área pidió que a esas se les ponga el índice, se
    nombren como el folio clínico y queden SUELTAS en la carpeta destino, sin
    crearles carpeta.
    """
    rtas = tmp_path / "salida"
    rtas.mkdir()
    _pdf(rtas / "RTA_ADRES_HUS403233.pdf", 3)
    destino = tmp_path / "GI-XX-XXXXX-2026"

    hechos = org.folios_de_respuestas(rtas, destino, prefijo="680010079201", aplicar=True)

    folio = destino / "680010079201_HUS403233_EPICRIS.pdf"
    assert folio.exists(), "no salió el folio con el nombre del EPICRIS"
    assert [f.name for f in destino.iterdir()] == [folio.name], "creó algo más que el PDF"
    assert len(hechos) == 1 and hechos[0].factura == "HUS403233"
    assert hechos[0].paginas == 4, "debería ser la carátula más las 3 de la respuesta"
    assert org.es_folio_nuestro(folio), "el folio quedó sin la firma del bot"


def test_solo_arma_las_facturas_de_la_lista(tmp_path):
    rtas = tmp_path / "salida"
    rtas.mkdir()
    for factura in ("HUS403233", "HUS404072", "HUS999999"):
        _pdf(rtas / f"RTA_ADRES_{factura}.pdf", 1)
    destino = tmp_path / "GI"

    org.folios_de_respuestas(
        rtas, destino, prefijo="680010079201", facturas={"HUS403233", "HUS404072"}, aplicar=True
    )

    assert sorted(f.name for f in destino.iterdir()) == [
        "680010079201_HUS403233_EPICRIS.pdf",
        "680010079201_HUS404072_EPICRIS.pdf",
    ]


def test_folio_suelto_sin_aplicar_no_escribe_nada(tmp_path):
    rtas = tmp_path / "salida"
    rtas.mkdir()
    _pdf(rtas / "RTA_ADRES_HUS403233.pdf", 2)
    destino = tmp_path / "GI"

    hechos = org.folios_de_respuestas(rtas, destino, prefijo="680010079201", aplicar=False)

    assert len(hechos) == 1
    assert not destino.exists(), "en simulación no puede crear la carpeta destino"


def test_no_pisa_un_pdf_que_no_armó_el_bot(tmp_path):
    """La misma guarda del folio: si el destino ya existe y es ajeno, no se toca."""
    rtas = tmp_path / "salida"
    rtas.mkdir()
    _pdf(rtas / "RTA_ADRES_HUS403233.pdf", 2)
    destino = tmp_path / "GI"
    destino.mkdir()
    ajeno = destino / "680010079201_HUS403233_EPICRIS.pdf"
    _pdf(ajeno, 7)

    hechos = org.folios_de_respuestas(rtas, destino, prefijo="680010079201", aplicar=True)

    Lector, _ = org._cargar_lector_escritor()
    assert len(Lector(str(ajeno)).pages) == 7, "pisó un archivo que no era del bot"
    assert "no lo escribió este bot" in hechos[0].aviso


def test_avisa_la_respuesta_cuyo_nombre_no_dice_la_factura(tmp_path):
    rtas = tmp_path / "salida"
    rtas.mkdir()
    _pdf(rtas / "no se sabe de quien.pdf", 1)
    destino = tmp_path / "GI"

    hechos = org.folios_de_respuestas(rtas, destino, prefijo="680010079201", aplicar=True)

    assert len(hechos) == 1 and not hechos[0].factura
    assert "no dice de qué factura" in hechos[0].aviso


def test_lista_de_facturas_en_txt(tmp_path):
    """El área manda la lista pegada de un Excel: con ceros, espacios y vacíos."""
    lista = tmp_path / "lista.txt"
    lista.write_text(
        "HUS403233\n  hus0000404072 \n\nHUS 404165\n# un comentario\nHUS404676\n",
        encoding="utf-8",
    )

    assert org.leer_lista_facturas(lista) == {
        "HUS403233",
        "HUS404072",
        "HUS404165",
        "HUS404676",
    }


def test_el_comando_arma_los_folios_sueltos(tmp_path):
    rtas = tmp_path / "salida"
    rtas.mkdir()
    for factura in ("HUS403233", "HUS404072"):
        _pdf(rtas / f"RTA_ADRES_{factura}.pdf", 2)
    lista = tmp_path / "lista.txt"
    lista.write_text("HUS403233\n", encoding="utf-8")
    destino = tmp_path / "GI-XX-XXXXX-2026"

    assert (
        org.main(
            [
                "--solo-respuestas",
                "--carpeta",
                str(rtas),
                "--salida",
                str(destino),
                "--lista",
                str(lista),
                "--prefijo",
                "680010079201",
                "--aplicar",
            ]
        )
        == 0
    )

    assert [f.name for f in destino.iterdir()] == ["680010079201_HUS403233_EPICRIS.pdf"]


# ─── El folio de la factura, suelto y sin carpetas ───────────────────────────


def _pdf_marcado(ruta: Path, paginas: list[str]) -> Path:
    """Un PDF donde cada página lleva el texto que la marca como su renglón."""
    from reportlab.pdfgen import canvas

    ruta.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(ruta))
    for texto in paginas:
        c.drawString(72, 720, texto)
        c.showPage()
    c.save()
    return ruta


def test_el_folio_de_la_factura_queda_suelto_y_en_orden(tmp_path):
    """La factura del XML trae la gráfica pegada; el detallado llega aparte.

    El área lo quiere 1 FACTURA · 2 DETALLADO · 3 REPRESENTACION GRAFICA, y el
    archivo suelto en la carpeta de radicación, sin carpeta propia.
    """
    xml = tmp_path / "XML"
    _pdf_marcado(
        xml / "680010079201_HUS403233_FACTURA.pdf",
        ["FACTURA ELECTRONICA DE VENTA", "sigue la factura", "REPRESENTACION GRAFICA", "y sigue"],
    )
    dets = tmp_path / "sin_aceptado"
    _pdf(dets / "HUS403233 DETALLADO.pdf", 2)
    salida = tmp_path / "GI"

    hechos = org.folios_de_facturas(xml, salida, dets, prefijo="680010079201", aplicar=True)

    folio = salida / "680010079201_HUS403233_FACTURA.pdf"
    assert folio.exists()
    assert [f.name for f in salida.iterdir()] == [folio.name], "creó algo más que el PDF"
    Lector, _ = org._cargar_lector_escritor()
    paginas = [p.extract_text() for p in Lector(str(folio)).pages]
    assert len(paginas) == 6, "2 de factura + 2 de detallado + 2 de gráfica"
    assert "FACTURA ELECTRONICA" in paginas[0]
    assert "REPRESENTACION GRAFICA" in paginas[4], "la gráfica quedó antes del detallado"
    assert hechos[0].paginas == 6
    assert org.es_folio_nuestro(folio)


def test_si_la_factura_ya_trae_el_detallado_no_se_le_agrega_otro(tmp_path):
    """Si no, el folio subiría al ADRES con el detallado DOS veces."""
    xml = tmp_path / "XML"
    _pdf_marcado(
        xml / "680010079201_HUS403233_FACTURA.pdf",
        ["FACTURA ELECTRONICA DE VENTA", "DETALLADO FACTURA", "REPRESENTACION GRAFICA"],
    )
    dets = tmp_path / "sin_aceptado"
    _pdf(dets / "HUS403233 DETALLADO.pdf", 5)
    salida = tmp_path / "GI"

    hechos = org.folios_de_facturas(xml, salida, dets, prefijo="680010079201", aplicar=True)

    Lector, _ = org._cargar_lector_escritor()
    folio = salida / "680010079201_HUS403233_FACTURA.pdf"
    assert len(Lector(str(folio)).pages) == 3, "le pegó el detallado de más"
    assert "ya trae el detallado" in hechos[0].aviso


def test_avisa_la_factura_que_no_tiene_pdf(tmp_path):
    xml = tmp_path / "XML"
    xml.mkdir()
    dets = tmp_path / "sin_aceptado"
    dets.mkdir()
    salida = tmp_path / "GI"

    hechos = org.folios_de_facturas(
        xml, salida, dets, prefijo="680010079201", facturas={"HUS403233"}, aplicar=True
    )

    assert len(hechos) == 1 and hechos[0].paginas == 0
    assert "no está el PDF de la factura" in hechos[0].aviso


def test_folio_de_factura_no_pisa_un_pdf_ajeno(tmp_path):
    xml = tmp_path / "XML"
    _pdf_marcado(xml / "680010079201_HUS403233_FACTURA.pdf", ["FACTURA ELECTRONICA DE VENTA"])
    dets = tmp_path / "sin_aceptado"
    dets.mkdir()
    salida = tmp_path / "GI"
    salida.mkdir()
    ajeno = salida / "680010079201_HUS403233_FACTURA.pdf"
    _pdf(ajeno, 9)

    hechos = org.folios_de_facturas(xml, salida, dets, prefijo="680010079201", aplicar=True)

    Lector, _ = org._cargar_lector_escritor()
    assert len(Lector(str(ajeno)).pages) == 9, "pisó un archivo que no era del bot"
    assert "no lo escribió este bot" in hechos[0].aviso


def test_el_comando_arma_los_folios_de_factura(tmp_path):
    xml = tmp_path / "XML"
    _pdf_marcado(
        xml / "680010079201_HUS403233_FACTURA.pdf",
        ["FACTURA ELECTRONICA DE VENTA", "REPRESENTACION GRAFICA"],
    )
    _pdf_marcado(xml / "680010079201_HUS404072_FACTURA.pdf", ["FACTURA ELECTRONICA DE VENTA"])
    dets = tmp_path / "sin_aceptado"
    _pdf(dets / "HUS403233 DETALLADO.pdf", 1)
    lista = tmp_path / "lista.txt"
    lista.write_text("HUS403233\n", encoding="utf-8")
    salida = tmp_path / "GI-XX-XXXXX-2026"

    assert (
        org.main(
            [
                "--solo-facturas",
                "--carpeta",
                str(xml),
                "--carpeta-facturas",
                str(xml),
                "--detallados",
                str(dets),
                "--salida",
                str(salida),
                "--lista",
                str(lista),
                "--prefijo",
                "680010079201",
                "--aplicar",
            ]
        )
        == 0
    )

    assert [f.name for f in salida.iterdir()] == ["680010079201_HUS403233_FACTURA.pdf"]


def test_solo_facturas_no_pide_la_carpeta_del_gestor(tmp_path):
    """--solo-facturas trabaja con --carpeta-facturas: exigir --carpeta sobra.

    Del paquete 31068: el comando reventó con «the following arguments are
    required: --carpeta» cuando el auditor lo corrió tal como se le indicó.
    """
    xml = tmp_path / "XML"
    _pdf_marcado(xml / "680010079201_HUS403233_FACTURA.pdf", ["FACTURA ELECTRONICA DE VENTA"])
    salida = tmp_path / "GI"

    assert (
        org.main(
            [
                "--solo-facturas",
                "--carpeta-facturas",
                str(xml),
                "--salida",
                str(salida),
                "--prefijo",
                "680010079201",
                "--aplicar",
            ]
        )
        == 0
    )

    assert (salida / "680010079201_HUS403233_FACTURA.pdf").exists()


def test_sin_carpeta_y_sin_modo_suelto_lo_dice_claro(tmp_path):
    """Quitarle el `required` no puede dejar pasar una corrida sin carpeta."""
    assert org.main(["--folio"]) == 1


# ─── Dejar en cada carpeta solo los dos folios ───────────────────────────────


def test_aparta_lo_que_no_es_folio_y_no_borra_nada(tmp_path):
    """El área pidió dejar solo EPICRIS y FACTURA. Lo demás se APARTA, no se borra.

    Son los soportes clínicos del paciente: si se borran y hay que rehacer un
    folio, no hay de dónde. Por eso se mueven a una carpeta aparte, que el
    auditor revisa y borra cuando esté seguro.
    """
    gi = tmp_path / "GI"
    carpeta = gi / "HUS404986"
    _pdf(carpeta / "680010079201_HUS404986_EPICRIS.pdf", 1)
    _pdf(carpeta / "680010079201_HUS404986_FACTURA.pdf", 1)
    _pdf(carpeta / "1 RESPUESTA A GLOSA.pdf", 1)
    _pdf(carpeta / "2 HISTORIA CLINICA.pdf", 1)
    (carpeta / "detallado.xlsx").write_text("x", encoding="utf-8")

    hechos = org.dejar_solo_los_folios(gi, aplicar=True)

    quedan = sorted(f.name for f in carpeta.iterdir())
    assert quedan == [
        "680010079201_HUS404986_EPICRIS.pdf",
        "680010079201_HUS404986_FACTURA.pdf",
    ]
    apartados = sorted(f.name for f in (gi / org.CARPETA_APARTADOS / "HUS404986").iterdir())
    assert apartados == ["1 RESPUESTA A GLOSA.pdf", "2 HISTORIA CLINICA.pdf", "detallado.xlsx"]
    assert hechos[0].apartados == 3


def test_no_toca_la_carpeta_a_la_que_le_falte_un_folio(tmp_path):
    """Sin los dos folios armados, apartar los soportes deja la factura sin nada."""
    gi = tmp_path / "GI"
    carpeta = gi / "HUS405001"
    _pdf(carpeta / "680010079201_HUS405001_EPICRIS.pdf", 1)
    _pdf(carpeta / "1 RESPUESTA A GLOSA.pdf", 1)

    hechos = org.dejar_solo_los_folios(gi, aplicar=True)

    assert (carpeta / "1 RESPUESTA A GLOSA.pdf").exists(), "apartó soportes sin el folio hecho"
    assert "falta el folio de la FACTURA" in hechos[0].aviso
    assert hechos[0].apartados == 0


def test_sin_aplicar_no_mueve_nada(tmp_path):
    gi = tmp_path / "GI"
    carpeta = gi / "HUS404986"
    _pdf(carpeta / "680010079201_HUS404986_EPICRIS.pdf", 1)
    _pdf(carpeta / "680010079201_HUS404986_FACTURA.pdf", 1)
    _pdf(carpeta / "1 RESPUESTA A GLOSA.pdf", 1)

    hechos = org.dejar_solo_los_folios(gi, aplicar=False)

    assert (carpeta / "1 RESPUESTA A GLOSA.pdf").exists()
    assert not (gi / org.CARPETA_APARTADOS).exists()
    assert hechos[0].apartados == 1, "la simulación debe decir cuántos apartaría"


def test_aguanta_carpetas_con_nota_en_el_nombre(tmp_path):
    """En el servidor vienen como «HUS354080_ACEPTADA TOTAL»."""
    gi = tmp_path / "GI"
    carpeta = gi / "HUS354080_ACEPTADA TOTAL"
    _pdf(carpeta / "680010079201_HUS354080_EPICRIS.pdf", 1)
    _pdf(carpeta / "680010079201_HUS354080_FACTURA.pdf", 1)
    _pdf(carpeta / "3 OTROS.pdf", 1)

    hechos = org.dejar_solo_los_folios(gi, aplicar=True)

    assert hechos[0].factura == "HUS354080"
    assert sorted(f.name for f in carpeta.iterdir()) == [
        "680010079201_HUS354080_EPICRIS.pdf",
        "680010079201_HUS354080_FACTURA.pdf",
    ]


def test_no_se_aparta_a_si_misma(tmp_path):
    """La carpeta de apartados no puede entrar en la barrida de la corrida siguiente."""
    gi = tmp_path / "GI"
    _pdf(gi / org.CARPETA_APARTADOS / "HUS1" / "algo.pdf", 1)
    carpeta = gi / "HUS404986"
    _pdf(carpeta / "680010079201_HUS404986_EPICRIS.pdf", 1)
    _pdf(carpeta / "680010079201_HUS404986_FACTURA.pdf", 1)

    hechos = org.dejar_solo_los_folios(gi, aplicar=True)

    assert [h.factura for h in hechos] == ["HUS404986"]
    assert (gi / org.CARPETA_APARTADOS / "HUS1" / "algo.pdf").exists()


def test_el_comando_deja_solo_los_folios(tmp_path):
    gi = tmp_path / "GI"
    carpeta = gi / "HUS404986"
    _pdf(carpeta / "680010079201_HUS404986_EPICRIS.pdf", 1)
    _pdf(carpeta / "680010079201_HUS404986_FACTURA.pdf", 1)
    _pdf(carpeta / "1 RESPUESTA A GLOSA.pdf", 1)

    assert org.main(["--dejar-solo-folios", "--carpeta", str(gi), "--aplicar"]) == 0

    assert sorted(f.name for f in carpeta.iterdir()) == [
        "680010079201_HUS404986_EPICRIS.pdf",
        "680010079201_HUS404986_FACTURA.pdf",
    ]
    assert (gi / org.CARPETA_APARTADOS / "HUS404986" / "1 RESPUESTA A GLOSA.pdf").exists()


# ─── Sacar los folios de las carpetas y dejarlos sueltos ─────────────────────


def test_saca_los_folios_y_deja_la_carpeta_vacia(tmp_path):
    """El área quiere todos los folios sueltos en la carpeta de radicación."""
    gi = tmp_path / "GI"
    carpeta = gi / "HUS404986"
    _pdf(carpeta / "680010079201_HUS404986_EPICRIS.pdf", 1)
    _pdf(carpeta / "680010079201_HUS404986_FACTURA.pdf", 1)

    hechos = org.sacar_los_folios(gi, aplicar=True)

    assert (gi / "680010079201_HUS404986_EPICRIS.pdf").exists()
    assert (gi / "680010079201_HUS404986_FACTURA.pdf").exists()
    assert not carpeta.exists(), "la carpeta quedó vacía y debía irse"
    assert hechos[0].sacados == 2


def test_no_borra_la_carpeta_si_adentro_queda_algo(tmp_path):
    """Si sobró un archivo, la carpeta se queda: no se pierde nada sin avisar."""
    gi = tmp_path / "GI"
    carpeta = gi / "HUS404986"
    _pdf(carpeta / "680010079201_HUS404986_EPICRIS.pdf", 1)
    _pdf(carpeta / "680010079201_HUS404986_FACTURA.pdf", 1)
    (carpeta / "una nota.txt").write_text("x", encoding="utf-8")

    hechos = org.sacar_los_folios(gi, aplicar=True)

    assert carpeta.exists() and (carpeta / "una nota.txt").exists()
    assert "quedó con 1 archivo" in hechos[0].aviso


def test_no_pisa_un_folio_que_ya_estaba_suelto(tmp_path):
    """Los 101 ya están sueltos: si uno se repite, no se pisa, se avisa."""
    gi = tmp_path / "GI"
    _pdf(gi / "680010079201_HUS404986_EPICRIS.pdf", 9)
    carpeta = gi / "HUS404986"
    _pdf(carpeta / "680010079201_HUS404986_EPICRIS.pdf", 1)
    _pdf(carpeta / "680010079201_HUS404986_FACTURA.pdf", 1)

    hechos = org.sacar_los_folios(gi, aplicar=True)

    Lector, _ = org._cargar_lector_escritor()
    assert len(Lector(str(gi / "680010079201_HUS404986_EPICRIS.pdf")).pages) == 9
    assert (carpeta / "680010079201_HUS404986_EPICRIS.pdf").exists(), "lo movió encima del otro"
    assert "ya hay uno suelto" in hechos[0].aviso
    assert hechos[0].sacados == 1, "el de la factura sí debía salir"


def test_sacar_sin_aplicar_no_mueve_nada(tmp_path):
    gi = tmp_path / "GI"
    carpeta = gi / "HUS404986"
    _pdf(carpeta / "680010079201_HUS404986_EPICRIS.pdf", 1)
    _pdf(carpeta / "680010079201_HUS404986_FACTURA.pdf", 1)

    hechos = org.sacar_los_folios(gi, aplicar=False)

    assert carpeta.exists() and not (gi / "680010079201_HUS404986_EPICRIS.pdf").exists()
    assert hechos[0].sacados == 2


def test_sacar_no_toca_la_carpeta_de_apartados(tmp_path):
    gi = tmp_path / "GI"
    _pdf(gi / org.CARPETA_APARTADOS / "HUS1" / "680010079201_HUS1_EPICRIS.pdf", 1)
    carpeta = gi / "HUS404986"
    _pdf(carpeta / "680010079201_HUS404986_EPICRIS.pdf", 1)

    hechos = org.sacar_los_folios(gi, aplicar=True)

    assert (gi / org.CARPETA_APARTADOS / "HUS1" / "680010079201_HUS1_EPICRIS.pdf").exists()
    assert [h.factura for h in hechos] == ["HUS404986"]


def test_el_comando_saca_los_folios(tmp_path):
    gi = tmp_path / "GI"
    carpeta = gi / "HUS404986"
    _pdf(carpeta / "680010079201_HUS404986_EPICRIS.pdf", 1)
    _pdf(carpeta / "680010079201_HUS404986_FACTURA.pdf", 1)

    assert org.main(["--sacar-folios", "--carpeta", str(gi), "--aplicar"]) == 0

    assert sorted(f.name for f in gi.iterdir()) == [
        "680010079201_HUS404986_EPICRIS.pdf",
        "680010079201_HUS404986_FACTURA.pdf",
    ]


# ─── Traer el XML de cada factura a la carpeta de radicación ─────────────────


def test_trae_el_xml_de_cada_factura_que_tiene_folio(tmp_path):
    """El XML va junto a los dos folios, suelto y sin crear carpetas."""
    gi = tmp_path / "GI"
    _pdf(gi / "680010079201_HUS403233_EPICRIS.pdf", 1)
    _pdf(gi / "680010079201_HUS403233_FACTURA.pdf", 1)
    xml = tmp_path / "XML"
    xml.mkdir()
    (xml / "680010079201_HUS403233_FACTURA.xml").write_text("<f/>", encoding="utf-8")
    (xml / "680010079201_HUS999999_FACTURA.xml").write_text("<otra/>", encoding="utf-8")

    hechos = org.traer_los_xml(gi, xml, aplicar=True)

    assert (gi / "680010079201_HUS403233_FACTURA.xml").read_text(encoding="utf-8") == "<f/>"
    assert not (gi / "680010079201_HUS999999_FACTURA.xml").exists(), "trajo una que no estaba"
    assert [h.factura for h in hechos] == ["HUS403233"] and hechos[0].traidos == 1


def test_el_xml_original_no_se_mueve(tmp_path):
    """Se COPIA: la carpeta del XML es la fuente y no puede quedar vacía."""
    gi = tmp_path / "GI"
    _pdf(gi / "680010079201_HUS403233_EPICRIS.pdf", 1)
    xml = tmp_path / "XML"
    xml.mkdir()
    origen = xml / "680010079201_HUS403233_FACTURA.xml"
    origen.write_text("<f/>", encoding="utf-8")

    org.traer_los_xml(gi, xml, aplicar=True)

    assert origen.exists(), "movió el XML en vez de copiarlo"


def test_avisa_la_factura_sin_xml(tmp_path):
    gi = tmp_path / "GI"
    _pdf(gi / "680010079201_HUS403233_EPICRIS.pdf", 1)
    xml = tmp_path / "XML"
    xml.mkdir()

    hechos = org.traer_los_xml(gi, xml, aplicar=True)

    assert hechos[0].traidos == 0 and "no está el XML" in hechos[0].aviso


def test_no_pisa_un_xml_que_ya_estaba(tmp_path):
    gi = tmp_path / "GI"
    _pdf(gi / "680010079201_HUS403233_EPICRIS.pdf", 1)
    (gi / "680010079201_HUS403233_FACTURA.xml").write_text("<el bueno/>", encoding="utf-8")
    xml = tmp_path / "XML"
    xml.mkdir()
    (xml / "680010079201_HUS403233_FACTURA.xml").write_text("<otro/>", encoding="utf-8")

    hechos = org.traer_los_xml(gi, xml, aplicar=True)

    assert (gi / "680010079201_HUS403233_FACTURA.xml").read_text(encoding="utf-8") == "<el bueno/>"
    assert "ya estaba" in hechos[0].aviso


def test_traer_xml_sin_aplicar_no_copia(tmp_path):
    gi = tmp_path / "GI"
    _pdf(gi / "680010079201_HUS403233_EPICRIS.pdf", 1)
    xml = tmp_path / "XML"
    xml.mkdir()
    (xml / "680010079201_HUS403233_FACTURA.xml").write_text("<f/>", encoding="utf-8")

    hechos = org.traer_los_xml(gi, xml, aplicar=False)

    assert not (gi / "680010079201_HUS403233_FACTURA.xml").exists()
    assert hechos[0].traidos == 1


def test_el_comando_trae_los_xml(tmp_path):
    gi = tmp_path / "GI"
    _pdf(gi / "680010079201_HUS403233_EPICRIS.pdf", 1)
    xml = tmp_path / "XML"
    xml.mkdir()
    (xml / "680010079201_HUS403233_FACTURA.xml").write_text("<f/>", encoding="utf-8")

    assert (
        org.main(["--traer-xml", "--carpeta", str(gi), "--carpeta-facturas", str(xml), "--aplicar"])
        == 0
    )

    assert (gi / "680010079201_HUS403233_FACTURA.xml").exists()


# ─── El detallado que se trae de su propia carpeta ───────────────────────────
#
# El detallado es el renglón 2 del folio de la FACTURA, pero no vive en la
# carpeta del gestor: sale de `descontar_aceptado_detallado.py`, ya sin la plata
# que el hospital aceptó. Antes había que copiarlo a mano a las 76 carpetas.


def test_el_detallado_se_trae_a_la_carpeta_y_entra_al_folio(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS405985" / "HC.pdf")
    _pdf(raiz / "HUS405985" / "680010079201_HUS405985_FACTURA.pdf", paginas=4)
    det = tmp_path / "DET"
    _pdf(det / "HUS405985.pdf", paginas=2)

    plan = org.planificar(raiz)
    org.revisar_facturas(plan)
    copias = org.copiar_detallados(plan, org._indice_detallados(det), aplicar=True)
    assert [(c.factura, c.estado) for c in copias] == [("HUS405985", org.ESTADO_COPIADA)]
    # Se copia CON la palabra DETALLADO: si no, el bot no sabría qué es y en la
    # corrida siguiente se iría a OTROS del folio clínico.
    assert (raiz / "HUS405985" / "HUS405985 DETALLADO.pdf").exists()

    org.aplicar_folios(plan, aplicar=True)
    folio = raiz / "HUS405985" / "680010079201_HUS405985_FACTURA.pdf"
    assert len(pypdf.PdfReader(str(folio)).pages) == 6  # 4 de factura + 2 del detallado
    assert (raiz / "HUS405985" / "2 DETALLADO.pdf").exists()


def test_el_detallado_va_de_segundo_detras_de_la_factura(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS405985" / "680010079201_HUS405985_FACTURA.pdf", paginas=4)
    _pdf(raiz / "HUS405985" / "REPRESENTACION GRAFICA.pdf", paginas=3)
    det = tmp_path / "DET"
    _pdf(det / "HUS405985.pdf", paginas=2)
    plan = org.planificar(raiz)
    org.revisar_facturas(plan)
    org.copiar_detallados(plan, org._indice_detallados(det), aplicar=True)
    assert [s.grupo.clave for s in plan[0].soportes_factura] == ["FACTURA", "DETALLADO", "DIAN"]


def test_no_se_trae_el_detallado_si_la_factura_ya_lo_trae_adentro(tmp_path):
    """El caso de la HUS311736: el PDF del XML ya es el folio completo."""
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS311736" / "680010079201_HUS311736_FACTURA.pdf", paginas=4)
    det = tmp_path / "DET"
    _pdf(det / "HUS311736.pdf", paginas=2)
    plan = org.planificar(raiz)
    plan[0].trae_la_factura = {"FACTURA": (1, 2), "DETALLADO": (3, 4)}
    copias = org.copiar_detallados(plan, org._indice_detallados(det), aplicar=True)
    assert copias[0].estado == org.ESTADO_YA_LO_TRAE
    assert not (raiz / "HUS311736" / "HUS311736 DETALLADO.pdf").exists()


def test_no_se_trae_el_detallado_si_la_carpeta_ya_tiene_uno(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS405985" / "DETALLADO.pdf", paginas=9)
    det = tmp_path / "DET"
    _pdf(det / "HUS405985.pdf", paginas=2)
    plan = org.planificar(raiz)
    copias = org.copiar_detallados(plan, org._indice_detallados(det), aplicar=True)
    assert copias[0].estado == org.ESTADO_YA_ESTABA
    assert len(pypdf.PdfReader(str(raiz / "HUS405985" / "DETALLADO.pdf")).pages) == 9


def test_el_detallado_que_no_esta_se_avisa_y_no_se_inventa(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS999" / "HC.pdf")
    det = tmp_path / "DET"
    det.mkdir()
    plan = org.planificar(raiz)
    copias = org.copiar_detallados(plan, org._indice_detallados(det), aplicar=True)
    assert copias[0].estado == org.ESTADO_SIN_DETALLADO


def test_copiar_detallados_sin_aplicar_no_copia_pero_muestra_el_folio(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS405985" / "680010079201_HUS405985_FACTURA.pdf", paginas=4)
    det = tmp_path / "DET"
    _pdf(det / "HUS405985.pdf", paginas=2)
    plan = org.planificar(raiz)
    org.revisar_facturas(plan)
    copias = org.copiar_detallados(plan, org._indice_detallados(det), aplicar=False)
    assert copias[0].estado == org.ESTADO_SE_COPIARIA
    assert not (raiz / "HUS405985" / "HUS405985 DETALLADO.pdf").exists()
    # La simulación igual muestra el folio como va a quedar de verdad.
    assert [s.grupo.clave for s in plan[0].soportes_factura] == ["FACTURA", "DETALLADO"]


def test_el_detallado_en_excel_queda_para_convertir(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS405985" / "680010079201_HUS405985_FACTURA.pdf", paginas=4)
    det = tmp_path / "DET"
    det.mkdir()
    (det / "HUS405985.xlsx").write_bytes(b"no es un pdf")
    plan = org.planificar(raiz)
    org.revisar_facturas(plan)
    org.copiar_detallados(plan, org._indice_detallados(det), aplicar=True)
    assert (raiz / "HUS405985" / "HUS405985.xlsx").exists()
    assert plan[0].detallados_sin_pdf == [raiz / "HUS405985" / "HUS405985.xlsx"]
    # En Excel NO entra al folio: al folio solo entran PDF.
    assert [s.grupo.clave for s in plan[0].soportes_factura] == ["FACTURA"]


def test_dos_corridas_dejan_el_mismo_folio_de_factura(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS405985" / "680010079201_HUS405985_FACTURA.pdf", paginas=4)
    det = tmp_path / "DET"
    _pdf(det / "HUS405985.pdf", paginas=2)
    for _ in range(2):
        plan = org.planificar(raiz)
        org.revisar_facturas(plan)
        org.copiar_detallados(plan, org._indice_detallados(det), aplicar=True)
        org.aplicar_folios(plan, aplicar=True)
    folio = raiz / "HUS405985" / "680010079201_HUS405985_FACTURA.pdf"
    assert len(pypdf.PdfReader(str(folio)).pages) == 6


def test_main_con_detallados_de_punta_a_punta(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS405985" / "HC.pdf")
    xml = tmp_path / "XML"
    _pdf(xml / "680010079201_HUS405985_FACTURA.pdf", paginas=4)
    det = tmp_path / "DET"
    _pdf(det / "HUS405985.pdf", paginas=2)
    assert (
        org.main(
            [
                "--folio",
                "--carpeta",
                str(raiz),
                "--carpeta-facturas",
                str(xml),
                "--detallados",
                str(det),
                "--aplicar",
            ]
        )
        == 0
    )
    folio = raiz / "HUS405985" / "680010079201_HUS405985_FACTURA.pdf"
    assert len(pypdf.PdfReader(str(folio)).pages) == 6


def test_main_avisa_si_la_carpeta_de_detallados_no_existe(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS405985" / "HC.pdf")
    assert (
        org.main(["--folio", "--carpeta", str(raiz), "--detallados", str(tmp_path / "no_existe")])
        == 1
    )


# ─── La respuesta a glosa, que también se trae de su carpeta ─────────────────
#
# Es el renglón 1 del folio clínico y el documento más importante: lo que el
# hospital le contesta a la ADRES. Sale de `respuestas_adres_por_factura.py`
# como `RTA_ADRES_<FACTURA>.pdf` y era el único que había que copiar a mano.


def test_la_respuesta_a_glosa_se_trae_y_queda_de_primera(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406048" / "HC.pdf", paginas=3)
    rtas = tmp_path / "RTA"
    _pdf(rtas / "RTA_ADRES_HUS406048.pdf", paginas=2)

    plan = org.planificar(raiz)
    copias = org.copiar_respuestas(plan, org._indice_detallados(rtas), aplicar=True)
    assert [(c.factura, c.estado) for c in copias] == [("HUS406048", org.ESTADO_COPIADA)]
    assert [s.grupo.clave for s in plan[0].soportes] == ["RESPUESTA", "HISTORIA"]

    org.aplicar_folios(plan, aplicar=True, prefijo="680010079201")
    folio = raiz / "HUS406048" / "680010079201_HUS406048_EPICRIS.pdf"
    assert len(pypdf.PdfReader(str(folio)).pages) == 6  # carátula + 2 + 3
    assert (raiz / "HUS406048" / "1 RESPUESTA A GLOSA.pdf").exists()


def test_no_se_trae_la_respuesta_si_la_carpeta_ya_tiene_una(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406048" / "RESPUESTA A GLOSA.pdf", paginas=9)
    rtas = tmp_path / "RTA"
    _pdf(rtas / "RTA_ADRES_HUS406048.pdf", paginas=2)
    plan = org.planificar(raiz)
    copias = org.copiar_respuestas(plan, org._indice_detallados(rtas), aplicar=True)
    assert copias[0].estado == org.ESTADO_YA_ESTABA
    assert not (raiz / "HUS406048" / "RTA_ADRES_HUS406048.pdf").exists()


def test_la_respuesta_que_no_esta_se_avisa_y_no_se_inventa(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS999" / "HC.pdf")
    rtas = tmp_path / "RTA"
    rtas.mkdir()
    plan = org.planificar(raiz)
    copias = org.copiar_respuestas(plan, org._indice_detallados(rtas), aplicar=True)
    assert copias[0].estado == org.ESTADO_SIN_RESPUESTA


def test_copiar_respuestas_sin_aplicar_no_copia_pero_muestra_el_folio(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406048" / "HC.pdf")
    rtas = tmp_path / "RTA"
    _pdf(rtas / "RTA_ADRES_HUS406048.pdf")
    plan = org.planificar(raiz)
    copias = org.copiar_respuestas(plan, org._indice_detallados(rtas), aplicar=False)
    assert copias[0].estado == org.ESTADO_SE_COPIARIA
    assert not (raiz / "HUS406048" / "RTA_ADRES_HUS406048.pdf").exists()
    assert [s.grupo.clave for s in plan[0].soportes] == ["RESPUESTA", "HISTORIA"]


def test_la_respuesta_no_se_cuela_en_el_folio_de_la_factura(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406048" / "680010079201_HUS406048_FACTURA.pdf", paginas=4)
    rtas = tmp_path / "RTA"
    _pdf(rtas / "RTA_ADRES_HUS406048.pdf", paginas=2)
    plan = org.planificar(raiz)
    org.copiar_respuestas(plan, org._indice_detallados(rtas), aplicar=True)
    assert [s.grupo.clave for s in plan[0].soportes] == ["RESPUESTA"]
    assert [s.grupo.clave for s in plan[0].soportes_factura] == ["FACTURA"]


def test_dos_corridas_dejan_el_mismo_folio_clinico(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406048" / "HC.pdf", paginas=3)
    rtas = tmp_path / "RTA"
    _pdf(rtas / "RTA_ADRES_HUS406048.pdf", paginas=2)
    for _ in range(2):
        plan = org.planificar(raiz)
        org.copiar_respuestas(plan, org._indice_detallados(rtas), aplicar=True)
        org.aplicar_folios(plan, aplicar=True, prefijo="680010079201")
    folio = raiz / "HUS406048" / "680010079201_HUS406048_EPICRIS.pdf"
    assert len(pypdf.PdfReader(str(folio)).pages) == 6


def test_main_con_respuestas_de_punta_a_punta(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406048" / "HC.pdf", paginas=3)
    rtas = tmp_path / "RTA"
    _pdf(rtas / "RTA_ADRES_HUS406048.pdf", paginas=2)
    assert (
        org.main(
            [
                "--folio",
                "--carpeta",
                str(raiz),
                "--respuestas",
                str(rtas),
                "--prefijo",
                "680010079201",
                "--aplicar",
            ]
        )
        == 0
    )
    folio = raiz / "HUS406048" / "680010079201_HUS406048_EPICRIS.pdf"
    assert len(pypdf.PdfReader(str(folio)).pages) == 6


def test_main_avisa_si_la_carpeta_de_respuestas_no_existe(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406048" / "HC.pdf")
    assert (
        org.main(["--folio", "--carpeta", str(raiz), "--respuestas", str(tmp_path / "nada")]) == 1
    )


# ─── La nota crédito, el cuarto y último que el bot trae solo ────────────────


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        ("HUS406456.pdf", "HUS406456 NOTA CREDITO.pdf"),
        ("NC_263272_HUS352904.pdf", "NC_263272_HUS352904.pdf"),
        ("HUS406456 NOTA CREDITO.pdf", "HUS406456 NOTA CREDITO.pdf"),
    ],
)
def test_nombre_con_que_se_copia_la_nota(nombre, esperado):
    """Sin la palabra, un HUS######.pdf se va a OTROS del folio CLÍNICO."""
    assert org.nombre_nota_pdf(Path(nombre)).name == esperado


def test_la_nota_credito_se_trae_y_queda_de_cuarta(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406456" / "680010079201_HUS406456_FACTURA.pdf", paginas=3)
    _pdf(raiz / "HUS406456" / "REPRESENTACION GRAFICA.pdf", paginas=2)
    det = tmp_path / "DET"
    _pdf(det / "HUS406456.pdf", paginas=2)
    notas = tmp_path / "NOTAS"
    _pdf(notas / "HUS406456.pdf", paginas=1)

    plan = org.planificar(raiz)
    org.revisar_facturas(plan)
    org.copiar_detallados(plan, org._indice_detallados(det), aplicar=True)
    copias = org.copiar_notas(plan, org._indice_detallados(notas), aplicar=True)
    assert [(c.factura, c.estado) for c in copias] == [("HUS406456", org.ESTADO_COPIADA)]
    assert (raiz / "HUS406456" / "HUS406456 NOTA CREDITO.pdf").exists()
    assert [s.grupo.clave for s in plan[0].soportes_factura] == [
        "FACTURA",
        "DETALLADO",
        "DIAN",
        "NOTAS",
    ]
    # Y NO se cuela en el folio clínico.
    assert [s.grupo.clave for s in plan[0].soportes] == []


def test_no_se_trae_la_nota_si_la_factura_ya_la_trae_adentro(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS311736" / "680010079201_HUS311736_FACTURA.pdf", paginas=4)
    notas = tmp_path / "NOTAS"
    _pdf(notas / "HUS311736.pdf", paginas=1)
    plan = org.planificar(raiz)
    plan[0].trae_la_factura = {"FACTURA": (1, 2), "NOTAS": (3, 4)}
    copias = org.copiar_notas(plan, org._indice_detallados(notas), aplicar=True)
    assert copias[0].estado == org.ESTADO_YA_LO_TRAE
    assert not (raiz / "HUS311736" / "HUS311736 NOTA CREDITO.pdf").exists()


def test_no_se_trae_la_nota_si_la_carpeta_ya_tiene_una(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406456" / "NC_263272_HUS406456.pdf", paginas=5)
    notas = tmp_path / "NOTAS"
    _pdf(notas / "HUS406456.pdf", paginas=1)
    plan = org.planificar(raiz)
    copias = org.copiar_notas(plan, org._indice_detallados(notas), aplicar=True)
    assert copias[0].estado == org.ESTADO_YA_ESTABA


def test_la_nota_que_no_esta_se_avisa_y_no_se_inventa(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS999" / "HC.pdf")
    notas = tmp_path / "NOTAS"
    notas.mkdir()
    plan = org.planificar(raiz)
    copias = org.copiar_notas(plan, org._indice_detallados(notas), aplicar=True)
    assert copias[0].estado == org.ESTADO_SIN_NOTA


def test_copiar_notas_sin_aplicar_no_copia(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406456" / "680010079201_HUS406456_FACTURA.pdf", paginas=3)
    notas = tmp_path / "NOTAS"
    _pdf(notas / "HUS406456.pdf", paginas=1)
    plan = org.planificar(raiz)
    copias = org.copiar_notas(plan, org._indice_detallados(notas), aplicar=False)
    assert copias[0].estado == org.ESTADO_SE_COPIARIA
    assert not (raiz / "HUS406456" / "HUS406456 NOTA CREDITO.pdf").exists()


def test_el_folio_de_la_factura_sale_en_el_orden_del_area(tmp_path):
    """FACTURA, DETALLADO, REPRESENTACIÓN GRÁFICA, NOTA CRÉDITO."""
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406456" / "680010079201_HUS406456_FACTURA.pdf", paginas=3)
    _pdf(raiz / "HUS406456" / "REPRESENTACION GRAFICA.pdf", paginas=4)
    det = tmp_path / "DET"
    _pdf(det / "HUS406456.pdf", paginas=6)
    notas = tmp_path / "NOTAS"
    _pdf(notas / "HUS406456.pdf", paginas=1)
    assert (
        org.main(
            [
                "--folio",
                "--carpeta",
                str(raiz),
                "--detallados",
                str(det),
                "--notas",
                str(notas),
                "--prefijo",
                "680010079201",
                "--aplicar",
            ]
        )
        == 0
    )
    folio = raiz / "HUS406456" / "680010079201_HUS406456_FACTURA.pdf"
    assert len(pypdf.PdfReader(str(folio)).pages) == 14  # 3 + 6 + 4 + 1


def test_main_avisa_si_la_carpeta_de_notas_no_existe(tmp_path):
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS406456" / "HC.pdf")
    assert org.main(["--folio", "--carpeta", str(raiz), "--notas", str(tmp_path / "nada")]) == 1


# ─── En la carpeta del XML manda la palabra FACTURA, no el alfabeto ──────────


def test_la_poliza_no_puede_pasar_por_factura(tmp_path):
    """Junto a `..._FACTURA.pdf` vive `..._INFOPOL.pdf`, de la póliza.

    Hoy gana la factura solo porque la F va antes que la I. Si a una le faltara
    su `_FACTURA.pdf`, el folio se armaría con la póliza y nadie se enteraría.
    """
    xml = tmp_path / "XML"
    _pdf(xml / "680010079201_HUS406456_INFOPOL.pdf")
    _pdf(xml / "680010079201_HUS406456_FACTURA.pdf")
    # Y una a la que solo le llegó la póliza: no se toma como su factura.
    _pdf(xml / "680010079201_HUS999_INFOPOL.pdf")

    indice = org.indice_facturas(xml)
    assert indice["HUS406456"].name == "680010079201_HUS406456_FACTURA.pdf"
    assert indice["HUS999"].name == "680010079201_HUS999_INFOPOL.pdf"
    assert not org.es_factura("680010079201_HUS999_INFOPOL.pdf")
    assert org.es_factura("680010079201_HUS406456_FACTURA.pdf")


# ─── El folio que el área deja en la carpeta del XML ──────────────────────────


def _folio_de_factura_ya_armado(tmp_path: Path) -> Path:
    """Arma un folio de verdad y devuelve su ruta, ya con la firma del bot."""
    raiz = tmp_path / "YA ARMADA"
    fac = raiz / "HUS311736"
    _pdf(fac / "680010079201_HUS311736_FACTURA.pdf")
    _pdf(fac / "HUS311736 DETALLADO.pdf")
    org.armar_folios(raiz, aplicar=True)
    folio = fac / "680010079201_HUS311736_FACTURA.pdf"
    assert org.es_folio_nuestro(folio), "el folio de prueba salió sin firma"
    return folio


def test_el_folio_que_quedo_en_la_carpeta_del_xml_no_pasa_por_factura(tmp_path):
    """El folio se llama igual que la factura: sin la firma, nadie los distingue.

    El área entrega los folios dejándolos en la misma carpeta del XML, encima
    de la factura original. Si el bot se llevara ese PDF en la corrida
    siguiente, armaría un folio DENTRO de otro folio, con la carátula vieja en
    la mitad, y el ADRES lo recibiría así.
    """
    xml = tmp_path / "XML"
    xml.mkdir()
    (xml / "680010079201_HUS311736_FACTURA.pdf").write_bytes(
        _folio_de_factura_ya_armado(tmp_path).read_bytes()
    )

    raiz = tmp_path / "G"
    _pdf(raiz / "HUS311736" / "HC.pdf")
    plan = org.planificar(raiz)
    copias = org.copiar_facturas(plan, org.indice_facturas(xml), aplicar=True)

    assert copias[0].estado == org.ESTADO_ES_FOLIO
    assert not (raiz / "HUS311736" / "680010079201_HUS311736_FACTURA.pdf").exists()
    assert plan[0].omitidos and "no la factura original" in plan[0].omitidos[0]


def test_la_factura_que_ya_esta_en_la_carpeta_manda_sobre_la_del_xml(tmp_path):
    """Las facturas ya armadas se pueden volver a correr sin susto.

    Cuando lleguen las notas crédito que faltaban, el área vuelve a correr el
    bot apuntando a la carpeta del XML donde ya dejó los folios. Como la
    factura original ya está en la carpeta de la factura, el XML ni se mira.
    """
    xml = tmp_path / "XML"
    xml.mkdir()
    (xml / "680010079201_HUS311736_FACTURA.pdf").write_bytes(
        _folio_de_factura_ya_armado(tmp_path).read_bytes()
    )

    raiz = tmp_path / "G"
    _pdf(raiz / "HUS311736" / "1 FACTURA.pdf", paginas=3)
    copias = org.copiar_facturas(org.planificar(raiz), org.indice_facturas(xml), aplicar=True)

    assert copias[0].estado == org.ESTADO_YA_ESTABA


def test_una_factura_de_verdad_sigue_pasando(tmp_path):
    """El candado mira la firma, no el nombre: la factura del XML no se frena."""
    xml = tmp_path / "XML"
    _pdf(xml / "680010079201_HUS311736_FACTURA.pdf")
    raiz = tmp_path / "G"
    _pdf(raiz / "HUS311736" / "HC.pdf")
    copias = org.copiar_facturas(org.planificar(raiz), org.indice_facturas(xml), aplicar=True)

    assert copias[0].estado == org.ESTADO_COPIADA
    assert (raiz / "HUS311736" / "680010079201_HUS311736_FACTURA.pdf").exists()
