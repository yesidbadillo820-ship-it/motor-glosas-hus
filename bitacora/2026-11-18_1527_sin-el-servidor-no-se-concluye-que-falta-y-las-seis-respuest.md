### Sin el servidor no se concluye que falta, y las seis respuestas del 18-11 (18-11)

Siguió de lo del 18-11 (el PC del motor perdió la entrada al servidor de soportes).
Faltaba recorrer las otras pantallas que leen de ese servidor. No se caían, y por eso
nadie lo notó, pero **decían cosas que no eran ciertas**.

**Lo que se encontró, con un servidor de mentira al que se le quita la entrada:**

1. **«Revisar soportes»** mostraba la factura INCOMPLETA, en rojo: «Le falta: XML de la
   factura, RIPS, CUV». Y de su ZIP decía «está dañado o no es un ZIP».
2. **«Preparar paquete»** armaba una carpeta vacía y la ponía **encima del paquete
   bueno de ese día**: de 9 archivos quedaban 2. Y contestaba «En Y: no hay ningún
   archivo con el número de esta factura».
3. **«Armar paquete»** (Radicar facturas nuevas, paso 2) decía «3 armadas», y los tres
   paquetes quedaban **sin los soportes de Y:**. Al volver el servidor contestaba «ya
   tienen su paquete armado» y no los volvía a armar.
4. **«Actualizar el informe»** escribía un informe nuevo, hecho a ciegas, encima del
   bueno: en el ensayo pasó de 1 a 11 facturas «con faltantes», de 11.

**La regla que quedó:** «no se pudo mirar» no es «no hay».

- **Revisar soportes** dice «NO SE PUDO REVISAR», en ámbar, con lo que contestó
  Windows. En el XML, el RIPS y el CUV dice «NO SE PUDO MIRAR» en vez de «FALTA». Se
  ve lo que el motor ya conocía de la factura, y los nombres sí se revisan.
- **Preparar paquete** y **Armar paquete** no arman. El paquete que había queda como
  estaba. Si el servidor se cae a la mitad, arma los que alcanzó y dice cuántos
  faltaron; al oprimir otra vez se arman solo esos.
- **Actualizar el informe** no lo reemplaza: dice que sigue valiendo el anterior.
- Una carpeta suelta que no se deja leer no detiene nada: sale en la lista, como antes.
- «Ya no existe: la renombraron o la movieron» ya no sale cuando lo que pasa es que
  la red no contesta. Windows les contesta lo mismo a las dos cosas.

**La IA de pago.** Yesid contestó P-225: «solo se debe aplicar el concepto de pago
cuando sea un caso super complicado o dicifil de analizar y se necesita que vea el
soporte y saque un buen concepto». Quedó así (PN-44):

- si el motor no alcanza el servidor y nadie adjuntó los PDF, el análisis con la IA de
  pago **no se lanza y no se gasta**; el aviso dice por qué y qué hacer;
- con los PDF adjuntos a mano sí se lanza;
- el análisis corriente no se frena;
- la pantalla dice para qué es la IA de pago donde se escoge y antes de gastar.

**Las otras cinco respuestas de Yesid, anotadas con su frase en el registro:**

- **PROTEGER** es la que antes se llamaba CAJACOPI: se le contesta a PROTEGER (OT-13).
- **PPL** puede ser FOMAG o Policía: se guía por el NIT (OT-13).
- El motor tiene que **distinguir devoluciones y glosas**; el libro trae sus hojas
  (PN-45).
- Las **ratificadas salen cerradas**, porque se van con respuesta automática (PN-46).
  Así estaba: no hubo que cambiar nada.
- Al llegar ratificada, de la primera respuesta **se conserva todo**, porque es lo que
  se lleva a conciliar (MC-24).

**Lo que mostró el PC (comandos que corrió Yesid el 18-11, sesión normal):**

- `ping Prime` contesta (172.17.80.118, 2 de 2).
- Las dos carpetas del servidor se listan bien desde esa sesión.
- `net use` no tiene entradas.

Verificado: el servidor y la cuenta están bien **desde la sesión de Yesid**. Sin
comprobar: si el motor, que corre en la sesión de su tarea, ya lo alcanza. Eso lo dice
la pantalla «Soportes». La causa de la caída no se sabe.

**Cómo se comprobó.**

- El mismo guion sobre el código de antes y el de ahora: de ahí salen las cifras de
  arriba (9 archivos y quedan 2; 3 «armadas» sin soportes; 11 de 11 «con faltantes»).
- 80 pruebas nuevas; las 520 de radicación y paquetes que ya había siguen pasando.
- **Sin el caso real.** El error se simuló en Linux; el PC es Windows.

#### PENDIENTE

- **En el PC:** la foto de «Soportes». Si dice «El motor no lo alcanza», reiniciar ese
  PC cuando nadie esté analizando (el motor vuelve solo).
- **Hacer en el motor lo que Yesid ya decidió:**
  - OT-13: quitar el «por confirmar» de PROTEGER y de PPL;
  - PN-45: que una devolución no se conteste como glosa (mirar primero cómo lee
    «Subir Excel» cada hoja);
  - MC-24: que al ratificarse no se borren la fecha en que se radicó la factura ni el
    número de radicado de la primera respuesta.
- **P-226, la decide Yesid:** si la IA de pago tampoco se lanza cuando el servidor
  contesta pero la factura no tiene soportes guardados.
- De P-93 quedó sin contestar: si una inicial ya contestada que llega en la hoja de
  ratificadas es la ratificación o es la misma glosa.
- El servidor de Facturación (net22) y la carpeta de contratos tienen su propio aviso;
  no se tocaron.

#### LO QUE SIGUE

- OT-13, PN-45 y MC-24, en ese orden, cada una con su prueba.
- En el PC, después de fusionar:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin bots
  corriendo), y abrir «Soportes».

#### CHANGELOG

- `app/core/carpetas_del_servidor.py`: `SinServidor` (lo que se lanza en vez de
  concluir), `lo_que_impide_mirar` y `por_que_no_se_lee`.
- `app/services/asistente_radicacion.py` (`detalle`): no abre nada de una carpeta que
  no se dejó mirar; `SIN_MIRAR`, `PAQUETE_SIN_MIRAR` y el campo `sin_mirar`.
- `app/services/armar_paquete.py`: `_que_y_deje_mirar` antes y después de copiar;
  `armar` se detiene si el servidor entero no contesta, y la que no se armó no cuenta
  como armada.
- `app/services/paquete_radicacion.py`: no arma sin poder mirar la carpeta.
- `app/services/informe_radicacion_y.py`: `listar_carpetas(…, sin_mirar)`,
  `_que_el_servidor_conteste` en `generar` y en `armar_informe`, y el motivo de las
  notificaciones.
- `app/services/evidencia_radicacion.py`: el mismo motivo para los envíos.
- `app/api/routers/analizar.py`: `_por_que_no_alcanza_los_soportes` y el freno en
  `_fijar_preferencia_ia`; el análisis que no arranca queda cerrado con su porqué.
- `app/api/routers/informe_radicacion_y.py`: `DetalleOut.sin_mirar`.
- `static/v2/v2-asistente-radicacion.js`, `static/v2/v2-radicar-facturas.js` y
  `static/index.html` (`PA_IA_PARA_QUE`).
- Guía (3.3, 3.4, 3.5 y 4.20) y registro (OT-13, MC-24, PN-44 a PN-46, P-226).
- Pruebas: `tests/test_services/test_radicacion_sin_el_servidor_de_archivos.py` (36),
  `tests/test_api/test_radicacion_sin_el_servidor_de_archivos_api.py` (4),
  `tests/test_api/test_la_ia_de_pago_sin_soportes_a_la_vista.py` (6),
  `tests/test_frontend/test_radicacion_dice_que_no_pudo_revisar.py` (9), y las que se
  agregaron a `test_carpetas_del_servidor.py`, `test_ia_de_pago_para_un_analisis.py` y
  `test_analizar_ia_de_pago.py`. `tests/_servidor_caido.py` ahora tampoco deja abrir
  archivos ni listar carpetas.
