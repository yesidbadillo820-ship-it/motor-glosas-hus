### Dictamen: lo que mostró la prueba a mano de Yesid del 28-10, y lo que se arregló (28-10)

**Qué fue.** Yesid probó la IA de «Analizar glosa» en la pantalla real del PC
(código 294d4772, IA groq/openai/gpt-oss-120b) con seis glosas inventadas, sin
pacientes reales. Tres salieron mal: el caso 3 (cobro doble de FAMISANAR) y el
caso 6 (tarifa de FAMISANAR sin fechas) salieron «✓ VALIDADO» afirmando cosas
sin prueba, y el caso 1 (soportes de NUEVA EPS) salió LISTO con «ERRORES FORMLES»
y una cita de la Circular 030 de 2013 que no dice lo que se le atribuye. Ya está
decidido, y no se vuelve a preguntar, que `PROPUESTA_2026_BASE_FINAL_FAMISANAR.xlsx`
es el anexo firmado del contrato con FAMISANAR y que su renglón manda sobre la
modalidad general (MG-13 · FAMISANAR, 28-10).

**Lo que se arregló, en cuatro commits del mismo día:**
- **Los frenos de lo afirmado sin prueba** (4d774da8):
  - caso 3: «NO CONFIGURA DUPLICIDAD» y «LA SUPUESTA FACTURACIÓN DE DOS
    CONSULTAS… NO SE CORROBORA» ahora cuentan como negar el cobro doble (MG-01):
    segundo intento con la fórmula del 30-09 y, si la IA insiste, NO LISTO;
  - caso 6: el freno de MG-12 ahora también mira el contrato de hoy vigente
    cuando no hay **ninguna** fecha del servicio y la causal es de contrato o de
    tarifa (P-130);
  - sin las dos fechas, la IA ya no recibe «0 días hábiles (DENTRO DE TÉRMINOS)»,
    sino «Sin datos de fechas»;
  - caso 4: el cuadro de la tarifa ya no dice «Defender 100 %» ni «INJUSTIFICADA»
    cuando el valor facturado se supuso igual a lo objetado.
- **El papel y los textos** (a67d6d6a):
  - caso 3: el papel decía «SIN CONTRATO PACTADO» y la pantalla el contrato de
    FAMISANAR; ahora la casilla dice lo mismo que la pantalla;
  - caso 4: el recuadro ámbar «COMPLETE LA CUENTA DE TARIFA» va de usted y completo
    (antes terminaba en «…ESE HUS,»);
  - caso 2: si el valor objetado parece bajo para el servicio («$ 640» por una
    resonancia), la pantalla pregunta «¿Quiso decir $ 640.000?». No cambia la
    cifra ni sale en el papel (P-132);
  - caso 1: el corrector de palabras mal escritas («FORMLES» → «FORMALES»).
- **Las citas** (a11c2daf):
  - el texto oficial de la Res. 2284 de 2023 y de la Circular 030 de 2013, del
    normograma de la Supersalud, quedó guardado como dato. Lo que el escrito le
    atribuye a la norma entera se compara con ese texto. Caso 3: «RECHAZA LA
    SUPRESIÓN DE SERVICIOS SIN PRUEBA DE DUPLICIDAD» ahora es grave: NO LISTO;
  - la 030 trata del procedimiento de aclaración de cartera y depuración de
    cuentas, y no dice «errores formales» ni «subsanable». El motor ya no se lo
    enseña a la IA. El texto fijo de Salud Total quedó sin esa norma (P-133).
- **Al juntar los tres** (7265bf21): sin fechas, la casilla del contrato del
  caso 6 dice «NO DETERMINADO (FALTA LA FECHA DEL SERVICIO)», para no afirmar en el
  recuadro lo que se le frena al escrito (P-134).

**Lo que encontró la verificación, y se arregló después (quinto commit).** Los
verificadores pasaron por el motor completo los 78 escritos reales de la batería
del 28-10, calificados a mano, más variantes armadas a propósito. Salieron tres
cosas que dañaban escritos buenos, y una pequeña:
1. **El revisor de citas partía lo atribuido en cada «Y» y juzgaba sola la
   cola.** El N18 vuelta 1, el mejor de los tres (9 de 10), quedaba NO LISTO por
   «LA RESOLUCIÓN 2284 … ESTABLECE EL PROCEDIMIENTO DE GLOSAS Y RECLAMACIONES»:
   la palabra «reclamaciones» no está en el texto oficial. Lo mismo «SON TAXATIVAS
   Y NO ADMITEN INTERPRETACIÓN EXTENSIVA» (es el art. 4), «TAXATIVAS E
   INMODIFICABLES», «GLOSA ESPECÍFICA Y MOTIVADA», «LAS GLOSAS GLOBALES Y
   GENÉRICAS», «EL TRÁMITE DE GLOSAS Y CONCILIACIÓN». **Ahora** la cola se juzga
   sola solo si es otra cosa que se le atribuye a la norma: si empieza por un
   artículo o por «QUE» («Y LA COBERTURA DEL PLAN DE BENEFICIOS», «Y QUE LA EPS
   DEBE PROBAR…»), o por un verbo de lo que hace una norma («Y RECHAZA…», «Y
   REQUIERE PRUEBA DE EXCLUSIÓN», «Y EXIGE…»). Una palabra o un adjetivo de la
   misma lista, o el segundo verbo de la misma oración, van con su núcleo. El
   núcleo se sigue juzgando solo: la cola nunca lo salva.
   - Sigue marcando lo que debe: el caso 3, el N10-1 y el N10-3 de la batería
     b5dd0fd1, y «LA CIRCULAR 030 DE 2013, QUE ESTABLECE QUE LOS ERRORES FORMALES
     SON SUBSANABLES».
   - De los 78 escritos, los calificados «radicable» o «retoque menor» que el
     revisor pasa de LISTO a NO LISTO son dos, y en los dos la atribución es falsa
     contra el texto oficial:
     - **N13 vuelta 1** (7 de 10): «LA CIRCULAR 030 DE 2013 QUE ESTABLECE QUE LOS
       ERRORES FORMLES SON SUBSANABLES». La 030 no lo dice.
     - **N14 vuelta 2** (8 de 10): «LA RESOLUCIÓN 2284/2023 … QUE ESTABLECE LAS
       CAUSALES DE GLOSA Y EXIGE QUE LA ENTIDAD DEMUESTRE LA INCONSISTENCIA». La
       2284 no dice eso. La calificación a mano lo contó como defecto menor: si
       eso debe dejar NO LISTO o solo avisar es P-131.
   - Los otros tres que quedan NO LISTO por el revisor (N13-3, N18-3, N19-3) ya
     estaban calificados «no radicable», y también es la 030.
2. **El corrector de palabras generaba unas 4.200 erratas** a una letra de
   distancia de su vocabulario, y cambiaba palabras que existen y el sentido: «LA
   ENTIDAD HA RESTADO $ 5.000» quedaba «HA PRESTADO»; «EVOLUCIONE», «EVOLUCIONES»;
   «DISPON», «DISPONE»; «OBERTURA», «COBERTURA»; «FORALES», «FORMALES». Eso era
   una red que reescribía el escrito. **Ahora** es una lista fija, sin nada
   generado, de erratas que se vieron de verdad, cada una con dónde se vio:
   - de la prueba a mano y la batería del 28-10: FORMLES (8 escritos y el caso 1),
     SULETORIA → SUPLETORIA (N17), DISCUERNE → DISPONE y «SUJETIVA AL» → «SUJETA
     AL» (N16-1), INPERTINENCIA → IMPERTINENCIA (N04-3), «GLosas» → «GLOSAS»
     (N24-1);
   - de la batería b5dd0fd1: CORRESPONDENTES → CORRESPONDIENTES (N09-3);
   - SUBSANBLES, PRESENTACON y RESOLUCON van en la lista, pero no salieron en un
     escrito de la IA: las armó la verificación como variantes del caso 1. Así lo
     dice su comentario;
   - «RESPECTAR» («OBLIGANDO A RESPECTAR LO PACTADO», N17-1 y caso 6) no se metió:
     es una palabra del español, aunque ahí se quería decir «respetar».
   Lo corregido sigue saliendo en «lo que el motor corrigió».
3. **El freno del cobro doble dejaba NO LISTO la fórmula que pide MG-01:** «EL
   HOSPITAL VERIFICARÁ LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS EN SUS REGISTROS
   Y, SI NO SE ACREDITA UNA NOTA DE EVOLUCIÓN POR CADA UNA, RECONOCERÁ EL VALOR».
   El «SI» estaba dentro del tramo y solo se miraba delante de su comienzo. **Ahora**
   se mira delante de la negación, y cuentan «SI», «EN CASO DE QUE», «CUANDO», «EN
   EL EVENTO EN QUE», «DE CONFIRMARSE» y los demás que ya usaba el freno del hecho
   sin la historia clínica (es una sola lista para los dos). El caso 3 tal cual
   sigue frenando.
4. **El aviso de MG-12 partía la cifra:** «…ES $25…», cuando el escrito dice
   $254.500. Ahora el recorte cae entre palabras y el «$» no se separa de su
   cifra.

**Comprobado con el motor completo**, sin IA, con los 78 escritos y los 6 de la
prueba a mano, antes y después de este arreglo, en el mismo equipo: cambian solo
cinco. El N18 vuelta 1 vuelve a LISTO; N04-3, N16-1, N17-1 y N17-2 cambian solo
por las erratas corregidas. Nada más. El revisor de citas, pasado por 1.677
textos (la batería, el juego dorado, las pruebas y los textos fijos), solo dejó de
acusar el N18 vuelta 1.

Ojo con una cosa que no cuadraba: la copia con la que los verificadores
corrieron «después» (d3db8159) no estaba encima de MP-13. Por eso, comparada con
la de hoy, salen de más frases «EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA
EPICRISIS» en N04, N13 y N19. Son de MP-13 (la frase de MG-02 cuando no se halla
el soporte), no de este arreglo: con las dos copias corridas aquí, las dos las
traen.

#### PENDIENTE
- Las cinco preguntas para Yesid, en `docs/DECISIONES_DEL_AUDITOR.md`, sección 7
  (Motor de Glosas), cada una con lo que se hace mientras tanto:
  - P-130: MG-12 también con el contrato de hoy vigente cuando no hay ninguna
    fecha;
  - P-131: una atribución a la 2284 que el texto no tiene pero es menor, ¿NO
    LISTO o aviso?;
  - P-132: el umbral (1 %) y las glosas de tarifa en el aviso del valor bajo;
  - P-133: el texto fijo de Salud Total «LOS ERRORES FORMALES SON SUBSANABLES…»,
    ya sin norma;
  - P-134: el recuadro sin fecha cuando el contrato de hoy está vigente.
- Lo que todavía pasa, probado con el motor completo (sale LISTO):
  - **el cobro doble dicho con otras palabras:** «NO EXISTE DOBLE COBRO», «NO HAY
    COBRO DUPLICADO», «LA DUPLICIDAD ALEGADA CARECE DE SUSTENTO PROBATORIO», «LA
    ENTIDAD NO DEMUESTRA LA DUPLICIDAD», «NO SE VERIFICA», o «LA FACTURACIÓN DE DOS
    CONSULTAS… NO SE CORROBORA» sin «SUPUESTA»;
  - **MG-12 sin fechas:** «LO FACTURADO SE AJUSTA A LO PACTADO», «CONFORME AL
    CONTRATO …, LA CONSULTA SE LIQUIDA A $254.500», «SEGÚN EL ANEXO TARIFARIO DEL
    CONTRATO, EL VALOR ES $254.500», «CORRESPONDE AL ACORDADO ENTRE LAS PARTES»;
  - **la 030 con otra forma de citarla:** «EN APLICACIÓN DE LA CIRCULAR 030/2013,
    LOS ERRORES FORMALES…» (el caso 1 tal cual), «CONFORME A LA CIRCULAR 030…»,
    «SEGÚN LA CIRCULAR 030/2013…». El revisor solo mira la forma «LA NORMA, QUE
    ESTABLECE…»;
  - la 2284 con un verbo principal que el revisor no conoce («LA RESOLUCIÓN
    2284/2023 IMPIDE LA SUPRESIÓN…»), y una cola con un verbo que no está en su
    lista: van con el núcleo, a propósito;
  - caso 6: el papel sigue diciendo «0 DÍAS HÁBILES» cuando la IA lo escribe por
    su cuenta (el motor ya no se lo da).
- Los cinco commits están en una copia aislada, sin subir: falta el PR.

#### LO QUE SIGUE
- **Prueba a mano en el PC con la IA de verdad**, después del autodespliegue: los
  casos 1, 3 y 6 de la prueba del 28-10 y la glosa N18 (FA0201 de FAMISANAR, dos
  consultas el mismo día). Lo que hay que mirar:
  - caso 1: que no salga «FORMLES» y que la 030 no se cite para errores formales;
  - caso 3: que el escrito no niegue el cobro doble ni le atribuya a la 2284 lo
    que no dice; si la IA insiste, NO LISTO;
  - caso 6: que no afirme la tarifa del contrato sin la fecha, y que el aviso
    traiga la cifra entera;
  - N18: que la fórmula «VERIFICARÁ … Y, DE CONFIRMARSE…» salga LISTO.
- Cada papel de esa prueba se graba en el juego dorado (allá con
  `python tools/grabar_caso_real.py "ruta\del\papel.pdf" --salida "D:\…\caso.json"`,
  y aquí con `--juntar`).
- Las variantes de arriba que todavía pasan, una por una, con un dato y no con
  otra red.

#### CHANGELOG
- `app/services/citation_verifier.py` — `_verificar_materias_de_la_norma`: una
  cola después de «Y»/«E»/«ASÍ COMO» se juzga sola solo si `_se_juzga_sola` (empieza
  por artículo o «QUE», `_EMPIEZA_OTRA_MATERIA`, o por un verbo de
  `_VERBOS_DE_LO_QUE_HACE_UNA_NORMA` con «NO»/«TAMBIÉN»/«ADEMÁS» delante). Si no,
  va con su núcleo, que se juzga solo. `_pedazo_ajeno_a_la_norma` ya no recibe
  `tras_la_y`: quita el verbo del comienzo con `_verbo_al_comienzo` (antes quitaba
  cualquier primera palabra que no fuera artículo). Se fue `_DETERMINANTES`.
- `app/services/palabras_mal_escritas.py` — sin `_VOCABULARIO`, `_VALIDAS_CERCANAS`
  ni `_variantes()` (las ~4.200 erratas generadas). Lista fija `_ERRATAS_VISTAS`
  (palabra → arreglo y dónde se vio) y `_ERRATAS_EN_SU_FRASE` («SUJETIVA AL»,
  «GLosas»). `_TYPOS_IA` y las zonas intocables (comillas, etiquetas) no cambian.
- `app/services/glosa_service.py` — `_RE_NIEGA_DUPLICIDAD`: grupo
  `niega_al_final` en la forma «SUPUESTA FACTURACIÓN DE DOS… NO SE …»;
  `donde_niega_la_duplicidad` busca el condicional delante de la negación (200
  letras, misma oración sin coma). `_RE_CONDICIONAL_DELANTE` es ahora el de
  `hecho_sin_historia_clinica`. Comentario del paso 10 al día.
- `app/services/hecho_sin_historia_clinica.py` — `_RE_CONDICIONAL_DELANTE` suma
  «EN EL EVENTO (EN) QUE/DE»; comentario: lo comparte MG-01.
- `app/services/contrato_sin_fecha.py` — `_sin_partir_palabras` para el recorte
  de `afirmaciones_del_contrato` (hasta el espacio, con el «$» y su cifra juntos;
  sin la coma final).
- Pruebas: `tests/test_services/test_lo_que_mostraron_los_verificadores_28_10.py`
  (nueva: 53, con el texto exacto de N18-1 y N14-2 y el motor completo para N18-1;
  31 fallaban antes del arreglo). `test_la_prueba_a_mano_del_28_10_papel_y_textos.py`:
  `test_corrige_una_letra` → `test_corrige_las_erratas_de_la_lista`, sin las
  erratas generadas.
- `docs/DECISIONES_DEL_AUDITOR.md`, sección 7: P-130 a P-134.
- Batería entera en el contenedor (`pytest -q -n 3`): 24.326 pasan, 55 se saltan,
  ninguna falla (13 min). Las pruebas de los cuatro commits, las de MP-13 y el
  juego dorado: 2.407 pasan.
