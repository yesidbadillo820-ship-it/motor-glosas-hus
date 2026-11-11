### Dispensario: la nota NCDGH337521 al SIMED (10-11)

**Qué pidió Yesid.** Armar la carpeta, tipificar y subir al SIMED una nota
sola. No mandó el PDF del CRRP ni dijo la factura, solo la ruta del share:
`\\172.16.32.83\factura_electronica_net22\202611\FACTURAS_NOTA\NCDGH337521`.

**Lo que se le dio.** Los comandos de PowerShell, en sesión normal, para
hacer los pasos 2 a 5 de DS-23 con esa sola nota:

- **Ver qué tiene la carpeta.** Solo lee:
  - la factura, que sale del RIPS (`numFactura`) y se pasa a HUS corto;
  - el número completo y el valor, que salen del XML;
  - la validación más nueva, por fecha, con sus causales si quedó
    rechazada.
- **Armar la carpeta.** Queda en
  `D:\USUARIO CARTERA\Documents\NOTAS_SIMED_10112026\NOTAS\337521\`, con
  `NC_337521_HUS<n>.pdf`, `XML_337521_HUS<n>.xml` y `CUV_337521_HUS<n>.json`.
  Solo se arma si el CUV está OK, el XML trae el número y hay PDF y factura.
  El número va solo en el nombre, como lo dejó `notas_acta_dispensario.py`
  en el acta 910. El robot saca el número completo (`NCDGH337521`) del XML,
  y así salió bien el 09-11.
- **Subir.** El robot va en «Facturas Conciliadas» con una sola nota
  (`--solo 337521 --con-cabeza`), con reporte y pantallazo de evidencia. Si
  sale YA_PROCESADA, la nota no es de un acta: va por `--pantalla rta-glosa`.

**Lo que no cuadraba.** El PDF que se sube es el `nc…pdf` del share: la
representación de la DIAN. Antes se subía el PDF del CRRP (DS-23, paso 1).
Se le avisó a Yesid en una línea. No se sabe todavía si el portal pone
reparo; lo dice el piloto.

**Lo que salió en el PC (10-11).**
- La carpeta del share trae `ad…337521.xml`, `ar…xml`, `nc…pdf`, `nc…xml` y
  `RIPS\` (EnvioDoker, ResultadosDoker y `Rips_NCDGH337521.json`), todo del
  09-11 a las 17:01.
- **Factura HUS486731**, la de la 306287 de abril del acta 910. El XML trae
  `NCDGH337521` y vale **$227.055**, lo mismo que acepta el acta en esa
  factura.
- **CUV OK**, validado el 09-11-2026 a las 17:01. PowerShell lo escribió
  «11/09/2026» porque, dentro de un texto, pone el mes primero.
- La carpeta quedó armada con `337521`. Yesid pidió que lleve el NCDGH: «pero
  deben quedar como esta el nombre de la carpeta con el NCDGH». Se anotó en
  DS-23 y se le dio el comando que la renombra a `NCDGH337521\` con
  `NC_/XML_/CUV_NCDGH337521_HUS486731`.

**Cargada.** El reporte `reporte_carga_simed_337521.csv` dice
**NCDGH337521 · HUS486731 · OK**: quedó en «Facturas Conciliadas» con el
número completo, y el PDF del share no tuvo reparos. Con eso, del acta 910
van 5 de 6 notas. Falta la 337442 (HUS523897): el 09-11 dio TIMEOUT, y
antes había quedado RECHAZADA con `337442` escrito en la fila 1.

#### PENDIENTE

- **(Ya cargada; queda como nota.)** Lo de la plata, que decidió Yesid al pedir subirla. Lo más probable, sin comprobar, es
  que la 337521 reemplace a la 306287, que nunca tuvo RIPS ni CUV. Pero si la
  306287 sí quedó cargada en el SIMED con el trámite 165334, serían dos notas
  por los mismos $227.055. Pidió subirla, y se le avisó en una línea.
- Que `notas_acta_dispensario.py` arme las carpetas con el número completo,
  como manda DS-23 desde el 10-11. Hoy las arma con el número solo (`337442`).
  El robot lee las dos formas.

#### LO QUE SIGUE

- Con el resultado del robot: OK con pantallazo, o la pantalla de la
  respuesta de glosa si no está en «Facturas Conciliadas».
