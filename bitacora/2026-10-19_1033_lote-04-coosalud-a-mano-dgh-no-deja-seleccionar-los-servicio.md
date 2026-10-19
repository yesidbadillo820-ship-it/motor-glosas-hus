### LOTE 04 COOSALUD a mano: DGH no deja seleccionar los servicios (19-10)

Yesid mandó `ERRORES_3.xlsx`, sin texto. Es el archivo de errores de DGH de un
cargue con fecha 09-10, y trae las mismas 24 filas de las mismas 9 facturas del
LOTE 04 que se le había entregado esa mañana (HUS347999, 349203, 350346,
350375, 354673, 354850, 355428, 356176 y 356219). Las 24 dicen lo mismo:
«el servicio existe en la cuenta por cobrar, pero no se encontraron servicios
seleccionables para la factura».

Ya les había pasado el 22-09. Ningún código lo arregla, y el registro dice qué
se hace (DGH-14): se digitan a mano en la pantalla de DGH.

**El defecto del bot, que es lo que importa.** El consolidado no conocía ese
mensaje:
- con `--rechazados ERRORES_3.xlsx` volvía a armar el mismo OBJECIONES de 24
  filas;
- el verificador lo daba VERDE.

Así salió el LOTE 04 de la mañana, con la sugerencia de «intentar el cargue».
Se arregló la causa:
- el consolidado reconoce el mensaje y lo avisa;
- el verificador da ROJO si una de esas facturas sigue en el archivo;
- sacarlas del reintento lo ordena Yesid (DGH-01). Con la orden
  `--sacar-no-seleccionables`:
  - salen del OBJECIONES, y el CDCONSEC se vuelve a numerar;
  - quedan en la hoja `A_MANO_EN_DGH` del REVISAR, con lo que se digita y con
    la nota de lo completado, reubicado o ajustado;
  - si todo el lote va a mano, no queda OBJECIONES para subir.

La primera versión las sacaba sola. La revisión en contra lo señaló: DGH-01
dice que del reintento nunca sale una factura por decisión de Claude, así que
pasó a ser una orden.

Se probó con el caso real (LOTE 04 + ERRORES_3):
- sin la orden, el OBJECIONES queda con las 24 filas y el verificador da ROJO,
  con el aviso;
- con la orden, quedan 0 filas para subir, y 9 facturas, 24 renglones y
  $2.508.829 en la hoja, iguales renglón por renglón al LOTE 04 de la mañana.

El LOTE 03 sigue VERDE con el verificador nuevo.

**Lo que se le entregó:**
- el LEEME («LOTE 04 COOSALUD VA A MANO EN DGH»);
- el REVISAR con la hoja `A_MANO_EN_DGH` y las 9 facturas para ir tachando.

**Pista para digitarlas, sacada del export de SEGUIMIENTO del 13-10:** dos
facturas viejas de este mismo grupo entraron el 24-09 (consecutivos 193206 y
193207), y en DGH quedaron con un código distinto al de la glosa:
- la HUS0000347898, glosada como 890282, quedó como 39143A-18;
- la HUS0000355572, glosada como 882298, quedó como 31125H.

En la pantalla conviene buscar cada servicio por la descripción y el valor. Por
qué DGH no deja seleccionarlas por archivo no está comprobado: solo se ve
dentro de DGH.

**Lo que no cuadra:** el 22-09 cayó también la HUS0000350361. No está en el
CRUCE de las 58 ni en el export de SEGUIMIENTO del 13-10. Se le pidió mirarla
en DGH.

**Lo que Yesid vio en DGH (19-10, más tarde).** «ESTAN ASI EN DGH»:
- las 9 del LOTE 04 aparecen «SIN SERVICIOS EN DGH», así que tampoco se ven
  para digitarlas a mano;
- 9 están en «SALDO CERO»: las 8 del grupo 2 del CRUCE y la HUS356346, que no
  estaba en ninguna base.

Lo que no cuadra: el DGReport del 23-09 sí les trae servicios y saldo
completo a las 9 «sin servicios». Quedó como P-74 en el registro: a quién se
le pide que lo revise y qué se hace con la glosa de VCO de las de saldo cero.

**Estado de las 155 facturas pendientes (la lista de Daniel del 15-10).** Se
cruzaron contra todo lo que hay del trabajo: el CRUCE, los lotes 01 a 04, el
MASIVO, la recepción de DGH del 13-10, la hoja de Cartera, las bases de DGH y
4.481 archivos más. Se entregó
`ESTADO 155 FACTURAS PENDIENTES COOSALUD 19-10-2026.xlsx`:

| Grupo | Facturas | Glosado en VCO |
|---|---|---|
| LOTE 03, entregado el 15-10 | 11 | $50.360.041 |
| Sin servicios en DGH | 9 | $2.508.829 |
| Saldo cero en DGH | 9 | $35.191.657 |
| Glosa nueva sin el ZIP de VCO (HUS357770, 364022, 364044) | 3 | $7.431.622 |
| Sin glosa en VCO | 26 | $0 |
| No están en el CRUCE del 15-10 | 97 | sin datos aquí |

Las 58 del CRUCE suman $95.492.149, al peso. De las 97 no hay ningún archivo
de VCO ni de DGH en este trabajo que las traiga. No están en la recepción de
DGH del 13-10, que solo trae lo cargado en septiembre y octubre de 2026.

**Búsqueda en el servidor de glosas (Z:), pedida por Yesid.** Pidió mirar si
hay información de estas facturas en `03-GLOSAS ESCANEADAS 2.0\2026` y
`\2025`. Claude no tiene acceso a Z:, así que se le entregó el buscador
`buscar_facturas_z.py` con su comando. Busca las 155 facturas:
- en los nombres de carpetas y archivos;
- dentro de los ZIP, hasta 3 niveles;
- en el texto de los Excel, CSV y TXT.

Anota cada hallazgo en el CSV apenas aparece, y retoma por mes si se corta.
Se probó con una carpeta armada a propósito: encontró los 6 casos sembrados,
sin falsos positivos, y aguantó un ZIP dañado. No quedó en el repositorio:
está en la entrega. Si sirve, se vuelve bot.

**Resultado de la búsqueda en Z: (19-10, tarde).** Yesid corrió el buscador
y mandó el CSV: 5.414 hallazgos de las 155 facturas.

*Un error del buscador, dicho y corregido.* Lo hallado «por contenido» dentro
de los Excel no sirve tal cual. El buscador leía el XML entero, y los Excel
grandes con renglones vacíos con formato traen `<row r="345502">`. Por eso
15 archivos de SAVIA, ADRES y la base de DGH «encontraron» las 155 a la vez.
La prueba de antes de entregarlo no traía un Excel así. Se corrigió: en el
contenido solo cuenta la factura escrita como «HUS…» en una celda. Se probó
con un Excel que reproduce la trampa.

*Lo seguro, por el nombre de los archivos:*
- **151 de las 155 tienen archivos de VCO en Z:**. La mayoría son
  `DEVOLUCION HUS….xlsx` (664 archivos).
- **De las 97 que no están en el CRUCE, 94 tienen solo DEVOLUCIÓN** (sin
  archivo de GLOSAS), archivadas entre junio de 2025 y septiembre de 2026.
  O sea, son devoluciones de COOSALUD, no glosas, y por eso no estaban en el
  CRUCE. Las otras 3 (HUS341899, HUS345502 y HUS346909) no tienen nada con su
  número en el nombre.
- **Las del paquete del 09-10** (LOTE 03 y las de saldo cero) tuvieron
  DEVOLUCIÓN el 16 o el 25-06-2025, y después la GLOSA, archivada el
  08-10-2026.
- **Las 9 «sin servicios»** (paquete del 22-09): 7 tienen solo la GLOSA, del
  22-09-2026, y 2 además la devolución del 25-06-2025.
- **HUS356346, la de saldo cero de $26.320.822:** junto a su devolución del
  16-06-2025 está `FACTURAS NC\HUS356346 NC 171248.xlsx`, una nota crédito
  cuyo archivo es del 30-10-2025. Muy probablemente es lo que la dejó en saldo
  cero en DGH, y después COOSALUD la glosó en el paquete del 09-10. Esto es
  deducción, sin comprobar en DGH.
- **La carpeta `FACTURAS NC` de esa devolución del 16-06-2025 trae 20
  facturas.** Entre ellas hay 6 de las 9 de saldo cero: 349873, 356346,
  358726, 358730, 359780 y 360053. Es una pista de que el saldo cero viene de
  notas crédito, sin comprobar. Solo la HUS356346 lleva «NC» en el nombre del
  archivo.

Lo revisó a ciegas otro revisor desde el CSV: 155 de 155 iguales.

Se entregaron:
- `RASTRO EN Z 155 FACTURAS COOSALUD 19-10-2026.xlsx`;
- el segundo bot `recoger_archivos_z.py`, que copia esos archivos de Z:,
  confirma lo hallado por contenido y lo empaca en un ZIP, para leer el código
  y el motivo de cada devolución.

**Historia en VCO de las 155 (19-10, noche).** Yesid corrió
`recoger_archivos_z.py` y mandó el ZIP: 638 archivos de VCO de 151 facturas.
Lo confirmado por contenido son las mismas 151; las otras 4 (HUS341899,
345502, 346909 y 410664) no salen en Z: por ningún lado. Con eso se armó
`HISTORIA VCO 155 FACTURAS COOSALUD 19-10-2026.xlsx`, radicación por
radicación. En su última radicación archivada en Z:, estos son los estados:
- **122 están DEVUELTAS:** las 94 que no estaban en el CRUCE, 25 de las «sin
  glosa» y las 3 de glosa nueva. Las causales son:
  - 817 USUARIO RETIRADO O MOROSO: 94;
  - 849 FACTURA NO CUMPLE REQUISITOS LEGALES: 22;
  - DE1601, otro responsable de pago: 6.

  Son devoluciones: se contestan subsanando y radicando otra vez, no con un
  OBJECIONES de glosas.
- **29 están GLOSADAS:** el LOTE 03, las de saldo cero y las «sin servicios».
  Las del paquete del 09-10 se radicaron en abril de 2025, se las devolvieron
  con 849 en junio de 2025, se radicaron otra vez el 11 y el 12-09-2026, y
  ahí las glosaron.
- **HUS0000356346 está anulada:** su archivo dice «Anulación de Factura
  Nº:HUS0000356346 · NOTA Credito N° 171248». Se volvió a radicar en VCO y la
  glosaron en $26.320.822. Quedó anotado en la P-74.
- **Las 3 de glosa nueva** (HUS357770, 364022 y 364044): en Z: solo está su
  devolución de junio de 2025, porque la glosa del 18-09-2026 no se archivó
  allí. Sigue haciendo falta su ZIP de VCO.
- **Ojo con «DEVUELTA».** Es lo último que está ARCHIVADO en Z:. En 28
  facturas (las 25 «sin glosa» y las 3 de glosa nueva), el CRUCE de VCO del
  15-10 trae una radicación más nueva, AUDITADA, que no está en Z:. De las 97
  no hay otro dato de VCO.
- **Historial de las devoluciones.** Muchas van y vienen entre DE1601 y 817,
  con hasta 5 radicaciones entre septiembre de 2025 y septiembre de 2026.

Lo rehízo a ciegas otro revisor desde los archivos, y salieron iguales:
- 155 facturas;
- 304 radicaciones;
- 274 devoluciones.

**LOTE 03 otra vez (19-10, 14:35).** Yesid lo pidió para subirlo de nuevo.
Se rehízo con los mismos insumos del 15-10 y la fecha del cargue 19/10/2026
(G-01). Salió idéntico renglón por renglón: solo cambian CDFECDOC y
CROFECOBJ. Son 11 facturas, 490 renglones y $50.360.041, y el verificador
dio VERDE, revisado contra el modelo, la base, ERRORES_LOTE_1 y ERRORES_3.
Lleva el mismo nombre para que reemplace al del 15-10.

**El LOTE 03 entró a DGH (19-10, tarde).** Yesid mandó `RECEPCIÓN DE OBJECIÓN
N° 196260.xlsx`:
- 11 facturas, consecutivos 196260 a 196270, todas Confirmado;
- 486 conceptos por $50.360.041, igual al peso que el OBJECIONES;
- DGH las registró con FechaDocumento y FechaObjecion del 09-10-2026, no del
  19-10.

Pidió el MASIVO para el Ing. Nelson, pero ese archivo es el reporte de
RECEPCIÓN (26 columnas, `CRRPRECEPCIONOBJECION`). Trae un Oid por factura
(633913 a 633923), no el `ListadoConceptos.Oid` de cada concepto. Por CO-26
no sirve, y los Oid no se inventan. Se le pidieron en un solo mensaje:
- el export de SEGUIMIENTO (34 columnas) de esos consecutivos;
- la hoja GLOSAS_Y_DEVOLUCIONES que traiga las 11 (CO-04).

#### PENDIENTE

*(Revisado el 19-10 en la noche. Se quitó lo que Yesid ya mandó: el CSV de la
búsqueda en Z:, el SEGUIMIENTO del LOTE 03 y la radicación de esas 11. El
MASIVO del LOTE 03 está en `bitacora/2026-10-19_1515_masivo-lote-03-…`.)*

- **P-74:** qué se hace con las 9 «sin servicios» y con las 9 de saldo cero.
- **Las 97 que no están en el CRUCE:**
  - En Z:, 94 aparecen DEVUELTAS. Ese es solo su último archivo en Z:, no el
    estado de hoy en VCO: falta confirmarlo en VCO, y saber si alguna tiene
    glosa y por cuánto.
  - Las otras 3 (HUS341899, HUS345502 y HUS346909) no tienen nada en Z:.
    Hay que buscarlas en VCO.
  - Las devueltas se contestan subsanando y radicando otra vez, no con un
    OBJECIONES.
- **Para un MASIVO de las 9 «sin servicios»:**
  - su export de SEGUIMIENTO, cuando DGH les muestre los servicios;
  - su hoja GLOSAS_Y_DEVOLUCIONES, o la fecha de recepción del paquete del
    22-09, porque no están en la del 13-10.

  Su radicación está en la BD de Cartera (P-82).
- **La HUS0000350361:** ver en DGH qué pasó con ella.
- **El LOTE 05:** el ZIP de VCO de la HUS357770, la HUS364022 y la HUS364044.
  La HUS356346 ya no va: está en saldo cero.
- **De la revisión en contra, para otro día** (ya pasaba antes de este
  cambio): el paso 6 del README («CORREGIR ERRORES DGH.bat») no sirve con el
  formato de errores que DGH devuelve hoy.

#### LO QUE SIGUE

- Cuando llegue el SEGUIMIENTO, mirar con qué código quedó en DGH cada servicio
  digitado a mano y anotarlo. Eso dice si había un camino por archivo.

**Lo que quedó en pie de la revisión en contra** (59 revisores; terminó
después de fusionados el #973 y el #974). Se arregló en un cambio aparte:
- **Un REVISAR viejo.** Si una corrida no deja nada que revisar, ahora se
  borra el REVISAR de la corrida anterior. Antes, su hoja `A_MANO_EN_DGH`
  podía mandar digitar facturas que ya iban en el OBJECIONES nuevo, y así se
  objetaban dos veces.
- **El verificador ya no calla** los otros errores de DGH del Excel de
  `--rechazados`: los avisa, sin cambiar el veredicto.
- **El aviso al leer los errores** dice «las que vengan en este cargue», para
  no prometer una hoja cuando la factura ya se omitió.
- **Pruebas nuevas:**
  - dos archivos de errores a la vez, como el caso real;
  - la omitida que además va a mano;
  - la observación de la guía;
  - el lote sin cargue con facturas en NO_INCLUIDOS.

La batería completa dio VERDE (20.522 pruebas).

#### CHANGELOG

- Arreglos de la revisión en contra, en el PR aparte:
  - `tools/consolidar_coosalud.py`: borra el REVISAR viejo cuando no hay nada
    que revisar, y cambia el texto del aviso;
  - `tools/verificar_objeciones_dgh.py`: el aviso de los otros errores;
  - 7 pruebas más en `test_coosalud_no_seleccionables.py`, para un total de
    24. Las 2 del REVISAR viejo y del aviso fallan con el código anterior.

- `tools/consolidar_coosalud.py`:
  - `RE_NO_SELECCIONABLE` y `_texto_mensaje`, que reconocen el mensaje con
    tildes, saltos de línea, `_x000d_` o mayúsculas;
  - `leer_rechazados_dgh(..., a_mano=set)`: una celda con los dos errores ya
    no pierde el «no tiene asociado»;
  - la orden `--sacar-no-seleccionables` (DGH-01) y `apartar_a_mano()`, que
    saca las facturas y vuelve a numerar el CDCONSEC;
  - la hoja `A_MANO_EN_DGH` del REVISAR, con la columna «ojo»;
  - COMPLETADOS, REUBICADOS y VALOR_AJUSTADO ya no cuentan lo que va a mano;
  - el lote sin cargue no escribe OBJECIONES, y borra el viejo del mismo
    nombre;
  - `_sin_cargue_txt` dice cuántas van a mano y cuántas quedaron fuera;
  - la lectura de `--rechazados` ahora pasa aunque no se dé la base;
  - con un verificador de otra versión al lado, avisa y sigue (antes se caía
    con TypeError).
- `tools/verificar_objeciones_dgh.py`: `verificar(..., a_mano=)` y
  `verificar_varios(..., a_mano=)` dan error con esas facturas, y `--rechazados`
  las lee, aun sin `--base`.
- `tests/test_tools/test_coosalud_no_seleccionables.py`: 17 pruebas. Las 9
  primeras se corrieron contra el código anterior: 8 fallan y la novena
  comprueba que lo de antes sigue igual. La batería completa dio VERDE.
- Documentación:
  - `docs/DECISIONES_DEL_AUDITOR.md`, DGH-14: el caso y la aplicación
    automática, que lo propuso Claude;
  - `tools/README_consolidar_coosalud.md`;
  - `docs/CONTEXTO_COOSALUD.md`;
  - `docs/ENTREGA_MODULO_COOSALUD.md`.
