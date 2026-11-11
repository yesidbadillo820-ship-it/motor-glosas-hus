"""Lo que salió en la prueba y error de «Validadores» (11-11-2026): el motor.

Yesid, 11-11-2026: «dale, arregle los diez y siga con Consultar». Cada prueba
lleva el número del punto de la nota
(`bitacora/2026-11-11_0917_prueba-y-error-de-validadores.md`).

Los RIPS de aquí son ficticios (HUS97xxxx), menos uno: el RIPS real que
entregó el sistema de facturación (`tests/fixtures/rips/Rips_HUS558039.json`),
que es el caso real contra el que se comprobó que la revisión de estructura
no da falsas alarmas.
"""

from __future__ import annotations

import copy
import json
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import PreAuditoriaEventoRecord
from app.services import preauditoria_concurrente as motor
from app.services import validador_adres_service as vas
from app.services import validador_rips as vr
from app.services.preauditoria_contrato import ItemFactura, Paciente, PayloadFactura
from app.services.preauditoria_reglas_duras import (
    Contexto,
    regla_cruce_genero,
    regla_doble_facturacion,
)
from app.services.preauditoria_rips import RipsFactura, traducir

RAIZ = Path(__file__).resolve().parents[2]
RIPS_REAL = RAIZ / "tests" / "fixtures" / "rips" / "Rips_HUS558039.json"
HOY = date(2026, 11, 11)
PRESTADOR = "680010393301"


# ── RIPS ficticios ──────────────────────────────────────────────────────
def consulta(n=1, cups="890201", fecha="2026-11-03 10:00", valor=68000, doc="1098000111"):
    return {
        "codPrestador": PRESTADOR,
        "fechaInicioAtencion": fecha,
        "numAutorizacion": None,
        "codConsulta": cups,
        "modalidadGrupoServicioTecSal": "01",
        "grupoServicios": "01",
        "codServicio": 328,
        "finalidadTecnologiaSalud": "44",
        "causaMotivoAtencion": "38",
        "codDiagnosticoPrincipal": "I10X",
        "tipoDiagnosticoPrincipal": "01",
        "tipoDocumentoIdentificacion": "CC",
        "numDocumentoIdentificacion": doc,
        "vrServicio": valor,
        "conceptoRecaudo": "05",
        "valorPagoModerador": 0,
        "numFEVPagoModerador": None,
        "consecutivo": n,
    }


def procedimiento(n=1, cups="871121", fecha="2026-11-03 11:00", valor=45000, doc="1098000111"):
    return {
        "codPrestador": PRESTADOR,
        "fechaInicioAtencion": fecha,
        "idMIPRES": None,
        "numAutorizacion": None,
        "codProcedimiento": cups,
        "viaIngresoServicioSalud": "02",
        "modalidadGrupoServicioTecSal": "01",
        "grupoServicios": "02",
        "codServicio": 706,
        "finalidadTecnologiaSalud": "15",
        "tipoDocumentoIdentificacion": "CC",
        "numDocumentoIdentificacion": doc,
        "codDiagnosticoPrincipal": "I10X",
        "codDiagnosticoRelacionado": None,
        "codComplicacion": None,
        "vrServicio": valor,
        "conceptoRecaudo": "05",
        "valorPagoModerador": 0,
        "numFEVPagoModerador": None,
        "consecutivo": n,
    }


def usuario(sexo="F", nacimiento="1985-06-15", doc="63500111", servicios=None, n=1):
    return {
        "tipoDocumentoIdentificacion": "CC",
        "numDocumentoIdentificacion": doc,
        "tipoUsuario": "01",
        "fechaNacimiento": nacimiento,
        "codSexo": sexo,
        "codPaisResidencia": "170",
        "codMunicipioResidencia": "68001",
        "codZonaTerritorialResidencia": "01",
        "incapacidad": "NO",
        "codPaisOrigen": "170",
        "consecutivo": n,
        "servicios": servicios if servicios is not None else {"consultas": [consulta()]},
    }


def rips(factura="HUS970001", usuarios=None, **mas):
    base = {
        "numDocumentoIdObligado": "900006037",
        "numFactura": factura,
        "tipoNota": None,
        "numNota": None,
        "usuarios": usuarios if usuarios is not None else [usuario()],
    }
    base.update(mas)
    return base


def con_la_estructura_mala():
    """El de la prueba: nueve errores de los que rechaza el Ministerio."""
    c = consulta()
    c["codPrestador"] = None
    c["codDiagnosticoPrincipal"] = None
    c["fechaInicioAtencion"] = "2026-11-03"  # sin la hora
    c["tipoDocumentoIdentificacion"] = None
    c["grupoServicios"] = "99"
    u = usuario(sexo="X", nacimiento="15/06/1985", servicios={"consultas": [c]})
    u["tipoUsuario"] = None
    u["codMunicipioResidencia"] = None
    return rips("HUS970003", [u], numNota="NC-55")


def crudo(datos, codificacion="utf-8") -> bytes:
    return json.dumps(datos, ensure_ascii=False).encode(codificacion)


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


@pytest.fixture(autouse=True)
def sin_ia(monkeypatch):
    """Ninguna de estas pruebas llama a la IA."""
    from app.core.config import get_settings

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


async def revisar(db, datos, actor="gestor@hus.gov.co"):
    return await vr.revisar(db, datos, actor=actor, archivo="RIPS.json", hoy=HOY)


# ═══════════════════════════════════════════════════════════════════════
#  Punto 9 — lo que no es un RIPS se dice en claro
# ═══════════════════════════════════════════════════════════════════════
class TestLoQueNoEsUnRipsSeDiceEnClaro:
    def test_el_cuv_se_reconoce_y_se_dice(self):
        cuv = {
            "ResultState": True,
            "ProcesoId": 1,
            "NumFactura": "HUS1",
            "CodigoUnicoValidacion": "f" * 96,
        }
        with pytest.raises(vr.ArchivoNoSirve) as e:
            vr.leer(crudo(cuv), "CUV_HUS1.json")
        assert "«CUV_HUS1.json» no es el RIPS: parece el CUV" in str(e.value)
        assert "Escoja el JSON del RIPS" in str(e.value)

    @pytest.mark.parametrize(
        "bytes_, frase",
        [
            (b"FACTURA HUS1\nEsto es un texto.\n", "no es un JSON, o está dañado"),
            (b"", "está vacío"),
            (b"   \n", "está vacío"),
            (b"[]", "no tiene la forma de un RIPS"),
            (b"42", "no tiene la forma de un RIPS"),
            (b'{"hola": 1}', "le falta la lista de usuarios"),
        ],
    )
    def test_cada_archivo_que_no_sirve_dice_por_que(self, bytes_, frase):
        with pytest.raises(vr.ArchivoNoSirve) as e:
            vr.leer(bytes_, "archivo.json")
        assert frase in str(e.value)
        assert "«archivo.json»" in str(e.value)

    def test_sin_usuarios_y_sin_numero_de_factura(self):
        with pytest.raises(vr.ArchivoNoSirve, match="no trae ningún usuario"):
            vr.leer(crudo(rips(usuarios=[])))
        with pytest.raises(vr.ArchivoNoSirve, match="le falta el número de la factura"):
            vr.leer(crudo(rips(factura="")))

    def test_el_que_pasa_del_tope_lo_dice_con_el_numero_y_sin_volcar_el_archivo(self):
        """Antes la pantalla mostraba el archivo entero como error: 13 millones
        de letras con un RIPS de 15 MB."""
        muchas = [{"codConsulta": "890201", "vrServicio": 1}] * (vr.MAX_POR_FAMILIA + 1)
        with pytest.raises(vr.ArchivoNoSirve) as e:
            vr.leer(crudo(rips(usuarios=[usuario(servicios={"consultas": muchas})])))
        texto = str(e.value)
        assert "20.001 consultas de un mismo usuario" in texto
        assert "el tope es 20.000" in texto
        assert len(texto) < 300

    def test_los_archivos_del_sistema_se_leen_con_marca_y_con_la_codificacion_vieja(self):
        con_tilde = rips(
            usuarios=[
                usuario(
                    servicios={
                        "otrosServicios": [
                            {"nomTecnologiaSalud": "JERINGA NÚMERO 21 ÑANDÚ", "vrServicio": 3000}
                        ]
                    }
                )
            ]
        )
        assert vr.leer(b"\xef\xbb\xbf" + crudo(rips()))["numFactura"] == "HUS970001"
        leido = vr.leer(crudo(con_tilde, "latin-1"))
        assert (
            "ÑANDÚ" in leido["usuarios"][0]["servicios"]["otrosServicios"][0]["nomTecnologiaSalud"]
        )


# ═══════════════════════════════════════════════════════════════════════
#  Punto 1 — «Se puede radicar» no quería decir que el RIPS estuviera bien
# ═══════════════════════════════════════════════════════════════════════
class TestLaEstructuraSiSeRevisa:
    def test_el_rips_real_del_sistema_de_facturacion_no_trae_ningun_hallazgo(self):
        """El caso real: un RIPS que el Ministerio ya validó no puede salir con
        errores de estructura. Si esta prueba falla, la pantalla le grita al
        auditor por un RIPS bueno."""
        real = vr.leer(RIPS_REAL.read_bytes(), RIPS_REAL.name)
        assert vr.revisar_estructura(real) == []
        assert vr.revisar_coherencia(real, HOY) == []

    def test_el_de_la_prueba_trae_sus_nueve_errores_con_el_sitio_en_claro(self):
        hallazgos = vr.revisar_estructura(con_la_estructura_mala())
        assert len(hallazgos) == 9
        assert {h.nivel for h in hallazgos} == {"ERROR"}
        sitios = {h.donde for h in hallazgos}
        assert "Usuario 1 · consulta 1 · codPrestador" in sitios
        assert "Usuario 1 · tipoUsuario" in sitios
        assert "numNota" in sitios
        # Nada de «usuarios[0].servicios.consultas[0]» en pantalla.
        assert not any("[" in s for s in sitios)

    def test_los_textos_van_con_sus_tildes(self):
        """Ahora se ven en la página: «vacio» y «codigo» ya no."""
        textos = " ".join(
            h.que + " " + h.como for h in vr.revisar_estructura(con_la_estructura_mala())
        )
        assert "vacío" in textos and "código" in textos
        for sin_tilde in ("vacio", "codigo", " numero ", "valido"):
            assert sin_tilde not in textos, sin_tilde

    @pytest.mark.parametrize(
        "campo, se_lee",
        [
            (
                "usuarios[0].servicios.consultas[2].codPrestador",
                "Usuario 1 · consulta 3 · codPrestador",
            ),
            (
                "usuarios[4].servicios.otrosServicios[0].vrServicio",
                "Usuario 5 · otro servicio 1 · vrServicio",
            ),
            (
                "usuarios[1].servicios.hospitalizacion[0].fechaEgreso",
                "Usuario 2 · hospitalización 1 · fechaEgreso",
            ),
            ("usuarios[0].fechaNacimiento", "Usuario 1 · fechaNacimiento"),
            ("numNota", "numNota"),
            ("usuarios", "usuarios"),
        ],
    )
    def test_donde_esta_cada_cosa(self, campo, se_lee):
        assert vr.donde_esta(campo) == se_lee

    async def test_el_veredicto_ya_no_es_se_puede_radicar(self, db):
        r = await revisar(db, con_la_estructura_mala())
        assert r.veredicto == "CON_ERRORES"
        assert r.titulo == "Hay que corregir antes de radicar"
        assert r.estructura_errores == 9 and len(r.estructura) == 9
        # La cuenta en sí estaba bien: por eso antes salía «Se puede radicar».
        assert r.cuenta.status == "APROBADO" and r.cuenta.alertas == []

    async def test_el_bueno_dice_lo_que_es_y_lo_que_no_se_reviso(self, db):
        r = await revisar(db, rips())
        assert r.veredicto == "SIN_REPAROS"
        assert r.titulo == "Sin reparos en lo que se pudo revisar"
        assert "radicar" not in r.titulo.lower()
        assert (r.factura, r.usuarios, r.servicios, r.valor) == ("HUS970001", 1, 1, 68000.0)
        no = " | ".join(r.no_revisado)
        assert "La tarifa y el contrato: el RIPS no dice a qué entidad se le cobra." in no
        assert "el XML de la factura y con el CUV" in no
        assert "No se usó la IA" in no
        assert r.con_ia is False
        assert any("estructura del RIPS" in x for x in r.revisado)
        # Lo que se dice va en claro: nada de nombres de campos ni del «HIS».
        for palabra in ("numDocumentoIdObligado", "HIS", "`", "notasClinicas"):
            assert palabra not in no + " ".join(r.revisado), palabra

    async def test_no_da_por_vigente_la_resolucion_que_ya_derogaron(self, db):
        """11-11-2026, al probar «Consultar». La pantalla titulaba «RIPS de una
        factura (Res. 2275 de 2023)» y el resultado decía que la estructura se
        revisó con esa resolución, a secas. El corpus verificado del motor dice
        que la derogó la Res. 948 del 14-05-2026, y el resto del motor ya escribe
        «Res. 948/2026 (Res. 2275/2023 antes del 14-05-2026)».

        Las tablas del validador salieron de los anexos de la 2275 y nadie las ha
        comparado con los documentos de la 948: se dice eso, ni más ni menos.
        """
        from app.services import normativa_completa as corpus

        vieja = corpus.RESOLUCIONES["RESOLUCION 2275 DE 2023"]
        assert vieja["vigente"] is False and vieja["derogada_desde"] == "2026-05-14"
        assert corpus.RESOLUCIONES["RESOLUCION 948 DE 2026"]["vigente"] is True

        r = await revisar(db, rips())
        estructura = next(x for x in r.revisado if "estructura del RIPS" in x)
        assert "con las reglas del anexo técnico de la Res. 2275 de 2023" in estructura
        assert vr.NO_SE_COMPARO_CON_LA_948 in r.no_revisado
        assert "Res. 948 de 2026" in vr.NO_SE_COMPARO_CON_LA_948
        assert "derogó" in vr.NO_SE_COMPARO_CON_LA_948
        # Y no afirma lo que no sabe: ni que la 948 cambió algo, ni que no.
        for afirmacion in ("no cambió", "cambió la estructura", "son las mismas"):
            assert afirmacion not in vr.NO_SE_COMPARO_CON_LA_948

    async def test_un_valor_que_no_se_puede_leer_dice_donde_esta(self, db):
        """Sin el texto crudo del lector («Input should be a valid number…»)."""
        u = usuario(servicios={"consultas": [consulta(), consulta(2, "890202", valor="mucho")]})
        with pytest.raises(vr.ArchivoNoSirve) as e:
            await revisar(db, rips(usuarios=[u]))
        assert str(e.value) == (
            "El RIPS no se pudo leer: «Usuario 1 · consulta 2 · vrServicio» trae un valor que no corresponde."
        )

    async def test_muchos_errores_se_cuentan_todos_y_se_muestran_los_primeros(self, db):
        rotas = []
        for n in range(150):
            c = consulta(n + 1, fecha=f"2026-10-{(n % 28) + 1:02d} 10:00")
            c["codPrestador"] = None
            c["codDiagnosticoPrincipal"] = None
            rotas.append(c)
        r = await revisar(db, rips(usuarios=[usuario(servicios={"consultas": rotas})]))
        assert r.estructura_errores == 300
        assert len(r.estructura) == vr.TOPE_HALLAZGOS


class TestLoQueNoPuedeSer:
    """En la prueba salieron «Se puede radicar» una factura en $ 0, una
    negativa y una con la atención fechada en el año entrante."""

    def test_la_factura_en_cero_se_avisa(self):
        (h,) = vr.revisar_coherencia(
            rips(usuarios=[usuario(servicios={"consultas": [consulta(valor=0)]})]), HOY
        )
        assert (h.nivel, h.donde, h.que) == ("AVISO", "Toda la factura", "Los servicios suman $ 0.")

    def test_un_servicio_en_cero_dentro_de_una_factura_con_valor_no_se_avisa(self):
        """Un servicio en $ 0 dentro de un paquete es normal."""
        u = usuario(
            servicios={"consultas": [consulta(1, valor=0), consulta(2, "890202", valor=68000)]}
        )
        assert vr.revisar_coherencia(rips(usuarios=[u]), HOY) == []

    def test_el_valor_negativo_se_avisa_con_singular_y_plural(self):
        uno = rips(usuarios=[usuario(servicios={"consultas": [consulta(valor=-68000)]})])
        (h,) = vr.revisar_coherencia(uno, HOY)
        assert h.nivel == "AVISO" and h.que == "Hay 1 servicio con valor negativo."
        assert h.donde == "Usuario 1 · consulta 1"
        dos = rips(
            usuarios=[
                usuario(
                    servicios={
                        "consultas": [
                            consulta(1, valor=-1),
                            consulta(2, "890202", valor=-2),
                            consulta(3, "890701", valor=10),
                        ]
                    }
                )
            ]
        )
        (h,) = vr.revisar_coherencia(dos, HOY)
        assert h.que == "Hay 2 servicios con valor negativo."

    def test_la_fecha_futura_es_un_error(self):
        futuro = rips(
            usuarios=[usuario(servicios={"consultas": [consulta(fecha="2027-03-01 10:00")]})]
        )
        (h,) = vr.revisar_coherencia(futuro, HOY)
        assert h.nivel == "ERROR"
        assert (
            h.que
            == "Hay 1 fecha posterior a hoy (11/11/2026): en un RIPS ninguna fecha puede ser futura."
        )
        assert "Usuario 1 · consulta 1 · fechaInicioAtencion (2027-03-01 10:00)" in h.donde

    def test_la_atencion_de_hoy_no_es_futura(self):
        hoy = rips(
            usuarios=[usuario(servicios={"consultas": [consulta(fecha="2026-11-11 23:50")]})]
        )
        assert vr.revisar_coherencia(hoy, HOY) == []

    def test_atender_antes_de_nacer_es_un_error_menos_al_recien_nacido(self):
        antes = rips(
            usuarios=[
                usuario(
                    nacimiento="2026-11-05",
                    servicios={"consultas": [consulta(fecha="2026-11-03 10:00")]},
                )
            ]
        )
        (h,) = vr.revisar_coherencia(antes, HOY)
        assert h.nivel == "ERROR" and "anterior al nacimiento del paciente" in h.que
        bebe = rips(
            usuarios=[
                usuario(
                    nacimiento="2026-11-05",
                    servicios={
                        "recienNacidos": [
                            {
                                "fechaNacimiento": "2026-11-05 03:00",
                                "fechaEgreso": "2026-11-04 10:00",
                            }
                        ]
                    },
                )
            ]
        )
        assert vr.revisar_coherencia(bebe, HOY) == []

    def test_muchos_sitios_se_resumen(self):
        muchas = [consulta(n + 1, fecha="2027-01-01 10:00") for n in range(8)]
        (h,) = vr.revisar_coherencia(rips(usuarios=[usuario(servicios={"consultas": muchas})]), HOY)
        assert h.que.startswith("Hay 8 fechas posteriores a hoy")
        assert h.donde.endswith("y 5 más")

    async def test_cada_uno_cambia_el_veredicto(self, db):
        cero = await revisar(
            db, rips(usuarios=[usuario(servicios={"consultas": [consulta(valor=0)]})])
        )
        assert cero.veredicto == "CON_ADVERTENCIAS" and cero.titulo == "Con advertencias"
        futura = await revisar(
            db,
            rips(usuarios=[usuario(servicios={"consultas": [consulta(fecha="2027-03-01 10:00")]})]),
        )
        assert futura.veredicto == "CON_ERRORES"


class TestLoQueElMotorNoPudoMirarSeDice:
    async def test_un_hombre_con_ecografia_obstetrica_se_bloquea_hablandole_a_cartera(self, db):
        u = usuario(
            sexo="M", servicios={"procedimientos": [procedimiento(1, "881401", valor=95000)]}
        )
        r = await revisar(db, rips("HUS970002", [u]))
        assert r.veredicto == "CON_ERRORES"
        (alerta,) = r.cuenta.alertas
        assert alerta.regla == "cruce_genero"
        # Antes: «…se corrige antes de timbrar», que le habla al facturador.
        assert alerta.detalle.endswith("se corrige antes de radicar.")
        assert "timbrar" not in alerta.detalle

    async def test_con_un_codigo_que_el_motor_no_conoce_la_regla_no_opina_y_se_dice(self, db):
        u = usuario(
            sexo="M", servicios={"procedimientos": [procedimiento(1, "684001", valor=2350000)]}
        )
        r = await revisar(db, rips("HUS970004", [u]))
        assert r.veredicto == "SIN_REPAROS"
        no = " | ".join(r.no_revisado)
        assert (
            "El sexo, la edad y la vía: el motor no tiene el nombre del código de ningún servicio"
            in no
        )
        assert "y el sexo, la edad y la vía donde el motor conoce el servicio" not in " ".join(
            r.revisado
        )

    async def test_si_conoce_unos_y_otros_no_dice_cuantos(self, db):
        u = usuario(
            servicios={
                "consultas": [consulta(1, "890201")],
                "procedimientos": [
                    procedimiento(1, "684001"),
                    procedimiento(2, "999999", fecha="2026-11-04 08:00"),
                ],
            }
        )
        r = await revisar(db, rips(usuarios=[u]))
        assert "El sexo, la edad y la vía en 2 de los 3 servicios" in " | ".join(r.no_revisado)

    def test_al_sistema_de_facturacion_se_le_sigue_hablando_de_timbrar(self):
        """El texto de siempre no cambia para quien pregunta antes de timbrar."""
        p = PayloadFactura(
            factura="HUS1",
            paciente=Paciente(sexo="M"),
            items=[
                ItemFactura(
                    cups="881401", descripcion="ECOGRAFÍA OBSTÉTRICA TRANSABDOMINAL", valor_total=1
                )
            ],
        )
        (alerta,) = regla_cruce_genero(p, Contexto())
        assert alerta.detalle.endswith("se corrige antes de timbrar.")
        (alerta,) = regla_cruce_genero(p, Contexto(momento="antes de radicar"))
        assert alerta.detalle.endswith("se corrige antes de radicar.")


# ═══════════════════════════════════════════════════════════════════════
#  Punto 2 — dos pacientes en la misma factura no son doble facturación
# ═══════════════════════════════════════════════════════════════════════
class TestLosRepetidosSeCuentanPorPaciente:
    async def test_dos_pacientes_con_la_misma_consulta_el_mismo_dia_no_se_avisan(self, db):
        dos = rips("HUS970011", [usuario(n=1), usuario(sexo="M", doc="91500444", n=2)])
        r = await revisar(db, dos)
        assert r.cuenta.alertas == []
        assert r.veredicto == "SIN_REPAROS"
        assert r.usuarios == 2 and r.cuenta.valor_en_riesgo == 0

    async def test_el_mismo_paciente_dos_veces_si(self, db):
        u = usuario(
            servicios={
                "consultas": [
                    consulta(1, fecha="2026-11-03 10:00"),
                    consulta(2, fecha="2026-11-03 15:00"),
                ]
            }
        )
        r = await revisar(db, rips(usuarios=[u]))
        (alerta,) = r.cuenta.alertas
        assert alerta.regla == "doble_facturacion" and alerta.valor_en_riesgo == 68000

    async def test_con_dos_pacientes_el_repetido_de_uno_si_se_avisa(self, db):
        repite = usuario(
            n=1, servicios={"consultas": [consulta(1), consulta(2, fecha="2026-11-03 16:00")]}
        )
        r = await revisar(db, rips(usuarios=[repite, usuario(doc="91500444", n=2)]))
        assert [a.regla for a in r.cuenta.alertas] == ["doble_facturacion"]
        assert r.cuenta.alertas[0].valor_en_riesgo == 68000

    def test_cada_linea_lleva_a_su_paciente_solo_cuando_hay_varios(self):
        uno, _ = traducir(RipsFactura.model_validate(rips()))
        assert {i.usuario for i in uno.items} == {""}
        dos, _ = traducir(
            RipsFactura.model_validate(rips(usuarios=[usuario(n=1), usuario(doc="91500444", n=2)]))
        )
        assert [i.usuario for i in dos.items] == ["CC63500111", "CC91500444"]

    def test_sin_documento_los_pacientes_se_distinguen_por_el_orden(self):
        a, b = usuario(n=1), usuario(n=2)
        for u in (a, b):
            u["tipoDocumentoIdentificacion"] = None
            u["numDocumentoIdentificacion"] = None
        dos, _ = traducir(RipsFactura.model_validate(rips(usuarios=[a, b])))
        assert [i.usuario for i in dos.items] == ["usuario 1", "usuario 2"]

    def test_lo_que_manda_el_sistema_sin_paciente_por_linea_se_cuenta_como_antes(self):
        p = PayloadFactura(
            factura="HUS1",
            items=[
                ItemFactura(cups="890201", valor_total=10, fecha=datetime(2026, 11, 3, 10)),
                ItemFactura(cups="890201", valor_total=10, fecha=datetime(2026, 11, 3, 15)),
            ],
        )
        assert len(regla_doble_facturacion(p, Contexto())) == 1


# ═══════════════════════════════════════════════════════════════════════
#  Punto 3 — lo revisado a mano no cambia las cifras de la Pre-auditoría
# ═══════════════════════════════════════════════════════════════════════
class TestLoRevisadoAManoVaAparte:
    def _evento(self, db, factura, estado, riesgo, actor=None):
        db.add(
            PreAuditoriaEventoRecord(
                factura=factura,
                estado=estado,
                valor_en_riesgo=riesgo,
                valor_factura=riesgo * 3,
                payload_base="{}",
                alertas="[]",
                actor=actor,
            )
        )
        db.commit()

    @pytest.mark.parametrize(
        "actor, a_mano",
        [("gestor@hus.gov.co", True), ("his", False), ("", False), (None, False)],
    )
    def test_quien_es_una_persona(self, actor, a_mano):
        assert motor.es_a_mano(actor) is a_mano

    def test_la_bloqueada_de_una_persona_no_deja_riesgo_sin_resolver(self, db):
        self._evento(db, "HUS970002", "BLOQUEO", 235000, "gestor@hus.gov.co")
        r = motor.resumen(db)
        assert (r["evaluaciones"], r["facturas_bloqueadas"], r["riesgo_sin_resolver"]) == (0, 0, 0)
        assert r["a_mano"] == {"evaluaciones": 1, "por_estado": {"BLOQUEO": 1}}

    def test_ni_al_revisarla_corregida_se_vuelve_dinero_salvado(self, db):
        """En la prueba: «riesgo sin resolver $ 235.000» y, al revisarla otra
        vez, «dinero salvado $ 235.000», con una factura ficticia."""
        self._evento(db, "HUS970002", "BLOQUEO", 235000, "gestor@hus.gov.co")
        self._evento(db, "HUS970002", "APROBADO", 0, "gestor@hus.gov.co")
        r = motor.resumen(db)
        assert r["dinero_salvado"] == 0 and r["facturas_corregidas"] == 0
        assert r["a_mano"]["evaluaciones"] == 2

    def test_lo_del_sistema_de_facturacion_se_cuenta_como_siempre(self, db):
        self._evento(db, "HUS1", "BLOQUEO", 500000, "his")
        self._evento(db, "HUS1", "APROBADO", 0, "his")
        self._evento(db, "HUS2", "BLOQUEO", 900000, None)  # filas de antes, sin quién
        self._evento(db, "HUS1", "APROBADO", 0, "coordinacion@hus.gov.co")
        r = motor.resumen(db)
        assert r["evaluaciones"] == 3
        assert r["dinero_salvado"] == 500000 and r["riesgo_sin_resolver"] == 900000
        assert r["a_mano"] == {"evaluaciones": 1, "por_estado": {"APROBADO": 1}}

    def test_una_persona_no_resuelve_lo_que_bloqueo_el_sistema(self, db):
        self._evento(db, "HUS1", "BLOQUEO", 500000, "his")
        self._evento(db, "HUS1", "APROBADO", 0, "gestor@hus.gov.co")
        r = motor.resumen(db)
        assert r["dinero_salvado"] == 0 and r["riesgo_sin_resolver"] == 500000

    async def test_lo_que_revisa_la_pantalla_queda_con_el_correo(self, db):
        r = await revisar(db, rips(), actor="gestor@hus.gov.co")
        fila = db.get(PreAuditoriaEventoRecord, r.evento_id)
        assert fila.actor == "gestor@hus.gov.co" and motor.es_a_mano(fila.actor)
        assert motor.resumen(db)["evaluaciones"] == 0
        assert motor.resumen(db)["a_mano"]["evaluaciones"] == 1

    def test_fuera_del_periodo_tampoco_se_cuenta_lo_de_a_mano(self, db):
        self._evento(db, "HUS1", "BLOQUEO", 1, "gestor@hus.gov.co")
        fila = db.query(PreAuditoriaEventoRecord).one()
        fila.creado_en = datetime.now(timezone.utc) - timedelta(days=200)
        db.commit()
        assert motor.resumen(db)["a_mano"]["evaluaciones"] == 0


# ═══════════════════════════════════════════════════════════════════════
#  El ADRES: puntos 4, 5 y 10
# ═══════════════════════════════════════════════════════════════════════
N1 = "FURIPS168001039330111112026.txt"
N2 = "FURIPS268001039330111112026.txt"


def _linea_f1(vf, factura):
    def valor(campo):
        nro, _sec, _concepto, longmax, fmt, permitidos, oblig = campo
        if nro == 3:
            return factura
        if permitidos:
            return sorted(permitidos)[0]
        if fmt == "fecha":
            return "15/05/2026"
        if fmt == "num":
            return "1"
        if fmt == "dir":
            return "CALLE 10 # 20 30"
        if fmt == "depto":
            return "68"
        if fmt == "mun":
            return "001"
        return "DATO"[: (longmax or 4)] if oblig == "SI" else ""

    return ",".join(valor(c) for c in vf.E1)


def _linea_f2(vf, factura):
    def valor(campo):
        nro, _concepto, _longmax, fmt, oblig = campo
        if nro == 1:
            return factura
        if nro in (2, 3):
            return "1"
        if fmt == "num":
            return "1000"
        return "1" if oblig == "SI" else ""

    return ",".join(valor(c) for c in vf.E2)


def _paquete(carpeta: Path, facturas) -> Path:
    vf = vas._motor()
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / N1).write_text(
        "\n".join(_linea_f1(vf, f) for f in facturas) + "\n", encoding="latin-1"
    )
    (carpeta / N2).write_text(
        "\n".join(_linea_f2(vf, f) for f in facturas) + "\n", encoding="latin-1"
    )
    return carpeta


@pytest.fixture
def trabajos(tmp_path, monkeypatch):
    """Los trabajos del ADRES, en una carpeta de la prueba y con la memoria limpia."""
    monkeypatch.setattr(vas, "DIR_TRABAJOS", tmp_path / "trabajos")
    vas.DIR_TRABAJOS.mkdir()
    monkeypatch.setattr(vas, "_trabajos", {})
    return vas.DIR_TRABAJOS


class TestElFuripsVacioSeDice:
    """Punto 5: antes salía «Listo · 0 facturas» y el botón del Excel fallaba."""

    @pytest.mark.parametrize("contenido", ["", "\n\n   \n"])
    def test_el_vacio_termina_en_error_con_su_mensaje(self, trabajos, contenido):
        tid, carpeta = vas.crear_trabajo("gestor@hus.gov.co")
        (carpeta / N1).write_text(contenido, encoding="latin-1")
        (carpeta / N2).write_text(contenido, encoding="latin-1")
        vas.correr_validacion(tid, carpeta)
        tr = vas.estado(tid)
        assert tr["estado"] == "ERROR"
        assert tr["mensaje"] == vas.MENSAJE_FURIPS_VACIO
        assert "no traen ninguna reclamación" in tr["mensaje"]
        assert vas.generar_informe(tid) is None
        assert not vas.ruta_informe(tid).exists()


class TestElExcelQuedaArmadoAlTerminar:
    """Punto 4: se armaba dentro de la descarga, y con un paquete grande el
    navegador se quedaba esperando sin saber."""

    def test_al_terminar_el_excel_ya_esta_en_el_disco(self, trabajos):
        tid, carpeta = vas.crear_trabajo("gestor@hus.gov.co")
        _paquete(carpeta, ["HUS980001", "HUS980002", "HUS980003"])
        vas.correr_validacion(tid, carpeta, sin_pdf=True)
        tr = vas.estado(tid)
        assert tr["estado"] == "LISTO" and len(tr["resultados"]) == 3
        assert Path(tr["informe"]).exists()
        assert vas.generar_informe(tid) == Path(tr["informe"])

    def test_bajarlo_no_lo_vuelve_a_armar(self, trabajos, monkeypatch):
        tid, carpeta = vas.crear_trabajo("gestor@hus.gov.co")
        _paquete(carpeta, ["HUS980001"])
        vas.correr_validacion(tid, carpeta, sin_pdf=True)
        real = vas._motor()

        class _NoSeLlama:
            def __getattr__(self, nombre):
                if nombre == "generar_excel":
                    raise AssertionError("el Excel se volvió a armar al bajarlo")
                return getattr(real, nombre)

        monkeypatch.setattr(vas, "_motor", lambda: _NoSeLlama())
        assert vas.generar_informe(tid).exists()
        assert vas.generar_informe(tid).exists()

    def test_mientras_lo_arma_el_estado_lo_dice(self, trabajos, monkeypatch):
        vistos = []
        real = vas._motor()

        class _Espia:
            def __getattr__(self, nombre):
                if nombre == "generar_excel":

                    def generar(*a, **k):
                        vistos.append((vas.estado(tid)["estado"], vas.estado(tid)["mensaje"]))
                        return real.generar_excel(*a, **k)

                    return generar
                return getattr(real, nombre)

        monkeypatch.setattr(vas, "_motor", lambda: _Espia())
        tid, carpeta = vas.crear_trabajo()
        _paquete(carpeta, ["HUS980001", "HUS980002"])
        vas.correr_validacion(tid, carpeta, sin_pdf=True)
        assert vistos == [(vas.ESTADO_ARMANDO, "Armando el Excel de 2 factura(s)…")]
        assert vas.estado(tid)["estado"] == "LISTO"

    def test_si_el_excel_no_se_puede_guardar_el_trabajo_lo_dice(self, trabajos, monkeypatch):
        real = vas._motor()

        class _NoGuarda:
            def __getattr__(self, nombre):
                if nombre == "generar_excel":
                    return lambda *a, **k: None
                return getattr(real, nombre)

        monkeypatch.setattr(vas, "_motor", lambda: _NoGuarda())
        tid, carpeta = vas.crear_trabajo()
        _paquete(carpeta, ["HUS980001"])
        vas.correr_validacion(tid, carpeta, sin_pdf=True)
        tr = vas.estado(tid)
        assert tr["estado"] == "ERROR" and "el Excel no se pudo guardar" in tr["mensaje"]

    def test_la_carpeta_de_los_soportes_sale_como_la_subio_el_auditor(self, trabajos):
        """Menor del punto 10: el Excel mostraba la carpeta temporal del motor."""
        from openpyxl import load_workbook

        tid, carpeta = vas.crear_trabajo()
        _paquete(carpeta / "ADRES", ["HUS980001"])
        soporte = carpeta / "ADRES" / "HUS980001"
        soporte.mkdir()
        (soporte / "HUS980001_FACTURA.pdf").write_bytes(b"%PDF-1.4\n% ficticio\n")
        vas.correr_validacion(tid, carpeta, sin_pdf=True)
        hoja = load_workbook(vas.generar_informe(tid))["SOPORTES"]
        carpetas = [f[1] for f in hoja.iter_rows(min_row=2, values_only=True)]
        assert carpetas == ["ADRES/HUS980001"]
        assert str(trabajos) not in " ".join(str(c) for c in carpetas)


class TestLaValidacionDeCadaQuienNoSeBorraPorLasDeLosDemas:
    """Menor del punto 10: veinte validaciones de otra persona le borraron al
    gestor la suya, con el botón «Bajar el Excel» todavía en pantalla."""

    def test_la_ultima_de_cada_persona_se_queda(self, trabajos):
        mia, carpeta_mia = vas.crear_trabajo("gestor@hus.gov.co")
        for _ in range(vas.MAX_TRABAJOS_VIVOS + 5):
            vas.crear_trabajo("coordinacion@hus.gov.co")
        assert vas.estado(mia) is not None
        assert carpeta_mia.exists()
        assert len(vas._trabajos) <= vas.MAX_TRABAJOS_VIVOS

    def test_las_viejas_de_la_misma_persona_si_se_van(self, trabajos):
        primera, carpeta = vas.crear_trabajo("gestor@hus.gov.co")
        for _ in range(vas.MAX_TRABAJOS_VIVOS):
            vas.crear_trabajo("gestor@hus.gov.co")
        assert vas.estado(primera) is None and not carpeta.exists()

    def test_con_mas_personas_que_el_tope_manda_el_disco(self, trabajos):
        for n in range(vas.MAX_TRABAJOS_VIVOS + 6):
            vas.crear_trabajo(f"persona{n}@hus.gov.co")
        assert len(vas._trabajos) == vas.MAX_TRABAJOS_VIVOS
        assert len(list(trabajos.iterdir())) == vas.MAX_TRABAJOS_VIVOS

    def test_el_correo_no_distingue_mayusculas(self, trabajos):
        mia, _ = vas.crear_trabajo("Gestor@HUS.gov.co")
        assert vas.estado(mia)["quien"] == "gestor@hus.gov.co"

    def test_descartar_un_trabajo_que_no_arranco(self, trabajos):
        tid, _ = vas.crear_trabajo("gestor@hus.gov.co")
        vas.descartar_trabajo(tid)
        assert vas.estado(tid) is None
        vas.descartar_trabajo("noexiste")  # no revienta


class TestDondeSeGuardaLoQueSeSube:
    """Punto 6: dos archivos con el mismo nombre se pisaban."""

    def test_el_mismo_nombre_dos_veces_no_se_pisa(self, tmp_path):
        uno = vas.ruta_para_guardar(tmp_path, "RIPS.json")
        uno.write_text("1")
        dos = vas.ruta_para_guardar(tmp_path, "RIPS.json")
        dos.write_text("2")
        tres = vas.ruta_para_guardar(tmp_path, "RIPS.json")
        assert [uno.name, dos.name, tres.name] == ["RIPS.json", "RIPS (2).json", "RIPS (3).json"]

    def test_con_carpetas_cada_uno_queda_en_la_suya(self, tmp_path):
        a = vas.ruta_para_guardar(tmp_path, "OCTUBRE/HUS1/RIPS.json", con_carpetas=True)
        b = vas.ruta_para_guardar(tmp_path, "OCTUBRE\\HUS2\\RIPS.json", con_carpetas=True)
        assert a == tmp_path / "OCTUBRE" / "HUS1" / "RIPS.json"
        assert b == tmp_path / "OCTUBRE" / "HUS2" / "RIPS.json"
        assert a.parent.is_dir() and b.parent.is_dir()

    def test_sin_pedirlo_las_carpetas_no_se_conservan(self, tmp_path):
        assert vas.ruta_para_guardar(tmp_path, "OCTUBRE/HUS1/RIPS.json") == tmp_path / "RIPS.json"

    @pytest.mark.parametrize(
        "nombre",
        [
            "../../fuera.json",
            "..\\..\\fuera.json",
            "/etc/fuera.json",
            "C:\\Windows\\fuera.json",
            "a/../../fuera.json",
        ],
    )
    def test_nada_se_guarda_fuera_de_la_carpeta(self, tmp_path, nombre):
        destino = tmp_path / "trabajo"
        destino.mkdir()
        ruta = vas.ruta_para_guardar(destino, nombre, con_carpetas=True)
        assert destino.resolve() in ruta.resolve().parents
        assert ruta.name == "fuera.json"

    def test_una_ruta_que_windows_no_abre_se_guarda_sin_sus_carpetas(self, tmp_path):
        larga = "/".join(["CARPETA CON UN NOMBRE BIEN LARGO"] * 9) + "/RIPS.json"
        ruta = vas.ruta_para_guardar(tmp_path, larga, con_carpetas=True)
        assert ruta == tmp_path / "RIPS.json"
        ruta.write_text("1")
        # Y si llega otro igual, tampoco lo pisa.
        assert vas.ruta_para_guardar(tmp_path, larga, con_carpetas=True).name == "RIPS (2).json"

    def test_un_nombre_vacio_tambien_tiene_donde_caer(self, tmp_path):
        assert vas.ruta_para_guardar(tmp_path, "").name == "archivo"

    def test_el_zip_no_escribe_en_la_carpeta_de_al_lado(self, tmp_path):
        """La comprobación era «empieza por…»: «…/abc_otra/x» pasaba por estar
        «dentro» de «…/abc»."""
        destino = tmp_path / "abc"
        destino.mkdir()
        z = tmp_path / "malo.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("../abc_otra/escapado.txt", "x")
            zf.writestr("adentro/bien.txt", "x")
        assert vas.extraer_zip_seguro(z, destino) == 1
        assert (destino / "adentro" / "bien.txt").exists()
        assert not (tmp_path / "abc_otra").exists()


class TestLasAutorizaciones:
    """Punto 6: decía que todo estaba bien cuando no había leído nada."""

    def _carpeta(self, tmp_path, archivos: dict) -> Path:
        subido = tmp_path / "subido"
        for nombre, datos in archivos.items():
            ruta = subido / nombre
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_bytes(datos if isinstance(datos, bytes) else crudo(datos))
        return subido

    CUV = {"ResultState": True, "NumFactura": "HUS970022", "CodigoUnicoValidacion": "a" * 96}

    def test_si_solo_se_sube_el_cuv_no_hay_informe_y_se_dice_que_es(self, tmp_path):
        subido = self._carpeta(tmp_path, {"CUV_HUS970022.json": self.CUV})
        salida = tmp_path / "informe.xlsx"
        with pytest.raises(vas.SinRips) as e:
            vas.informe_de_autorizaciones(subido, salida)
        assert str(e.value) == (
            "«CUV_HUS970022.json» no es un RIPS: parece el CUV (la respuesta del Ministerio). "
            "Escoja el JSON del RIPS."
        )
        assert not salida.exists()

    def test_varios_que_no_son_rips_se_nombran(self, tmp_path):
        subido = self._carpeta(
            tmp_path, {"a.json": self.CUV, "b.json": b"no soy json", "c.json": {"hola": 1}}
        )
        with pytest.raises(vas.SinRips) as e:
            vas.informe_de_autorizaciones(subido, tmp_path / "informe.xlsx")
        texto = str(e.value)
        assert texto.startswith("Ninguno de los 3 archivos es un RIPS:")
        assert "«b.json» no es un JSON, o está dañado" in texto
        assert "Expecting value" not in texto

    def test_sin_ningun_json_tambien_se_dice(self, tmp_path):
        subido = self._carpeta(tmp_path, {"leame.txt": b"hola"})
        with pytest.raises(vas.SinRips, match="ningún archivo .json"):
            vas.informe_de_autorizaciones(subido, tmp_path / "informe.xlsx")

    def test_con_rips_y_cuv_se_cuenta_cada_cosa(self, tmp_path):
        from openpyxl import load_workbook

        subido = self._carpeta(
            tmp_path,
            {
                "OCTUBRE/HUS970021/RIPS.json": rips("HUS970021"),
                "OCTUBRE/HUS970022/RIPS.json": rips("HUS970022"),
                "OCTUBRE/HUS970022/CUV.json": self.CUV,
            },
        )
        salida = tmp_path / "informe.xlsx"
        hecho = vas.informe_de_autorizaciones(subido, salida)
        assert (hecho["leidos"], len(hecho["no_leidos"]), hecho["servicios"]) == (2, 1, 2)
        resumen = list(load_workbook(salida)["RESUMEN"].iter_rows(min_row=2, values_only=True))
        # Los dos RIPS que se llaman igual están los dos, cada uno con su carpeta.
        assert [(f[1], f[9]) for f in resumen[:2]] == [
            ("HUS970021", "OCTUBRE/HUS970021/RIPS.json"),
            ("HUS970022", "OCTUBRE/HUS970022/RIPS.json"),
        ]
        assert str(tmp_path) not in " ".join(str(f[9]) for f in resumen[:2])


def test_el_rips_de_la_prueba_no_se_cambia_al_revisarlo(db):
    """La revisión lee: lo que se le pasa queda como estaba."""
    original = con_la_estructura_mala()
    copia = copy.deepcopy(original)
    vr.revisar_estructura(original)
    vr.revisar_coherencia(original, HOY)
    assert original == copia
