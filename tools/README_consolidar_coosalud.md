# Guía: `consolidar_coosalud.py` — Consolidados + archivo de OBJECIONES (DGH)

Bot que automatiza los pasos 2 a 5 de la guía de cartera de COOSALUD. Parte de la
carpeta **CARGUE MASIVO COOSALUD** (la que arma `organizar_cargue_masivo_coosalud.py`)
y produce, en un solo paso, los consolidados y el archivo de cargue de objeciones
para DGH.

Reemplaza el proceso manual de: consolidar con Power Query, crear la columna
OBSERVACIÓN FINAL, agrupar por `id_detalle` con `Text.Combine`, hacer el BUSCARV
al detalle, filtrar/arreglar la base DGH y diligenciar el archivo de objeciones.

---

## 1) Uso

**Forma fácil (sin terminal):** deja `CONSOLIDAR COOSALUD.bat` junto a
`consolidar_coosalud.py`, arrastra la carpeta "CARGUE MASIVO COOSALUD" encima
del `.bat` (o doble clic) y responde: fecha y, si la tienes, la ruta de la
base DGH. Instala `openpyxl` solo la primera vez.

**Por terminal** (los comandos van en UNA sola línea — el separador `^` solo
funciona en CMD, no en PowerShell):

```bat
REM Básico (sin base DGH: SLNSERPRO sale del codigo_servicio del detalle)
py consolidar_coosalud.py --carpeta "D:\USUARIO CARTERA\Desktop\CARGUE MASIVO COOSALUD" --fecha 04/07/2026

REM Completo, con la base DGH para el cruce
py consolidar_coosalud.py --carpeta "D:\USUARIO CARTERA\Desktop\CARGUE MASIVO COOSALUD" --fecha 04/07/2026 --servicios "D:\...\SERVICIOS FACTURADOS COOSALUD DGH.xlsx"
```

| Parámetro     | Para qué sirve                                                | Por defecto |
|---------------|---------------------------------------------------------------|-------------|
| `--carpeta`   | Carpeta organizada con GLOSAS/DETALLES/FACTURAS (**obligatorio**) | — |
| `--fecha`     | Día de la carpeta que se revisa, `DD/MM/AAAA` (**obligatorio**). Va en CDFECDOC y CROFECOBJ. **No** decide la extemporaneidad: esa se cuenta con la fecha de cada glosa (ver el punto 6) | — |
| `--servicios` | Base DGH de servicios facturados (xlsx/csv/txt), tal cual se descarga | (sin cruce) |
| `--glosas-y-devoluciones` | La hoja de control de Cartera del día (`GLOSAS_Y_DEVOLUCIONES_<fecha>.xlsx`). Su FECHA RADICACION y sus DIAS RADICACION VS RECEPCION **mandan** en la extemporaneidad (CO-04, 13-10-2026) | (radicación de VCO, con aviso) |
| `--recepcion-paquete` | Fecha en que se recibió el paquete, `DD/MM/AAAA`. Las facturas sin la cuenta de la hoja de Cartera se cuentan hasta ella (P-172, 09-12-2026) | la FECHA RECEPCION que más se repite en la hoja para las facturas del paquete |
| `--salida`    | Dónde dejar los resultados                                    | `<carpeta>\CONSOLIDADOS` |

Requiere Python 3 con `openpyxl` (`py -m pip install openpyxl`).

## 2) Qué produce (en `<carpeta>\CONSOLIDADOS`)

> **POR LOTE:** el cargue de DGH solo soporta **300 facturas**, así que si la
> carpeta viene en `LOTE 01`, `LOTE 02`, … (como la deja el organizador), se
> crea **una subcarpeta por lote** — `CONSOLIDADOS\LOTE 01\`, `LOTE 02\`… —
> y cada una trae SU PROPIO juego de archivos con el nombre del lote:
> `OBJECIONES LOTE 01.xlsx`, `CONSOLIDADO GLOSAS LOTE 01.xlsx`, etc.
> Cada `OBJECIONES` arranca su consecutivo en 1 y **se sube a DGH por separado**.
> Si la carpeta no tiene lotes, todo sale junto en `CONSOLIDADOS\` como siempre.

1. **CONSOLIDADO GLOSAS.xlsx**
   - Hoja `GLOSAS`: todas las glosas + columna **OBSERVACION FINAL**
     (`codigo_glosa + " " + justificacion_glosa + "$" + valor`).
   - Hoja `AGRUPADO`: una fila por `id_detalle` con las observaciones combinadas
     por saltos de línea (lo que hacía el Agrupar por de Power Query).
2. **CONSOLIDADO DETALLE.xlsx** — todos los detalles + OBSERVACION FINAL pegada
   por `id_detalle` (lo que hacía el BUSCARV).
3. **CONSOLIDADO FACTURAS.xlsx** — cabeceras de factura unidas.
4. **SERVICIOS FACTURADOS COOSALUD.xlsx** (solo con `--servicios`) — la base DGH:
   - filtrada a **solo las facturas trabajadas**,
   - **"arreglada"**: en los medicamentos (SLNSERPRO_SERVICIO vacío) se rellenan
     SERVICIO/CUPS y descripciones con el código y nombre del medicamento,
   - con solo las 10 columnas del proceso.
5. **OBJECIONES.xlsx** — el archivo de cargue DGH, con el formato exacto de la
   plantilla real:

   | Campo | Valor |
   |---|---|
   | CDCONSEC | consecutivo por factura, texto (1,1,1… 2,2,2…) |
   | CDFECDOC / CROFECOBJ | `--fecha` como fecha Excel |
   | CRNCXC | factura con ceros: `HUS0000496207` |
   | CROCLAOBJ | 0 · GENUSUARIO4: `999` |
   | CRNCONOBJ | código completo de la glosa del servicio. **Una glosa CL (médica) manda por encima de todo**: si el servicio tiene alguna CL, va la CL (la de mayor valor entre las CL); si no hay CL, va la de mayor valor (TA2901, …) |
   | SLNSERPRO | Código DGH del servicio. Se cruza en varios niveles (todos dentro de la factura): **1)** código exacto · **2)** **nombre de medicamento inequívoco** — evita que dos medicamentos distintos que comparten base y un cero a la izquierda se lleven el mismo código (portal `20048691-1` KETAMINA vs `20048691-01` SALBUTAMOL; DGH los tiene como `20048691-1` y `20083667-1`, y el nombre los separa) · **3)** mismo código con el sufijo sin ceros (`19931216-05` = `19931216-5`) · **4)** misma base de medicamento, otra presentación (`20055559-1` → `20055559-14`) · **5)** por descripción (ej. *DERECHOS DE SALA PARA CURACIONES*). Si el renglón que dio el cruce **ya no tiene cupo** para la glosa completa, o no tiene ningún renglón de ese valor y otro del **mismo servicio** sí (mismo CUPS, o el mismo código con otro sufijo), la glosa pasa **entera** a ese otro renglón de la misma factura y queda en la hoja `REUBICADOS` del REVISAR. Si DGH **no tiene** ese servicio en la factura, se **completa con otro renglón de DGH de esa misma factura** (regla 3: el que tenga cupo, comparta más palabras de la descripción o tenga el mismo valor que **un renglón** de DGH) y queda en la hoja `COMPLETADOS` del REVISAR para confirmarlo. Nunca se escribe un código que la factura no tiene: si la factura no está en la base DGH o no le queda cupo en ningún renglón, la fila queda por fuera, en `NO_INCLUIDOS` |
   | CROVALOBJ | valor_glosado del servicio (número) |
   | CRDOBSERV | OBSERVACIÓN FINAL combinada |
   | CROTIPOBJ | **por factura completa**: 0=administrativa (sin CL) · 1=médica (solo CL) · 2=mixta — si la factura es mixta, TODAS sus filas llevan 2 |

6. **CONSOLIDADO RESPUESTAS GLOSAS.xlsx** — la respuesta predeterminada del
   área para **cada glosa** del lote (hoja `BASE` + hoja `FACTURAS`):
   - **FECHA RADICACION** (de la cabecera de la factura) · **FECHA GLOSA**
     (la `fecha_glosa` que trae cada glosa del portal) · **FECHA DE
     VENCIMIENTO** (fecha glosa + 15 días hábiles).
   - **Con `--glosas-y-devoluciones` manda la hoja de Cartera** (CO-04,
     13-10-2026): radicación del hospital y días a la recepción, tal cual.
     Si pasan de 20, todas las glosas de la factura van RE9502, incluida la
     calidad. La radicación del portal VCO no sirve para esto: en las
     facturas viejas o devueltas es la del cargue en VCO, y así el paquete
     del 09-10 quedó en VCO con RE9901 cuando era RE9502. Lo que sigue es lo
     que se hace con una factura que no está en la hoja.
   - **Factura que no está en la hoja del día:** se le pide la hoja al
     auditor en una línea (CO-04). Con el LOTE 03 (19-10-2026) y con el paquete
     del 09-11-2026 él mandó sacar la radicación de la BD de Cartera
     (`BD GLOSAS Y RADICACION A SEPT 2026.xlsx` y `DB GLOSAS Y RADICACION OCT
     2026.xlsx`, en el servidor de glosas).
     - **Cómo se saca:** con `tools\sacar_de_bd_radicacion.py --excel "<la BD>"
       --lista "<TXT de facturas>" --salida "<CSV>"`, que solo lee. Sirve el
       renglón de la hoja de radicación cuya columna FACTURA es la factura
       (FACTURA_EN_SU_COLUMNA = SÍ) y cuyo NIT es 900226715. No sirven los
       renglones donde el número solo sale en «Valor Factura», ni los de las
       series viejas «EHUS…» o «HUSE…»: son de otras facturas. Esto lo propuso
       Claude (P-172).
     - **Los días:** el 09-11-2026 Yesid escogió contar «Fecha de cada glosa», y el
       11-11 lo cambió a la recepción del paquete. **Desde el 09-12-2026 (P-172, G-73):
       «Siempre hasta la recepción del paquete»**, para los paquetes que siguen. La
       factura sin la cuenta de la hoja (no está, o está sin días ni FECHA RECEPCION,
       como la de la BD) se cuenta desde su radicación hasta `--recepcion-paquete`;
       sin esa opción, hasta la FECHA RECEPCION que más se repite en la hoja para las
       demás facturas del paquete. El consolidado dice cuál fecha tomó y de dónde. Si
       no hay ninguna, cuenta como antes, hasta cada glosa, y pide la fecha. El MASIVO
       del LOTE 03 (19-10) se había hecho con FECHA RECEPCION 09-10-2026, y se deja
       como salió.
   - **Sin la hoja, la fecha que cuenta es la de cada glosa, no la `--fecha`**
     (el consolidado avisa que falta la hoja). Por eso:
     - si el archivo **no trae** la columna `fecha_glosa`, se cuenta hasta la
       `--fecha` y el consolidado lo avisa;
     - si la trae pero **una celda viene vacía o no se puede leer**, no se
       supone ninguna fecha. Esa glosa se contesta **de fondo** (`RE9901` y el
       texto de su tipo) y **nunca como extemporánea**: sin fecha no se puede
       afirmar. En el consolidado va con `EXTEMPORANEA = SIN FECHA`, y el
       aviso nombra las facturas. No se deja en blanco porque el bot de VCO
       ignora la glosa sin respuesta, y la factura se perdería de la corrida.
     - se leen fechas con o sin hora (`2026-09-20 12:07:14`,
       `2026-09-20T12:07:14`, `20/09/2026 12:07 p. m.`, `2026/09/20`) y el
       número de serie de Excel, entre los años 2000 y 2050.
   - **DIA**: días **hábiles** entre radicación y glosa (festivos colombianos
     incluidos) · **EXTEMPORANEA**: `SI` si pasó de 20 días hábiles
     (art. 57, Ley 1438 de 2011).
   - **COD / COD RESPUESTA GLOSA**: `RE9502` (extemporánea) o `RE9901`
     (a tiempo) · **OBSERVACION RTA GLOSA**: el texto del área según el tipo
     (TARIFAS, AUTORIZACION, FACTURACION, SOPORTES, COBERTURA). Solo las glosas
     de **CALIDAD** a tiempo quedan con la observación vacía: esas las responde
     auditoría médica. **COBERTURA la responde cartera** y ya tiene su texto.
   - El texto de **extemporaneidad** se arma por factura: lleva los **días
     hábiles** que pasaron y la **fecha de radicación** reales, no un texto
     genérico. Si faltara alguno de los dos datos, el hueco queda a la vista
     (`xx`, `XXXX-XX-XX`) en vez de dar por buena una respuesta a medio llenar.
   - Los textos se editan al inicio de `consolidar_coosalud.py`
     (constantes `OBS_POR_TIPO`, `PLANTILLA_OBS_EXTEMPORANEA`, `DESC_RTA_*`).
     Última actualización del área: **14-09-2026** (texto de COBERTURA).
   - **Los textos son del área, no del programador.** Cada uno va firmado a
     nombre del hospital ante la EPS, así que no se reescriben «para que suenen
     mejor»: hay pruebas que los fijan palabra por palabra.

   - El `OBJECIONES.xlsx` queda con **una sola hoja** (como la guía), ya limpio
     para el cargue. **Con la base DGH, todo servicio glosado va en el
     OBJECIONES** (regla 5), salvo lo que no tiene de dónde salir. Lo que hay
     que mirar queda en un archivo aparte, **`REVISAR (no van en el
     cargue).xlsx`**, que no se sube. Ojo: las hojas `COMPLETADOS`,
     `REUBICADOS` y `VALOR_AJUSTADO` son renglones que **sí van** en el
     OBJECIONES; se listan para confirmarlos antes de subir.
     - `NO_INCLUIDOS`: lo único que queda **FUERA** del OBJECIONES, con el
       motivo en cada fila: la factura no viene en la base DGH («no está en
       DGH»), la factura tiene saldo $0, el copago cubre todo el servicio, o el
       servicio ya quedó cubierto y ningún otro renglón del mismo servicio la
       recibe completa («sin cupo»). La pantalla cuenta aparte los «no están
       en DGH» y los «sin cupo».
     - `COMPLETADOS`: servicios que DGH no tiene en la factura, completados con
       otro renglón de DGH de esa misma factura (regla 3), con el renglón
       elegido y el por qué.
     - `REUBICADOS`: glosas que pasaron **enteras** a otro renglón del mismo
       servicio en la factura, porque al renglón del cruce no le cabían o no
       tenía ninguno de ese valor (caso real: la HUS358506 trae el 881437 y el
       31126F, los dos con CUPS 881437). Una glosa nunca se parte en dos filas.
       Una glosa que cruza con su código **exacto** se queda en él (regla 6),
       salvo que ese renglón no alcance para todas las glosas que cruzan con
       él. «Otra presentación» vale solo entre medicamentos.
     - `VALOR_AJUSTADO`: objeciones que se **caparon** al máximo que DGH acepta
       (no se pierde la objeción, solo se ajusta el valor). Ej: se glosó 117.300
       pero el saldo era 112.300 → se objeta 112.300.
     - `CODIGO_CON_ESPACIOS`: códigos que en la base DGH traen un espacio
       común al final. El OBJECIONES los escribe limpios (a DGH no le molesta
       el espacio de los bordes).
     - `A_MANO_EN_DGH` (va de primera, solo con `--sacar-no-seleccionables`):
       las facturas a las que DGH ya contestó «no se encontraron servicios
       seleccionables» (en el Excel de errores de `--rechazados`). Ningún
       código lo arregla (DGH-14). Sacarlas del reintento lo ordena el auditor
       (DGH-01): sin la orden siguen en el OBJECIONES, el bot lo avisa y el
       verificador da ROJO. Con la orden salen del archivo y quedan aquí, con
       el servicio, el código de glosa, el valor, la observación y la nota de
       lo que se completó, reubicó o ajustó. Si todo el lote va a mano, no
       sale OBJECIONES para subir.
     - `NO_ACEPTADOS_DGH`: renglones de la base que **no se usan**: los que
       DGH ya contestó que la cuenta no tiene (`--rechazados`) y los que en la
       base traen **espacio duro** (carácter 160). El 09-10-2026 el `37915AV`
       con espacio duro se escribió limpio y DGH rechazó el LOTE 01 entero con
       «la cuenta por cobrar no tiene asociado el servicio». Sus glosas se
       completan con otro renglón de la factura (hoja `COMPLETADOS`).

   El cargue evita así los tres errores de DGH: *servicio no asociado a la
   cuenta*, *valor objeción mayor al del servicio* y *valor objetado mayor al
   saldo*. El copago se respeta también en lo completado y lo reubicado: DGH
   trae el valor bruto del servicio y no deja objetar la cuota moderadora.
   Lo completado y lo reubicado tampoco pasa de **lo que se le cobró a la
   EPS** por ese servicio (suma del `valor_total` del DETALLE del portal por
   código). DGH valida contra eso (columna VR ENT de su factura), y la base
   de DGH solo trae el valor unitario, que puede ser mayor: así se cayó el
   documento 59 (HUS0000362378) del LOTE 01 del 09-10. El verificador no ve
   ese tope, porque solo tiene la base.
   Con `--incluir-no-cruzados` lo de `NO_INCLUIDOS` vuelve al OBJECIONES con
   el código del portal (marcaría error y rompe la regla 3).

   - **Al final, el OBJECIONES terminado se verifica solo** con
     `verificar_objeciones_dgh.py` (si se dio la base DGH): las 16 columnas y
     el formato del modelo, CDCONSEC 1..N con uno por factura, reglas 1 a 4,
     y que nada pase del valor del servicio ni del saldo en DGH. Un código
     que DGH no acepta (espacio duro, o en el Excel de errores con
     `--rechazados`) es ERROR, y también una factura que DGH ya contestó «no
     se encontraron servicios seleccionables». La pantalla dice **VERDE** o **ROJO** por lote;
     con ROJO no se sube. A mano:

     ```
     py tools\verificar_objeciones_dgh.py "CONSOLIDADOS" --base "BASE_DGH.xlsx" --modelo "OBJECIONES.xlsx" --rechazados "ERRORES.xlsx"
     ```

     Si un lote quedó sin OBJECIONES porque todo va a mano, no hay archivo
     que verificar: el verificador lo dice y remite a la hoja A_MANO_EN_DGH.

## 3) Defensas incluidas (validadas con revisión adversarial)

- **Valores colombianos**: `1.234.567,89`, `26,140`, `$ 1.500` se leen bien.
- **Archivos `~$` de Excel** (libro abierto) se ignoran; un xlsx corrupto aborta
  con el nombre del archivo.
- **Duplicados**: archivos o filas repetidas (mismo `id_glosa` / `id_detalle`)
  se saltan con aviso — nunca se duplica el valor objetado.
- **Encabezados en otro orden** entre lotes: las filas se reordenan por nombre.
- **Códigos/id tipados como número** (`890466.0`) cruzan igual y salen limpios.
- **xlsx con `dimension` mentirosa** (portales) se leen completos.
- **Base DGH en streaming**: 80MB+ sin agotar la memoria.
- Facturas fuera del patrón HUS y glosas sin detalle se reportan con OJO.

## 4) Flujo completo del día

```
1. ORGANIZAR CARGUE COOSALUD.bat  <- arrastrar el ZIP del portal
2. py consolidar_coosalud.py --carpeta ... --fecha DD/MM/AAAA --servicios BASE_DGH.xlsx
3. Mirar en pantalla que cada lote diga VERIFICADO ... VERDE, y revisar los
   archivos "REVISAR (no van en el cargue)" de cada lote: confirmar las hojas
   COMPLETADOS y REUBICADOS (esos renglones SÍ van en el OBJECIONES)
4. Subir a DGH el OBJECIONES de CADA lote, uno por uno
   (CONSOLIDADOS\LOTE 01\OBJECIONES LOTE 01.xlsx, luego LOTE 02, ...)
5. Si DGH contesta «la cuenta por cobrar no tiene asociado el servicio»:
   vuelva a correr el consolidado con el Excel de errores y suba el archivo
   COMPLETO que sale:
   py consolidar_coosalud.py --carpeta ... --fecha DD/MM/AAAA --servicios BASE_DGH.xlsx --rechazados "ERRORES.xlsx"
   Esos códigos no se vuelven a escribir en su factura; sus glosas pasan a
   otro renglón de la misma factura (hojas COMPLETADOS y NO_ACEPTADOS_DGH).
   Si DGH contesta «no se encontraron servicios seleccionables», el mismo
   comando lo avisa y el verificador da ROJO: por archivo no entran (DGH-14).
   Si el auditor ordena sacarlas, se agrega --sacar-no-seleccionables y van a
   la hoja A_MANO_EN_DGH (DGH-01).
6. Para los demás errores de DGH: CORREGIR ERRORES DGH.bat
   - Quita las facturas que "ya se encuentran Objetadas" (normal si ya se
     subieron en un cargue anterior; no hay nada que hacer con ellas).
   - Capa los valores que DGH no acepta (tarifa pactada menor a la base) y
     arma el "OBJECIONES ... REINTENTO.xlsx" para volver a subir.
```
