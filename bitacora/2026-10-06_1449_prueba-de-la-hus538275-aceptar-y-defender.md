### La prueba de la HUS0000538275: aceptar y defender el mismo concepto (06-10)

Yesid probó en el PC el concepto **AU0601 de $804.000** de la factura
HUS0000538275 (Dispensario Médico: drenaje de silicona X 19 FR), de tres
maneras. Mandó las pantallas.

| Corrida | Qué pidió | Qué salió |
|---|---|---|
| GL-4958 | Defender | «Validado», con dos datos inventados por la IA y una cita mal atribuida que puso el motor |
| GL-4959 | Aceptar $80.000 | «Validado», sin la defensa de los $724.000 restantes |
| GL-4960 | Aceptar los $804.000 | «NO LISTO», por un motivo que no aplica |

Se encontraron cuatro defectos del motor (no de la IA), y quedaron arreglados.

**1. La aceptación nombraba otro servicio.**
- Decía «CORRESPONDIENTE AL SERVICIO FACTURADO **CONSULTA DE (CUPS FMQ943)**».
  Lo glosado era «DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230».
- La descripción salía de los soportes: una «CONSULTA DE CONTROL…» de la
  historia clínica. Además, el corte de palabras partía «CONTROL» en «CON».
- **Ahora** sale del renglón de la glosa, que es lo que la entidad objetó. Los
  soportes no se leen para esto, y el corte es por palabra entera.
- Y **«CUPS» solo si el código está en el catálogo**; si no, «CÓDIGO». FMQ943
  es un código institucional de material quirúrgico. El escrito de defensa ya
  seguía esa regla, porque la entidad cruza los CUPS contra su sistema.
- Ahora dice: «…CORRESPONDIENTE AL SERVICIO FACTURADO DRENAJE DE SILICONA X 19
  FR SIN CONECTOR-REF: 2230 (CÓDIGO FMQ943)».

**2. La aceptación total salía «NO LISTO PARA RADICAR».**
- El motivo era «Responde a otra cosa: no contesta lo que la entidad objeta».
- Con el campo «Valor aceptado» lleno, la IA redacta igual una defensa, y los
  frenos revisan esa defensa. Después el motor la cambia por el texto de
  aceptación del área, pero el veredicto se quedaba con lo medido en la
  defensa.
- Una aceptación no discute la objeción: es la decisión del 28-09, que ya regía
  para los botones «Aceptar 100 %» y «Aceptar parcial».
- **Ahora** el veredicto se saca del papel que se entrega:
  - las citas se revisan sobre ese papel (el revisor no llama a la IA);
  - se quitan los recuadros que hablaban de la defensa: riesgo de
    ratificación, confianza, piloto automático y sus avisos.
- Con el arreglo de hoy (#894), esto pesaba más: un «NO LISTO» falso
  escondía «Marcar respondida».

**3. La aceptación parcial salía «VALIDADO» sin la defensa de lo no aceptado.**
- El «VALIDADO» y las dos citas por revisar (Ley 100 y Res. 2284) eran de la
  defensa que se botó.
- El papel dice que los $724.000 no aceptados «SE SUSTENTA[N] EN LA
  ARGUMENTACIÓN TÉCNICA Y JURÍDICA QUE SE ANEXA», y esa argumentación no va:
  el motor la descarta. Radicado así, la entidad ratifica esos $724.000 sin
  discutirlos.
- **Ahora** sale «NO LISTO», con el motivo verdadero: «Dice que la parte no
  aceptada ($724.000) se sustenta en una argumentación que se anexa, y esa
  argumentación no va en el escrito».
- Es provisional: cómo se arma la parcial con su defensa lo decide Yesid (ver
  PENDIENTE).

**4. La defensa le atribuía al Código Civil una cita de la Ley 100.**
- Salió: «EL RÉGIMEN TARIFARIO Y CONTRACTUAL APLICABLE (PACTA SUNT SERVANDA —
  ART. 1602 C.C. Y ART. 871 C.CO.) DISPONE QUE «LAS ENTIDADES PROMOTORAS DE
  SALUD SON LAS ENTIDADES RESPONSABLES DE LA AFILIACIÓN…»».
- Esa frase la armó el motor, no la IA. Una de sus redes cambia «el art. 177 de
  la Ley 100» por el principio contractual, pero dejaba detrás la cita textual
  del art. 177, que es la definición de EPS. Así, la cita quedaba atribuida al
  Código Civil, y en un caso del Dispensario (Fuerzas Militares), un régimen
  que no funciona con EPS.
- **Ahora**, cuando la oración trae la cita textual, la red quita la oración
  entera. Sin cita textual hace lo de siempre.
- No es una red nueva: es la misma, que dejó de fabricar el defecto.

**Comprobado:**
- con el texto real de la glosa y las pruebas nuevas
  (`tests/test_api/test_la_prueba_de_la_hus538275.py`): con el código de antes
  fallan 14 de 16;
- las 2 que pasan con el de antes son las que deben pasar siempre: que la
  defensa no cambie, y la red sin cita textual;
- el paso completo de guardar y responder, corrido con una base de prueba.

#### PENDIENTE

- **Decisión de Yesid: la aceptación parcial con su defensa.** Hoy los dos
  caminos para aceptar parcialmente prometen una argumentación que no va en el
  papel:
  - el campo «Valor aceptado» dice «…QUE SE ANEXA» (desde hoy sale «NO LISTO»);
  - el botón «◐ Aceptar parcial» dice «…CONFORME AL ARGUMENTO JURÍDICO
    DESARROLLADO EN LA RESPUESTA PRINCIPAL», y ese botón no llama a la IA.

  La propuesta: decirle a la IA cuánto se aceptó, para que defienda solo el
  resto, y pegar esa defensa debajo de la aceptación. Para eso la escribió el
  área («se anexa»). Necesita una corrida real en el PC para probarla (cuesta
  una llamada a la IA por concepto).
- **Dos datos que inventó la IA en la defensa (GL-4958), y el control los dio
  por buenos.** Arreglarlos exige cambiar lo que se le dice a la IA, y eso solo
  se comprueba con una corrida real:
  - «19 FR» lo leyó como «DIECINUEVE FRANJAS». FR es el calibre French del
    drenaje, no una cantidad;
  - presentó el código FMQ943 como «MAMOPLASTIA DE REDUCCIÓN BILATERAL», y
    dijo que ese código «aglutina el drenaje». FMQ943 es el drenaje mismo, un
    material quirúrgico.

  La propuesta es darle a la IA ese dato: un código FMQ es material
  quirúrgico, y «Fr» es un calibre.
- **Grabar los papeles reales en el juego dorado,** en el PC:
  `python tools/grabar_caso_real.py "ruta\del\papel.pdf"` con el PDF de la
  GL-4958, que es la defensa. El grabador hoy solo reconoce defensas («ESE HUS
  NO ACEPTA»), no aceptaciones.

#### LO QUE SIGUE

- Con la decisión de Yesid, armar la aceptación parcial con su defensa.
- Los dos datos de la IA, con una corrida real para comprobar.

#### CHANGELOG

- `app/utils/parsers_glosa.py`, `_detectar_servicio_desde_texto`:
  - primero el renglón del concepto;
  - la descripción solo del texto de la glosa;
  - el corte por palabra entera;
  - `_etiqueta_del_codigo` (nueva), con «CUPS» o «CÓDIGO» según
    `_cups_esta_en_catalogo`.
- `app/api/routers/analizar.py`: `_veredicto_de_la_aceptacion` (nueva). Se
  llama cuando el escrito es de aceptación:
  - revisa las citas del papel;
  - recalcula el bloqueo con `_bloqueos_para_radicar`;
  - quita los recuadros de la defensa;
  - en la parcial bloquea con el motivo.
- `app/services/glosa_service.py`, `_neutralizar_art_177_relleno`: si la
  oración trae la cita textual, se va entera.
- `tests/test_api/test_la_prueba_de_la_hus538275.py` (nueva): 16 pruebas, que
  incluyen el paso completo de guardar y responder con una base en memoria.
