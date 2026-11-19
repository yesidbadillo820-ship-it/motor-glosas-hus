### Auditoría Guane / Comparta: la lectura por página con OCR y el cruce por carpeta (19-11)

**Lo que pidió Yesid.** «digame como va el avance porque veo mucho codigo mucha cosa
pero no veo que me diga si de las facturas glosadas que son tantas si trae el soporte en
el pdf tal con folio tal». Se le contestó que, por el nombre, ya se sabe qué PDF hay de
cada factura y en qué descarga, pero todavía no qué trae por dentro. Eso lo da la
herramienta nueva.

**La herramienta nueva: `tools\LEER_SOPORTES_AUDITORIA.cmd`** (etapa 5). De las 1.741
facturas con la glosa 8.1:
- toma el PDF que lleva el número de cada una;
- lee cada página:
  - la que trae texto digital, con ese texto;
  - la escaneada, con OCR en el PC (PyMuPDF y el idioma español), sin internet y sin IA;
- dice qué es cada página (factura, historia clínica, epicrisis, autorización, orden,
  resultados, recibido del usuario…) y en qué página está;
- entrega el Excel `FOLIOS_POR_FACTURA_<fecha>.xlsx`:
  - una fila por factura, del tipo «factura: pág. 1 · historia clínica: págs. 2-4 ·
    autorización: pág. 5», con siete preguntas de sí o no;
  - una fila por página, con la frase que muestra la clase;
- el resumen para el chat trae solo cifras, y cruza lo que trae el PDF con lo que dijo
  Comparta en el recurso.

Es **preliminar**: la clase sale de palabras y se revisa a mano. No compara con el Anexo
Técnico 5, porque su texto oficial no está cargado.

Cómo trabaja:
- un PDF repetido se lee una sola vez;
- el OCR corre en varios procesos a la vez;
- se puede cortar con Ctrl+C y sigue donde quedó;
- si el OCR falla en las primeras páginas, para y dice por qué;
- `--bajar-idioma` baja el idioma español del registro público de npm (unos 10 MB) y
  comprueba su huella antes de guardarlo. Es lo único que sale a internet, y no lleva
  nada del caso.

Se probó con el OCR de verdad, en el contenedor y en dos procesos: una página escaneada
inventada de historia clínica salió con su clase y con calidad buena.

**El cruce de la etapa 4 (`RELACIONAR_AUDITORIA`) ahora también:**
- encuentra solo la sábana del recurso dentro del ZIP de la notificación: ya no hace
  falta `--sabana`;
- cuenta los PDF de factura por la carpeta de adentro del ZIP, para compararlos con las
  carpetas del CD;
- cuenta las facturas por el año de la factura;
- cruza la 8.1 con lo que dijo Comparta en el recurso, con la plata de cada grupo.

#### PENDIENTE

- **Yesid** (sesión normal, sin administrador):
  - fusionar el PR;
  - correr otra vez `RELACIONAR_AUDITORIA` y pegar su resumen;
  - correr el piloto de `LEER_SOPORTES_AUDITORIA` (`--bajar-idioma --piloto 20`) y
    pegar su resumen; después, la corrida completa.
- **Yesid, P-230:** ¿la Clínica tiene el CD del 24-09-2021, o una copia completa?
- **Claude:**
  - con el piloto, ver cuántas páginas quedan «sin clase» y afinar las clases, sin
    mirar texto clínico: con las cifras y, si Yesid lo autoriza, con las palabras de la
    hoja `Palabras_sin_clase`;
  - cargar el texto oficial del Anexo Técnico 5 de la Res. 3047 de 2008.

#### LO QUE SIGUE

El resumen del piloto de la etapa 5.

#### CHANGELOG

- `tools/auditoria_documental/leer_soportes.py` (nuevo) y
  `tools/LEER_SOPORTES_AUDITORIA.cmd` (nuevo, con finales de línea de Windows).
- `tests/test_tools/test_leer_soportes_auditoria.py`: 42 pruebas con carpetas
  inventadas y un OCR de mentira, y una más con el OCR de verdad, que solo corre donde
  está el idioma (`AUDITORIA_TESSDATA`). Se probaron cuatro errores puestos a
  propósito, y las pruebas atraparon los cuatro:
  - sin la regla del título;
  - sin cambiar la copia por el original;
  - sin guardar el texto en el buscador;
  - repitiendo lo terminado.
- `tools/auditoria_documental/relacionar.py`: las sábanas dentro de los ZIP, la carpeta
  de adentro, el año de la factura y la tabla de la 8.1.
  `tests/test_tools/test_relacionar_auditoria.py`: 52 pruebas, 4 nuevas.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la etapa 5, los pasos 7 a 10 de la etapa 4, el
  estado y lo que sale del PC.
