### Auditoría Guane / Comparta: lo que mostró la versión 4 de la lectura en el PC (19-11)

**Yesid fusionó el PR #1215 y corrió la versión 4 en el PC** (19-11, 16:48), con el
cruce después. Subió los dos resúmenes y la bitácora del caso. Todo es preliminar: la
clase sale de palabras clave y no se comparó con el Anexo Técnico 5.
- **Corrió el programa fusionado.** Claude comprobó las huellas de las copias que guardó:
  son las del código de GitHub, con finales de línea de Windows.
- **Salió lo que se esperaba, sin repetir el OCR:**
  - de las 895 páginas sin texto, 53 en blanco, 662 casi en blanco y 180 para mirar a
    mano;
  - «faltan: 0», con un PDF sin páginas.
- **La calidad del OCR en las páginas con texto:** 120 malas, no 986.
- **El tipo de PDF de las 1.134 facturas con la 8.1 y su PDF leído:**
  - 397 traen soportes de la atención;
  - 98 traen solo papeles administrativos, y las 98 tienen páginas por mirar;
  - 639 traen solo el cobro. En 637 de ellas no queda ninguna página por mirar: según
    sus palabras, el PDF es solo la factura.
- **Frente a lo que dijo Comparta:**
  - «no se aportó nada» (723 leídas): 318 traen soportes de la atención, con $20.354.501
    reclamados; 77 solo papeles administrativos; 328 solo el cobro;
  - «solo listados» (411 leídas): 79 traen soportes, con $6.773.340; 21 solo papeles
    administrativos; 311 solo el cobro.
- **El cruce dio las mismas cifras que el de las 16:03.** La tabla por año ya cabe en la
  pantalla.
- **Algo que no cuadró:** en la consola del PC se partieron las filas de la tabla del tipo
  de PDF. En el archivo del resumen están bien. Se compacta con el próximo cambio del
  programa.

El detalle está en `docs/AUDITORIA_GUANE_COMPARTA.md`.

#### PENDIENTE

- **Yesid:** abrir 3 o 4 páginas «casi en blanco» y decir si son hojas con motas o si
  traen algo. En el Excel `FOLIOS_POR_FACTURA_20261119_164823.xlsx` están en la hoja
  `Paginas`: se filtra la columna «qué es (preliminar)».
- **Yesid:** decir qué títulos traen las primeras filas de la hoja `Comienzos_sin_clase`,
  solo el título.
- **Yesid** (lo propuso Claude): empezar la revisión a mano por las 98 facturas de «solo
  papeles administrativos». Pueden traer hojas clínicas que las reglas no reconocieron.
- **Yesid, si quiere:** autorizar o no un OCR de internet para la letra a mano. Sin su
  orden, no se usa.
- **Yesid, P-230:** ¿la Clínica tiene el CD del 24-09-2021, o una copia completa?
- **Claude:**
  - cargar el texto oficial del Anexo Técnico 5 de la Res. 3047 de 2008;
  - compactar la tabla del tipo de PDF con el próximo cambio del programa.

#### LO QUE SIGUE

Con los títulos de `Comienzos_sin_clase`, afinar las clases para que bajen las 1.435
páginas sin clase. Con lo que vea Yesid en las casi en blanco, confirmar o bajar el umbral.
