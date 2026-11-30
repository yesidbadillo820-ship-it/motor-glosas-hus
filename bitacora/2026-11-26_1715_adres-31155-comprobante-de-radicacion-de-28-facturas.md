### ADRES 31155: comprobante de radicación de 28 facturas (26-11)

**El pedido.** Yesid, 26-11-2026, mandó el archivo `PAQUETE_31155_2.xlsx` con
la lista de 28 facturas. Escribió: «necesito revisar en las carpetas
"\\Prime\radicacion_2026\4. ABRIL 2026 - SOPORTES RADICACION" […] el pdf de
radicacion de estas facturas o el comprobante de radicacion de la misma que
compruebe que si se radicaron». Dio todas las carpetas de la raíz de
`\\Prime\radicacion_2026`, de febrero a diciembre y las de manejo interno.

**Lo que ya dice el propio ADRES.** El archivo es el reporte de reclamaciones
del ADRES del paquete 31155, con una fila por factura. Ahí las 28 están
radicadas, cada una con su número de radicación:

- 13 van en el consolidado 542417, radicado el 19-05-2026. La radicación de
  cada una es del 20-05-2026, con los radicados del 14558240 al 14558258;
- 15 van en el consolidado 542710, del 21-05-2026, con los radicados del
  14559022 al 14559042.

Todas dicen «Gestion de Pago» y «En Trámite»; 22 tienen aprobado $0.

**Lo que se armó.** Un script de Python para correr en el PC, que solo lee
`\\Prime\radicacion_2026`:

1. Primero mira las carpetas del ADRES de cada mes (AD-22).
2. Si a alguna factura le falta el comprobante, sigue con todas las carpetas de
   la lista. Puede tardar de 20 a 40 minutos; la medición del 09-11 leyó
   174.000 carpetas en 17,7 minutos.

Busca, por el nombre de archivos y carpetas:

- la factura, con o sin «HUS» y con o sin ceros;
- su radicado del ADRES;
- su consolidado.

Donde sale la factura, mira la carpeta del envío y toma lo que dice que se
subió, con la regla RF-13: pantallazos, certificados, constancias, correos y
«ADRES.pdf». Lee el texto de esos PDF para ver si nombran la factura, su
radicado o su consolidado. Cumple RF-11: las carpetas de manejo interno no
prueban que se radicó.

Deja todo en `D:\USUARIO CARTERA\Documents\ADRES 31155 RADICACION 26-11-2026`:

- los comprobantes, en `COMPROBANTES\<factura>`;
- el Excel `RADICACION_31155_28_FACTURAS_26-11-2026.xlsx`;
- lo revisado, en `cache`, para seguir donde iba si se corta.

**Cómo se probó.** Contra un servidor armado a propósito, con estos casos:

- un certificado del consolidado que nombra 10 de 13 facturas;
- un certificado escaneado, sin texto;
- un PDF con el radicado en el nombre;
- una carpeta con el radicado en vez del número de la factura;
- una carpeta con el consolidado;
- una factura que solo está en «Con inconvenientes»;
- un número suelto fuera del ADRES, que no se toma;
- una factura cuyo número es igual al de un consolidado;
- una carpeta sin permiso y un error raro en un hilo;
- la segunda corrida, que usa lo guardado.

Todos salieron bien. Además leyó 20.402 carpetas en 3,5 segundos.

**No se le entregó todavía.** Yesid cortó ese turno y pidió el acta
AHG-306-2026 de ASMET. El script vive solo en el chat, como los anteriores, y
no se subió al repositorio.

#### PENDIENTE

- Darle a Yesid el bloque de PowerShell para el PC, en sesión normal y sin
  administrador, cuando lo vaya a correr.

#### LO QUE SIGUE

- Con el resultado, decirle por cada factura qué comprobante hay y dónde está.

#### CHANGELOG

Sin cambios de código.
