### El Validador FURIPS (Circular 022/2023) ya no pierde el informe al final (20-10)

Yesid preguntó por el bot que valida los FURIPS contra la Circular 022 de 2023:
«yo te habia pedido un bot que hacia una validacion de la circular-022-de-2023
que era de los fur la tienes por hay?».
- **Sí estaba.** Vive en `tools/adres/validar_furips.py` y se corre de dos
  formas:
  - con doble clic: `tools/adres/VALIDAR_FURIPS.cmd`;
  - desde el motor: Centro de Automatización → «Validador FURIPS (ADRES)».
- **Lo corrió desde el motor sobre el oficio FHUS-AS-I01655-26**
  (`\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\7-PRE
  AUDITORIA C2\5 SOPORTES RECIBIDOS DE FACTURACION ADRES\10. OCTUBRE\FHUS-AS-I01655-26`).
  - **Trabajos #3 y #4:** «No existe la carpeta: W:\...». El agente de bots
    no ve la unidad W:. Con la ruta `\\Prime\...` sí corrió.
  - **Trabajo #5:** validó las 75 facturas en unos 25 minutos y se cayó al
    final, al guardar el Excel, con «PermissionError». En «Dónde guardar el
    informe» había quedado la carpeta del oficio y no un archivo, y openpyxl
    trató de abrir la carpeta como si fuera el Excel. Se perdió todo el
    trabajo.
  - **Se le indicó correrlo otra vez** con un .xlsx en su disco
    (`D:\USUARIO CARTERA\Documents\INFORME_VALIDACION_FURIPS_FHUS-AS-I01655-26.xlsx`).

**El arreglo (para todos los casos iguales):**
- **«Dónde guardar» puede ser una carpeta:** el informe va adentro como
  `INFORME_VALIDACION_FURIPS_<fecha>.xlsx`. Una carpeta como «10. OCTUBRE» no
  se confunde con una extensión.
- **Antes de leer una sola factura,** el bot comprueba que puede escribir
  donde va el informe. Si no puede, lo avisa de una vez y lo guarda en
  `Documentos\INFORMES_FURIPS`.
- **Si el guardado final falla igual** (el Excel abierto, sin permiso), el
  informe queda en esa carpeta de respaldo, o en la temporal de Windows, y
  se dice dónde. El trabajo ya no se pierde.
- **Una unidad que el bot no ve (W:):**
  - busca en Windows a qué ruta de red corresponde y la usa;
  - si no la encuentra, el error pide la ruta que empieza por \\.
- **En los formularios del motor,** la nota de «Copiar como ruta» ahora
  avisa que una unidad de red puede no verse. Pone de ejemplo
  W:\SERVIDOR GLOSAS\… = \\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\….
- **El validador web del ADRES** entrega el informe aunque haya quedado en
  la carpeta de respaldo.

**En otro PC, sin Python (20-10).** Yesid corrió `VALIDAR_FURIPS.cmd` en otro
PC arrastrando la carpeta del oficio, y salió «No se encontró Python». Ese PC
no lo tiene instalado.
- El aviso «CMD.EXE se inició con esta ruta como el directorio actual. No se
  permiten rutas UNC» no detiene nada: Windows no deja trabajar desde una
  carpeta de red y el .cmd sigue con las rutas completas.
- **Arreglo:** `VALIDAR_FURIPS.cmd` y `VALIDAR_PLANOS_ADRES.cmd` ahora hacen
  lo mismo que `AUDITAR_DEV_EPS.cmd`:
  - buscan Python también donde lo deja el instalador nuevo de python.org
    (`%LOCALAPPDATA%\Python\pythoncore-3*`, sin PATH) y en
    `%LOCALAPPDATA%\Programs\Python\Python3*`;
  - si no está, lo instalan solos, por usuario y sin administrador: primero
    con winget y, si no hay, con el instalador de python.org.

**Cómo se comprobó:**
- Se reprodujo la falla con el código de antes: guardar sobre una carpeta
  que existe se cae.
- 30 pruebas nuevas, en `tests/test_tools/test_validar_furips_salida.py`.
- Las 130 pruebas del validador FURIPS y del validador web pasan.
- La verificación completa salió VERDE.

#### PENDIENTE

- **Que Yesid confirme que la corrida nueva del oficio FHUS-AS-I01655-26
  dejó el Excel**, y revisar con él los hallazgos.
- **La traducción de W: a la ruta de red no se probó en Windows.** El
  contenedor es Linux. Además, solo sirve si el agente corre con la misma
  cuenta que conectó la unidad.

#### LO QUE SIGUE

- **Después de fusionar y desplegar**
  (`C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`, sesión
  normal), correr otra vez el validador con «Dónde guardar» = la carpeta del
  oficio. El informe debe quedar adentro.

#### CHANGELOG

- `tools/adres/validar_furips.py`:
  - `resolver_salida`, `puede_escribir` y `_guardar_con_respaldo`;
  - `generar_excel` devuelve dónde quedó el informe;
  - `ruta_de_red` (registro `HKCU\Network\<letra>`) y la pista de la unidad
    en los errores.
- `app/services/bots_hus.py`: el rótulo del campo «salida» dice «una carpeta
  o un .xlsx».
- `app/services/validador_adres_service.py`: `generar_informe` usa la ruta
  que devuelve `generar_excel`.
- `static/index.html`: la nota de rutas avisa de las unidades de red.
- `tests/test_tools/test_validar_furips_salida.py` (nuevo).
