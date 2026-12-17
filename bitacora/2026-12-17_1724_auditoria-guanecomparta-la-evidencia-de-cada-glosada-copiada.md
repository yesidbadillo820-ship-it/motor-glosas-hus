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

**No probado:** el comando no se pudo correr aquí, porque el contenedor no tiene PowerShell ni
`robocopy`. Lo corre Yesid, y la comparación de las huellas dice si quedó bien.

#### PENDIENTE

- **Yesid:** correr el comando de la guía y pegar las dos últimas líneas en el chat: cuántos
  archivos hay en D: y en E:, y LISTO u OJO.
- **Si sale OJO:** ver qué archivos difieren antes de usar la copia.
- **Si quiere la evidencia solo en E::** darle el comando que quita la de D:, y corregir en el
  informe del 17-12 la ruta del apartado 5.10 y del anexo B.

#### LO QUE SIGUE

- Si las carpetas se vuelven a armar (por ejemplo, después de bajar otra vez la hoja del NAS que
  no se deja leer), copiar la nueva con el mismo comando, cambiando las fechas.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: GC-12.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la sección «La copia de la evidencia en
  `E:\NAS_COMPARTA\SOPORTES`», con el comando.
