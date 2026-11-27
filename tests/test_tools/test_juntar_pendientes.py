"""Los PENDIENTE de la bitácora, juntos, del más nuevo al más viejo y fuera del repo.

POR QUÉ EXISTE (E2 del plan del fin de semana, 27-11-2026). Cada chat deja lo que quedó
pendiente en su propio archivo de `bitacora/`; son cientos. `tools/juntar_pendientes.py`
los junta en un solo archivo, con la fecha y el tema de cada uno, y lo guarda fuera del
repositorio (el autodespliegue del PC borraría lo que quede adentro).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from tools import juntar_pendientes as jp

RAIZ = Path(__file__).resolve().parents[2]


def _nota(carpeta: Path, nombre: str, texto: str) -> None:
    (carpeta / nombre).write_text(texto, encoding="utf-8")


def _bitacora_de_prueba(tmp_path: Path) -> Path:
    carpeta = tmp_path / "bitacora"
    carpeta.mkdir()
    _nota(
        carpeta,
        "2026-11-20_0900_lo-viejo.md",
        "### Lo viejo (20-11)\n\nSe hizo algo.\n\n#### PENDIENTE\n- Decidir lo viejo.\n",
    )
    _nota(
        carpeta,
        "2026-11-27_1712_lo-nuevo.md",
        "### Lo nuevo (27-11)\n\nSe hizo otra cosa.\n\n#### PENDIENTE\n- Mirar en el PC.\n"
        "\n#### LO QUE SIGUE\n- La batería.\n",
    )
    _nota(carpeta, "2026-11-25_1000_sin-pendiente.md", "### Sin pendiente (25-11)\n\nListo.\n")
    _nota(carpeta, "Mal Nombre.md", "### Algo\n\nTexto.\n")
    _nota(carpeta, "README.md", "# La carpeta\n")
    return carpeta


def test_el_mas_nuevo_va_primero_con_su_fecha_y_su_tema(tmp_path):
    lectura = jp.leer_pendientes(_bitacora_de_prueba(tmp_path))
    assert [p.tema for p in lectura.pendientes] == ["Lo nuevo (27-11)", "Lo viejo (20-11)"]
    assert lectura.pendientes[0].fecha == "27-11-2026" and lectura.pendientes[0].hora == "17:12"
    assert lectura.pendientes[0].texto == "- Mirar en el PC.", "solo el PENDIENTE, no LO QUE SIGUE"
    assert lectura.sin_pendiente == 1


def test_los_pendientes_con_algo_mas_en_el_titulo_tambien_salen():
    """El caso real del 09-11 (acta 910): tres PENDIENTE en un archivo, dos con apellido."""
    texto = (
        "### Acta 910 (09-11)\n\nHecho.\n\n#### PENDIENTE\n- Lo primero.\n\n"
        "#### LO QUE SIGUE\n- Seguir.\n\n#### Las cinco quedaron validadas\nNarración.\n\n"
        "#### PENDIENTE (portal nuevo)\n- Lo del portal.\n\n#### CHANGELOG (tabla nueva)\n- x\n\n"
        "#### PENDIENTE (segundo piloto)\n- Lo del piloto.\n"
    )
    assert jp.bloques_pendientes(texto) == [
        ("", "- Lo primero."),
        ("(portal nuevo)", "- Lo del portal."),
        ("(segundo piloto)", "- Lo del piloto."),
    ]


def test_lo_que_viene_despues_con_otro_titulo_no_es_pendiente():
    """El caso real del 27-10 (MP-13): «REVISIÓN EN CONTRA» venía después del PENDIENTE."""
    texto = (
        "### MP-13 (27-10)\n\nHecho.\n\n#### PENDIENTE\n- Confirmar con Yesid.\n\n"
        "#### REVISIÓN EN CONTRA (28-10)\nLo que se revisó al otro día.\n\n#### LO QUE SIGUE\n- y\n"
    )
    assert jp.bloques_pendientes(texto) == [("", "- Confirmar con Yesid.")]


def test_un_archivo_mal_nombrado_no_tumba_el_resto_y_se_dice(tmp_path):
    lectura = jp.leer_pendientes(_bitacora_de_prueba(tmp_path))
    assert len(lectura.ilegibles) == 1 and lectura.ilegibles[0].startswith("Mal Nombre.md:")
    reporte = jp.armar_reporte(lectura, datetime(2026, 11, 27, 18, 0))
    assert "## Archivos que no se pudieron leer" in reporte
    assert reporte.index("Lo nuevo (27-11)") < reporte.index("Lo viejo (20-11)")
    assert "`bitacora/2026-11-27_1712_lo-nuevo.md`" in reporte
    assert "Sin pendiente" not in reporte


def test_escribe_fuera_del_repositorio(tmp_path, capsys):
    salida = tmp_path / "afuera" / "pendientes.md"
    codigo = jp.main(["--salida", str(salida), "--carpeta", str(_bitacora_de_prueba(tmp_path))])
    assert codigo == 0 and salida.is_file()
    assert "Mirar en el PC." in salida.read_text(encoding="utf-8")
    assert "2 pendientes, en 2 archivos" in capsys.readouterr().out


def test_no_escribe_dentro_del_repositorio(tmp_path, capsys):
    adentro = RAIZ / "artifacts" / "no_debe_quedar.md"
    codigo = jp.main(["--salida", str(adentro), "--carpeta", str(_bitacora_de_prueba(tmp_path))])
    assert codigo == 2 and not adentro.exists()
    assert "dentro del repositorio" in capsys.readouterr().out


def test_la_carpeta_de_siempre_queda_fuera_del_repositorio():
    assert not jp.dentro_del_repositorio(jp.carpeta_de_salida() / "x.md")
    assert jp.NOMBRE_DE_LA_CARPETA == "PENDIENTES DEL MOTOR"


def test_con_la_bitacora_de_verdad(tmp_path):
    """El caso real: la carpeta bitacora/ del repositorio se lee entera."""
    lectura = jp.leer_pendientes()
    assert len(lectura.pendientes) > 50
    nombres = [p.archivo for p in lectura.pendientes]
    assert nombres == sorted(nombres, reverse=True), "del más nuevo al más viejo"
    salida = tmp_path / "pendientes.md"
    assert jp.main(["--salida", str(salida)]) == 0
    assert salida.read_text(encoding="utf-8").startswith("# Pendientes de la bitácora")
