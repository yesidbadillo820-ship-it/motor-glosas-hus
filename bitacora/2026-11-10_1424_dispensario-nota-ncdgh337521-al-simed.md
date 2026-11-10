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

#### PENDIENTE

- La salida de los comandos: la factura, el valor y el estado del CUV.
- Si la factura es la HUS0000486731, esta nota reemplazaría a la 306287 de
  abril. El acta 910 dice que ese valor ya se aceptó en el trámite 165334;
  que vaya o no lo decide Yesid.

#### LO QUE SIGUE

- Con el resultado del robot: OK con pantallazo, o la pantalla de la
  respuesta de glosa si no está en «Facturas Conciliadas».
