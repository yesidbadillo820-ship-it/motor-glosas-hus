### Tanda 2 de la batería masiva: quedó a medias, y lo que mostró (10-11)

**Qué pasó.** Yesid corrió la tanda 2 (M101 a M200) en el PC del motor y subió el
Excel `BATERIA_IA_masiva_b4_ddcbb500.xlsx`. La tanda paró en 36 de 100: el código
del motor cambió en plena corrida, de `ddcbb500` a `c0ac90ef`. A las 16:43 y a las
16:47 se habían fusionado el #1124 y el #1125, de otros chats, y la batería arrancó
a las 16:51. Lo revisó Claude solo, desde el chat (G-38).

#### Lo que salió bien

- **Ningún análisis llegó vacío.** Los tres que escribió Claude salieron. Era la
  falla más grande de la tanda 1 (7 de 100).
- **El aviso del servicio facturado en $ 0** salió en M101 y en M116.
- En cero: régimen equivocado, normas derogadas, casillas sin llenar, «vigente» a
  un contrato vencido, y escritos que no piden el levantamiento.

#### Lo que falló, y quedó arreglado

1. **La tabla pegada de Excel tomaba lo facturado (M136).** La fila traía
   «63.200,00» en VALOR FACTURADO y «9.100,00» en VALOR GLOSADO, y el motor
   contestó la glosa por $ 63.200. Estaba anotado desde el 28-10 (caso D11) y no
   se había arreglado. Ahora el motor lee el encabezado de la tabla y toma la
   columna de lo glosado. Con varios códigos, cada uno recibe el valor de su fila.
   Si el encabezado no dice cuál columna es, o a una fila le falta la cifra, todo
   sigue como antes: no se adivina.
2. **El aviso «LA GLOSA SUPERA EL VALOR FACTURADO» no salió (M128).** La glosa
   decía «EL VALOR UNITARIO FACTURADO NO CORRESPONDE AL MANUAL…», sin cifra, y
   aparte «Valor facturado: $ 254.500 - Valor objetado: $ 397.000». El motor creyó
   que lo facturado era el precio de una unidad y no comparó. Ahora, si la glosa
   trae un «valor facturado» a secas con su cifra, se compara. Los dos casos
   reales que originaron esa regla (la jeringa del 15-09 y la incubadora del
   14-10) siguen sin compararse, como debe ser.
3. **El freno de cantidades no vio una forma de cargarle la prueba a la entidad
   (M125).** El escrito decía «LA ENTIDAD NO HA PROPORCIONADO PRUEBAS QUE CONFIRMEN
   ESE DESVIACIÓN», y salió LISTO. Por MG-01 eso también es negar. El freno conocía
   cinco verbos; ahora conoce también proporcionar, acreditar, allegar, adjuntar,
   suministrar y anexar, y las palabras «desviación», «desfase» y «sobrecobro».
   Con ese escrito el motor ya pide el segundo intento y, si la IA insiste, queda
   NO LISTO.
4. **A la IA nadie le decía que el servicio se facturó en $ 0 (M101 y M116).** El
   aviso le salía al auditor, pero los dos escritos discutieron si el servicio
   estaba en el paquete, sin haber visto lo pactado, y no mencionaron el cero.
   Ahora la IA recibe el dato con las dos cifras. **Esto lo propuso Claude y falta
   que Yesid lo confirme (P-183).**
5. **Con varias causales, cada sección recibía como «valor total» el de la primera
   causal (M113 y M130; en la tanda 1, M070).** La glosa abre con «VALOR FACTURADO
   DEL SERVICIO: $ 106.300» y después trae cada causal con su valor. Esa primera
   cifra hacía que el motor no repartiera. Dos consecuencias:
   - las secciones decían «DENTRO DEL VALOR TOTAL OBJETADO DE $ 21.700», y ese era
     el valor de una sola causal;
   - el escrito quedaba NO LISTO por «el valor que dice el escrito no es el valor
     objetado», cuando las cifras estaban bien.

   Ahora una cifra que el texto rotula como FACTURADO no bloquea el reparto. Las
   35 glosas de varias causales de la batería ya se reparten.
6. **«Valor objetado: COP 1.660.900» se leía como $ 0 (M143).** No alcanzó a
   correr: salió al pasar los 500 casos por el lector de valores. Ya lo lee.

Después de los arreglos, el lector de valores lee bien los 500 casos de la batería.

#### Lo que se vio y no se tocó

- **Por qué se cortó la corrida.** La batería deja un archivo
  (`data\pruebas_ia\EN_CURSO_…txt`) que renueva cada minuto, y el autodespliegue
  lo respeta hasta 3 horas. Por el código, no debió bajar nada con la batería
  corriendo. No se pudo comprobar desde el chat: falta ver el registro del PC
  (`C:\motor-glosas\repo\data\autodeploy.log`).
- **Los tres escritos de Claude tardaron entre 194 y 266 segundos cada uno.**
- **Seis de los 36 quedaron NO LISTO:**
  - tres por afirmar el contrato o la tarifa sin la fecha del servicio (M122, M124
    y M132): es MG-12, y la batería no trae esa fecha;
  - uno por decir que el valor se ajusta a la tarifa sin mostrar la cuenta (M134);
  - M113 y M130, por la cifra del punto 5.
- **M113 también quedó NO LISTO por «afirma lo que dice un documento»**, con la
  frase «PONE A DISPOSICIÓN DE LA ENTIDAD LA HISTORIA CLÍNICA PARA SUSTENTAR LA
  INDICACIÓN». Es el freno de MG-02, que es estricto a propósito.
- **La fórmula aguada.** M125 escribió «DE SER NECESARIO, RECONOCERÁ EL VALOR
  CORRECTO», y en la tanda 1 M094 escribió «DE SER CORRECTO, RECONOCERÁ EL VALOR
  FACTURADO». No niegan, pero tampoco es la fórmula del 30-09. El motor frena la
  negación, no la falta de la fórmula.
- **El párrafo fijo de tarifas** dice «A LA FECHA DE PRESTACIÓN DEL SERVICIO
  FACTURADO, NO OBRABA ADICIÓN VIGENTE» cuando la glosa no trae la fecha del
  servicio (M128, M136; en la tanda 1, M030 y M100). Es la duda P-71.

#### Lo que está probado y lo que no

**Probado:** 90 pruebas nuevas, 9 de ellas con el motor completo y una IA de
mentira que contesta los escritos de verdad de la tanda. Se deshizo cada arreglo,
uno por uno (17 marchas atrás), y en todos los casos falla alguna prueba.

**No probado:** contra la IA de verdad. Lo dice la próxima corrida en el PC.

#### PENDIENTE

- Que Yesid mande el registro del autodespliegue, para saber por qué se cortó.
- Que Yesid confirme P-183 (el escrito dice que el servicio se facturó en $ 0) y
  P-179 (el cobro doble que nombra la otra factura).
- Volver a correr la tanda 2 completa, con este código ya en el PC y sin fusionar
  nada de otros chats mientras corre.
- Decidir lo que salió de la calificación a mano (abajo): la regla para las glosas
  SA, y si el motor pide el segundo intento cuando falta la fórmula del 30-09.

#### La calificación a mano de la tanda 1: los 90 escritos

Claude leyó los 90 escritos de la tanda 1, uno por uno, contra las decisiones del
registro (MG-01 a MG-20) y lo que cada caso debía decir. No es la calificación de
Yesid: es una primera lectura para saber qué arreglar primero. El Excel se le
entregó en el chat (`CALIFICACION_A_MANO_TANDA_1_BATERIA_IA_10112026.xlsx`), con
la cita textual de cada defecto. Un programa comprobó que las 190 citas están en
su escrito.

| Veredicto | Escritos | Qué quiere decir |
|---|---|---|
| BIEN | 13 | Se puede radicar como está |
| ACEPTABLE | 17 | Se puede radicar; solo defectos leves |
| FLOJO | 33 | Hay que corregirlo antes de radicar |
| MALO | 27 | No se debe radicar así |

- **Se pueden radicar como están 30 de 90.**
- **De los 27 MALOS, el motor dejó NO LISTO 6. Los otros 21 salieron como listos.**
  Ese es el riesgo. Siete de esos 21 son los cobros dobles negados, que con el
  arreglo de hoy ya quedan frenados.
- **El texto fijo del motor casi nunca falla** (13 de 15 entre BIEN y ACEPTABLE). Lo
  que falla es lo que redacta la IA: de los 72 escritos de Groq, 57 son FLOJO o
  MALO.
- Por grupo, los peores: cobro doble y cantidades (8 MALOS de 11), tarifas (6 de
  10) y las glosas SA (3 de 3).

**Qué arreglar primero** (lo que sigue pendiente, en orden):
1. **Las glosas SA** (M036, M040 y M051). El escrito habla de tarifa SOAT y de un
   servicio, y no pide la medición del indicador ni la cláusula. Dos dicen que el
   acuerdo no existe. El motor no tiene una regla para esa familia.
2. **Tarifas: el «CUPS alternativo» que la glosa no trae** (M057, M063 y M072; M124
   en la tanda 2). A la IA siempre se le da una regla con el ejemplo «la EPS
   pretende aplicar una tarifa distinta del CUPS 39143», aunque la glosa no nombre
   otro CUPS (`glosa_ia_prompts.py`, regla 3 del BLOQUE 1). Es la causa más
   probable; no se comprobó quitándola.
3. **Tarifas: la cuenta al revés** (M071 y M043). El motor recomienda aceptar una
   parte y el escrito defiende todo: dice que la tarifa «es superior» a lo
   facturado, y es menor. M071 salió LISTO.
4. **Soportes: «no es requerido» o «documentación adicional»** sobre un documento
   que sí se exige (M010, M016, M047 y M070). El freno de MG-04 no conoce esas
   formas.
5. **«CÓDIGO DE OTRO SISTEMA»** puesto al número de una autorización, de una ley o
   de una resolución (9 escritos). La frase la sugiere el revisor de citas del
   motor: cuando el escrito llama «CUPS» a un número que no tiene forma de CUPS,
   le dice a la IA que escriba «código de otro sistema» (`citation_verifier.py`,
   `_verificar_cups`). Falta ver por qué ese número llegó como CUPS.
6. **El texto fijo pide «el pago de los $ … objetados»** cuando la glosa objeta más
   de lo facturado (M024).
7. **La plantilla de «tarifa institucional HUS»** (alta complejidad, art. 87 del
   Decreto 2423) usada para un laboratorio o una consulta (M005; M128 en la tanda
   2).
8. **Normas con algo que no dicen** (25 escritos): la Res. 2284 «exige», «rechaza»
   o «prohíbe»; el art. 22 del Decreto 4747; el art. 57 de la Ley 1438. El revisor
   de citas solo mira lo que va entre comillas.
9. **Residuos** (35 escritos): el paréntesis «(RESOLUCIÓN 2718 DE 2024 SI EL
   SERVICIO ES DE 2025)», «ENTIDAD PAGADORA AFILIADO», la entidad sin nombrar (11)
   y erratas.

#### LO QUE SIGUE

- Con el registro del autodespliegue, arreglar el corte de la batería.
- Arreglar lo de la calificación a mano, en el orden de arriba. El 1 necesita que
  Yesid diga qué se le pide a la entidad en una glosa SA.
- Decidir con Yesid si el motor debe pedir el segundo intento cuando el escrito no
  trae la fórmula del 30-09, aunque no niegue nada.

#### CHANGELOG

- `app/utils/tabla_pegada.py` (nuevo): `filas_de_la_tabla_pegada`, que lee la
  columna de lo glosado y la de lo facturado por el encabezado.
- `app/services/glosa_service.py`:
  - `_extraer_valor`: la tabla con encabezado va antes que todo; «COP» entre el
    rótulo y la cifra.
  - `_el_facturado_es_de_una_sola_unidad`: no, si hay un «valor facturado» a
    secas con su cifra (`_RE_FACTURADO_A_SECAS_CON_SU_CIFRA`).
  - `_LE_CARGA_LA_PRUEBA_A_QUIEN_GLOSA`: los verbos salen de `_VERBOS_DE_PROBAR`;
    «DEBE ACREDITAR», «DEBE ALLEGAR LAS PRUEBAS».
  - `_RE_EL_COBRO_DOBLE_O_LA_CANTIDAD`: «desviación», «desfase», «sobrecobro» y
    «sobrefacturación».
  - `dato_del_servicio_facturado_en_cero` (nuevo), que se agrega al system prompt
    en una defensa sin «Valor aceptado».
- `app/services/multi_codigo.py`:
  - `_valores_de_la_tabla_pegada` (nuevo), que usa `valores_por_codigo`;
  - `_RE_LO_FACTURADO_ROTULADO`: lo rotulado como facturado no cuenta como «una
    cifra antes del primer código».
- Pruebas:
  - `tests/test_services/test_lo_que_mostro_la_tanda_2_masiva.py` (90, nuevo);
  - `tests/test_services/escritos_de_la_tanda_2.py` (nuevo): cuatro escritos de
    verdad, copiados del Excel.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-183. (Primero se llamó P-182; otro chat tomó
  ese número el mismo día, en el #1126, y se cambió antes de abrir el PR.)
- `docs/BATERIA_PRUEBA_IA_MASIVA.md`: la tanda 2.
