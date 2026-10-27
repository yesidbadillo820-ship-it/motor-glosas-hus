### P-117 · El soporte se nombra con su archivo y su página, y el Dispensario ya no dice «se anexa» (27-10)

**Por qué.** Las plantillas del Dispensario decían que se adjuntaban documentos:
- «CON LA PRESENTE RESPUESTA SE ANEXA EL SOPORTE ESPECÍFICO…»;
- «SE APORTAN LOS SOPORTES DE CONSUMO…»;
- «SE REMITE LA FILA TARIFARIA…».

Pero el robot del SIMED corre con `--sin-soportes` y no sube nada. En el lote del 26-10 eran 43 textos de 11 facturas.

Yesid pidió: «ya que tenemos en indenixador trabajando y buscando los soportes se deberia traer ese soporte e incluso la hoja y pagina de donde esta». Ese mismo día escogió, entre las opciones que le dio Claude:
- **nombrar el soporte en el texto**, no subirlo;
- con la **página del PDF**, contada desde 1;
- con la frase «… **OBRA EN EL ARCHIVO** <archivo>, PÁGINA <n>, DE LOS SOPORTES RADICADOS CON LA FACTURA»;
- si no se encuentra, la **frase de MG-02**, y la glosa queda marcada para revisar.

Quedó en P-117 de `docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que hace ahora el bot del lote.**
- **Ninguna plantilla dice ya «se aporta», «se anexa» ni «se remite».** Cada plantilla dice qué documento invoca:
  - la orden médica y el resultado;
  - las notas de ingreso y de enfermería;
  - la hoja de gasto;
  - la descripción quirúrgica…

  Mientras no se busque, la frase es la de MG-02: «EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN MÉDICA Y EL REPORTE DE RESULTADO.»
- **En el paso 3, el bot ya recorre Y: y arma el índice de los PDF de cada factura.** Ahora además los abre, una sola vez por factura, y busca la página donde aparece el título de cada documento. Si la encuentra, el texto dice, por ejemplo: «LA ORDEN MÉDICA OBRA EN EL ARCHIVO HEV_900006037_HUS552002.PDF, PÁGINA 2, DE LOS SOPORTES RADICADOS CON LA FACTURA.»
- **Gana la página que además nombra el CUPS de la glosa.** En la plantilla de soporte genérico es obligatorio: la descripción quirúrgica de otro procedimiento no prueba el servicio glosado, y entonces no se cita.
- **Un PDF escaneado sin texto no da página.** No se inventa: va la frase de MG-02.
- **Lo que no se halló queda marcado.** La glosa queda con «Revisar: no se halló en los PDF de la factura …» en la columna Aviso de la hoja CONTROL.
- **Hoja nueva «SOPORTES CITADOS».** Por cada glosa dice qué documento se buscó y en qué archivo y página quedó, o que no se halló, para comprobarlo a ojo.
- **El control del lote frena cualquier «se anexa».** Antes de subir, el control de formato de `gen_lote.py` ya no deja pasar ningún «SE ANEXA», «SE APORTAN» ni «SE REMITE». No cuenta lo que se cita de la entidad entre comillas.
- **El tarifario no está en Y:.** Por eso la lista de precios, el tarifario del dispositivo y el listado tarifario no se buscan: van directo con «EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD …».

**Comprobado:**
- con 54 pruebas nuevas, armadas con PDF de prueba hechos a propósito (página correcta, CUPS que desempata, PDF sin texto, factura sin PDF, el texto bajo los 4.000 caracteres);
- con las 377 pruebas del Dispensario;
- con la verificación completa.

**Falta el caso real** (mandamiento 12), y es lo primero que sigue.

**Importante para el lote del 26-10.** El paquete `respuestas_glosa_DISPENSARIO_26OCT.xlsx` que se le entregó el 26-10 se armó con las plantillas viejas y todavía dice «se anexa». Hay que volver a generarlo con el bot, después de fusionar este cambio.

**El caso real, 27-10 en la tarde.** Yesid corrió el bot sobre el export del 26-10 con `--sin-cargue`. Salió:
- **70 de las 80 facturas «SIN SOPORTE EN Y:»**, casi todas de la HUS0000564260 en adelante. El bot recorría de febrero a septiembre. Con el listado de Y: que mandó Yesid (G-10) se confirmó la carpeta `Y:\10. OCTUBRE 2026 - SOPORTES RADICACION`, y ahí estaba la HUS0000565194. Ya está en la lista del bot, y también en la del bot de COOSALUD (`clasificar_regimen_coosalud.py`), que tenía la misma falta.
- **0 soportes nombrados y 38 glosas para revisar.** De las 9 facturas con glosas que nombran soportes, solo la HUS0000561312 tenía PDF. El bot decía «10 PDF con texto», pero contaba también los escaneados, así que no se sabe si de verdad tenían texto. Muchos FEV salieron «SIN_LECTURA (instale Tesseract-OCR…)».

**Lo que se hizo con eso**, sin cambiar la búsqueda a ciegas (mandamiento 2):
- **Un diagnóstico de solo lectura,** `tools/glosas_dispensario/diagnosticar_soportes.py`. Para cada PDF de la factura dice:
  - su tipo según el prefijo del nombre (Res. 2284/2023: OPF orden, PDX resultado, HAM administración de medicamentos, DQX descripción quirúrgica, HEV historia…);
  - cuántas páginas tienen texto;
  - en qué página aparece cada título y cada CUPS, y cuántas páginas traen ciertas palabras sueltas;
  - por qué la búsqueda de hoy no halla el soporte.

  Escribe `DIAGNOSTICO_SOPORTES_<GI>.xlsx` en la carpeta del GI y nunca copia texto de las páginas.
- **El paso 3 del bot dice ahora:**
  - en qué carpetas buscó;
  - cuáles de la lista no existen;
  - qué carpeta de radicación hay en Y: que no está en la lista;
  - cuál no se pudo recorrer.

  Además deja `soportes_por_factura_<GI>.json`, que es lo que lee el diagnóstico.
- **El paso 3b dice «N PDF en Y:, M abiertos, K con texto».**
- **Privacidad:** con una página mal escrita, la librería de PDF imprimía palabras de la página, que pueden ser nombres de pacientes. Se apagaron esos mensajes, como ya se hacía en `herramientas_pdf.py`.
- **Revisiones en contra:**
  - la primera la hicieron tres revisores (lógica, privacidad y uso en Windows); encontraron 11 defectos, todos corregidos con su prueba;
  - una segunda ronda verificó los arreglos: 8 cerrados y 3 todavía abiertos, más algunos defectos nuevos. También quedaron corregidos:
    - el OCR del paso 3 también imprimía palabras de la página: comprobado en un proceso nuevo, y se apagó;
    - con Python 3.12 o más nuevo, el recorrido de Y: se tragaba en silencio el error de una subcarpeta. Ahora se usa `os.walk`, que lo reporta, y el bot dice «N subcarpeta(s) no se pudieron leer»;
    - el aviso mandaba a `--rutas-soportes`, que REEMPLAZA la lista. Ahora hay `--rutas-extra`, que AGREGA, y el aviso trae la línea lista;
    - una carpeta raíz de la lista ya no marca como «fuera» a sus subcarpetas;
    - el diagnóstico ya no culpa a los títulos cuando un PDF no se pudo leer o una página solo trae un pie;
    - la factura de otra corrida no se cuenta como «sin PDF»;
    - lo pegado después de la ruta se avisa;
    - el README apunta a la corrida con el JSON.

**La segunda corrida, 27-10 en la noche** (ya con el #1017 fusionado; carpeta `REVISION_SOPORTES_26OCT_B`). Yesid pegó la salida de los dos comandos:
- **Las 80 facturas con soporte en Y:** (antes, 70 sin soporte). Se recorrió de febrero a octubre, con 98.974 facturas con PDF a la vista (antes, 88.825).
- **28 de las 38 glosas que nombran soportes** ya los nombran con su archivo y su página (antes, 0). Las otras 10 van con «el hospital pone a disposición…». Son de 5 facturas:
  - HUS0000561312: 0 de 2. De sus 10 PDF, 4 no tienen texto.
  - HUS0000565194: 0 de 1.
  - HUS0000566511: 0 de 1.
  - HUS0000568218: 3 de 7.
  - HUS0000568235: 5 de 7.
- **Las 9 facturas tienen PDF:** son 83, y 78 tienen texto. O sea, la falta ya no es de carpetas: hay que mirar en el Excel del diagnóstico (hoja RESUMEN) por qué no salen esas 10.
- **32 de las 80 facturas** salen «SIN_LECTURA (instale Tesseract-OCR…)»: su FEV es escaneado, y sin OCR el bot no lo lee. Instalar Tesseract en el PC es P-39 y lo decide Yesid.
- El paso 4 dice «299 sin cotejo posible» y «Sin tarifario a mano». Es lo esperado: desde DS-09 el cotejo contra el 440 es solo de consulta, y no se pasó el anexo.

**El Excel del diagnóstico** (Yesid lo subió el 27-10 en la noche) dice por qué no salen esas 10:
- **5 se arreglaron: la página con el CUPS no traía el título.**
  - HUS0000568235, glosas 1 y 2: el DQX titula «DESCRIPCION QUIRURGICA» en la página 1 y nombra los CUPS 772905 y 813104 en la 3.
  - HUS0000568218, glosas 18 a 20: el CUPS 901221H está en las páginas 10 y 11 del PDX, que es el archivo de resultados y no dice «REPORTE DE RESULTADO» en ninguna parte.

  Desde ahora, el tipo de archivo de la Res. 2284/2023 (DQX, PDX, HAM, OPF) también dice qué documento es. Se usa solo con una página que nombra el CUPS y no trae el título de otro documento («HISTORIA CLÍNICA» no cuenta: es el encabezado de todas las hojas del HUS). El HEV y el PDE no entran, porque traen de todo. La hoja SOPORTES CITADOS dice «Archivo DQX de la Res. 2284/2023 y la página nombra el CUPS». Lo propuso Claude, y está anotado en P-117 de DECISIONES.
- **3 no tienen arreglo con los PDF: el 21519H solo aparece en la factura** (HUS0000565194 glosa 2, HUS0000566511 glosa 8 y HUS0000568218 glosa 4). Ningún soporte nombra el 21519H, ni siquiera el 21519. Esas glosas siguen con «el hospital pone a disposición…».
- **2 necesitan OCR: la HUS0000561312** (glosas 1 y 2, CUPS 224249-2). 28 de sus 48 páginas son escaneadas.

Con el arreglo deberían salir 33 de 38. Falta comprobarlo en la tercera corrida.

**La revisión en contra del arreglo** (tres revisores y un verificador por hallazgo, 27-10 en la noche) confirmó dos defectos. Los dos quedaron corregidos con su prueba:
- **Alta:** la regla del archivo podía sumar una cita falsa al lado de una buena. En la HUS0000565790, glosas 22 a 32, ya se citaba la hoja de gasto del DQX. Una página de insumos sin título, más adelante en ese mismo DQX, se habría citado como «LA DESCRIPCIÓN QUIRÚRGICA OBRA EN…». Ahora la regla solo llena huecos: en el SOPORTE genérico, solo si no se halló ningún documento. Además, una página dentro de una hoja de gasto no vale por el archivo. La hoja de gasto del HUS lleva el título solo en su primera hoja: los PDE del lote lo traen en la página 1 y los códigos en las demás. La regla de «la sección del título anterior» que propuso el revisor no se aplicó completa: habría quitado la página 10 del PDX, que Yesid confirmó.
- **Baja:** el porqué del diagnóstico decía «ni lo nombra» de un archivo con páginas escaneadas. Ahora dice si el archivo nombra el CUPS y en qué página, por qué no valió, y cuántas de sus páginas no tienen texto.

Se descartaron 4 hallazgos, cada uno con su razón: un título que no está en la lista, una prueba que faltaba sin un defecto detrás, y dos que repetían el primero.

**La tercera corrida, 27-10 en la noche** (ya con el #1018 fusionado; carpeta `REVISION_SOPORTES_26OCT_C`). Yesid pegó la salida:
- **«Soportes nombrados con archivo y página: 33»**, como se esperaba (antes, 28). Quedan 5 glosas con «pone a disposición»: las 3 del 21519H y las 2 de la HUS0000561312.
- Soportes indexados: 99.740 facturas con PDF a la vista.
- **La hoja SOPORTES CITADOS lo confirma** (Yesid pegó la salida del comando):
  - HUS0000568235, glosas 1 y 2: `DQX_900006037_HUS568235.pdf`, página 3, «Archivo DQX de la Res. 2284/2023…»;
  - HUS0000568218, glosas 19 y 20: `PDX_900006037_HUS568218.PDF`, página 10, «Archivo PDX…». La 18 llegó cortada en lo que se pegó, pero el total de 33 la incluye;
  - HUS0000568218, glosa 4 (21519H): nada, como se esperaba;
  - HUS0000565790, glosas 22 a 32: **solo la hoja de gasto**, en el DQX página 71 o 68, «Título «HOJA DE GASTO»…». No apareció ninguna descripción quirúrgica nueva: el defecto que halló la revisión en contra no está.

  P-117 queda probado con el caso real (mandamiento 12).


#### PENDIENTE
- **Mirar a ojo dos páginas** antes de dar por buena la regla del tipo de archivo:
  - el DQX de la HUS0000568235, página 3: **confirmado.** Yesid, 27-10: «sí, la página 3 es la descripción quirúrgica»;
  - el PDX de la HUS0000568218, página 10: **confirmado.** Yesid, 27-10: «sí, la página 10 del PDX es el resultado».

  La regla queda.
- **La tercera corrida**, con el arreglo, para comprobar el 33 de 38. Primer vencimiento del lote: 03-11.
- **El 21519H** no aparece en ningún soporte, solo en la factura. Quizá el resultado lo nombra por su descripción y no por el código. No se cambió.
- **Si lo que está en Y: es lo mismo que se radicó** a la entidad. Si no lo es, «de los soportes radicados con la factura» sería falso. No está comprobado.
- **Los títulos con que se busca cada documento** (`glosa_motor.TERMINOS_DE_LOS_DOCUMENTOS`). Son los habituales del HUS, pero no se han medido contra un expediente real. Si en el caso real algún documento no aparece y sí está, se agrega su título.
- **Las frases que afirman sin decir «se anexa»** siguen como estaban: «reposa en la historia clínica», «consta en la nota operatoria», «anexa a la cuenta», «los RIPS anexos». Según MG-02 tampoco deberían afirmarse sin el documento. Se pueden pasar al mismo buscador.
- **Cada mes nuevo de Y: hay que agregarlo a la lista del bot.** Desde el 27-10 el bot avisa cuando hay en Y: una carpeta de radicación que no está en la lista.
- **Rótulo de OPF:** `soportes_autodiscovery_service.py` lo llama «otros_procedimientos», y la Res. 2284 lo llama «orden o prescripción facultativa». No se cambió.
- **El bot guarda en `lectura_facturas_<GI>.json` el nombre del paciente** que lee del FEV. Viene de antes y queda solo en el PC, en la carpeta del GI.

#### LO QUE SIGUE
- **Correr el caso real** (sesión normal, sin permisos de administrador; recorre Y: una vez y lee los PDF de las facturas, así que **puede tardar varios minutos**, y no sube nada al portal):

  Primero se ubica el export del lote. El 27-10 el comando con el nombre exacto («GLOSAS_Y_DEVOLUCIONES_26*.xlsx») no encontró nada en Descargas, y el bot paró con «argument --excel: expected one argument». Este comando solo lista, no toca nada:

  ```
  cd C:\motor-glosas\repo
  .\tools\autodeploy_motor_local.cmd YA
  Test-Path tools\glosas_dispensario\ubicar_pruebas.py
  Get-ChildItem "D:\USUARIO CARTERA\Downloads","D:\USUARIO CARTERA\Documents" -Filter "*GLOSAS*.xlsx" -Recurse -Depth 2 -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 15 LastWriteTime, FullName | Format-Table -AutoSize -Wrap
  ```

  La lista del PC (27-10) dio el export del lote: `D:\USUARIO CARTERA\Downloads\GLOSAS Y DEVOLUCIONES 26 OCTUBRE.xlsx` (26-10, 2:32 p. m.). Con esa ruta, entre comillas:

  ```
  cd C:\motor-glosas\repo
  py tools\glosas_dispensario\bot_lote_dispensario.py --excel "D:\USUARIO CARTERA\Downloads\GLOSAS Y DEVOLUCIONES 26 OCTUBRE.xlsx" --gi REVISION_SOPORTES_26OCT --sin-cargue
  ```

  (El 27-10 se corrió una vez con el texto «<ruta del export>» copiado tal cual. El bot creó la carpeta y `gen_lote.py` reventó con un error de openpyxl. Desde ese día el bot avisa en claro si el export no existe o no es .xlsx, y no crea nada.)

  El resultado queda en `D:\USUARIO CARTERA\Documents\REVISION_SOPORTES_26OCT\respuestas_glosa_REVISION_SOPORTES_26OCT.xlsx`. Allí se miran las hojas SOPORTES CITADOS y CONTROL.
- **Segunda corrida, con octubre y el diagnóstico** (después de fusionar; sesión normal; el bot tarda varios minutos y no sube nada al portal). Usa otra carpeta, `REVISION_SOPORTES_26OCT_B`, para no reescribir la primera:

  ```
  cd C:\motor-glosas\repo
  .\tools\autodeploy_motor_local.cmd YA
  py tools\glosas_dispensario\bot_lote_dispensario.py --excel "D:\USUARIO CARTERA\Downloads\GLOSAS Y DEVOLUCIONES 26 OCTUBRE.xlsx" --gi REVISION_SOPORTES_26OCT_B --sin-cargue
  py tools\glosas_dispensario\diagnosticar_soportes.py --gi-carpeta "D:\USUARIO CARTERA\Documents\REVISION_SOPORTES_26OCT_B"
  ```

  Con la salida de pantalla y el Excel `DIAGNOSTICO_SOPORTES_REVISION_SOPORTES_26OCT_B.xlsx` (hojas RESUMEN y PALABRAS) se ajustan los títulos o la búsqueda con datos reales. **Corrida el 27-10 en la noche** (resultado arriba). Falta que Yesid suba ese Excel, que no trae texto de las páginas, solo nombres de archivo, páginas y conteos.
- Con ese caso revisado, se arma el paquete del lote con su GI real y se corre el piloto con la HUS0000567246.

#### CHANGELOG
- `tools/glosas_dispensario/glosa_motor.py`:
  - nuevas `MARCA_PRUEBAS`, `DOCUMENTOS_QUE_INVOCA`, `TERMINOS_DE_LOS_DOCUMENTOS` y `EXIGE_EL_SERVICIO`;
  - nuevas `oracion_de_las_pruebas`, `no_hallados`, `con_las_pruebas`, `argumento` y `_argumento`; `redactar` usa `_argumento`;
  - plantillas sin «se aporta», «se anexa» ni «se remite»: TARIFA (con contrato), TARIFA_SALDO, MISCODIFICACION, ESTANCIA_CAUSACION, INSUMO_MEDICAMENTO, MATERIALES, SOPORTE, LISTA_PRECIOS (con su par sin contrato), TARIFA_DISPOSITIVO y PERTINENCIA.
- `tools/glosas_dispensario/ubicar_pruebas.py` (nuevo): `leer_pdfs`, `ubicar_pruebas` y `aviso_de_lo_no_hallado`.
- `tools/glosas_dispensario/bot_lote_dispensario.py`:
  - paso 3b `poner_pruebas_en_excel` (con `_tipo_de_la_plantilla`);
  - se quitó `frase_anclaje`, que era código sin uso, junto con su prueba;
  - desde el 27-10 en la tarde, `--excel` se revisa antes de crear la carpeta: debe existir y ser un .xlsx.
- `tools/glosas_dispensario/gen_lote.py`: `_AFIRMA_QUE_SE_ADJUNTA` en el control de formato.
- `app/services/ubicacion_soportes.py`: `paginas_planas` y `primera_pagina` públicas, con preferencia por la página que nombra un texto; `ubicar_documentos` las usa y devuelve lo mismo que antes.
- `docs/ENTREGA_MODULO_GLOSAS_DISPENSARIO_SIMED.md` §8.2: la nota del 27-10.
- Pruebas: `tests/test_tools/test_el_soporte_se_nombra_con_su_pagina.py`.
- Después del caso real (27-10 en la tarde):
  - `tools/glosas_dispensario/diagnosticar_soportes.py` (nuevo);
  - en `bot_lote_dispensario.py`:
    - `RUTAS_SOPORTES_DEFECTO` con octubre;
    - nuevas `rutas_que_no_existen`, `carpetas_fuera_de_la_lista` y `soportes_por_factura`;
    - `indexar_soportes(..., no_recorridas=)`;
    - el mensaje del paso 3b;
  - `app/services/ubicacion_soportes._paginas_de` apaga los mensajes de MuPDF;
  - `tools/clasificar_regimen_coosalud.py`, con octubre;
  - `tools/glosas_dispensario/extraer_factura_pdf._con_ocr` apaga los mensajes de MuPDF;
  - `indexar_soportes` recorre con `os.walk` (subcarpetas que no se leyeron) y hay `--rutas-extra`;
  - el README de la carpeta;
  - pruebas en `tests/test_tools/test_diagnosticar_soportes.py`.
- Caso real del 27-10 en la noche, el tipo de archivo de la Res. 2284:
  - `glosa_motor.PREFIJOS_DE_LOS_DOCUMENTOS` (DQX, PDX, HAM, OPF);
  - `ubicar_pruebas.prefijo_del_archivo`, `_en_su_archivo` y `como_se_hallo`. El hallazgo por archivo lleva `por_el_archivo: True` y `termino` = el prefijo;
  - gana el título con el CUPS; después, el archivo con el CUPS; al final, el título sin el CUPS (fuera del SOPORTE genérico);
  - la hoja SOPORTES CITADOS del bot y la hoja RESUMEN del diagnóstico usan `como_se_hallo`;
  - `por_que_no` dice si tampoco lo nombra el archivo de ese documento;
  - `codigo_del_prefijo` usa `prefijo_del_archivo`;
  - pruebas nuevas en los dos archivos de prueba de P-117.
  - revisión en contra: `ubicar_pruebas` busca primero por título en todos los documentos y después llena huecos con `_en_su_archivo` (en SOPORTE, solo si no halló ninguno); `vale_por_el_archivo` (sin otro título en la página y fuera de una hoja de gasto); `diagnosticar_soportes._ni_en_su_archivo` dice dónde nombra el CUPS el archivo y cuántas páginas no tienen texto.
