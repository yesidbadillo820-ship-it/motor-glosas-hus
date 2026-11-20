### ADRES 31126: detallados y expedientes de las 7 facturas (20-11)

**Lo que pidió Yesid el 20-11-2026.** Subió `RTA_ADRES_EVIDENCIAS_1.zip`, las
7 hojas de respuesta que sacó el motor ese día a las 9:31, y dio la ruta del
paquete: `…\00.00PROYECTO ADRES ADRES\2026\8.PAQUETE 31126- Octubre 16 -EN
TRAMITE`. Pidió: «faltaria hacerle el detallado tambien y colocarle y modificar
la portada colocandole la nueva que lleve esta hoja de respuesta, quitar valores
y todo el trabajo que siempre se hace».

**Lo que hay en el paquete** (listado del PC, 20-11). Son 7 facturas: HUS473958,
473966, 474005, 474010, 474037, 474087 y 474116.
- `2.FACTURA Y XML DIEGO`: la factura y el XML de cada una.
- `4.SOPORTES RADICA INICIAL`: una carpeta por factura, con el `_EPICRIS.pdf`,
  el `_FACTURA.pdf` y el `.xml`. La HUS473958 y la HUS474005 traen además el
  `FACOSTE`. La carpeta de la HUS473958 se llama «P NUEVO DETALLADO Y NOTA
  CREDITO». La de la HUS474116 trae sueltos `FRA.pdf` y `HOJA DE GASTOS.pdf`.
- `CERTIFICADOS TOPES SOAT`: un certificado por factura.
- `RELACION FACT. ANTERIOR PAQUETE 31126.xlsx`: de qué factura anulada viene
  cada una y con qué notas crédito se anuló. La HUS474043 la pagó entera el
  ADRES ($3.197.900): no lleva expediente.
- `1.NOTIFICACION ADRES`: el reporte de glosas del ADRES y sus inconsistencias.

**Las cifras.** El ADRES no aprobó nada en estas 7: son glosa total y suman
**$29.103.298**. Según las hojas del motor, solo la HUS473958 tiene aceptado:
**$20.254**. Son el tornillo bloqueado ($15.168 de $172.115) y el clavo de
Kirschner ($5.086 de $28.200), por mayor valor de la osteosíntesis.

**Lo que decidió Yesid** (quedó en el registro).
- La hoja de respuesta de la HUS473958 decía «SE EXPIDIÓ LA FACTURA HUS462496»,
  una factura del 31112. Escogió «Corríjala usted (Recomendado)». Se cambió solo
  ese número en una copia. La zona se comparó en imagen y el resto del texto
  quedó igual (AD-17).
- Los certificados de topes SOAT: «Sí, en OTROS» (AD-26).

**Lo que va hecho.**
- **Detallados.** Se corrió `ajustar_detallado_glosas.py` con el export de DGH
  del 12-11 (`DETALLADOS_PARA_COOSALUD.xlsx`, que trae estas 7) y el reporte
  original del ADRES (`ReporteGlosasReclam-PAQUETE 31126.xlsx`, igual a
  `ReporteGlosasReclamaciones.xlsx`). Resultado: 41 renglones, nada que quitar,
  $29.103.298. Cada uno de los 7 suma exacto el valor de su factura.
- **El bot de expedientes leía en blanco la relación de anuladas.** Buscaba
  «ANULADA» o «ANTIGUA», y la del 31126 dice «FACT. ANTERIOR». Se arregló, con
  su prueba: ahora lee las 5 facturas que traen anulada.

#### PENDIENTE

- **El Excel del motor del 31126**, sacado el mismo día (AD-07). No llegó en el
  zip del PC. Sin él no se le puede quitar lo aceptado a la HUS473958.
- **La nota crédito N° 277774 del 19/11/2026, por $20.254**, de la HUS473958.
  La respuesta dice que se adjunta, pero no está en el paquete.
- Después: los 7 detallados en PDF con su CUADRE, y los comandos del PC (las
  respuestas y los detallados a su carpeta, los certificados a la carpeta de
  cada factura, y el bot de expedientes en simulación, piloto y completo).

#### LO QUE SIGUE

1. Yesid sube el Excel del motor y la nota 277774.
2. Detallados en PDF y CUADRE, y luego el armado con el piloto primero.

#### CHANGELOG

- `tools/expedientes_adres.py`: `leer_anuladas()` reconoce «FACT. ANTERIOR»
  como la factura anulada.
- `tests/test_tools/test_expedientes_adres.py`:
  `test_la_relacion_de_facturas_anteriores_del_31126_tambien_se_lee`.
- `docs/DECISIONES_DEL_AUDITOR.md`: AD-26 y el caso de la HUS473958 en AD-17.
