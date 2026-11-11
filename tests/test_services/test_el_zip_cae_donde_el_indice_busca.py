"""El .zip de soportes tiene que caer donde el índice sí busca (20-08-2026).

La carpeta de soportes se resolvía en DOS lugares con reglas distintas:

    Indexador                        Subida del .zip
    1. config/soportes_root.txt      1. SOPORTES_LOCAL_ROOT
    2. SOPORTES_ROOT                 2. SOPORTES_ROOT
    3. SOPORTES_LOCAL_ROOT           3. /tmp/motor-soportes
    4. /tmp/motor-soportes

La subida **ni siquiera leía** `config/soportes_root.txt`, que es donde el
hospital dejó escrita la suya (`\\\\Prime\\radicacion_2026`).

Resultado: el auditor subía un .zip, el motor decía «subido», y los PDFs
quedaban en una carpeta que el índice **nunca recorre**. Después buscaba la
factura, no aparecía, y no había forma de entender por qué — el archivo
estaba, pero en otro lado.

Dos lugares decidiendo lo mismo con reglas distintas es un defecto esperando
el momento.

11-11-2026 — LO QUE CAMBIÓ, Y LO QUE NO. Ese arreglo hizo que la subida usara
la misma carpeta del índice, que en el PC es el servidor del hospital
(`\\\\Prime\\radicacion_2026`): el motor quedó ESCRIBIENDO en la carpeta
oficial de radicación. Yesid listó el servidor ese día y ahí estaba la carpeta
`contratos`, creada por el motor. Ahora lo que se sube a mano va a la carpeta
propia del motor (`carpeta_de_lo_subido`) y el índice recorre LAS DOS. La
lección del 20-08 sigue en pie y es la que cuidan estas pruebas: lo que se
sube tiene que aparecer al buscar, y la carpeta se decide en un solo lugar.
"""

from __future__ import annotations

from app.services import soportes_autodiscovery_service as svc


class TestUnaSolaRespuestaParaTodos:
    def test_manda_el_archivo_del_hospital_sobre_las_variables(self, monkeypatch, tmp_path):
        """`config/soportes_root.txt` va primero a propósito: el vigilante que
        revive el motor conserva las variables de cuando ÉL arrancó."""
        monkeypatch.setattr(svc, "_raiz_configurada", lambda: r"\\Prime\radicacion_2026")
        monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path / "otra"))
        monkeypatch.setenv("SOPORTES_LOCAL_ROOT", str(tmp_path / "otra-mas"))
        assert svc.raiz_de_soportes() == r"\\Prime\radicacion_2026"

    def test_sin_ese_archivo_manda_SOPORTES_ROOT(self, monkeypatch, tmp_path):
        monkeypatch.setattr(svc, "_raiz_configurada", lambda: None)
        monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path / "share"))
        monkeypatch.setenv("SOPORTES_LOCAL_ROOT", str(tmp_path / "local"))
        assert svc.raiz_de_soportes() == str(tmp_path / "share")

    def test_después_SOPORTES_LOCAL_ROOT(self, monkeypatch, tmp_path):
        monkeypatch.setattr(svc, "_raiz_configurada", lambda: None)
        monkeypatch.delenv("SOPORTES_ROOT", raising=False)
        monkeypatch.setenv("SOPORTES_LOCAL_ROOT", str(tmp_path / "local"))
        assert svc.raiz_de_soportes() == str(tmp_path / "local")

    def test_y_sin_nada_configurado_el_default(self, monkeypatch):
        monkeypatch.setattr(svc, "_raiz_configurada", lambda: None)
        monkeypatch.delenv("SOPORTES_ROOT", raising=False)
        monkeypatch.delenv("SOPORTES_LOCAL_ROOT", raising=False)
        assert svc.raiz_de_soportes() == "/tmp/motor-soportes"


class TestElIndiceYLaSubidaMiranLoMismo:
    """La prueba que importa: que no puedan volver a separarse."""

    def test_el_indexador_usa_el_resolvedor_unico(self, monkeypatch, tmp_path):
        destino = tmp_path / "elegida"
        monkeypatch.setattr(svc, "raiz_de_soportes", lambda: str(destino))
        indexador = svc.SoportesIndexer()
        assert str(indexador.raiz) == str(destino)

    def test_la_subida_del_zip_usa_el_mismo(self, monkeypatch, tmp_path):
        destino = tmp_path / "elegida"
        monkeypatch.setattr(svc, "raiz_de_soportes", lambda: str(destino))
        from app.api.routers import soportes as router

        assert str(router._local_root()) == str(destino)

    def test_con_el_servidor_configurado_no_caen_en_el_pero_el_indice_las_ve(
        self, monkeypatch, tmp_path
    ):
        """El caso real: el hospital configura su servidor. Lo subido a mano no
        va al servidor (el motor solo lo lee), y el índice recorre el servidor
        y además la carpeta de lo subido."""
        servidor = tmp_path / "radicacion_2026"
        propia = tmp_path / "data" / "soportes"
        monkeypatch.setattr(svc, "_raiz_configurada", lambda: str(servidor))
        monkeypatch.delenv("SOPORTES_ROOT", raising=False)
        monkeypatch.setenv("SOPORTES_LOCAL_ROOT", str(propia))

        from app.api.routers import soportes as router

        indexador = svc.SoportesIndexer()
        assert str(indexador.raiz) == str(servidor)
        assert str(router._local_root()) == str(propia)
        assert str(router._local_root()) != str(indexador.raiz)
        assert [str(r) for r in indexador.raices_extra] == [str(propia)]

    def test_sin_servidor_configurado_siguen_siendo_la_misma(self, monkeypatch, tmp_path):
        """En una instalación sin servidor de archivos no hay nada que cuidar:
        la subida y el índice usan la misma carpeta, como desde el 20-08."""
        monkeypatch.setattr(svc, "_raiz_configurada", lambda: None)
        monkeypatch.delenv("SOPORTES_ROOT", raising=False)
        monkeypatch.setenv("SOPORTES_LOCAL_ROOT", str(tmp_path / "local"))

        from app.api.routers import soportes as router

        indexador = svc.SoportesIndexer()
        assert str(router._local_root()) == str(indexador.raiz)
        assert indexador.raices_extra == []

    def test_el_router_ya_no_resuelve_por_su_cuenta(self):
        """Si alguien vuelve a poner la resolución a mano en el router, esta
        prueba se pone roja."""
        import inspect

        from app.api.routers import soportes as router

        fuente = inspect.getsource(router._local_root)
        assert "os.getenv" not in fuente, (
            "El router volvió a resolver la carpeta por su cuenta. Así fue como "
            "los .zip terminaron en una carpeta que el índice nunca recorre."
        )
        assert "carpeta_de_lo_subido" in fuente
