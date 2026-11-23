### IA de pago para un análisis, solo el administrador (17-11)

Yesid, el 17-11-2026, con las 15 facturas reales del libro del día: «PASA ESTAS 15
POR LA IA DE PAGO PARA QUE SU RESPUESTA SEA MAS CERTERA».

**Desde la nube no se pudo, y se le dijo:** ese motor de prueba no tiene las claves
de la IA ni los contratos, las tarifas y los soportes del PC. Pasarlas ahí habría
dado un escrito peor que el del PC, y pagando.

**Lo que se midió ahí, con la IA de mentira.** De las 15:
- 7 ya van solas a la IA de pago (más de $ 10 millones, o 3 causales o más):
  POSITIVA, SEGUROS DEL ESTADO, SANITAS, SALUD TOTAL contributivo, las dos de
  FAMISANAR y SALUD MIA;
- 2 no usan IA (texto fijo): BOLIVAR, extemporánea, y PROTEGER;
- 6 van por la IA gratuita, y no había cómo mandarlas a la de pago: ARL SURA,
  MUNDIAL, DISPENSARIO, FOMAG, PPL 2024 y SALUD TOTAL subsidiado.

**Lo que quedó: la opción «IA de pago» en «Analizar glosa».**
- Está en el menú de «Automático»: «Que escriba la IA de pago». **Solo le sale al
  administrador.** Coordinación y los gestores no la ven; si la piden a mano, el
  motor sigue con la IA de siempre y no gasta.
- **El costo se dice antes de gastar.** La ventana pregunta: «Cuesta entre US$ 0,30
  y US$ 1 por glosa. ¿Seguir?». Si se contesta que no, no se manda nada.
- **Vale para un análisis** y vuelve sola a «Automático», para que nadie pague de
  más por dejarla puesta. «Analizar todos» no la usa.
- No cambia lo que no usa IA: la extemporánea y la ratificada siguen con su texto
  fijo, sin costo.
- Sin la clave de Anthropic la opción sale apagada. Y el motor contesta que no se
  puede, en vez de escribir callado con la IA de siempre.

**De dónde sale el costo.** Es la cuenta gruesa de P-200: la consola de Anthropic
del 12-11 mostró unos 10 centavos de dólar por llamada, y un análisis hace de 2 a
5 llamadas. No es un precio exacto: el gasto de verdad queda en «Gasto de la IA»,
en Diagnóstico.

Cómo se comprobó: 44 pruebas nuevas y, en el navegador, con el motor de prueba y
una clave de mentira (nada salió ni costó): como administrador, sobre la glosa de
MUNDIAL de las 15, la ventana preguntó el costo, el motor recibió el pedido, las 3
llamadas fueron al modelo de pago y el botón volvió a «Automático». Como gestor, la
opción no sale y pedirla a mano no gasta.

#### PENDIENTE

- **Pasar las 15 en el PC.** Con la cuenta del administrador, en cada una de las 6
  que van por la gratuita: abrirla en «Analizar», escoger «Que escriba la IA de
  pago» y oprimir la flecha. Cuenta gruesa: US$ 2 a 6 por las 6. Las 7 complejas
  ya van solas (US$ 1,5 a 2 si se vuelven a analizar).
- Falta el caso real: aquí no se ha visto ningún escrito de Claude sobre estas 15.
- P-199, punto 7, sigue sin decidir: si la página debe seguir mandando sola a
  Claude los casos complejos.

#### LO QUE SIGUE

- En el PC, después de fusionar:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin
  bots corriendo) y probar la opción con una de las 6.

#### CHANGELOG

- `app/services/preferencia_ia.py`: el modo `PAGO` (solo administrador),
  `ia_de_pago()` y su parte en la clave de la caché.
- `app/services/glosa_service.py`: con ese modo y con clave, el análisis lleva
  `_modelo_override` como el caso complejo; el Haiku de los casos livianos sube a
  Sonnet. No es una red nueva sobre el escrito: es un dato del enrutador.
- `app/api/routers/analizar.py`: `_fijar_preferencia_ia` contesta 409 si el
  administrador la pide y no hay clave.
- `app/services/estado_ia_modelos.py`: `pago_disponible` en lo que ve el
  administrador.
- `static/index.html`: `paIAEsAdmin`, `paIAEsDeUnaVez`, `paIAConfirmarPago`,
  `paIAVolverAAutomatico`, la opción en `paModeloHTML` y el modo en los dos envíos.
- Pruebas: `tests/test_services/test_ia_de_pago_para_un_analisis.py` (22) y
  `tests/test_frontend/test_analizar_ia_de_pago.py` (22).
