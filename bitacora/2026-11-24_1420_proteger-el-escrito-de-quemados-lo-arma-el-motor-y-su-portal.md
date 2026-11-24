### PROTEGER: el escrito de la Unidad de Quemados lo arma el motor, y PROTEGER se contesta en su portal GENESIS (24-11) (Claude Code)

**Lo que salió con la IA después del PR #1270.** Yesid fusionó el #1270, analizó
la HUS0000574344 con «⚡ Analizar todos» y subió el PDF consolidado (GL-9537). La IA
(gpt-oss-120b, en Groq) tenía la regla de quemados y aun así escribió:
- «CÓDIGO 18300», un código que no es el del servicio;
- «SE CONFIGURA UN VICIO DE MODIFICACIÓN UNILATERAL DEL CONTRATO», con los arts.
  1602 del C.C. y 871 del C.Co. transcritos, cuando no hay contrato;
- ninguna cifra. El motor lo dejó NO LISTO («Afirma que el valor se ajusta a la
  tarifa sin exhibir la liquidación»);
- en el papel, «Tarifa aplicada: TARIFA NO DETERMINADA» y, como fundamento, los
  arts. 871 y 1602 y la Res. 2284.

Yesid: «vamos paso a pso primero hasta ya no tener todo con soporte de radicacion
ante la entidad y demas no vamos a seguir a otras glosas». Ese PDF no se mandó.

**Lo que se arregló en el motor:**
1. **El escrito lo arma el motor, sin la IA**, como el del cobro doble (MG-21).
   Aplica a una glosa de tarifa de un servicio de la Unidad de Quemados (106M02,
   107M02, 111A01, 125A01), sin contrato, cuando la entidad paga el SOAT pleno.
   - De la glosa salen los días y lo facturado («IPS FACTURA 3 DIAS $ 4.661.400»),
     lo que reconoce la entidad por día («POR VALOR DE $ 1.216.300») y la
     diferencia que glosa.
   - Las cifras tienen que cuadrar: 3 × ($ 1.553.800 − $ 1.216.300) = $ 1.012.500.
     Lo facturado por día tiene que estar dentro de la tarifa del Decreto 2423 de
     ese año.
   - El escrito cita el Acuerdo 03 de 2018 (la Unidad de Quemados va a la tarifa
     del Decreto 2423, más el 15 %) y la Resolución 159 de 2018. Trae la cuenta: el
     38625 son 26,64 salarios mínimos diarios, $ 1.554.800 el día en 2026 y
     $ 1.788.000 con el 15 %. El hospital facturó $ 1.553.800, sin el 15 %.
   - Dice que el SOAT es obligatorio sin acuerdo solo en tránsito, eventos
     catastróficos y atención inicial de urgencias, y que 3 días en cuidado
     intermedio no son esa atención. Pide el pago de todo (MG-25).
   - Dice que **se aporta copia del Acuerdo 03 de 2018**: va en la carpeta del GI.
   - El papel lleva «Tarifa aplicada: TARIFA INSTITUCIONAL DE LA UNIDAD DE
     QUEMADOS (ACUERDO No. 03 DE 2018…)» y, como normas, el acuerdo, la
     resolución y el Decreto 2423 con el 780.
   - Si falta un dato o las cifras no cuadran, escribe la IA, con la regla, como
     antes. Con «Aceptar parcial» tampoco lo arma.
2. **El vicio del contrato, sin contrato.** El motor le daba a la IA el vicio
   «MODIFICACIÓN UNILATERAL DEL CONTRATO» (arts. 1602 y 871) en toda glosa con
   «MAYOR VALOR COBRADO… TARIFA», y le exigía nombrar al menos un vicio. Ahora no
   se lo da si ningún contrato rige.
3. Dos cosas que encontró la prueba con el motor completo:
   - una red de limpieza (`_normalizar_codigo_dictamen`) cambia un número que no
     es CUPS por el código de la glosa. El escrito salía con «EL CÓDIGO TA0101 VALE
     26,64 SALARIOS». Ahora el escrito dice siempre «CÓDIGO SOAT 38625», y esa red
     no lo toca;
   - la casilla de tarifa del papel se vaciaba si decía «SOAT» (el arreglo de la
     mañana, pensado para la IA). Ya no se vacía cuando la escribe el motor.

**El portal de PROTEGER.** Yesid mandó las fotos de GENESIS
(`genesis.protegereps.com`, perfil IPS): «y le envie las fotos para que supiera de
como es la pagina de proteger».
- La glosa llega en «Cuentas Médicas → Notificación Glosa». La de la HUS574344 es la
  **NG-454-68001**, número de glosa **FD-1139-68001**, notificada el 06-11-2026, por
  $ 1.012.500.
- Se contesta con «Ver detalle» (el ojo) y «Gestionar». El formulario pide valor
  aceptado IPS, observaciones, CUV, un archivo .zip y un archivo .json, y tiene el
  botón GUARDAR.
- La ventana «¿Desea actualizar su correo de Notificación de Glosa?» muestra
  `glosasydevoluciones@hus.gov.co`: se le da Cancelar.
- La ficha del motor dice que a PROTEGER (ficha «CAJACOPI EPS S.A.S.», OT-13) se le
  contesta por **correo**, a direcciones de `cajacopieps.com`. El portal muestra
  otra cosa: queda en P-252.
- En el portal hay otras dos glosas pendientes de PROTEGER: la NG-456-68001
  (10-11, $ 1.273.700) y la NG-457-68001 (11-11, $ 98.600).
- La notificación del portal es del 06-11. El motor tiene el 07-11 (fecha de la
  hoja I/R) y dice que vence el 26-11.

**Los GI.** Yesid: «recuerda que los GI no son inventados toca pedirlos al
gestor». El robot «Carpeta del GI o del GR» ya pide el consecutivo como dato
obligatorio y no lo inventa.

**Comprobado:**
- `test_la_entidad_ya_paga_el_soat_pleno.py`: pasan sus 66 pruebas.
- La prueba en contra: se apagó cada pieza, una por una, y en cada caso fallan
  sus pruebas.
  - sin el filtro del vicio, 1;
  - sin el escrito del motor, 2;
  - sin la guarda de la casilla de tarifa, 1;
  - sin quitar el «X000D» de los saltos de Excel, 2;
  - con «CÓDIGO 38625» a secas, 2.
- Las 1.239 pruebas vecinas (tarifa, SOAT, texto fijo, prompt, pertinencia,
  ratificadas, cobro doble, multi-código) pasan.

**Lo que no se probó:** con la factura de verdad en el PC (Yesid la vuelve a
analizar después de fusionar), y el portal GENESIS al guardar.

#### PENDIENTE
- **P-252:** la ficha de PROTEGER dice CORREO (`cajacopieps.com`) y el portal
  GENESIS tiene «Gestionar Glosa». No se cambió la ficha: vive en
  `tools/suite_cartera_hus/config/entidades.json`, que tiene claves.
- **P-250** sigue: el motor no cuenta el XML de la factura (`ad0900…xml`) como «la
  factura electrónica». El aviso es un dato, no deja el escrito NO LISTO, pero dice
  «⛔ NO RADICAR TODAVÍA».
- El portal pide CUV y JSON. Con $ 0 aceptado no hay nota crédito: van los de la
  factura (el CUV está en `ResultadosDoker_HUS574344_…json`). Es lo que supone
  Claude, y lo confirma el portal al guardar.
- La red de los códigos (`_normalizar_codigo_dictamen`) cambia un código SOAT
  escrito por la IA («CÓDIGO 38625») por el de la glosa. Pasa en otras glosas,
  aunque esta ya no.
- La copia del Acuerdo 03 de 2018 para la carpeta: `ACUERDO No. 03 DE 2018 (4).pdf`,
  en `HUS RESOLUCIONES 2020` de la carpeta de resoluciones del HUS en `\\Prime`
  (solo lectura: se copia, no se mueve).

#### LO QUE SIGUE
- Yesid fusiona, corre `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo) y vuelve a analizar la HUS0000574344 con
  «⚡ Analizar todos».
- PDF consolidado, el GI que da el gestor, la carpeta («Carpeta del GI o del GR»)
  con la copia del acuerdo, «Gestionar» en GENESIS con $ 0, «Ya la radiqué» con la
  constancia del portal, y DGH (OT-10).
- Después, SURA (vence el 27-11).

#### CHANGELOG
- `app/services/soat_pleno_reconocido.py`:
  - `escrito_de_quemados()` y `NORMAS_DE_QUEMADOS`;
  - `_normalizado` quita el «X000D» que deja otra limpieza.
- `app/services/glosa_service.py`:
  - `_quemados_fijo` antes de la cadena de textos fijos y la rama que lo usa;
  - en el camino del texto fijo: DEFENDER_TOTAL, sin `_suavizar_tono`, y el
    servicio, el contrato, la tarifa y las normas del papel;
  - la casilla de tarifa no se vacía cuando la escribe el motor;
  - `_anio_de()`.
- `app/services/glosa_ia_prompts.py`: `VICIO_DEL_CONTRATO`; el vicio se quita si
  ningún contrato rige (`el_contrato_rige`), y la ficha se busca antes del bloque
  de vicios.
- `tests/test_services/test_la_entidad_ya_paga_el_soat_pleno.py`: las clases
  `TestElEscritoDeQuemados` y `TestElViciodelContratoSinContrato`. Cuatro pruebas
  que pasaban por la IA ahora usan la glosa sin las cifras del día.
- `docs/DECISIONES_DEL_AUDITOR.md`: lo del portal en OT-13 y P-252.
