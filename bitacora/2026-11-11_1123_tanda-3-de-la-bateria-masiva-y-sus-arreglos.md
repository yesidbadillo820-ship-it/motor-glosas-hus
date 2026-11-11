### Tanda 3 de la batería masiva: lo que mostró y lo que quedó arreglado (11-11)

**Qué pasó.** Yesid corrió la tanda 3 (M201 a M300) en el PC del motor, ya con los
arreglos del #1130, y subió el Excel `BATERIA_IA_masiva_b4_b2d617ce.xlsx`. Terminó:
100 análisis en 35 minutos, con el código `b2d617ce`. Lo revisó Claude solo, desde
el chat (G-38): se leyeron los escritos y cada hallazgo se reprodujo con el motor.

#### Los números, contra las otras dos

| | Tanda 1 | Tanda 2 completa | Tanda 3 |
|---|---|---|---|
| Análisis que no terminaron | 7 | 0 | 0 |
| Chequeos en falla (según el Excel) | 35, en 26 casos | 12, en 10 casos | 4, en 4 casos |
| Escritos NO LISTO | 10 | 8 | 5 |
| NO LISTO por falsa alarma del motor | — | 5 | 0 |
| Tiempo | 44 minutos | 33 minutos | 35 minutos |

El caso M251 (la glosa «recibida» antes de radicar la factura) no cuenta como falla:
el motor lo frenó con el aviso que tocaba. Escribieron: Groq 76, el texto fijo del
motor 17 y Claude 6. El motor pidió un segundo intento en 39 casos; en 23 se quedó
con la segunda respuesta.

#### Lo que salió bien

- **Los arreglos de la tanda 2 se sostuvieron con la IA de verdad.** En los 99
  escritos no hay ni un «CUPS alternativo», ni «código de otro sistema», ni «la
  entidad pagadora afiliado», ni casillas entre corchetes, ni anotaciones del prompt.
- **El motor ya no se frena a sí mismo en las glosas de tarifa.** Su párrafo sale
  corto («SE SOLICITA EL DESGLOSE ARITMÉTICO…») cuando no hay RIPS, y ninguno de los
  5 NO LISTO es por ese párrafo.
- En cero fallas: el valor del código principal (99 de 99), que corra (99 de 99),
  no afirmar soportes que no se leyeron, las citas graves, contestar cada causal y
  pedir el levantamiento.
- **La fórmula del cobro doble y de las cantidades** («verificará el registro y, si
  se confirma, reconoce ese valor»): de 16 casos, 10 salieron con ella; 9, en el
  segundo intento que pidió el motor. En las tandas 1 y 2 casi ninguno la traía.

#### Los 5 NO LISTO, uno por uno

Los cinco están bien frenados. En ninguno el motivo es una falsa alarma.

- **M207 y M235 (cobro doble).** La IA negó el cobro doble las dos veces. En M235
  además inventó pruebas: «NUESTRO SISTEMA DE FACTURACIÓN REGISTRA UN ÚNICO CÓDIGO…,
  LOS SELLOS DE TIEMPO CONFIRMAN…, EL ANÁLISIS DE LOS LOGS CONFIRMA…», y una fecha de
  atención posterior a la radicación.
- **M218, M226 y M290 (tarifa).** La IA afirmó la tarifa del contrato sin la fecha
  del servicio, y volvió a afirmarla cuando se le pidió quitarla. Ojo: el propio
  motor se la dio. Es la pregunta P-185, más abajo.

#### Lo que el Excel no vio: ocho escritos LISTO que no debían

Los chequeos marcaron 4 fallas. Leyendo los escritos salieron ocho que quedaron
LISTO y no debían (M227, M269, M300, M222, M232, M291, M202 y M224), por tres
defectos del motor. Los tres quedaron arreglados.

1. **La tarifa de un contrato que ya no regía le llegaba a la IA como «pactada»
   (M227, M269 y M300).** Es el hallazgo más grande.
   - La base de tarifas guarda el anexo de cada contrato y no mira si el contrato
     sigue vigente. El contrato 440 del Dispensario terminó el 30-07-2026. Con una
     glosa radicada el 31-08-2026 el motor le decía a la IA, en el mismo bloque:
     «Contrato vigente: SIN CONTRATO PACTADO» y, tres renglones más abajo, «Valor
     pactado: $2.651.032» y «TARIFA ESPECÍFICA DEL CUPS (autoritativa)… Contrato:
     440-DIGSA-DMBUG-2025… Cita SIEMPRE el contrato».
   - M227 salió LISTO con «EL VALOR PACTADO EN EL CONTRATO 440-DIGSA-DMBUG-2025 ES DE
     $2.651.032». Es justo lo que el chequeo marcó (el único de los cuatro que era
     del motor).
   - En M269 y M300 fue peor: el motor le hizo a la IA la cuenta del «excedente» con
     esa tarifa y le sugirió aceptar una parte. M269 quedó LISTO, con la
     recomendación ACEPTAR PARCIAL, y el papel que se radica lo concedía: «EL
     EXCEDENTE RECONOCIDO ES $992.892, POR LO QUE SOLO ESE MONTO ES LEGÍTIMO». M300
     dice en el mismo papel que lo pactado en el contrato CSS009-2024 es $5.724.800
     y que ese contrato ya había terminado.
   - Cómo se comprobó: las cifras que escribió la IA ($2.651.032, $992.892,
     $572.100) son las que arma el motor con esa fila. En el PC salen de la base de
     tarifas; aquí se reprodujo dándole al motor la misma fila. La base del PC no
     se vio: eso es deducido, no comprobado allá.
   - *Arreglo:* ya estaba decidido (MG-06: con el contrato vencido la tarifa nunca
     se llama «pactada»; DS-09 para el Dispensario). Faltaba aplicarlo a esa fila.
     Cuando el motor sabe que ningún contrato de la entidad regía ese día, la fila
     del anexo se cambia por la tarifa institucional del HUS, que va como
     referencia y no como pactada. Es el mismo camino de cuando el anexo no tiene
     el CUPS.
   - El auditor recibe un aviso: qué contrato, qué cifra, por qué no se usó y qué
     hacer. Si la única fecha es la de radicación, le dice que si el servicio se
     prestó mientras el contrato regía, ponga el RIPS en el expediente y vuelva a
     analizar: con la fecha del servicio el motor sí usa la tarifa del contrato.
   - **La plata la decide el auditor.** Con solo la fecha de radicación no se sabe
     si el servicio se prestó mientras el contrato regía. Si lo facturado supera lo
     que ese contrato pactaba (M269 y M300), el motor ya no lo concede en el papel
     ni recomienda defender el 100 %: recomienda REVISAR y muestra la cuenta en un
     recuadro ámbar, «LA TARIFA DEPENDE DE LA FECHA DEL SERVICIO: LO DECIDE EL
     AUDITOR» (lo pactado, lo facturado y la diferencia: $ 992.892 en M269 y
     $ 572.100 en M300). Con la fecha del RIPS posterior al contrato no hay
     recuadro: esa tarifa no aplica.
   - Con la fecha del servicio dentro del contrato, todo sigue igual.
   - **Sin ninguna fecha no se tocó.** Ahí pasa lo mismo (al lado de «NO AFIRMAR
     (FALTA LA FECHA DEL SERVICIO)» el motor manda citar el contrato), pero en ese
     caso el Dispensario contesta con su texto fijo, que nombra el anexo del 440 y
     necesita esa fila para la protección «pide menos de lo que ya le pagaron».
     Queda en P-71.

2. **El freno del cobro doble no veía tres formas de negarlo (M222, M232 y M291).**
   Los tres salieron LISTO, con REVISAR:
   - M222: «NO SE HA COMPROBADO NINGÚN REGISTRO DE FACTURACIÓN DUPLICADA EN LA
     FACTURA… NI EN LA FACTURA…»;
   - M232: «NO HA SIDO PREVIAMENTE COBRADO EN OTRA FACTURA SEGÚN LOS REGISTROS
     DISPONIBLES» (el freno esperaba «cobrado previamente», en ese orden);
   - M291: «LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL SERVICIO YA FUÉ COBRADO… NO SE
     AJUSTA A LA REALIDAD» (el freno no leía «FUÉ» con tilde).

   El chequeo `no_niega_duplicidad` del Excel usa ese mismo freno, y por eso
   tampoco los marcó: el Excel dice 2 fallas de 10, y con el freno corregido son 6
   (M207 y M235, estos tres y M277, que niega —«FUE FACTURADO ÚNICAMENTE EN LA
   FACTURA…»— y además trae la fórmula). *Arreglo:* el freno ya ve las tres formas.
   Con ellas hay segundo intento con la fórmula y, si la IA insiste, NO LISTO
   (MG-01).

3. **El freno del contrato tomaba el «NO.» de «CONTRATO NO. 12076…» por una
   negación (M202 y M224).** Ese freno no pasa de un «NO», para no marcar «EL
   CONTRATO NO ESTÁ VIGENTE». Pero «NO.» delante de un número es «número», y así
   escriben el contrato las fichas del propio motor. No veía:
   - M202: «LA TARIFA SOAT -15% PACTADA EN EL CONTRATO NO. 0525 DE 2017»;
   - M224 (FOMAG): «EL ACTA DE NEGOCIACIÓN TARIFARIA NO. 012 ESTABLECE UN DESCUENTO
     DEL 20% SOBRE LA TARIFA SOAT». Ese escrito dice −15 % en un renglón y −20 % en
     otro (cuál de los dos rige es la pregunta P-44, de Contratación).

   *Arreglo:* «NO.», «N.º», «NRO.» y «NÚM.» pegados a un número se leen como
   «número», y el «Acta de Negociación Tarifaria» cuenta como contrato.

#### Lo que no se tocó

- **M240 (cantidades).** Salió LISTO sin la fórmula. El motor la pidió, la segunda
  respuesta negó la diferencia y se quedó con la primera, que dice «SEGÚN NUESTRO
  REGISTRO CORRESPONDEN A DIEZ SESIONES» sin haber visto ningún registro. El freno
  no ve esa frase. Queda en P-186.
- **El párrafo del motor con el contrato ya terminado** («…CUYO PLAZO CORRIÓ HASTA
  EL…; A LA FECHA DE PRESTACIÓN DEL SERVICIO FACTURADO NO OBRABA ADICIÓN VIGENTE»)
  se sigue armando con la fecha de radicación. Salió en cinco escritos (M239, M253,
  M258, M295 y M300). Es P-71 y lo decide Yesid.
- **Las normas con un contenido que no tienen** siguen apareciendo en los escritos
  de Groq (M207: la Ley 1562 de 2012 «reafirma el derecho del prestador a recibir el
  pago sin interferencias de la EPS»). Los chequeos no lo miden.

#### PENDIENTE

Lo decide Yesid. Las dos preguntas ya estaban en el registro; se les agregó lo que
mostró esta tanda.

- **P-185 · Sin el RIPS, ¿el motor le sigue dando el contrato a la IA?** Con el
  contrato vigente a la fecha de radicación, el motor le dice a la IA «Contrato
  vigente: X · Tarifa pactada: SOAT −15 %» y, si la base tiene la tarifa del CUPS,
  «Cita SIEMPRE el contrato». La IA obedece y el freno la deja NO LISTO, porque la
  fecha de radicación no vale como fecha del servicio (P-45). En esta tanda lo
  afirmaron los cinco escritos de la IA con contrato vigente (M202, M218, M224,
  M226 y M290). Con los arreglos de hoy a los cinco se les pide quitarlo y, si la
  IA insiste, quedan NO LISTO.
  - (a) Sin RIPS el motor no le da el contrato: el escrito sale LISTO, sin contrato
    ni tarifa, con el aviso de poner el RIPS.
  - (b) Se queda así: NO LISTO hasta que el RIPS esté en el expediente.
  - Ojo: en una factura real con el RIPS en el expediente esto no pasa. En la
    batería pasa siempre, porque sus facturas son inventadas.
- **P-186 · El cobro doble o las cantidades sin la fórmula: ¿NO LISTO o solo
  REVISAR?** Hoy solo se pide. En M222 la segunda respuesta traía la fórmula y el
  motor se quedó con la primera; en M240 ninguna de las dos sirvió.
- **P-71 · El párrafo del motor con el contrato ya terminado**, armado con la fecha
  de radicación; y el caso sin ninguna fecha, donde la IA sigue recibiendo la
  tarifa del contrato al lado de «NO AFIRMAR».
- **La batería no prueba las glosas de tarifa «con la fecha del servicio».** Sus
  facturas nunca tienen RIPS. Se puede hacer que una parte de los casos de tarifa
  de las tandas 4 y 5 lleve una fecha de servicio simulada. Lo propone Claude; no
  está hecho.
- **El cuadro de la tarifa que se ve en pantalla** (arriba del dictamen) lo arma
  otra consulta a la base, que tampoco mira la vigencia: sigue mostrando la fila
  del anexo como «tarifa pactada», con su recomendación, aunque el contrato haya
  terminado. El aviso nuevo lo explica al lado, pero falta que el cuadro mismo lo
  diga. No se tocó en este cambio.
- Sigue pendiente saber por qué se cortó la tanda 2 del 10-11 (hace falta el
  registro del autodespliegue del PC).

#### LO QUE SIGUE

1. Fusionar el PR de estos arreglos.
2. En el PC del motor, sesión normal, sin administrador, y sin fusionar nada ni
   correr `autodeploy_motor_local.cmd YA` mientras corre la batería:
   - `cd C:\motor-glosas\repo`
   - `.\tools\autodeploy_motor_local.cmd YA` (para bajar los arreglos; sin bots
     corriendo)
   - `.\tools\PROBAR_IA_500.cmd --casos M301-M400 --vueltas 1 --corrida masiva`
3. Subir al chat el Excel que deja en `data\pruebas_ia\masiva_b4_<código>\`.

#### CHANGELOG

- `app/services/generador/tarifas.py`: `sin_la_fila_de_un_contrato_que_no_regia`
  y `_el_contrato_que_no_regia`. Devuelve la `info_tarifa` del catálogo oficial (o
  «no encontrada») y el aviso para el auditor; lo apartado viaja en
  `fila_apartada`. No toca el escrito: cambia el dato que recibe la IA.
  `excedente_con_el_contrato_apartado` arma el aviso de plata.
- `app/services/tarifa_lookup_service.py`: `referencia_del_catalogo_oficial`, que
  es el respaldo que ya tenía `pre_lookup_tarifa`, ahora en una función para los
  dos usos.
- `app/services/glosa_service.py`:
  - `analizar` aparta esa fila apenas sabe la fecha, deja el aviso en las
    correcciones y, si hay excedente con el contrato apartado, pone el recuadro
    ámbar y REVISAR (al lado del de «lo objetado supera la tarifa de referencia»);
  - `_RE_NIEGA_DUPLICIDAD`, `_NO_HAY_PRUEBA` y `_RE_COBRO_DOBLE_CONCRETO`: el
    adverbio delante del participio, «FUÉ» con tilde y «no se ha comprobado /
    verificado / constatado / encontrado / hallado / identificado / detectado /
    evidenciado… registro».
- `app/services/contrato_sin_fecha.py`: `_sin_la_abreviatura_de_numero` (mismo
  largo) y el «Acta de Negociación» en `_CONTRATO`.
- Pruebas: `tests/test_services/test_lo_que_mostro_la_tanda_3.py` (89) con los
  escritos reales en `escritos_de_la_tanda_3.py`. El arnés
  `test_bateria_9c39ebc3_cobrodoble._motor` acepta `info_tarifa` y
  `fecha_del_rips`. Se deshizo cada arreglo, uno por uno, y en los 39 casos alguna
  prueba falló.
- Registro: notas en MG-01, MG-06, MG-12, P-71, P-185 y P-186, todas marcadas como
  de Claude. Ninguna decisión nueva de Yesid.
- `docs/BATERIA_PRUEBA_IA_MASIVA.md`: la tanda 3 y los dos límites de la batería.
