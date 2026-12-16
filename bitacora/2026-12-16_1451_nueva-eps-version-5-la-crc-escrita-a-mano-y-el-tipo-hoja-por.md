### nueva eps version 5: la CRC escrita a mano y el tipo hoja por hoja (16-12)

**16-12-2026, lo que mostraron la CRC y el PDE reales.** Yesid mandó la CRC de
HUS600029 y el PDE de HUS600053, de ENV-241710, que se le habían pedido.

- **La CRC es el formato del hospital (GFI-FAC-FO-02), llenado a mano y escaneado.**
  - El escáner le deja encima unas letras invisibles, que son su propio OCR. El número
    escrito a mano lo leyó como «10c1SGL/S Zo».
  - Por eso ni las letras del PDF ni el OCR del robot traían el número en las 17 CRC:
    la letra a mano no la lee ninguna máquina.
  - A ojo, el número escrito es el del RIPS. Las casillas del tipo (T.I, C.C, Otro) van
    en blanco.
- **El PDE de HUS600053 trae 6 hojas:**
  - la hoja 1, la autorización de NUEVA EPS, escaneada. Dice TI, 16 años de edad y la
    fecha de nacimiento. El OCR del escáner leyó «TI.» como «71», pegado al número;
  - la hoja 2, la lista de chequeo del HUS (GFI-FAC-FO-04), en la letra del PDF. Dice
    «Cédula Ciudadanía»;
  - las hojas 3 a 6, escaneadas y sin letras.
  - El RIPS dice TI. Lo que está mal es la lista de chequeo.
  - La (4) lo puso en amarillo, «se leyó con OCR», y eso estaba mal. El OCR era de la
    hoja 3, y la CC está en la letra de la hoja 2. La (4) miraba el PDF entero, no hoja
    por hoja.

**16-12-2026, versión «16-12-2026 (5)».** Lo que cambió:

- El tipo de documento se mira hoja por hoja.
  - El hallazgo dice en qué hoja está el tipo distinto, y si esa hoja está en la letra
    del PDF o se leyó con OCR. Las letras invisibles del escáner cuentan como OCR.
  - Si la hoja está en letra, sale en rojo. Si se leyó con OCR, sale en amarillo. Es
    P-332, mientras Yesid decide.
- La hoja escaneada donde la máquina no leyó el documento sale en amarillo: «HOJA
  ESCANEADA: EL DOCUMENTO SE MIRA A OJO». En la CRC dice que se llena a mano.
- El Excel de la revisión trae una hoja nueva, **MIRAR A OJO**. Tiene una fila por cada
  hoja así, con su imagen al lado del documento del RIPS.
  - En la CRC, la imagen es el renglón del paciente: el nombre, las casillas del tipo y
    el número.
  - Si la hoja no trae esos rótulos, va la hoja entera, en pequeño.
- Donde decía «en las primeras 1 hojas», ahora dice «en su única hoja».
- **Comprobado con los dos PDF reales.** Se armó aparte una copia con un RIPS de prueba,
  que lleva el tipo y el número del Excel de las 13:38. Nada de eso va al repositorio.
  - La CRC de HUS600029 sale en amarillo y va a MIRAR A OJO. El recorte muestra el
    renglón del paciente, con el número escrito a mano.
  - El PDE de HUS600053 sale en rojo: «dice CC (hoja 2); el RIPS dice TI. Está en la
    letra del PDF, no en OCR.»
- Ojo con el PDE. La hoja 1 sí dice TI, pero la máquina no la lee (el «71» pegado). Si
  la leyera, saldría en amarillo, porque P-332 pone en amarillo el PDF que trae los dos
  tipos.
- La primera corrida con la (5) vuelve a leer los PDF, porque lo que guardó la (4) no
  dice cómo se leyó cada hoja. Tarda como la primera vez. Las siguientes, no.
- **La prueba que dejaba la batería en ROJO.** `test_una_sola_pagina.py` contaba 4
  enlaces en la página principal. Desde el arreglo de la CSP (#1538) quedan 2, y la
  página funciona bien. Este chat la puso al día, y OpenCode hizo lo mismo a la misma
  hora, en el #1540, que se fusionó primero. Al juntar las ramas quedó la de OpenCode.

#### PENDIENTE

- Yesid: instalar la (5) con el ZIP y volver a correr la opción 1 de ENV-241710. En la
  hoja MIRAR A OJO se ven las 17 CRC.
- Yesid: decidir HUS600053. Con la (5) sale RETENIDA. Puede corregir la lista de chequeo
  y volver a correr la opción 1, o radicarla así. *Lo decidió el mismo 16-12 (NE-20):* la
  lista de chequeo es interna y no frena la radicación. Va en la versión (6), que tiene
  su propia bitácora.
- Yesid: el masivo (opción 3) de ENV-241710, antes de las 5:00 p. m.
- HUS600046: revisar el PDE (autorización 326948645 en el RIPS y 320943845 en el PDE).
- Decide Yesid: P-330, P-331 y P-332. P-332 ya trae lo de la (5).
- [En qué PC corrió el piloto].
- VERIFICAR en VERDE antes de fusionar.

#### LO QUE SIGUE

1. Con el Excel de la (5), mirar a ojo las 17 CRC y anotar las que no traen el número
   del RIPS.
2. El masivo de ENV-241710 y el certificado de su lote.
3. Los envíos que siguen: opción 1, y después la 3.

#### CHANGELOG

- `tools/revision_previa_nueva_eps.py`, versión «16-12-2026 (5)»:
  - `leer_primeras_hojas()` devuelve también `como`, que dice cómo se leyó cada hoja
    (`letra`, `ocr`, `escaner`, `imagen` o `vacia`). Lo calculan `_como_hoja()` y
    `_letra_invisible()`, que usa `get_texttrace()` de PyMuPDF (tipo 3: letra
    invisible). `ocr` cuenta también las hojas con el OCR del escáner.
  - `revisar_tipo_documento()` va hoja por hoja, con `_tipos_en_hojas()`.
  - `PACIENTE_A_OJO`, `_detalle_a_ojo()` y `Soporte.mirar`.
  - `imagen_para_mirar()`, `_caja_del_paciente()` y `_hoja_mirar()` arman la hoja MIRAR
    A OJO, con imágenes (openpyxl con Pillow; el `.cmd` ya instala Pillow).
  - `_en_las_primeras()`.
  - Memorias nuevas `NEPS-PRIMERAS-3-HOJAS@…` y `NEPS-OCR-3-300-HOJAS@…`.
  - El LEEME del Excel.
- `tools/radicar_nueva_eps.py` y `tools/LEEME_radicar_nueva_eps.txt` (CRLF): la versión
  (5) y lo que revisa.
- `tests/test_tools/test_revision_previa_nueva_eps.py`: 5 pruebas nuevas, con datos
  inventados, y 3 al día. Pasaron las 67 de la revisión y las 40 del robot.
- `tests/test_frontend/test_una_sola_pagina.py`: queda la del #1540 (OpenCode), que
  pone al día la misma cuenta. La de este chat se dejó al juntar las ramas.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-332 con lo de la (5).
- `bitacora/2026-12-16_1338_…`: el resultado de VERIFICAR de la (4).
- VERIFICAR: se paró al juntar las ramas y al llegar la (6). Se corre una sola vez con la
  (6), y el resultado queda en su bitácora.
