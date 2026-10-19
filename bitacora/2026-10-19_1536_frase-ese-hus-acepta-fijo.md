### Mesa de conciliación: «EN CONCILIACION ESE HUS ACEPTA GLOSA…» vuelve a ser fijo (19-10)

En la mañana del 19-10, otra sesión cambió la frase del acta (MC-14): al
aceptar decía «EN CONCILIACION EPS ACEPTA GLOSA…» o «EN CONCILIACION
ASEGURADORA ACEPTA GLOSA…», según la casilla «Tipo de entidad». Yesid lo vio en
la mesa y lo corrigió el mismo día: «tengo aca un problema y es que me habia
equivocado y es EN CONCILIACION ESE HUS ACEPTA GLOSA....», y enseguida «DEBE
SER FIJO».

Quedó así:

- **Quien acepta es siempre el hospital:** «EN CONCILIACION ESE HUS ACEPTA
  GLOSA PARCIAL (o TOTAL) POR EL VALOR DE $… POR CONCEPTO DE, …», con EPS, con
  aseguradora o con cualquier otra entidad.
- **Quien levanta sigue siendo la entidad:** «EN CONCILIACION ASEGURADORA
  LEVANTA GLOSA» o «EPS LEVANTA GLOSA», y en la frase mixta «… ASEGURADORA
  LEVANTA LA DIFERENCIA POR EL VALOR DE $…». La casilla «Tipo de entidad» de
  «Datos del acta» ahora solo cambia esa parte. Esto lo dejó así Claude: la
  corrección habla solo del «acepta» (anotado en MC-14 como «lo propuso
  Claude»).
- **Los renglones que ya decían «EPS ACEPTA» o «ASEGURADORA ACEPTA» no hay que
  volver a tocarlos:** al abrir la mesa, la frase sale sola con «ESE HUS
  ACEPTA», porque el motor saca el concepto de lo guardado y arma la frase con
  los valores. Lo mismo en el Excel y en el PDF del acta, y en la observación de
  la nota crédito.
- **Una mesa que ya se haya CERRADO hoy con la frase mala** se queda con la
  frase con que se cerró. Se le preguntó si había cerrado alguna o si se
  ponía el botón «Reabrir», y contestó: «dejarlas asi ya las proximas que
  salgan bien». Queda así, sin botón (MC-17, que resuelve la pregunta P-72).
- En el pantallazo que mandó Yesid, el renglón 1 (código 608, MIXTA) tiene
  acepta $1.200.000 + levanta $120.000 = $1.320.000 (el glosado), pero por
  conciliar es $145.900, porque ya se habían aceptado $1.174.100 en la glosa
  inicial. Por eso la mesa dice «reparte $1.174.100 de más». O se está
  aceptando dos veces lo mismo, o el «Por conciliar» o lo aceptado están mal
  escritos. Yesid aclaró: «era de una prueba que estaba haciendo». No hay
  nada que corregir.

Registro: `docs/DECISIONES_DEL_AUDITOR.md`, MC-01 y MC-14 corregidas, la frase
vieja va en «Ya no se hace», y MC-17 nueva (sale de ahí la pregunta P-72).

#### PENDIENTE

- Nada de este frente. Las dos preguntas que quedaron se cerraron el mismo
  19-10: las mesas cerradas se dejan como están (MC-17), y el renglón 608 era
  una prueba.

#### LO QUE SIGUE

- El PR #980 ya se fusionó. Que Yesid actualice el motor con
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal,
  sin «Ejecutar como administrador», sin bots corriendo) y vuelva a abrir la
  mesa.

#### CHANGELOG

- Después del PR #980: `docs/DECISIONES_DEL_AUDITOR.md` gana MC-17 y pierde
  P-72. El comentario de `texto_del_acta` en `app/services/mesa_conciliacion.py`
  ya no dice «mientras tanto»: cita MC-17. El código no cambia.
- `app/services/mesa_conciliacion.py` (`texto_de_la_conciliacion`): el
  sujeto de la frase de aceptar ahora es fijo («ESE HUS»). `quien` solo se
  usa en las frases de levantar. `_PATRON_ACEPTA` sigue reconociendo «ESE
  HUS / EPS / ASEGURADORA ACEPTA», para sacar el concepto de lo guardado.
- `app/services/acta_conciliacion_excel.py`: solo cambia el comentario de
  `_FRASE_ACEPTA`, que sigue reconociendo los tres sujetos.
- `static/index.html`: la guía de la mesa dice que quien acepta es siempre
  ESE HUS. El aviso al cambiar el tipo de entidad ahora dice «Donde la
  entidad levanta, la frase ahora dice … LEVANTA».
- Pruebas:
  - en `tests/test_api/test_mesa_aseguradora_y_refacturar.py`, aceptar con
    EPS, ASEGURADORA, ARL o vacío nunca nombra a la entidad;
  - lo guardado con «ASEGURADORA ACEPTA» sale con ESE HUS;
  - reabrir y cerrar deja la frase con ESE HUS;
  - las demás pruebas de la mesa se pasaron a «ESE HUS ACEPTA».
