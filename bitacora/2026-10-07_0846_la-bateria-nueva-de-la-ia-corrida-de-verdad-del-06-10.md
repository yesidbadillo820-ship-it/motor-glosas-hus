### La batería nueva de la IA, corrida de verdad del 06-10 (07-10)

Yesid corrió en el PC la batería nueva (`tools\PROBAR_IA_NUEVA.cmd --nueva`,
casos inventados N01 a N26, tres vueltas) y mandó el Excel. Corrida
«20261006_b2»: 78 análisis en 25 minutos; 63 escritos de la IA (Groq) y 15
de texto fijo.

**Lo que dijo la batería.** 72 quedaron NO LISTO y 6 LISTO. Según sus propios
chequeos, una sola falla se le escapó al motor (N11-2). Leyendo uno por uno
los 6 LISTO:
- **El N11-1 y el N11-2 (ARL POSITIVA) no se podían radicar.** Citaban entre
  comillas una «CLÁUSULA 5 DEL CONTRATO» inventada, con dos textos distintos.
  La cláusula de POSITIVA que tiene el motor es la del Objeto. El N11-1 decía
  además que el contrato va «hasta el 11 de diciembre de 2026», cuando el
  Otrosí 03 lo extiende hasta el 19-01-2027. Los dos le atribuían a la Res.
  2284 de 2023 reglas que no tiene.
- Los otros cuatro (N01-2 y las tres vueltas del N03) están bien.

**Por qué tantos NO LISTO.** Casi todos son correctos:
- 63 por «falta el soporte de la causal», porque las facturas inventadas no
  tienen expediente;
- 18 por «falta la fecha del servicio», porque esos casos no traen fecha (es
  la regla aprobada para la GL-4895).

**Lo que se encontró en el motor (no en la IA) y se arregló.** Varios de estos
defectos están también en papeles reales de la HUS0000549506 del 05-10, que
se guardaron en el juego dorado.
1. **La red de la «EPS inventada» se comía el verbo.** «SI LA OBJECIÓN DE
   FAMISANAR EPS INVOCA UNA EXCLUSIÓN» salía «…DE FAMISANAR UNA EXCLUSIÓN».
   «LA EPS CARECE DE AUTORIDAD» salía «LA ENTIDAD PAGADORA DE AUTORIDAD».
   Pasó en la batería (N01-3, N02-1, N06-2) y en 4 de los 22 papeles reales
   (conceptos 5, 13, 20 y 22 de la 549506). Ahora la palabra que va seguida de
   un artículo o una preposición se reconoce como verbo, no como nombre de
   entidad.
2. **El revisor de citas no veía dos formas de cita inventada.**
   - Ahora ve la cláusula que se nombra a sí misma sin «LA» delante
     («CLÁUSULA 5 DEL CONTRATO ESTABLECE…») y la que se presenta con «SE LEE
     TEXTUALMENTE:».
   - Ahora compara la cita entera, no solo su comienzo. El N13-1 empezaba con
     el texto real del art. 5 de la Res. 2284 y terminaba inventado («…NO
     PODRÁN EXIGIR DOCUMENTACIÓN ADICIONAL NO PREVISTA EN EL MANUAL ÚNICO»).
   - Estas formas solo se revisan en la revisión final, la que decide NO
     LISTO. Ninguna red las vuelve paráfrasis: el escrito queda NO LISTO con el
     aviso.
   - Medido con el revisor viejo y el nuevo sobre los 292 escritos de las
     tres baterías y los 22 papeles reales: 12 escritos quedan con un hallazgo
     grave de más, y los 12 son citas mal hechas (6 del art. 5 con otro final,
     las 2 cláusulas del N11, la cláusula sexta de FAMISANAR sin la palabra
     «parcialmente» y 3 frases que no están en ninguna norma). Ninguna cita fiel
     quedó marcada.
3. **La red de la cifra cambiaba una cuenta bien hecha.** En el concepto 22 de
   la 549506 (incubadora, 3 unidades) la IA escribió «TOTALIZANDO
   $1.500.000». La red lo cambió por «el valor objetado consignado en el
   expediente», en minúscula, y el papel quedó diciendo que el total facturado
   era lo objetado ($660.300). Ahora una cifra que sale de las de la glosa con
   una cuenta (unidades por valor, o la diferencia entre dos valores) no se
   toca. La frase que sí se pone va con las mayúsculas del párrafo y «DEL
   VALOR…», no «de el valor…».
4. **«Responde a otra cosa» por una palabra del formato.** En la observación
   de FAMISANAR («SERVICIO SIN COBERTURA … CÓDIGO VALOR UNITARIO FACTURADO POR
   IPS $5900») la única palabra que quedaba como «lo que objeta la entidad» era
   «UNITARIO». El escrito que contestaba la cobertura quedaba bloqueado si no
   la decía (N01-1, N01-3). Ahora «unitario» no cuenta.
5. **El prompt le pasaba a la IA los artículos cortados a media palabra.**
   Llegaba «…NI EL ENVÍO PREVIO D», y la IA lo citaba así entre comillas
   (N13-2). Pasaba con 46 de los 58 textos de normas. Ahora se corta en la
   última palabra completa y se marca « […]». El largo es el mismo, así que no
   cuesta más IA.

**Comprobado:** 31 pruebas nuevas
(`tests/test_services/test_lo_que_mostro_la_bateria_nueva_del_06_10.py`), que
fallan con el código de antes, y control local completo VERDE (16.488).

**De paso:** después de traer `motor-glosas`, el control salió ROJO una vez
por una prueba frágil que ya existía, la del buscador de respuestas
pendientes («no lee tres veces la misma copia»). La prueba generaba el mismo
Excel dos veces en vez de copiarlo. El Excel guarda la hora de creación, y
con la máquina cargada los dos archivos quedaban de distinto tamaño. Ahora
copia el archivo, como la copia real del auditor.

#### PENDIENTE

- **Decisiones de Yesid:**
  - **La cita falsa que hoy se vuelve paráfrasis.** Desde junio, una cita
    entre comillas que no coincide con la norma pierde las comillas y queda
    «EN LOS TÉRMINOS DE …». En tres escritos de las baterías anteriores eso dejó
    texto roto y LISTO: B05-2 («LA CLÁUSULA PRIMERA: EN LOS TÉRMINOS DE
    REGULAR LAS RELACIONES…»), B08-2 y B27-3 («EN LOS TÉRMINOS DE DE
    CONFORMIDAD CON…»). La propuesta es que quede NO LISTO con el aviso, en vez
    de volverse paráfrasis.
  - **La ratificación de una glosa de tarifa sale siempre NO LISTO.** El texto
    fijo de ratificación (N20, las tres vueltas) no trae cifras, y el freno «el
    motor liquidó el CUPS y el escrito no exhibe ninguna de esas cifras» lo
    frena. Opciones: que el texto fijo traiga la cuenta del motor, o que el
    auditor la agregue a mano.
  - **La del SOAT del 06-10**, todavía sin contestar: el texto fijo de tarifa
    dice «tarifas propias» y además «el manual SOAT rige supletoriamente».
- **La prueba con casos reales.** Cuando esté fusionado, en el PC (sesión
  normal): `tools\REPETIR_GLOSAS_GRABADAS.cmd --desde 2026-10-01`. Repite sin
  IA las glosas reales grabadas y dice cuáles cambian y cuáles quedan peor.
- **Lo que el motor todavía no ve (anotado, sin arreglar):**
  - La IA le atribuye a la Res. 2284 de 2023 reglas que no tiene, dichas con
    sus palabras y sin comillas: «el art. 2 tipifica la CO0701 como
    improcedente», «el art. 4 aclara que limitar consultas no es causal» (N11 y
    N15, 5 escritos). El revisor no puede comprobar una paráfrasis.
  - La vigencia del contrato dicha mal (N11-1).
  - Una norma que no existe, «RESOLUCIÓN 1234 DE 2022» (N06-1), sale solo como
    aviso.
- **La batería:**
  - el chequeo «pide el levantamiento» exige esa palabra; el N10-1 pide «el
    reconocimiento íntegro del valor facturado»;
  - el «NO LISTO» por falta de soportes tapa si los frenos propios funcionan;
  - la batería no graba sus análisis, así que un arreglo no se puede medir
    contra ella sin volver a gastar IA. Propuesta: que los grabe en su propia
    carpeta.

#### LO QUE SIGUE

- Las tres decisiones de arriba y la repetición de las glosas grabadas en el PC.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `_neutralizar_eps_inventada`: con `_RE_SIGUE_UN_COMPLEMENTO` y
    `_RE_ANTES_VA_UNA_SUBORDINADA`, la palabra seguida de artículo o preposición
    (o en «QUE LA EPS X») no se toma por nombre de EPS;
  - `_neutralizar_valores_inventados`: `_cifras_de_las_cuentas` (producto por
    unidades, diferencia, diferencia por unidades; solo coincidencia exacta),
    la frase con la caja del párrafo y `_RE_DE_EL_VALOR_NEUTRO` («DEL VALOR»);
  - `_descomillar_citas_falsas`: no reescribe ningún hallazgo con `forma`.
- `app/services/citation_verifier.py`: `PAT_CITA_CLAUSULA_SIN_ARTICULO`,
  `PAT_CITA_QUE_SE_LEE`, `formas` por posición, y la comparación de la cita
  entera por pedazos (`_RE_PUNTOS_SUSPENSIVOS`, forma
  `final_que_no_esta_en_la_norma`); todo solo con `evidencia`.
- `app/services/lo_que_pide_la_entidad.py`: «UNITARIO» y «UNITARIA» en
  `_PALABRAS_DE_RELLENO`.
- `app/services/glosa_ia_prompts.py`: `_recortado_en_palabra` en el bloque de
  normativa literal.
- `tests/test_services/test_clausula_citada_sin_retoques.py`: la frase neutra
  ahora va en mayúsculas en un párrafo en mayúsculas.
- `tests/test_tools/test_buscar_respuestas_pendientes.py`: la copia se hace con
  `shutil.copy2` (la prueba fallaba de vez en cuando).
