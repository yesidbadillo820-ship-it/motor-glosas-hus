### G-73 grupo B, lote 4: el consolidado de la pre-auditoría sale ordenado (P-270) (09-12)

Del grupo B del informe, Yesid escribió el 09-12-2026: «B: confirmo todas». En el P-270
eso quiere decir «Sí»: el botón «Exportar Excel» de la pre-auditoría saca el consolidado
ordenado, como el que se le entregó el 27-11, armado fuera del motor
(`bitacora/2026-11-27_1236_pre-auditoria-el-consolidado-del-27-11-ordenado-para-leer.md`).
Los guiones de ese día no están en el repositorio: se rehízo en el generador del motor
(`app/services/preauditoria_excel.py`). Rama `opencode/g73-grupo-b-lote-4-excel-ordenado`,
PR en borrador contra `motor-glosas`.

**FACTURAS.** Las 29 columnas van en seis bloques de colores:
1. la factura;
2. el resultado;
3. de dónde viene;
4. quién la trabajó;
5. los plazos;
6. lo que escribió el gestor.

Además:
- la factura, la entidad y el valor quedan fijos a la izquierda;
- arriba dice cuántas facturas y cuánta plata se ven con el filtro puesto;
- «Lo que escribió el gestor» y «Observaciones» son una sola columna, y si dicen cosas
  distintas van las dos: no se pierde nada;
- cada plazo trae su estado (VENCIDA, VIGENTE, YA RADICADA, A TIEMPO, TARDÍA…) y sus días
  en columnas aparte.

Esto mueve las columnas de puesto, que no se movían desde el 22-09 «para no descuadrar a
nadie»: lo decidió Yesid con el P-270. Las otras hojas y las pruebas buscan ahora cada
columna por su título.

**El nombre de la entidad.** Sale la razón social sin la forma legal (S.A., S.A.S.,
LTDA), con la regla que ya tenía el motor para las actas, «lo demás no se adivina». La
razón social completa y el NIT van al lado. El 27-11 se usó una lista de nombres cortos
hecha para ese archivo (LA PREVISORA, MUNDIAL…), y esa lista no está en el repositorio.
No se volvió a inventar.

**RESUMEN.** Trae además:
- las vencidas para radicar (las devueltas y las pendientes);
- las que llegaron tarde de Facturación, también contadas solo desde el 23-09-2026,
  cuando se acordó el plazo;
- las facturas devueltas al menos una vez.

La tasa de devolución cuenta solo las revisadas: el Excel decía «de cada 100 facturas
revisadas» y contaba también las pendientes. El gráfico pasó de torta a barras, con el
eje desde 0.

**POR GESTOR y POR ENTIDAD.** Traen las pendientes y la fila de total, que cuadra con el
RESUMEN:
- la factura sin gestor en «Auditó» tiene su fila, y la sin entidad también;
- POR ENTIDAD trae todas las entidades: decía «las 25 con más facturas» aunque fueran
  13.

**DEVUELTAS AL DETALLE.** Cada fila tiene el alto de su texto.

**CÓMO LEER.** Explica:
- las hojas, los seis bloques y los colores;
- los estados del sistema, con las palabras del motor;
- los plazos y el nombre de la entidad;
- qué cambió.

También dice lo que no cuadra en los datos: facturas sin gestor o sin entidad, y un NIT
con dos nombres. Se avisa y no se corrige. Las hojas cortas caben a lo ancho de la
página al imprimir.

**Cómo se comprobó.** Además de las pruebas, se armó un consolidado ficticio de 32
facturas y se recalculó con LibreOffice:
- lo que se ve con el filtro (32 facturas, $ 3.200.528) es lo mismo que suma la hoja;
- RESUMEN: 32 = 12 + 10 + 10, y la tasa es 10 de 22;
- vencidas 20, tardías 29 y devueltas alguna vez 18, lo mismo que contadas a mano;
- los totales de POR GESTOR y POR ENTIDAD son iguales a los del RESUMEN.

#### PENDIENTE
- **Correrlo en el PC con el consolidado de verdad** y abrirlo en Excel. Así se ve que
  todo cuadre con miles de facturas, y se ve cómo queda en su pantalla.
- **Los nombres cortos del área** (LA PREVISORA, MUNDIAL, SOLIDARIA…): si Yesid los quiere
  así, que dé la lista por NIT y se pone como dato.
- **Si alguien tenía un Excel que lee la hoja FACTURAS por la letra de la columna**, hay
  que revisarlo, porque las columnas cambiaron de puesto.

#### LO QUE SIGUE
- En el PC, después de fusionar: en «Pre-auditoría» → «Exportar Excel», abrir el
  libro y leer primero «CÓMO LEER».
- Grupos R y E del informe.

#### CHANGELOG
- `app/services/preauditoria_excel.py`:
  - `BLOQUES_FACTURAS`, `COLUMNAS_FACTURAS`, `PLAZO_RAD`, `PLAZO_FAC` y `OBSERVACION`;
  - `columna()` y `_letra()`;
  - `estado_del_plazo`, `una_sola_observacion`, `nombre_corto_de_la_entidad`,
    `lo_que_no_cuadra`, `_alto_para`, `_a_lo_ancho`, `_fila_del_resumen` y `_por_grupo`;
  - `_titulo` con `sub_desde`;
  - CÓMO LEER, RESUMEN, POR GESTOR, POR ENTIDAD y FACTURAS rehechas. POR QUÉ SE
    DEVUELVEN e HISTORIAL quedaron igual.
- `app/services/plazo_envio_facturacion.py`: `ACUERDO_CON_FACTURACION = date(2026, 9, 23)`.
- **Pruebas nuevas:** `tests/test_services/test_el_consolidado_ordenado.py` (34).
- **Pruebas ajustadas** (buscan la columna por su título):
  - `test_lo_que_salio_en_la_prueba_de_preauditoria_excel.py`;
  - `test_el_excel_trae_las_devoluciones_que_tuvo.py`;
  - `tests/test_api/test_preauditoria.py`, donde «ya radicada» pasa a «YA RADICADA».
- **Docs:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`, en la sección 3.9, el Excel del
  consolidado.
