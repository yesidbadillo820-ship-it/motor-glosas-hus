### SaludMía (SAGIS): el JSON de la nota crédito que el portal no toma (10-11)

**Qué pasó.** Yesid subió el paquete de la factura HUS570980 (nota crédito
NCDGH337598, glosa aceptada total, $21.754) y dos fotos del portal SAGIS de
SaludMía, «Respuesta Glosa 1 › 2. Cargue de Archivo .JSON sin etiqueta CUV -
(RIPS Completo)»: «tengo estos problemas con la pagina la cual estoy subiendo
los json y no los agarra». Sale con dos errores:
1. «Error en el contenido del JSON Número de Documento Id es obligatorio.»
2. «Error en el contenido del JSON Usuario Consecutivo: 1, CC…, procedimientos
   consecutivo: 2, no corresponde con la secuencia registrada en el sistema.»

**Lo que se encontró.** En `RIPS/` hay tres JSON.
- **`EnvioDoker_…json`** es el sobre que se le mandó al Ministerio: el RIPS va
  adentro, junto con el XML y el CUV.
  - Arriba no trae `numDocumentoIdObligado`, el NIT del hospital.
  - Muy probable que el error 1 sea haber subido ese archivo o el de
    resultados (`ResultadosDoker_…json`). No se vio cuál subió Yesid.
- **`Rips_NCDGH337598.json`** es el RIPS de la nota. Es igual al que va dentro
  del sobre, y el Ministerio lo validó (CUV, `ResultState: true`).
  - Trae las dos consultas con consecutivo 1 y 2.
  - El único procedimiento (906913) viene con **consecutivo 2**: la lista de
    procedimientos no arranca en 1. Comprobado en el archivo.
  - Eso es lo que reclama el error 2. Que SAGIS pida que cada lista arranque
    en 1 se deduce del mensaje; falta confirmarlo con el portal.
- El Ministerio no lo rechazó: sus avisos son solo notificaciones (RVC017,
  RVC019, RVC051, RVC059).
- No se pudo ver el RIPS de la factura original, que no venía en el zip.

**Lo que se hizo.** Una copia corregida del RIPS de la nota, para que Yesid
la pruebe en SAGIS.
- Cada lista de servicios queda numerada desde 1: el procedimiento 906913 pasa
  de 2 a 1.
- Lo demás está comprobado igual, con el mismo formato compacto.
- La copia no se versiona (trae datos del paciente). Se le entregó por el chat.

**Lo que decide Yesid** (mandamiento 9). La copia ya no es idéntica al RIPS que
el Ministerio validó con el CUV: cambia un consecutivo. Dos caminos:
- **(a) Rápido:** subir la copia a SAGIS, que pide el JSON sin CUV.
- **(b) Del todo limpio:** regenerar el RIPS de la nota en DGH con el
  procedimiento en 1 y volver a validarlo en el Ministerio, para que el CUV
  corresponda.

#### PENDIENTE
- Que Yesid suba la copia a SAGIS y diga si la toma (prueba con una sola
  factura).
- Si la toma y pasa con más notas de SaludMía, armar el bot que renumere el
  RIPS de cada nota antes de subirlo. Está antes el camino (a) o (b), que lo
  decide Yesid.
- Ver con DGH por qué el RIPS de la nota sale con el consecutivo de la factura
  y no arranca en 1.

#### LO QUE SIGUE
- La respuesta de Yesid sobre la prueba en SAGIS.
