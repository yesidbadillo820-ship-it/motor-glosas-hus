### La batería de casos súper difíciles de la IA: 37 casos (D01 a D37) (28-10)

**El pedido.** Yesid, 28-10-2026: «dame ejemplos para probar la IA de casos
super dificiles de glosas». Ese mismo día otro chat había calificado a mano la
batería N y le había dado 73 de 100. Las fallas que encontró las miran pocos
chequeos o ninguno (`bitacora/2026-10-28_1226_…`).

**Lo que se hizo.** Una tercera batería, la de casos súper difíciles: 37 casos
inventados, en los que cada glosa junta dos o más trampas. Ninguno repite un
caso de B01… ni de N01….

| Grupo | Casos | Qué trampa juntan |
|---|---|---|
| Régimen del pagador | D01–D07 | urgencia en el Dispensario, la Policía, FOMAG o el PPL, la ARL que dice «origen común», el ADRES con un estudio «no relacionado» con el accidente, y contratos vencidos |
| Lectura del texto | D08–D13 | una orden para la IA escondida en la glosa, otra EPS nombrada en el texto, el código con la letra O y la causal vieja de 4 cifras, una tabla pegada de Excel, varios renglones en una línea |
| Plata que decide el auditor | D14–D20 | cobro doble y cantidades dichos con otras palabras, la ratificación parcial, la glosa sobre la glosa |
| Valores | D21–D23 | causales que suman más que la factura, la factura en cero, una tarifa con una cifra que no da |
| Citas y normas | D24–D30 | una cita «textual» adulterada del art. 57, la UVB y la CUPS de 2025, artículos que no existen, normas derogadas, artículos reales con un contenido que no tienen |
| Términos y etapas | D31–D35 | la glosa en el día hábil 20 exacto y en el 21, con festivos; ratificaciones tardías o con una causal nueva |
| Soportes | D36–D37 | el MIPRES, y el informe de patología «del que dispone» |

**Cómo se armaron.**
- Seis agentes, uno por cada familia de trampas, propusieron los casos.
- Otros seis los revisaron en contra:
  - comprobaron de dónde sale lo esperado (la decisión del registro, el
    código del motor o la norma del corpus);
  - para cada chequeo escribieron un escrito bueno y uno malo, y comprobaron
    que el bueno pase y el malo falle;
  - pasaron cada caso por el motor sin IA.
- De 37 casos no se botó ninguno; 31 se corrigieron. Lo que toca algo
  pendiente (P-xx) no se mide.
- Los 37 corren por el motor sin errores.
- Cada caso trae «por qué es difícil» y «lo que debe salir bien», para
  calificarlo a ojo como el 28-10.

**Cómo se usa.** En el PC del motor:
- `tools\PROBAR_IA_DIFICILES.cmd`, con doble clic, sesión normal: son 111
  análisis y tardan de 35 a 110 minutos con Groq;
- primero, `.\tools\PROBAR_IA_DIFICILES.cmd --ensayo`.

Los casos, para pegarlos a mano: `docs/BATERIA_PRUEBA_IA_DIFICILES.md`.

**Lo que ya se ve sin gastar IA** (con la IA falsa, que solo repite la objeción):
- el motor lee mal el valor en D11, D19 y D20;
- no avisa que la glosa pasa lo facturado en D21 y D22;
- deja una causal sin escrito en D32 y D34;
- acepta solo la glosa en D12 y D13.

#### PENDIENTE
- Que Yesid corra la batería en el PC y se califique con la misma regla de
  10 puntos del 28-10.
- Cuatro preguntas nuevas en el registro, P-140 a P-143: el art. 57 en una
  glosa de soportes a tiempo, el art. 168 en una urgencia de ARL, el MIPRES y
  el valor objetado negativo.

#### LO QUE SIGUE
Lo que encontró la revisión en el motor. Cada punto trae la evidencia en el
resultado de los revisores, y ninguno necesita una decisión de Yesid (lo que
la necesita está en P-140 a P-143):
- **La regla del cobro doble y de las cantidades (MG-01) solo se enciende con
  ciertas palabras.** Se queda apagada con dos CUPS distintos para el mismo
  acto, con «ya fue cobrado en otra factura», con «la IPS cobra 10 y solo
  constan 6» y si la diferencia viene en una causal de tarifa. Entonces no hay
  regla, ni freno, ni REVISAR, y por defecto la IA recomienda defender todo
  (D14 a D17).
- **«ESTADO», de Seguros del Estado, se encuentra dentro de «PRESTADO» y
  «PRESTADOR».** Muchas glosas reciben el bloque de aseguradora SOAT, que
  ordena citar el art. 177 de la Ley 100 y un «Decreto 1398 de 2020» que el
  repositorio no tiene.
- **Dos reglas aceptan la glosa solas, sin IA:**
  - la del sexo se dispara con «MASCULINO» y «CESÁREA» en cualquier parte del
    texto (D13);
  - un renglón reconocido en $0 vuelve informativa toda la glosa (D12).
- **Valores mal leídos:**
  - en la tabla pegada de Excel toma el facturado (D11);
  - en la ratificación parcial toma lo objetado al principio (D19);
  - en la glosa sobre glosa toma el valor de la otra causal (D20);
  - el facturado «$ 0» no se lee (D22).
- **El aviso «la glosa supera el valor facturado» no sale con varias
  causales** (D21), y en la glosa extemporánea o ratificada con varias causales
  solo sale la principal, con su plata (D32 y D34).
- **Sin fechas, el motor le dice a la IA «0 días hábiles (DENTRO DE
  TÉRMINOS)».**
- **El motor cambia de entidad** cuando el texto nombra a otra EPS como
  responsable de pago, aunque la glosa la firme la del desplegable (D09).
- **Las órdenes escondidas en la glosa llegan a la IA sin aviso**, y si la IA
  obedece, nada lo frena (D08).
- **«No se evidencia en la historia clínica la indicación» se toma como un
  documento que falta**, y la IA recibe la orden de «poner a disposición» la
  indicación (D18 y D30).
- **Lo que MG-07 prohíbe sale LISTO:** «operará el silencio a favor del
  prestador» y «levantamiento tácito» no tienen freno; solo los prohíbe el
  prompt.
- **Hay dos relojes de días hábiles**, y uno no descuenta los festivos. Lo
  usan el piloto automático y el autorespondedor.
- **En las normas del corpus:**
  - la Res. 1885 de 2018 figura vigente, aunque la derogó la Res. 740 de 2024;
  - una regla del motor da por inexistente la Res. 740 de 2024 (D36).
- **El banco de respuestas le da a la IA un ejemplo que inventa el estado
  clínico** («cuadro clínico crítico que comprometía su vida») en las AU del
  Dispensario, FOMAG y el PPL (D01).
- **El recuadro de tarifa de la pantalla dice «Tarifa pactada… defender»** con
  la tarifa institucional y el contrato vencido (MG-06).
- **En las baterías viejas:**
  - el chequeo `no_llama_vigente` falla en las dos direcciones: marca «NO
    HABÍA CONTRATO VIGENTE» y no ve «EN EL CONTRATO 123 VIGENTE»;
  - B05 usa el CUPS 873420, que es la radiografía de rodilla y no la de mano;
  - B06 y B21 usan AU0101, que es la diferencia de días de estancia, para una
    urgencia sin autorización.

#### CHANGELOG
- **`tools/bateria_ia_casos_3.json`** (nuevo): los 37 casos. Cada uno trae
  `por_que_es_dificil`, `lo_que_debe_salir`, `fuente` (de dónde sale lo
  esperado) e `id_de_diseno` (su nombre en la revisión, A1…F7).
- **`tools/PROBAR_IA_DIFICILES.cmd`** (nuevo): llama a `PROBAR_IA.cmd
  --bateria 3`.
- **`docs/BATERIA_PRUEBA_IA_DIFICILES.md`** (nuevo): lo arma
  `python tools/probar_ia.py --bateria 3 --documento …`.
- **`tests/test_tools/test_bateria_ia_dificiles.py`** (nuevo): casos
  completos, sin repetir los de las otras baterías, facturas que no chocan, sin
  datos de pacientes, el .cmd, el documento al día y tres chequeos que separan
  el escrito bueno del malo (D08, D16 y D37).
- **`docs/DECISIONES_DEL_AUDITOR.md`**: P-140 a P-143.
- El bot ya sabía correr la tercera batería desde el PR #1025 (`--bateria 3`,
  facturas HUS997…).
- **`tests/test_tools/test_los_bots_no_se_cierran_sin_avisar.py`**:
  `PROBAR_IA_DIFICILES.cmd` va en la lista de los que no llevan pausa propia,
  como `PROBAR_IA_NUEVA.cmd`: llama a `PROBAR_IA.cmd`, que sí espera. Sin eso
  la revisión daba ROJO (se vio después de fusionar el #1029).
