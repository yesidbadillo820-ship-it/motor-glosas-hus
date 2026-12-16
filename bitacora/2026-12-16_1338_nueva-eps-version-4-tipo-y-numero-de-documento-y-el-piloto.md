### nueva eps version 4: tipo y numero de documento, y el piloto (16-12)

**16-12-2026, el piloto quedó radicado.** Yesid corrió el piloto (opción 2) con
ENV-241710 a las 13:28, todavía con la versión «16-12-2026 (2)»:

- La revisión dejó 17 LISTAS y 1 RETENIDA (HUS600046), igual que a las 13:08.
- El portal validó el RIPS y el CUV de HUS600029 «todos sin error». Yesid contestó S
  a «Guardar» y a «Cerrar».
- Quedó el **lote 750099 cerrado**, con HUS600029 radicada. El portal revisó los 4
  soportes («todos correctos») y la factura salió «Válido».
- El certificado quedó en `RADICACION NUEVA EPS\CERTIFICADOS\750099\`.
- Salieron dos avisos «no pude leer la pantalla … Execution context was destroyed».
  El robot miró la página justo cuando el portal estaba cambiando de página, después
  de «Guardar» y de «Cerrar». No es un error: siguió solo y leyó el lote. Se deja como
  está, y si vuelve a salir en el masivo se mira.
- **Lo que confirmó el piloto, con el portal de verdad:** la entrada a mano, el aviso
  «Confirmo lectura», la carga del RIPS y del CUV, la validación (cerca de un minuto
  para un RIPS), el lote, la subida de soportes, el cierre y el certificado. Todo
  funcionó como en la copia del portal.
- Antes, a las 13:24, el mismo piloto se había parado sin abrir el portal. El Excel de
  la revisión estaba abierto y Windows no dejó reemplazarlo (`PermissionError`). No
  se subió nada. Yesid lo cerró y volvió a correrlo. Eso es lo que arregla la versión
  (3).

**16-12-2026, versión (4): el tipo y el número de documento.** Yesid lo pidió ese día:
«OJO TAMBIEN ES IMPORTANTE QUE EL ROBOT REVISE QUE EL TIPO DE DOCUMENTO Y EL DOCUMENTO
SEA EL MISMO EN TODOS LOS SOPORTES EN SUS PDF Y EN LOS JSON» (NE-19).

- En las 3 primeras hojas de cada PDF, la revisión previa mira qué tipo de documento
  está escrito junto al número del paciente: CC, TI, RC, CE, PA, PT…, en sigla o en
  palabras («Cédula de Ciudadanía», «Tarjeta de Identidad»). Lo compara con el del
  RIPS:
  - Si es otro tipo, sale en rojo «EL TIPO DE DOCUMENTO NO ES EL DEL RIPS» y la factura
    queda RETENIDA.
  - Si esa hoja se leyó con OCR, o el PDF trae los dos tipos, sale en amarillo, porque
    puede ser un error de lectura. Es P-332, mientras Yesid decide.
  - Si el PDF escribe el número sin tipo, no se compara, y la hoja SOPORTES dice «no lo
    escribe». En la muestra pasa con la HAM, la PDX, la RAN, la DQX y la HAU.
- El RIPS también se revisa por dentro. Si trae el mismo número con dos tipos, sale
  en rojo. Si trae más de un paciente, sale en amarillo.
- El CUV (ResultadosDoker) no trae el documento del paciente, así que ahí no hay nada
  que comparar.
- La CRC. En ENV-241710, 14 de las 18 CRC tenían letras, pero el número del paciente no
  estaba en ellas. Otras 3 se leyeron con OCR y tampoco apareció.
  - Ahora la hoja donde no aparece el documento se vuelve a leer con OCR, más fino (300
    ppp). Si ahí aparece, la hoja SOPORTES dice «sí, con OCR».
  - Esa segunda lectura solo rescata: nunca pone un rojo.
  - Se comprobó con un PDF armado a propósito, con el número pegado como imagen encima
    de una hoja con letras. **Con las CRC reales de ENV-241710 no alcanzó**: lo dice
    la corrida de Yesid, más abajo.
- La hoja SOPORTES trae dos columnas nuevas: «Tipo de documento junto al número» y
  «Tipo de documento en el RIPS». El RESUMEN muestra el documento con su tipo.
- **Comprobado con la muestra real ENV-241772.**
  - Todos los PDF que escriben el tipo dicen CC, igual que el RIPS. No salió ningún rojo
    nuevo: la factura sigue RETENIDA por las 2 estancias, como antes.
  - Con una copia de la muestra en la que se cambió el RIPS a TI, salieron 5 rojos (EPI,
    FEV, HEV, OPF y PDE) y 1 amarillo (la CRC, leída con OCR).
  - Así salió también con el ZIP nuevo descomprimido aparte, en 11 segundos por corrida.
- La versión «16-12-2026 (4)» trae también la (3), la del Excel abierto. El ZIP (13
  archivos) se le mandó a Yesid hacia las 13:35.

**16-12-2026, la (4) con el envío real.** Yesid corrió la opción 1 con la (4) a las
13:38, en el mismo PC del piloto, y mandó los dos Excel:

- Siguen 17 LISTAS y 1 RETENIDA (HUS600046). El Excel de la radicación ya muestra
  HUS600029 RADICADA en el lote 750099, así que el masivo sube las otras 16.
- Los tipos del RIPS: CC en 13 facturas, TI en 2 (HUS600053 y HUS600075), RC en 1
  (HUS600029) y PT en 1 (HUS600059). El robot leyó bien el RC y el PT en la FEV y en el
  PDE.
- Todos los PDF que escriben el tipo junto al número dicen lo mismo que el RIPS, menos
  uno: **en HUS600053, el PDE de NUEVA EPS dice CC y el RIPS dice TI.** Sale en
  amarillo porque se leyó con OCR. Si el PDE de verdad dice CC, el paciente ya tenía
  cédula y el RIPS salió con TI. Se le dejó a Yesid el comando para apartarla de su
  copia del envío (no de Z:) y el de devolverla. Decide él.
  - Yesid corrió los dos comandos seguidos, en Windows PowerShell. El primero apartó
    los 7 archivos de HUS600053 y el segundo los devolvió a `RIPS\` y `SOPORTES\`.
    Quedó como estaba, y el masivo la sube. Se le avisó que, si la quiere por fuera,
    corra solo el primero.
  - Así quedaron probados los dos comandos en su PC: funcionan.
- **La CRC no se resolvió.** La segunda lectura con OCR sí corrió en ese PC (rescató la
  OPF de HUS600046: «sí, con OCR»), pero en las 17 CRC tampoco encontró el número del
  paciente. O lo traen escrito a mano, o no lo traen. Se le pidió a Yesid una CRC real
  para ver cuál es.

**16-12-2026, lo que decía el Excel de las 13:08** (`REVISION_PREVIA_NUEVA_EPS_ENV-241710_16122026.xlsx`):

- En las 18 facturas sale el amarillo «EL CUV AVISA DEL CONTRATO» (FED137: «El
  Contrato no se encuentra aprobado o no está registrado en SIIFA»). Es un aviso del
  Ministerio y no frenó la validación. El piloto lo confirmó: el portal validó
  HUS600029 sin error.
- En 17 CRC, y en la OPF de HUS600046, sale «no se halló el documento». La segunda
  lectura de la (4) resolvió la OPF, pero no las CRC.
- En 4 facturas (HUS600053, HUS600056, HUS600059 y HUS600094) no se leyó qué autoriza el
  PDE, y en 2 (HUS600044 y HUS602049) no se pudo verificar. Están en amarillo: no
  frenan la radicación.
- HUS600075: la autorización del RIPS y la del PDE difieren en un número (329689629 y
  329639629). Lo más probable es que sea una mala lectura del OCR.
- HUS601528: no se leyó la cantidad.
- **HUS600046, el único rojo:** el RIPS cobra el 890278 con la autorización 326948645, y
  el PDE trae la 320943845. Parece un error de verdad. Hay que mirar ese PDE antes de
  radicarla.

#### PENDIENTE

- Yesid: el masivo (opción 3) de ENV-241710, en el mismo PC del piloto, donde quedó la
  memoria de lo ya radicado. No repite HUS600029.
- Yesid: mirar en la hoja 1 del PDE de HUS600053 si dice CC o TI, y decidir si se
  radica o se aparta.
- HUS600046: revisar el PDE (autorización 326948645 en el RIPS y 320943845 en el PDE).
- Yesid: mandar una CRC real de ENV-241710 (por ejemplo la de HUS600030). [Por qué ni el
  texto ni el OCR traen el número del paciente en las 17 CRC].
- [En qué PC corrió el piloto]. La consola de las 13:24 era del PC de cartera
  (`C:\Users\cartera\…`), y la de las 13:28 usa las mismas carpetas. Si fue ahí, el
  portal sí abre en ese PC. Eso lo confirma Yesid, porque NE-05 dice que solo abre en
  el PC de NUEVA EPS.
- Decide Yesid: P-330, P-331 y P-332.
- Una corrida VERDE de VERIFICAR, y después fusionar el PR.

#### LO QUE SIGUE

1. Con la CRC real, ver por qué no trae el número legible y si el robot puede leerlo.
2. El masivo de ENV-241710 y el certificado de su lote.
3. Los envíos que siguen: opción 1, y después la 3. Cada día, el masivo pide un
   piloto cerrado ese día.

#### CHANGELOG

- `tools/revision_previa_nueva_eps.py`, versión «16-12-2026 (4)»:
  - `revisar_documento_rips()`: los documentos del RIPS con su tipo. Pone el rojo
    «EL RIPS TRAE DOS TIPOS DE DOCUMENTO PARA EL MISMO NÚMERO» y el amarillo «EL RIPS
    TRAE MÁS DE UN PACIENTE».
  - `tipos_junto_al_documento()` y `revisar_tipo_documento()`: el tipo escrito antes o
    después del número, en sigla o en palabras, en las 3 primeras hojas.
    - «EL TIPO DE DOCUMENTO NO ES EL DEL RIPS» va en rojo, o en amarillo si se leyó con
      OCR o si el PDF trae los dos tipos.
    - En la FEV se usa también el tipo que lee `extraer_documentos_fev`.
    - Un tipo escrito después de «Historia» no cuenta («No. Historia: CC…» es el número
      de la historia).
  - `Lector.con_ocr()`: la segunda lectura con OCR, a 300 ppp, de las 3 primeras hojas.
    - Guarda su propia memoria (`NEPS-OCR-3-300@…`).
    - Solo corre si hay Tesseract (`Lector.puede_releer`).
    - `leer_primeras_hojas()` gana `forzar`, `dpi` y `fallo_ocr`.
  - Las hojas SOPORTES y RESUMEN, y el LEEME del Excel, con lo nuevo.
- `tools/radicar_nueva_eps.py` y `tools/LEEME_radicar_nueva_eps.txt` (CRLF): versión
  «16-12-2026 (4)» y el renglón nuevo de lo que revisa.
- `tests/test_tools/test_revision_previa_nueva_eps.py`: 10 pruebas nuevas, todas con
  datos inventados. Una de ellas cubre 19 formas de escribir el tipo.
  - Prueban el rojo, el amarillo por OCR, el RIPS con dos tipos y con dos pacientes.
  - Prueban la segunda lectura: la que halla el documento, la que no lo halla y la que
    no corre sin Tesseract.
  - Una corre con el Tesseract de verdad, sobre un número pegado como imagen.
  - Pasaron las 192 pruebas del robot.
- `docs/DECISIONES_DEL_AUDITOR.md`: NE-19 en la sección 5.20 y P-332 en la sección 7.
- VERIFICAR: dos corridas, las dos en ROJO por pruebas que no son del robot. Las del
  robot pasaron en las dos.
  - Sobre la rama del #1539: 16 pruebas de la página y del API, que rompió el #1533 (la
    CSP) y arregló el #1538, y 5 archivos de otros chats sin formato.
  - Sobre la rama principal, ya con el #1539 (fd1ab25a): fallaron 5 de 40.894 pruebas,
    todas de la página. Corridas solas, 4 pasaron: fallan cuando la máquina va cargada.
    La quinta contaba 4 enlaces en la página principal, y desde el #1538 quedan 2. Se
    puso al día con la versión (5) (ver su nota).
