### ARMADA 277775: lo que mostró el PC el 02-12

**Lo que dijo Yesid (02-12-2026).** A «¿La subió usted a mano o con el robot?»: «con el
robot». A «¿El «dispensario cartagena» que mencionó el 26-11 es el Hospital Naval de
Cartagena?»: «si». Lo segundo quedó en el registro como AR-02.

**Lo que hay en el PC.** Se miró con un comando que solo lee:

- **Los pantallazos del robot de notas del 26-11** (`C:\motor-glosas\repo\debug_screenshots\`):
  - 11:14, `111401_no_entro.png`: la clave con el error de dedo (ver la nota del 26-11);
  - 11:22, `112240_validacion_rechazada_551353.png`: el botón verde dijo que faltaban los
    soportes; es el robot de antes del arreglo;
  - 11:40, `114053_soporte_rechazado_al_confirmar_338135.png`: ya con el arreglo del PR
    #1291. Pulsó «Iniciar subida» y, al confirmar, el portal abrió su «RESULTADO DE
    ERRORES». En esa página el robot escribe el número solo, 338135. Con ese aviso, lo más
    común es que el Ministerio tenga el número completo, NCDGH338135: es la duda que quedó
    abierta el 26-11.
- **Ningún reporte del robot nombra la 338135.** El reporte que guarda el robot si no se le
  dice dónde (`reporte_carga_simed.csv`) se pisa en cada corrida.
- **La carpeta `D:\USUARIO CARTERA\Documents\ARMADA NOTAS 24-11-2026` ya no muestra nada**:
  o se movió o quedó vacía.
- **Un envío que sale bien no deja pantallazo** (salvo con `--evidencias-dir`). Por eso,
  desde el PC no se puede saber si después de las 11:40 el robot la terminó. Que Yesid diga
  «con el robot» y que el último rastro sea un rechazo no cuadra todavía.

Los pantallazos `objetado_no_cuadra_1.png` (26-11, 12:16 y 13:24; 01-12, 15:30 y 15:31) son
de otro robot, el de las respuestas de glosa del Dispensario (`responder_glosas_simed.py`):
no son de la Armada.

**El pantallazo de las 11:40 (Yesid lo mandó el 02-12).** El «RESULTADO DE ERRORES» dice:
«El Numero de la NC no corresponde con el reportado ante el Ministerio - HUS551353». Esa
página de la Armada también compara el número con el del Ministerio, como la tabla del SIMED
(09-11) y la respuesta de glosa (14-10). El robot escribía 338135.

**El arreglo.** El robot escribe ahora en todas las páginas el número completo del XML
(NCDGH338135), y sube los soportes con ese mismo número. Las actas 858 y 869 del SIMED se
cargaron con el número solo, pero eso fue antes de que el portal lo comparara.

Las pruebas:

- con el código de antes, las 6 pruebas nuevas o cambiadas fallan; con el arreglo, pasan las
  271 del robot de notas;
- no está probado contra el portal (mandamiento 12). Lo prueba el piloto de esta misma nota,
  si sigue a medias, o la próxima de la Armada.

Los 3 soportes que Yesid mandó al chat (el PDF, el XML y el CUV de la carpeta) cuadran entre sí:
NE 338135 (crédito N° 277775), Hospital Naval (901541021), $215.700, HUS0000551353, acta 920.
Del XML, el robot saca «NCDGH338135», y el CUV es válido y no trae errores. La carpeta está ahora
en `D:\USUARIO CARTERA\Documents\_AGRUPADO\10_FACTURACION_SOPORTES\ARMADA NOTAS 24-11-2026\NOTAS\NCDGH338135`.

Yesid fusionó el PR #1395 el 03-12 (8:13 a. m.).

**El piloto en el PC (03-12, 8:20 a 8:21).** Con el robot arreglado, `--portal armada --solo
338135 --con-cabeza`:

- entró al portal («Login OK», usuario 900006037);
- buscó la HUS551353 en «Facturas Conciliadas», recargó y volvió a filtrar para confirmar:
  no aparece;
- terminó en `YA_PROCESADA`, sin tocar nada. El reporte quedó en
  `...\ARMADA NOTAS 24-11-2026\rep_nc_338135_03-12.csv`.

La factura ya no está pendiente en el portal: la nota 277775 se envió el 26-11, como dijo
Yesid. Cómo se terminó después del rechazo de las 11:40 no quedó en ninguna parte del PC; la
carpeta se tocó a las 11:44. El frente queda cerrado.

#### PENDIENTE

- La próxima nota de la Armada es la primera prueba de verdad del número completo
  (mandamiento 12): el robot escribe NCDGH… y sube los soportes con ese número.
- Si se quiere la prueba del envío de la 277775 (DS-19), sacarla del portal: la factura ya
  no está en «Facturas Conciliadas».

#### LO QUE SIGUE

- Las próximas notas de la Armada, con `--portal armada` y una lista (`--lista`) cuando sean
  varias, con piloto de una primero (G-31).

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: AR-02 en la sección 5.16.
- `tools/cargar_soportes_simed.py`: `numero_para_el_portal()` devuelve el número completo
  (`numero_completo()`) en todas las páginas; antes, en «Facturas Conciliadas», el número
  solo. En la tabla ya se usaba el completo, así que el cambio llega a la página de un solo
  campo (la de la Armada) y al nombre de sus soportes.
- `tests/test_tools/test_simed_pagina_vieja_sube_con_iniciar.py`: el caso del 26-11 a las
  11:40 en el comentario de arriba; el campo dice NCDGH338135 y los soportes van con ese
  número.
- `tests/test_tools/test_simed_tabla_de_notas.py` y `tests/test_tools/test_simed_nota_rta_glosa.py`:
  en «conciliadas» también va el número completo.
- `tools/README_cargar_soportes_simed.md`: la sección de la Armada, con la respuesta a la duda
  del número.
