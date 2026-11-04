### Radicar facturas, fase 2: armar el paquete (04-11)

Después de fusionar el #1076, Yesid corrió el comando de solo lectura que lista
lo que traen los ZIP de net22. Revisó las 5 primeras facturas del 1 de octubre,
de HUS571114 a HUS571118, en `\\172.16.32.83\factura_electronica_net22\pdf\2026\10\01`.
El resultado lo subió en `contenido_zip_net22_octubre.txt`.

**Lo que salió.** Es un dato de su listado y quedó anotado en RF-09.
- **`HUS….zip` es el paquete electrónico de la factura,** y lo arma el sistema de
  Facturación. Trae:
  - el documento adjunto de la DIAN (`ad<…>.xml`);
  - la factura en PDF (`HUS….pdf`);
  - el RIPS (`RIPS_900006037_HUS….json`);
  - el CUV (`RIPS_CUV_900006037_HUS….json`).
- En 4 de las 5 facturas trae además un soporte `PDX_900006037_HUS….pdf`, ya con
  el nombre del Anexo Técnico 2. La HUS571117 no lo trae.
- **`ArchivosAdicionales.zip` estaba vacío (0 archivos) en las 5.**

**Lo que eso quiere decir para el paso 2.**
- Lo de la DIAN, el RIPS y el CUV sale de ese ZIP, con los nombres que ya le pone
  Facturación.
- Los soportes clínicos salen de la carpeta de la factura en Y: (RF-03).
- Todo va en una carpeta por factura, en
  `D:\USUARIO CARTERA\Documents\SIIFA\RADICACION\<ENTIDAD>\<fecha>` (RF-10).
- **El radicador que ya existe no sirve tal cual.** `tools/radicar_facturacion.py`
  usa la nomenclatura del ADRES (`FEV_`, `RIP_`), y sus perfiles son de junio,
  sin los NIT de las entidades. RF-10 pide los nombres del Anexo Técnico 2.

#### PENDIENTE

- **Construir el paso 2:**
  - armar el paquete de las LISTAS de una entidad y un mes;
  - la lista para el radicador;
  - el piloto con la factura falsa en el formato de COOSALUD (RF-04).
- **Si COOSALUD pide un ZIP por factura y no una carpeta,** se agrega. Su perfil
  de junio dice `ZIP_FACTURA`, pero ese dato no lo ha confirmado Yesid.

#### LO QUE SIGUE

- El PR de la fase 2, que se vea en pantalla al fusionarlo (G-42).

#### CHANGELOG

- Sin cambios de código todavía. `docs/DECISIONES_DEL_AUDITOR.md`: en RF-09, lo
  que traen los ZIP.
