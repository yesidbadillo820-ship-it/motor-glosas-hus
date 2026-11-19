### Auditoría Guane / Comparta: la lectura completa y la segunda pasada de las ilegibles (19-11)

**La lectura completa terminó en el PC** (19-11, 14:55). Leyó 6.062 páginas, todas
escaneadas, de los 1.155 PDF de las facturas con la 8.1, en 49:48 con 4 procesos. Lo que
mostró (preliminar, con la primera versión de las clases):
- **Por factura:**
  - 1.132 traen la factura;
  - 343 traen registros clínicos;
  - 160 traen orden o fórmula, y 59 resultados;
  - 30 traen autorización;
  - ninguna trae un «recibido del usuario».
- **640 traen solo la factura, o además páginas que no se reconocen.**
- **Frente a lo que dijo Comparta:**
  - de las 723 donde dijo «no se aportó nada», 273 traen registros clínicos, con
    $17.613.501 reclamados;
  - de las 411 donde dijo «solo listados», 70 los traen, con $6.306.990.
- **Quedaron 1.490 páginas sin clase y 898 ilegibles o en blanco.** El detalle está en
  `docs/AUDITORIA_GUANE_COMPARTA.md`.

**Lo que pidió Yesid al verla:** «necesito que esas 898 que son ilegibles se vuelvan
legibles asi nos toque con otro lector de OCR». Se le explicó:
- las páginas en blanco no tienen nada que leer;
- las giradas y las muy claras sí se pueden rescatar en el PC;
- la letra a mano no la lee bien ningún OCR del PC;
- un OCR de internet necesita su autorización expresa, porque son historias clínicas
  (regla 5 del encargo).

**La herramienta, versión 3: la segunda pasada (`--releer`).** Relee las páginas que
quedaron ilegibles, y las sin clase con texto malo, en el PC y sin IA:
- primero con el contraste estirado;
- si no sale, girada de lado y de cabeza;
- si todavía no sale, con el modelo «best» de Tesseract, el otro lector. Viene en el
  mismo paquete público y `--bajar-idioma` lo baja con su huella comprobada.

Lo que al final no tiene texto queda «en blanco (sin tinta)» o «con tinta, sin texto
legible (revisar a mano)». Las segundas van en el Excel con factura, PDF y página.

Se probó con el OCR de verdad, en páginas inventadas:
- una página girada se leyó entera;
- una fotocopia muy clara dio 23 palabras con el contraste estirado, y 0 sin él;
- la página en blanco quedó en blanco.

**Una cosa que no cuadraba, y quedó arreglada:** la copia del programa que guardó la
lectura de las 14:55 era la versión 2, pero la lectura la hizo la versión 1. La versión 2
se fusionó mientras corría, y la copia se leía del disco al terminar. Lo comprobó Claude
con las huellas de los dos archivos. Desde la versión 3, los cuatro programas de la
auditoría se guardan en memoria al arrancar, y la copia sale de ahí.

#### PENDIENTE

- **Yesid** (sesión normal, sin administrador):
  - fusionar el PR;
  - correr la segunda pasada: primero `--bajar-idioma --releer --piloto 50`, después
    `--releer`;
  - pegar el resumen;
  - decir qué títulos traen las primeras filas de la hoja `Comienzos_sin_clase`, solo el
    título.
- **Yesid, si quiere:** autorizar o no un OCR de internet para la letra a mano. Sin su
  orden, no se usa.
- **Yesid, P-230:** ¿la Clínica tiene el CD del 24-09-2021, o una copia completa?
- **Claude:** cargar el texto oficial del Anexo Técnico 5 de la Res. 3047 de 2008.

#### LO QUE SIGUE

El resumen de la segunda pasada y los títulos de las páginas sin clase.

#### CHANGELOG

- `tools/auditoria_documental/leer_soportes.py` (versión 2026-11-19.3):
  - la segunda pasada: `releer_pagina`, `releer_del_documento`, `releer_todo`,
    `paginas_para_releer`, `guardar_relectura` y la tabla `relectura` en la base;
  - el texto releído queda con el método «OCR2», en el buscador;
  - las dos pasadas comparten `en_procesos`;
  - `--bajar-idioma` baja también el modelo best, con su huella;
  - en el resumen, la sección de la segunda pasada; en el Excel, las columnas de páginas
    en blanco y para mirar a mano, y «segunda pasada» en la hoja Paginas;
  - `reclasificar` no pierde lo que dijo la segunda pasada.
- `tools/auditoria_documental/reconocimiento.py`: `recordar_este_programa`. La copia que
  hace `copiar_este_programa` es la del arranque. Lo llaman también `procesar.py`,
  `relacionar.py` y `leer_soportes.py`.
- `tests/test_tools/test_leer_soportes_auditoria.py`: 72 pruebas, 15 nuevas. Cuatro
  usan el OCR de verdad y solo corren donde están los dos modelos (`AUDITORIA_TESSDATA`
  y `AUDITORIA_TESSDATA_BEST`). Se probaron siete errores puestos a propósito, y al
  final las pruebas los atraparon todos:
  - sin giros, sin contraste o sin el modelo best;
  - la sin clase que nunca cambia;
  - releer lo ya releído;
  - reclasificar perdiendo la segunda pasada;
  - la tinta sin mirar el fondo.

  Al principio tres pasaban sin que fallara ninguna prueba: releer lo ya releído, sin
  contraste y sin el modelo best. Se reforzaron las pruebas hasta que las atraparon. La
  del contraste necesita una fotocopia clara de verdad: con texto gris normal, el OCR
  lee igual con contraste y sin él.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la versión 3, lo que mostró la lectura completa y
  el estado.
