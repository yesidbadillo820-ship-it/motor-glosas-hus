### ADRES 31112: el trámite en DGH, con las respuestas del motor tal cual (18-11)

**Lo que dijo Yesid el 18-11-2026**, al revisar el primer zip del trámite: «pero
el excel que me dio no tiene las mismas respuestas que le dimos en el portal del
motor y que estan en el excel que sacamos del motor lleva otras preguntas».

**Tenía razón.** Se comparó cada renglón con la columna U del Excel del motor
(RTA GLOSA COMPLETA): solo 28 de 140 llevaban la respuesta tal cual.
- **Las 108 terapias** de la HUS461890, 461969, 463402, 464163 y 468889 (glosa
  2103 del FURIPS) llevaban un texto que armó el bot. El motor dice «2103-SE
  SUBSANA-POR VALOR DE … SE IDENTIFICA HALLAZGO, SE REALIZA AJUSTE
  CORRESPONDIENTE EN EL MEDIO FISICO Y MAGNETICO PARA LA VALIDACION DEL FURIPS».
- **Tres renglones de DGH juntan dos glosas del ADRES** y llevaban la respuesta
  de una sola. Son la NASOSINUSCOPIA de la HUS462027 (honorarios 39006 + sala
  39210), el COLGAJO de la HUS462372 (cirujano 39005 + ayudantía 39118) y su
  EXTRACCIÓN (ayudantía 39117 + cirujano 39004). La observación de DGH lo dice,
  una línea por glosa con «código$valor» al final.
- Otros dos solo cambiaban un espacio especial (`\xa0`) por uno normal: son
  iguales.

**Se entregó** `TRAMITE_DGH_ADRES_31112_18-11-2026_CORREGIDO.zip`, con los
mismos tres libros y su LEEME.
- 136 renglones llevan la respuesta del motor tal cual. Tres llevan sus dos
  respuestas, separadas por « || ». La ratificada de la HUS461861 va como la
  decidió Yesid (AD-25), porque no tiene respuesta en el motor.
- Ningún renglón lleva la respuesta de otra causal. Se comprobó con la causal
  que nombra cada renglón de DGH.
- **El piloto no cambió.** Si ya lo subió, está bien. Cambian 111 renglones del
  archivo de las 17 y del completo.
- Las cifras son las mismas: $150.244 aceptados en un renglón (RE9801) y 139 en
  RE9901.
- Las 6 respuestas de la glosa 3209 de la HUS464606 no tienen renglón en DGH,
  porque allá solo se cargó la 4010. Por eso no van en el trámite.

**Un defecto que se encontró antes de entregar.** Con el paso nuevo, la vitamina
D de la HUS464606 tomó la respuesta de la 3209, que viene primero en el motor, y
no la de la 4010, que es la que nombra el renglón. Ahora, si dos respuestas
tienen el mismo código y valor, manda la causal que dice la línea. Tiene su
prueba.

#### PENDIENTE

- **Subir a DGH** el piloto y después el de las 17, del zip CORREGIDO, no del
  primero.
- Siguen igual, de la nota anterior: el saldo de la HUS461861, las 19 facturas
  con aceptado que no venían en el export de DGH, la corrida de la versión G y la
  representación gráfica de la HUS461890.
- *Lo propuso Claude:* quitar también las notas que el bot agrega cuando reparte
  plata entre renglones. Falta que Yesid lo confirme (AD-06).

#### LO QUE SIGUE

1. Yesid sube el piloto y dice qué contestó DGH.
2. Con eso, el de las 17, o el arreglo que haga falta.

#### CHANGELOG

- `tools/respuesta_tramites_dgh_adres.py`:
  - paso 0 de `decidir()`: las glosas que nombra la observación de DGH
    (`lineas_citadas()`). Si suman lo del renglón, llevan sus respuestas tal
    cual, y con dos del mismo código y valor manda la causal de la línea;
  - paso 4: la glosa del FURIPS completo ya contestada lleva su respuesta tal
    cual, sin el texto del bot.
- `tests/test_tools/test_respuesta_tramites_dgh_adres.py`:
  `TestElRenglonQueJuntaVariasGlosas` (4 pruebas) y
  `test_con_dos_glosas_del_mismo_examen_manda_la_causal_de_la_linea`. Además, la
  de la terapia ahora pide la respuesta exacta del motor.
- `tools/README_respuesta_tramites_dgh_adres.md`.
- `docs/DECISIONES_DEL_AUDITOR.md`: la regla de la observación, en AD-06.
