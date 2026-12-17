### El freno del quality gate habla del texto final, y la medición separa frenos de avisos (10-12)

Yesid corrió en el PC, el 10-12-2026, `MEDIR_QUALITY_GATE.cmd --desde 2026-12-02 --hasta
2026-12-07`. Los números: 346 análisis, 142 NO LISTO (41,0 %), 104 de ellos por el gate,
73 llamadas a Claude por US$ 7,00. Al leer las citas que salieron frenadas aparecieron tres
cosas que no estaban bien. Las tres quedaron arregladas y probadas:

1. **El gate frenaba por lo que el motor ya había arreglado.** 23 de los 104 NO LISTO del
   gate nombraban un código, no una norma: «código 730102» y «CÓDIGO FMQ5413», casi todos de
   FAMISANAR y de LA PREVISORA SOAT. El escrito de la IA llamaba CUPS a un código que no
   está en el catálogo. El gate lo frenaba por eso, y *después* la red de los CUPS le quitaba
   esa palabra. El escrito salía NO LISTO por algo que ya no tenía, y la misma red le cambiaba
   el texto al recuadro rojo. Se reprodujo con la revisión de verdad del gate. Ahora el freno
   se vuelve a mirar al final del análisis, sobre el escrito que de verdad se entrega:
   - si el texto final ya no trae lo que el gate objetó, el freno se quita, y el auditor lo
     lee en «lo que corrigió el motor»;
   - lo que el motor no arregla sigue frenando, con el motivo al día;
   - pasa lo mismo con la nota de la sección cuando hay varios códigos;
   - y con «Refinar» y al recalificar lo LISTO viejo: si el escrito nuevo ya no trae la cita
     que el gate objetó, el freno sale. Antes se quedaba siempre, marcado «sin revisar».
   - Con «Corregir a mano» el recuadro sale siempre: lo fusionó otra sesión el mismo 10-12
     (HUS0000580254), porque el texto es de una persona. Las dos cosas encajan: el recuadro
     sale primero, y lo de este arreglo solo alcanza ahí la nota de una sección de varios
     códigos.
2. **El gate no recibía el texto de la glosa.** Frenaba como «cita falsa» el escrito que copia
   la glosa entre comillas. El resto del motor ya lo acepta desde la decisión P-66 de Yesid
   (09-12: «citarla tal cual no es inventar»). Ahora el gate también la recibe. Lo inventado
   entre comillas sigue frenando.
3. **La medición contaba los avisos como frenos.** Las tres primeras de su lista de «citas
   inválidas» nunca frenaron nada: eran avisos de norma derogada, y bajan el puntaje sin dejar
   el escrito NO LISTO. Son la Resolución 2275 de 2023 (12 veces), la 3047 de 2008 (11) y la
   4331 de 2012 (11). Además, los CUPS frenados no salían en ninguna lista, y una misma cita
   salía en dos grupos («código 734106» y «código 734106. Revísela antes de radicar»). Ahora
   la medición tiene tres listas aparte: frenos (normas), CUPS frenados y avisos. Cuenta
   cuántos NO LISTO lo fueron solo por un código que el motor ya había corregido, que son los
   que con el arreglo de hoy habrían salido sin el freno.

Visto de paso, sin tocarlo:

- **La red que quita «el código de la glosa como si fuera el del servicio» deja la frase coja
  si va precedida de «AL».** Por ejemplo, «EN LO RELATIVO AL CÓDIGO FA0101» queda «EN LO
  RELATIVO AL.». Solo salió con la respuesta de prueba; en el juego dorado no está. Se arregla
  cuando aparezca en un escrito real.
- **La fecha del RIPS de la HUS0000573099 (POSITIVA).** El RIPS de la carpeta de octubre de
  2026 del servidor de facturación electrónica dice «ingreso el 17/10/2024 (ambulatorio)». Si
  es un error del RIPS, el motor escogería el contrato y la tarifa de 2024. Se le preguntó a
  Yesid.

#### PENDIENTE

- Medir otra vez en el PC un día posterior al despliegue de este arreglo, con
  `MEDIR_QUALITY_GATE.cmd`. Debería bajar el NO LISTO puesto por el gate, y la lista ya dice
  qué frena y qué solo avisa.
- Las citas que sí frenaron (la 2284/2023 por atribución falsa, el artículo 105 de la Ley 1438
  y el 22 del Decreto 4747): mirar con la medición nueva cuáles frenan de verdad y en qué
  escritos. Que la norma esté bien o mal citada lo decide Yesid o la abogada (P-284).
- HUS0000573099: que Facturación confirme la fecha de ingreso del RIPS.

#### LO QUE SIGUE

- Con la medición nueva, decidir si alguna otra revisión del gate también la arregla una red
  del motor después. Hoy solo se vuelve a mirar la de las citas, que es la que mostraron los
  datos.

#### CHANGELOG

- `app/services/quality_gate_adapter.py`:
  - cada freno (`recuadro_no_aprobado`, `nota_de_seccion_no_aprobada`) lleva en
    `data-freno-del-gate` (base64) lo que no pasó y las citas graves de la revisión;
  - nuevo `frenos_sobre_el_texto_final`: vuelve a mirar las citas sobre el escrito final, y
    quita o vuelve a escribir el freno;
  - nuevo `AVISO_DEL_FRENO`.
- `app/services/quality_gate/post_validator.py`:
  - nuevos `es_cita_grave`, `citas_graves` y `razon_de_citas_graves` (una sola regla de «cita
    grave»);
  - `check_citas_verificadas` recibe `texto_glosa`, y `post_validar_dictamen` se lo pasa
    (P-66).
- `app/services/glosa_service.py`: paso (5) antes del NO LISTO, el freno del gate sobre el
  texto final.
- `app/services/escrito_cambiado.py` (`revisar`, el de «Corregir a mano», «Refinar» y la
  recalificación): el mismo paso con el escrito nuevo.
- `tools/medir_quality_gate.py`:
  - `citas_del_motivo` (solo las graves), `avisos_del_motivo` y `clave_de_la_cita`;
  - los CUPS en su lista;
  - `solo_por_codigos_ya_corregidos` y la cuenta nueva en pantalla, en el CSV y en el JSON.
- Pruebas:
  - `tests/test_services/test_el_freno_del_gate_habla_del_texto_final.py` (22 casos, entre
    ellos el análisis completo del código principal y de la sección de varios códigos, y
    «Refinar»; sin el paso (5) fallan 3, y sin el de `revisar`, 1);
  - `tests/test_tools/test_medir_quality_gate.py` (casos nuevos; el caso «media» cambia
    porque un aviso no es un freno).
- `docs/QUALITY_GATE_F6.md`: lo que mostró la medición del 10-12 y lo que se arregló.
