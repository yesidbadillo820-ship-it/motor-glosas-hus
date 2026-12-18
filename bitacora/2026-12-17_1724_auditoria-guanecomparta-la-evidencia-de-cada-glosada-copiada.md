### Auditoría Guane–Comparta: la evidencia de cada glosada, copiada a E:\NAS_COMPARTA\SOPORTES (17-12)

Después de correr las matrices, Yesid escribió: «LOS SOPORTES QUE QUEDEN EN
"E:\NAS_COMPARTA\SOPORTES"». Se le preguntó qué quería decir, con tres opciones:
- que ya había bajado ahí soportes del NAS;
- que los iba a bajar ahí;
- que se copiara ahí la evidencia.

Escogió «Copiar ahí la evidencia». Quedó como GC-12 en `docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que se le dio:** un comando de PowerShell, en sesión normal y sin administrador. Copia con
`robocopy` a `E:\NAS_COMPARTA\SOPORTES` tres cosas:
- la carpeta `EVIDENCIA_POR_FACTURA_20261217_155118`;
- su índice;
- el Excel de factura por factura del 17-12 a las 17:14.

Después compara la huella SHA-256 de cada archivo en los dos lados y dice LISTO u OJO. Está en
`docs/AUDITORIA_GUANE_COMPARTA.md`, en «La copia de la evidencia en `E:\NAS_COMPARTA\SOPORTES`».

**Lo que se decidió al aplicarlo (lo propuso Claude):**
- **La copia de D: se queda.** El informe del 17-12 y las matrices la citan, y GC-01 pone los
  resultados en D:. La opción que escogió Yesid decía «y no en D:», así que se le avisó: si
  quiere que se quite de allá, se le da el comando.
- **`E:\NAS_COMPARTA\SOPORTES` no es un origen.** Casi todo lo de adentro viene de la
  acreencia: 1.173 archivos, contra 79 del NAS y 26 del recurso. Por eso nunca se pasa como
  `--origen`, ni `E:\NAS_COMPARTA` entero.
- **Ojo con el nombre.** Aunque la carpeta queda dentro de `NAS_COMPARTA`, lo que hay en ella no
  es del NAS de Comparta. Cada archivo dice de dónde salió en su nombre y en la ficha de su
  carpeta.

**Comprobado en el PC (17-12, 17:28).** Yesid corrió el comando:
- copió 1.746 carpetas y 3.019 archivos, 356 MB, en 2 minutos y sin errores;
- copió también los dos Excel;
- la comparación de las huellas dio 3.019 archivos en D: y 3.019 en E:, ninguno distinto:
  LISTO.

**Quitar la copia de D: (17-12).** Se le preguntó si dejaba las dos copias, y escogió «Quitar la
copia de D». El comando está en la guía. Vuelve a comparar las huellas, y borra la carpeta de D:
solo si la de E: es igual. El índice y los Excel se quedan en D:, porque las matrices leen el
índice de allá. Quedó en GC-12. Yesid pidió primero el Excel por origen («rapdio solo el
excel»), así que el comando de borrar se le dio después.

**La evidencia por origen, en Excel (17-12, 17:44, GC-13).** Sobre las carpetas de los grupos,
Yesid pidió: «separamela tambien por la evidencia encontrada en la ACREENCIA, EN EL NAS Y LO QUE
ENVIO LA CLINICA», y enseguida «esto damelo en excel».
- Por la prisa, se le dio por el chat un programa, que quedó en
  `D:\AUDITORIA_GUANE_COMPARTA_2026\13_HERRAMIENTAS_Y_SCRIPTS\evidencia_por_origen_20261217.py`.
- El programa lee la hoja TODAS del Excel de factura por factura. Escribe
  `EVIDENCIA_POR_ORIGEN_20261217_174401.xlsx`, con las hojas RESUMEN, ACREENCIA, NAS, CLINICA y
  TODAS. La copia en E: quedó igual por su huella.
- Se probó antes con el caso inventado de las pruebas de las matrices, también guardado como lo
  deja PowerShell (UTF-8 con BOM).
- Con los datos de verdad, todo cuadra con el informe. El detalle está en la guía, en «La
  evidencia por origen, en Excel».
- **Lo nuevo:** de las 605 glosadas sin fecha en la hoja ESCANER, 601 traen «NO REPORTA» y 4
  tienen la fecha mal escrita.

**El informe, actualizado (18-12).** Yesid pidió «Actualizar el informe». Se entregó
`INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261218.docx` (14 páginas, con la fecha del día por
GC-10), con la ruta nueva de las carpetas, las matrices y los dos Excel como hechos, el plan sin
las matrices y lo de H14, H16 y las 601 «NO REPORTA». El detalle está en la guía, en «El informe
del 18-12». Cada cambio se comprobó en el Word y en su vista en PDF.

#### PENDIENTE

- **Yesid:** correr el comando que quita la copia de D: (en la guía) y pegar la última línea:
  LISTO, OJO o NO SE BORRO NADA.
- **El informe del 18-12:** Yesid ya lo guardó en `11_INFORMES_CONSOLIDADOS` (el de 15 páginas,
  del 18-12). Falta llenar `[nombre]` y `[destinatario]`, lo que sigue en la nota de lo que se
  puede subsanar (18-12).

#### LO QUE SIGUE

- Si las carpetas se vuelven a armar (por ejemplo, después de bajar otra vez la hoja del NAS que
  no se deja leer), copiar la nueva con el mismo comando, cambiando las fechas.
- Pasar el programa del Excel por origen a `matrices_de_la_auditoria.py`, con su prueba, para que
  salga con `tools\MATRICES_AUDITORIA.cmd` (lo propone Claude). Yesid dijo «Por ahora no» el
  18-12: no se hace hasta que lo pida.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: GC-12 (con la copia de D: que se quita) y GC-13.
- `docs/AUDITORIA_GUANE_COMPARTA.md`:
  - la sección «La copia de la evidencia en `E:\NAS_COMPARTA\SOPORTES`», con los dos comandos;
  - la sección «La evidencia por origen, en Excel»;
  - el párrafo «El informe del 18-12» y la fila «6 a 11» del estado.
