### ADRES 31112: el piloto de verdad frenó tres facturas, y por qué (17-11)

**Lo que pasó el 17-11-2026 por la tarde.** Con el bot de expedientes ya
fusionado (PR #1175), Yesid lo corrió en el PC de cartera contra el paquete
31112 de verdad. Era la primera vez que corría en Windows y contra el servidor.
Pidió dos veces que fuera rápido: «hacerlo rapido que lo necesito urgente».

**1. La simulación (solo lee).** Salió bien y no tocó nada del servidor.
- 37 facturas: 23 con el folio ya unido (casi todas con la portada vieja), 9
  con los soportes separados y 5 con inconsistencias.
- 32 listas para armar y 5 pendientes.
- Las 5 pendientes decían «el XML … dice ser de PR…»: en su carpeta hay un
  segundo XML que no es el de la factura. El mensaje no decía qué era.
- No había CUADRE en la carpeta `DETALLADOS`. Se le mandó otra vez el del 13-11
  (37 facturas, $253.283.324) para dárselo al bot con `--cuadre`.

**2. El piloto de 3 facturas, con el CUADRE.**
- El CUADRE leyó las 37 y ningún detallado quedó pendiente: **los PDF de
  `DETALLADOS` sí son los de sin lo aceptado.**
- Las 3 del piloto **no pasaron la comprobación**: «las páginas del folio no
  son las de los originales». La HUS461861 y la HUS461890 por el folio de la
  factura; la HUS462005 por el de los soportes.
- El bot no publicó nada: no quedó ningún archivo con nombre final. Para eso
  es la comprobación.

**La causa, reproducida aquí.** Al copiar una página a un PDF nuevo, la
librería copia lo que la página trae, pero no su «grupo de transparencia»: un
dato de la página que dice en qué colores se dibuja y se mezcla. Lo traen todas
las páginas de los PDF que salen de Word, de Excel o de un navegador. Sin él,
la página se dibuja apenas distinta. La comprobación compara cada página armada
con la original, por lo que dice y por cómo se ve; lo notó y frenó.
- Con páginas de laboratorio: con el grupo en RGB, en CMYK o con perfil de
  color, la huella de la página cambia al copiarla, **aunque la página no
  tenga nada transparente** (basta el texto negro). Sin grupo, o copiándolo,
  queda igual.
- También se probó lo demás que trae un PDF de verdad: anotaciones, campos de
  formulario, páginas giradas o recortadas, enlaces y PDF/A se copian bien. Una
  capa apagada no (es raro; la comprobación la frena).
- Ninguno de los PDF de verdad que había aquí trae ese grupo: ni el folio de
  la HUS461890 del ejemplo (44 páginas), ni los 37 detallados del 13-11, ni las
  respuestas a glosa. Por eso las pruebas de la mañana no lo mostraron. **Nunca
  se había armado el folio con una factura de verdad** (ese PDF no se tenía
  aquí), y era justo donde fallaba.
- **Lo que no está comprobado:** que en el PC la causa sea esa misma. Es lo
  más probable —coincide con lo que pasó: pasó el folio de la HUS461890, que no
  trae grupos, y fallaron los de las facturas—, pero solo se sabrá al repetir
  el piloto con la versión nueva.

**Lo que se hizo** (`tools/expedientes_adres.py`, versión `17-11-2026-B`).
- **Copia el grupo de cada página**, con su perfil de color si lo trae. La
  página armada queda igual a la original. Verificación completa del
  repositorio: VERDE (29.813 pruebas). PR #1177.
- **Si una página no coincide, el motivo dice cuáles**, de qué archivo y qué
  les pasa: «dicen lo mismo, pero no se ven igual» o «no dicen lo mismo».
- **Dice qué es cada XML**: factura, nota crédito, nota débito o respuesta; su
  número; quién lo expidió (nombre y NIT) y sobre qué factura es. Ninguno se
  copia al expediente, salvo el de la factura. Con eso:
  - la nota crédito de la factura, o una respuesta sobre ella (la validación de
    la DIAN, un acuse de recibo), se anota y se sigue;
  - el documento de otra empresa (la factura del proveedor que el gestor dejó
    de soporte) se avisa y se sigue;
  - otra factura del mismo hospital, o una nota sobre otra factura, deja la
    factura pendiente.
- **Una respuesta de la DIAN que nombra la factura ya no pasa por el XML de la
  factura.** Antes bastaba con que nombrara el número.
- **La pantalla**: el número va adelante (en el PC quedaba en el renglón de
  abajo), y al final salen las pendientes con su motivo y los avisos
  agrupados. Con pegar la pantalla basta para saber qué pasó.
- **Lo que no entra, se avisa.** Un PDF de la carpeta de facturas que no es la
  factura, el detallado, la representación gráfica ni una nota sale en los
  avisos con lo que parece ser. La póliza (`…_INFOPOL.pdf`) no, porque siempre
  está.
- Una representación gráfica o una nota crédito que nombra otra factura deja
  la factura pendiente.
- Las cuentas dicen cuántas necesitan la portada nueva y, de esas, cuántas
  traían la vieja.

**El diagnóstico.** Se le mandó a Yesid `diagnostico_folio.py`, que solo lee:
mira los PDF de las tres facturas del piloto y dice en cuáles páginas pasa, por
qué, y si copiando el grupo quedan iguales. No está en el repositorio (es de
una sola vez).

#### PENDIENTE

- **Falta comprobarlo con los archivos de verdad.** La causa está reproducida
  en laboratorio y es muy probable que sea la misma del PC, pero no está
  confirmada: hay que correr el diagnóstico o repetir el piloto con la versión
  nueva. Si todavía falla, la pantalla ya dice cuáles páginas y qué les pasa.
- **Qué son los 5 XML «PR…».** Con la versión nueva la pantalla lo dice: el
  documento, su número y quién lo expidió. Si son de otra empresa, las 5
  facturas dejan de estar pendientes; si son del mismo hospital, siguen
  pendientes y Yesid dice qué hacer.
- **Hay una factura que solo está en la carpeta de facturas** (sin soportes ni
  detallado). La pantalla nueva dice cuál es.
- Yesid no alcanzó a subir el `CONTROL_EXPEDIENTES.xlsx` ni el
  `INVENTARIO_EXPEDIENTES.json`: el plan de cada factura no se revisó aquí.
- Siguen sin confirmar las propuestas de AD-24: dos PDF y el XML por factura
  (el pedido decía «un único PDF»), y que los otros XML no se entregan.
- Siguen sin resolver, de la nota anterior: si los folios nuevos también
  reemplazan a los viejos dentro de las carpetas «…-OK» del servidor (hoy solo
  quedan en `D:`), y el valor aceptado de la HUS466438 (138829) en la página.

#### LO QUE SIGUE

1. Yesid fusiona el PR y corre `autodeploy_motor_local.cmd YA`. La primera
   línea del bot debe decir `versión 17-11-2026-B`.
2. Piloto de 3 con `--cuadre … --piloto 3 --aplicar`. Deben salir «se armó y
   pasó la comprobación».
3. Se mira un folio de cada tipo, y después todo el paquete con `--aplicar`.
4. Lo que quede pendiente se revisa con la pantalla, que ya trae el motivo.

#### CHANGELOG

- `tools/expedientes_adres.py`:
  - `copiar_grupos()` e `_injertar()`: el grupo de transparencia de cada página
    copiada, con lo que referencia (el perfil de color), una sola vez por
    archivo; `armar_pdf()` los llama después de cada `insert_pdf`;
  - `_las_que_no_coinciden()`: el detalle del motivo en `comprobar_folio()`;
  - `mirar_xml()`: tipo de documento, número (del sobre, o el primer `ID`
    después de las extensiones), emisor y NIT, la factura referida y lo que
    dice la respuesta. Acepta prefijos distintos y el documento escapado;
  - `describir_xml()`, `_mismo_nit()`, `_de_otro_emisor()`;
  - `_escoger_xml()` y `_el_xml_de_la_factura()`: las reglas de arriba;
  - `_escoger_factura()` y `_lo_que_parece()`: el aviso de lo que no entra;
  - `_extras_de_la_factura()`: la nota o la representación gráfica de otra
    factura no entran;
  - `_trae_la_nota()`: avisa si está el XML de la nota y no su PDF;
  - `renglones_de_pantalla()` y `_sin_lo_propio()`: la pantalla;
  - `resumen()`: las cuentas de la portada;
  - `VERSION = "17-11-2026-B"`.
- `tests/test_tools/test_expedientes_adres.py`: de 114 a 138 pruebas.
- `tools/README_expedientes_adres.md` y `docs/DECISIONES_DEL_AUDITOR.md`
  (AD-24: lo que propuso Claude sobre los otros XML, y el hecho del CUADRE).
