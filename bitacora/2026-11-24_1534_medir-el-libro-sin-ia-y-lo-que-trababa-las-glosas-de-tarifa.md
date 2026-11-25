### Medir el libro completo sin la IA, y lo que trababa las glosas de tarifa (24-11) (Claude Code)

**El reclamo.** Después de un día entero con una sola glosa de tarifa (PROTEGER,
HUS0000574344), Yesid: «Si para contestar una glosa nos estamos demorando todo este
tiempo, ¿qué va a pasar cuando tengamos que procesar 1.000 glosas de diferentes
entidades…? Necesito resultados, no más explicaciones ni respuestas complacientes».
Y después: «dale de aca hasta las 5:30… para mañana no quiero trabas ni peros». Y:
«haz un solo PR unificando todo».

**Lo que estaba mal, dicho sin maquillaje:**
- la IA no sirve para las glosas de tarifa: con reglas explícitas inventó un código,
  un contrato y no hizo la cuenta. Además tarda 10 minutos en 3 renglones;
- el motor le daba instrucciones falsas: el vicio del contrato obligatorio, el «par
  académico», la Ley 23 mal citada, y «detecta vicios por ti mismo»;
- las reglas de limpieza dañaban texto bueno: cambiaban un código SOAT por el de la
  glosa;
- faltaban datos: la tarifa de quemados y el canal de PROTEGER;
- el ciclo de prueba es lento: PR, batería, fusionar, desplegar, analizar, bajar el
  PDF, subirlo al chat;
- Claude dio por buenas cosas sin medirlas contra glosas reales en cantidad.

**Lo que se hizo (va en el mismo PR que el papel limpio):**
1. **`tools/medir_el_libro_sin_ia.py` (nueva).**
   - Copia la base del motor y toma las glosas del libro (por facturas, por el día
     en que se cargaron o por entidad).
   - Junta los renglones como «⚡ Analizar todos» (MG-24) y pasa cada grupo por el
     camino de «Analizar glosa» con la IA apagada.
   - Dice, grupo por grupo, si el motor lo contesta solo, si necesita la IA, o si
     queda NO LISTO y por qué.
   - Deja un Excel con el mapa:
     - RESUMEN;
     - NECESITAN LA IA, por causal y entidad, que es la lista de respuestas armadas
       con datos por construir;
     - NO LISTO DEL MOTOR, por motivo;
     - POR ENTIDAD y GRUPOS.
   - Con una base de mentira armada como la del PC, PROTEGER sale contestada por el
     motor (los 3 renglones en un grupo) y la VDRL de SURA va a la IA. Tardó 5
     segundos.
2. **El XML de la factura es la factura electrónica (P-250).** Lo aplicó Claude,
   con el «no quiero trabas».
   - El escrito, el panel de «Analizar», la bandeja y el bloque del prompt ya no
     dicen «Falta la factura electrónica… ⛔ NO RADICAR TODAVÍA» si el XML de la
     DIAN (`ad0900…xml`) está en el expediente.
   - Salía en cada glosa de tarifa (TA, FA, DE). Una sola regla:
     `catalogo_glosas.LO_CUMPLE_TAMBIEN`.
3. **Un código SOAT es un código real.** La red de los códigos ya no lo cambia por
   el de la glosa.
4. **La IA no inventa vicios.** Sin el bloque de vicios que detecta el motor, el
   prompt le dice «NO nombres vicios», y ya no «intenta detectar vicios por ti
   mismo».

5. **La objeción citada de la entidad no es del hospital.** «LA ENTIDAD OBJETA:
   TARIFA CONTRATADA CON…» ya no se toma como si el hospital afirmara el contrato
   (N05 a N07 de la batería). El detector partía la oración en los dos puntos.

**Lo que no se hizo, a propósito:** extender el escrito armado con datos (el de
quemados) a toda glosa de tarifa sin contrato. En la atención inicial de urgencias
el SOAT sí es obligatorio sin contrato:
- Decreto 887 de 2001, art. 1;
- Acuerdo 03 de 2018, art. 3;
- Resolución 054 de 2026, art. 2, parágrafo primero.
Muchas glosas de entidades sin contrato son de urgencias. Se hace con la medición
del libro, separando urgencias de estancias y cirugías, y lo de plata lo decide
Yesid.

**Comprobado:**
- `test_medir_el_libro_sin_ia.py` (13 pruebas):
  - corre la herramienta de punta a punta;
  - compara el texto del grupo con la función de verdad de la pantalla
    (`_textoDelGrupo`, con Node).
- `test_el_xml_es_la_factura_electronica.py` (8 pruebas).
- Las 1.859 pruebas que tocan los soportes pasan.
- La batería de 58 casos sin IA (`medir_bateria_sin_ia.py`), en 20 segundos:
  - 6 LISTO y 44 LISTO con un dato que falta (en su mayoría el soporte, porque
    corre sin expediente);
  - 7 NO LISTO y 1 error a propósito (fechas al revés). Con el arreglo 5, 4 NO
    LISTO, todos legítimos:
    - dos sin entidad;
    - dos en que la entidad cita un artículo que no existe (el 450 de la Ley
      1438) y el escrito no lo dice.
  - De los 7 NO LISTO:
    - dos no tienen entidad, y está bien que frenen;
    - tres (N05, N06, N07) los causa la IA de mentira, que repite la objeción
      «tarifa contratada con FAMISANAR…». El control lo toma como si el hospital
      afirmara el contrato.

**En el PC no arrancó (24-11, 16:26).** Yesid fusionó el PR #1275, corrió el
autodespliegue («deploy aplicado», a1686eb) y la medición se cayó antes de medir
nada: «ConnectionRefusedError: medir_bateria: la red está apagada a propósito»,
dentro de `socket.socketpair()` al crear el bucle de asyncio.
- La causa: en Windows, ese par une dos sockets del mismo proceso por 127.0.0.1,
  y `apagar_la_red` (de `tools/medir_bateria_sin_ia.py`) cortaba también esa
  conexión, que no sale a ninguna red.
- En Linux el par es nativo y no se conecta. Por eso la prueba de punta a punta
  en la nube no lo vio: la lógica estaba probada, el encaje con el PC no
  (mandamiento 12).
- La misma falla tenía la batería de 58 casos en Windows.
- El arreglo: mientras se arma el par, y solo para 127.0.0.1, la conexión pasa.
  Cualquier otra, incluida una IA local en 127.0.0.1, sigue cortada y queda
  anotada.
- `test_la_red_apagada_deja_arrancar_el_bucle_en_windows.py` (4 pruebas) usa en
  Linux el par de Windows (`socket._fallback_socketpair`). Con el código de antes,
  la primera falla con el mismo error del PC.

#### PENDIENTE
- La medición del libro real: la corre Yesid en el PC (abajo) y sube el Excel. De
  ahí sale el orden de trabajo de mañana.
- El escrito armado con datos para toda glosa de tarifa sin contrato con tarifa
  propia del HUS (como el de quemados): se construye si la medición dice que pesa.

#### LO QUE SIGUE
- En el PC, después de fusionar y del autodespliegue (sesión normal, sin
  administrador):
  `venv\Scripts\python.exe tools\medir_el_libro_sin_ia.py --cargadas-el 2026-11-17`.
  Si no sale nada, con las facturas: `--facturas HUS0000574344 HUS0000574652 …`.
- Con el Excel: atacar primero las categorías de NECESITAN LA IA con más renglones
  y los motivos de NO LISTO DEL MOTOR.
- PROTEGER: PDF limpio, GI del gestor, GENESIS con $ 0.

#### CHANGELOG
- `tools/medir_el_libro_sin_ia.py` (nueva) y `tests/test_tools/test_medir_el_libro_sin_ia.py`.
- `app/services/catalogo_glosas.py`: `LO_CUMPLE_TAMBIEN`, `cumple_el_pedido()`,
  `la_causal_tiene_su_soporte()`.
- `app/services/glosa_service.py`:
  - `_falta_el_soporte_de_la_causal` usa la regla nueva;
  - `_numero_es_codigo_verificable` reconoce el SOAT.
- `app/api/routers/analizar.py` (`_evidencia_de_los_soportes`),
  `app/services/bandeja_glosas.py` (`soportes_de`) y
  `app/services/anexos_soportes.py`: la regla nueva.
- `app/services/glosa_ia_prompts.py`: «NO nombres vicios» sin el bloque.
- `tests/test_services/test_el_xml_es_la_factura_electronica.py` (nueva).
- `app/services/contrato_sin_fecha.py`: `_ANTES_DE_LO_QUE_SE_DICE` en `_oraciones`;
  `tests/test_services/test_la_objecion_citada_no_es_del_hospital.py` (nueva).
- `docs/DECISIONES_DEL_AUDITOR.md`: P-250 aplicada por Claude.
