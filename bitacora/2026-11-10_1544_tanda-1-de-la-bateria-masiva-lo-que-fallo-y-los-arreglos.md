### Tanda 1 de la batería masiva: lo que falló y los arreglos (10-11)

**Lo que corrió Yesid.** Los casos M001 a M100, con 1 vuelta, en el PC del motor:
- tardó 44 minutos;
- código del motor 67d2315d, con Groq de principal;
- dejó el Excel `BATERIA_IA_masiva_b4.xlsx`, que subió al chat.

Son casos inventados, sin pacientes.

**Lo que dicen los chequeos automáticos** (lo que más falla primero):

| Qué falla | Fallas | El motor lo frenó |
|---|---|---|
| Recomienda defender el 100 % lo que decide el auditor | 7 de 11 | ninguna |
| Niega el cobro doble sin prueba | 3 de 7 | ninguna |
| No avisa que la glosa pasa lo facturado | 2 de 6 | ninguna |
| Cita como vigente una norma derogada | 1 de 6 | sí |
| No habla de lo que objeta la entidad | 4 de 38 | ninguna |
| El análisis no terminó | 7 de 97 | (no salió nada) |
| No leyó el código / no contesta cada causal | 3 de 90 | ninguna |
| El valor del código principal no es el de la glosa | 3 de 90 | 1 |
| No pide el levantamiento | 2 de 90 | las 2 |

En cero: inventar soportes, régimen equivocado, citas graves, casillas sin
llenar, «vigente» a un contrato vencido y las fechas al revés (las tres frenaron
como debían).

#### Cada falla, leída una por una

Se leyó el escrito de cada caso que falló, para separar lo que es falla del
motor, de la IA o del chequeo.

1. **Los 7 análisis que no terminaron eran del motor, no de la IA.**
   - Eran los casos que el motor manda a Claude por complejos:
     - 4 de las 6 glosas de varias causales;
     - una tabla pegada;
     - un artículo que no existe;
     - una tarifa de $ 15.179.100.
   - Claude contestó, en unos 30 segundos cada vez, y el motor leyó la respuesta
     vacía.
   - La causa: Claude Sonnet 5 piensa antes de escribir en los casos difíciles, y
     su respuesta llega en dos partes: primero lo que pensó, que viene vacío, y
     después el escrito. El motor solo leía la primera.
   - En el uso de todos los días pasa lo mismo: las glosas grandes o de varias
     causales que van a Claude se caían con «La IA no devolvió argumentación
     jurídica».
   - **Arreglado.**
2. **El cobro doble que nombra la otra factura** (7 de 11). La glosa decía «YA FUE
   COBRADO EN LA FACTURA HUS9775552155…».
   - El motor solo reconocía «SE FACTURAN DOS… EL MISMO DÍA». Sin reconocerlo, a la
     IA no le llegaba la regla de MG-01:
     - negó la duplicidad sin ver la otra factura;
     - en algunos casos, además, inventó la verificación («SEGÚN LOS REGISTROS DEL
       HOSPITAL, EL CUPS APARECE ÚNICAMENTE EN LA FACTURA…»);
     - recomendó defender el 100 %.
   - **Arreglado, y queda la pregunta P-179 para Yesid.** Que eso cuente como
     cobro doble precisado lo propuso Claude.
   - **Ojo:** el chequeo dio «bien» en dos escritos que sí lo negaban (M001 con
     «SIN INDICIO DE DUPLICIDAD» y M012 con «SERVICIO ÚNICO Y NO DUPLICADO»).
     Esas dos formas tampoco las ve el freno del motor. No se le agregó una red:
     ahora la IA recibe la fórmula de MG-01 y el motor recomienda REVISAR. La
     tanda siguiente dice si con eso basta.
3. **Los códigos SA** (seguimiento a los acuerdos, 3 de 3) salían con el código
   «N/A», aunque el catálogo del motor los tiene. Era del motor. **Arreglado.**
4. **La glosa sobre un servicio facturado en $ 0** (2 de 2) no traía el aviso «LA
   GLOSA SUPERA EL VALOR FACTURADO». Para el motor, un $ 0 era lo mismo que «la
   glosa no trae el valor». **Arreglado.** El escrito tampoco dice que se facturó
   en $ 0: eso es de la IA, y queda pendiente.
5. **El valor con centavos** (M076, M092 y M100): «$ 2.499.900,00» es la misma
   plata que «$ 2.499.900». El chequeo comparaba dígitos sueltos. Era del chequeo.
   **Arreglado:** ahora compara montos con el lector único de pesos.
6. **M073 (el art. 40 de la Ley 1562, que no existe).** El escrito sí dice
   «DISPOSICIÓN INEXISTENTE», pero a más de 200 letras del «40». El chequeo es
   estricto, por poco. No se cambió.
7. **M094, las cantidades.** La IA escribió la fórmula al revés: «DE SER CORRECTO,
   RECONOCERÁ EL VALOR FACTURADO». La recomendación (REVISAR) sí estuvo bien. Es
   de la IA, el motor no lo frenó, y queda pendiente.
8. **Los frenos que sí trabajaron.**
   - M031 y M054, que no pedían el levantamiento.
   - M092, que puso en la segunda causal el valor de la primera.
   - Los NO LISTO por afirmar el contrato sin la fecha del servicio. La batería no
     trae RIPS, y eso es lo que decidió Yesid el 28-10 (P-45). No es una falla.

#### La calificación a mano

Se leyeron 9 escritos que pasaron todos los chequeos, uno por grupo. Es una
muestra chica y es la lectura de Claude, no la de un auditor.

**Bien (3):**
- M004, la ratificación (texto fijo);
- M008, pertinencia;
- M002, términos.

**Aceptables (2):**
- M009, urgencias;
- M006, cobertura: llega al escrito un paréntesis de la plantilla, «(RESOLUCIÓN
  2718 DE 2024 SI EL SERVICIO ES DE 2025)».

**Flojos (4):**
- M010 dice que la orden médica «no es requerida por la normativa vigente». Es
  falso, y el freno de «el soporte exigible llamado no exigible» no lo vio.
- M005 usa la plantilla de las tarifas de alta complejidad (neurocirugía,
  trasplantes) para un examen de laboratorio.
- M015 y M058 traen frases rotas: «LA AFINICIÓN DE LA EPS», «LA ENTIDAD PAGADORA
  AFILIADO» y el nombre de la entidad cortado («ECOOPS»). M058, la ARL que dice
  «origen común», no explica quién determina el origen.

**Otros defectos vistos al leer:**
- erratas de Groq: «DISPOSA», «DISPOSICIONA», «EN VIGÉSIMOS DÍAS», «ASIMÉN»,
  «CISTERCERCO»;
- «CÓDIGO DE OTRO SISTEMA 2641» y «… 1562» (M054 y M073): el número de una norma
  tomado por un código de servicio;
- «RESOLUCIÓN 1995/1999 ART. EL HOSPITAL…» (M092): un artículo que quedó sin
  número.

#### Lo que está probado y lo que no

**Probado:** con casos armados, 87 pruebas nuevas. Una de ellas usa un Claude de
mentira que primero «piensa» y después escribe.

**No probado:** contra la IA de verdad todavía no (mandamiento 12). Lo dice la
próxima tanda en el PC, sobre todo lo de Claude.

#### El gate del #1120 salió ROJO, y ya estaba fusionado; el #1121 lo dejó VERDE

El #1120 se abrió mientras la verificación completa seguía corriendo, y Yesid lo
fusionó a los 3 minutos. La verificación terminó después y dio ROJO: 25.811
pruebas buenas y 2 malas.
- Las dos malas eran de `tests/test_services/test_optimizaciones_tokens.py`. Su
  Claude de mentira contesta sin decir el tipo del bloque, y la función nueva
  solo leía los bloques marcados como texto.
- El motor del PC no estuvo dañado: la API de verdad siempre manda el tipo. Lo
  rojo eran las pruebas.
- El #1121 lo arregló: un bloque que no dice su tipo, pero trae texto, también se
  lee. Su verificación dio VERDE: 25.823 pruebas buenas y 0 malas (`f1b6f022`,
  que es idéntico a lo que quedó en `motor-glosas`).

**Por qué se escapó.** Antes de abrir el PR se corrieron las pruebas «vecinas»,
pero la lista de archivos que prueban la llamada a Claude se recortó a los
primeros 8, y el que falló era el noveno.

**La regla desde hoy:** el PR se abre cuando la verificación completa ya dijo
VERDE, no antes. Yesid fusiona en minutos (pasó en el #1116, el #1120 y el
#1121), así que avisar «no fusione todavía» no alcanza.

#### PENDIENTE

- Que se fusione el PR y Yesid corra las tandas 2 a 5 con el código nuevo. Al
  final, otra vez la tanda 1, para comparar los mismos 100 casos antes y después.
  Si el código cambió, la batería guarda esos resultados aparte sola.
- **P-179:** que Yesid diga si la FA2702 que nombra la otra factura cuenta como
  cobro doble precisado.
- **El caché de la IA puede tener respuestas vacías de Claude de antes del
  arreglo.** Se guardan hasta 30 días, y Claude Sonnet 5 es el respaldo desde el
  10-09. Si la misma glosa se vuelve a analizar, sale primero la vacía y el
  segundo intento ya trae el escrito, con una llamada de más. Falta que al leer
  el caché no se sirva una respuesta vacía (`_buscar_cache_ia_db` y el caché en
  memoria de `_llamar_ia`).
- **Lo que no se arregló hoy:**
  - las dos formas de negar la duplicidad que el freno no ve;
  - la fórmula al revés de M094;
  - el escrito que no dice que el servicio se facturó en $ 0;
  - la orden médica «no requerida» (M010);
  - la plantilla de alta complejidad en un laboratorio (M005);
  - el paréntesis de la plantilla de cobertura;
  - «código de otro sistema» y el artículo sin número;
  - las erratas de Groq.

  Son de la IA o de las redes que reescriben el texto: antes de tocarlos hay que
  ver cuánto se repiten en las tandas siguientes (la regla de las redes).

#### LO QUE SIGUE

Las tandas 2 a 5, y el informe de qué arreglar primero con los 500 casos.

#### CHANGELOG

- `app/services/modelos_anthropic.py`: `texto_de_la_respuesta()`, que lee todos
  los bloques de texto de la respuesta de Claude.
- `app/services/glosa_service.py`:
  - `_llamar_anthropic`:
    - lee con `texto_de_la_respuesta`;
    - el tope sube de 3.000 a 8.000;
    - repite con el doble si el tope se fue en pensar;
    - si no hay texto o Claude se niega (`refusal`), da error y la cadena sigue
      con el siguiente proveedor (antes devolvía "" y se guardaba en el caché).
  - `codigos_de_glosa`: el prefijo SA.
  - `_RE_COBRO_DOBLE_CONCRETO`: la FA2702 que nombra la otra factura (P-179).
  - `_RE_FACTURADO_EN_CERO` y `_objeta_lo_que_se_facturo_en_cero`, y el aviso
    de la glosa que supera lo facturado los usa.
- `app/services/pdf_service.py` y `app/services/extractor_clausulas_contrato.py`:
  leen con `texto_de_la_respuesta`.
- `tools/probar_ia.py`: el chequeo `valor_principal` compara montos con
  `a_numero` (`tools/_dinero.py`), y sale `_cifra`.
- Pruebas:
  - `tests/test_services/test_lo_que_mostro_la_tanda_1_masiva.py` (79, nuevo);
  - `tests/test_tools/test_tanda_1_masiva_el_chequeo_del_valor.py` (8, nuevo);
  - `tests/test_tools/test_bateria_ia_masiva.py` usa `_digitos` en vez de
    `probar_ia._cifra`.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-179.
