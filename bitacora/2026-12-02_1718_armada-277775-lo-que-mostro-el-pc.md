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

#### PENDIENTE

- Ver el pantallazo de las 11:40 (`114053_soporte_rechazado_al_confirmar_338135.png`): qué
  dice el «RESULTADO DE ERRORES».
- Ver en el portal de la Armada si la HUS0000551353 sigue en «Facturas Conciliadas». Si ya no
  está, se envió; si sigue, quedó a medias.
- Si el error es del número: que en la página de un solo campo de la Armada el robot escriba
  el número completo (`numero_para_el_portal()`), con su prueba.
- Si hay que volver a correr el robot para esta nota, rearmar la carpeta NCDGH338135, que ya
  no está donde quedó el 26-11.

#### LO QUE SIGUE

- Con el pantallazo y lo que muestre el portal, cerrar el piloto o arreglar el número.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: AR-02 en la sección 5.16.
