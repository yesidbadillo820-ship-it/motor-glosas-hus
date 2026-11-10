### Dispensario: lote DISPENSARIO_RTA_10112026 para el SIMED (10-11)

**Qué llegó.** Yesid mandó dos archivos para subir al SIMED, «todo el
trabajo completo»:
- `RTA_A_GLOSA_DISPENSARIO.xlsx`: export del DGH, hoja «RTA GLOSA
  DISPENSARIO », con las respuestas ya confirmadas (las confirmó LAMI el
  09-11). Son 30 facturas y 37 objeciones: $1.355.024 objetados y $0
  aceptados. Todas son del Dispensario (U220311), Glosa_Inicial,
  administrativas y con RE9901.
- `DISPENSARIO_MARY_SOPORTES.zip`: carpeta «DISPENSARIO MARY 03 NOV», con
  30 PDF del reporte «TRÁMITE DE OBJECIÓN» del DGH, uno por factura.

**Cómo cuadra.**
- Hay un PDF por factura, ni uno de más ni uno de menos.
- Cada PDF se comparó con el Excel: misma factura, mismo número de trámite,
  mismos valores por objeción, mismo total y el mismo número de
  observaciones. Cuadran los 30.
- Nada acepta valor, así que este lote no lleva notas crédito.
- Códigos: TA0801 (18), TA0201 (12), SO4201 (4), TA5701, FA0701 y TA2301
  (1 cada uno). No hay CL médicas.

**Se aplicó otra vez DS-27, como dice P-171:** los textos van igual que en el
DGH. Lo que choca con el registro quedó marcado en la hoja CONTROL del
paquete (32 de los 37 textos):
- 29 dicen «EL CONTRATO 440-DIGSA/DMBUG-2025 NO SE ENCUENTRA VIGENTE» y
  «BASE TARIFARIA APLICABLE: TARIFA NO DETERMINADA». DS-09 pide no decir que
  el contrato no está vigente. Esa ficha es la del motor web cuando no tiene
  la fecha del servicio (`app/services/glosa_ia_prompts.py`).
- 2 dicen que el contrato estaba «vigente a la fecha de prestación», con
  facturas de septiembre.
- 9 llaman «código de otro sistema» a un Oid del DGH (1561xxx).
- 8 citan cifras que no se cotejaron: $231.556 (5), $255.281, $348.758 y
  $117.300.
- La HUS0000567086, objeción 1, empieza «ES ESE HUS».

**Los PDF van adjuntos.** DS-16 dice que lo normal es `--sin-soportes` y que
adjuntar lo decide él. El zip se llama SOPORTES y trae el trámite de cada
factura, que es lo que el robot adjunta con `--soportes-glosa` (receta de
`docs/CONTEXTO_DISPENSARIO_GLOSAS.md`). Así se entendió, y se le avisa en una
línea.

**El arreglo del robot de respuestas.** `responder_glosas_simed.py` buscaba
«Iniciar subida» solo por su letrero. El 19-10 avisó «Sin botón 'Iniciar
subida' visible» en las 4 objeciones de la HUS564583, y nunca se supo si esos
PDF subieron. El 09-11 el volcado del cargador del SIMED (HUS523897) mostró
el botón sin letrero: un cuadrito azul con title «Iniciar subida» y clase
`start`. El robot de las notas lo pulsa desde ese día. Ahora el de respuestas
también lo busca por el title y por la clase, y dice con cuál lo encontró.

**Lo que está probado y lo que no.** El arreglo tiene sus pruebas, con una
página de mentiras. Que la pestaña Soportes de una objeción use el mismo
cargador que las notas es **muy probable, sin comprobar**: lo dice el piloto,
con la HUS0000561233, mirando después esa pestaña en el SIMED.

**El paquete** (`DISPENSARIO_RTA_10112026.zip`, armado en el chat, no está en
el repositorio porque trae datos reales):
- `RESPUESTAS_DISPENSARIO_RTA_10112026.xlsx`, con las hojas Respuestas Glosa
  (la que lee el robot), CONTROL y RESUMEN (con fórmulas). Se leyó con el
  propio lector del robot y salen 30 facturas, 37 objeciones, $1.355.024 y
  ningún texto vacío. El más largo, ya saneado, tiene 2.374 caracteres, por
  debajo de los 2.609 que ya pasaron el 19-10.
- `SOPORTES\HUS0000xxxxxx.pdf`: los 30 PDF tal cual. El robot los encuentra
  todos por su nombre.
- `LEEME.txt`, con los comandos.

#### PENDIENTE

- Fusionar el arreglo del robot (con la batería en VERDE) y correr
  `tools\autodeploy_motor_local.cmd YA`.
- El piloto con la HUS0000561233 y mirar en el SIMED que el PDF quedó en
  Soportes. Después `--todas` y la segunda pasada.
- El GI de este lote para el paquete de evidencias: lo da Yesid (DS-20).
- Del acta 910 sigue la 337442 (HUS523897): la foto del robot.
- La clave del SIMED sigue sin cambiarse (DS-17).

#### LO QUE SIGUE

El cargue, con los comandos del LEEME, y el informe de lo subido.

#### CHANGELOG

- `tools/responder_glosas_simed.py`: `SELECTORES_INICIAR_SUBIDA` y
  `boton_iniciar_subida()` (letrero, title, clase `start` y
  `.fileupload-buttonbar .start`); `subir_soportes_modal()` lo usa.
- Pruebas: `tests/test_tools/test_simed_iniciar_subida_sin_letrero.py` (9).
- Guía: `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`, el botón sin letrero.

#### El cargue (10-11, 12:02 a 13:13)

- **El arreglo funcionó en el SIMED real.** Batería VERDE (25.596 pruebas) y
  PR #1112 fusionado. En cada objeción el robot encontró el botón sin
  letrero con `.fileupload-buttonbar .start`, y el portal dijo «Registro de
  respuesta a glosa completado».
- **Piloto:** la HUS0000561233 salió OK y dejó su pantallazo
  `HUS561233_20261110_120336.png`.
- **La pasada masiva y la segunda pasada:** 28 facturas quedaron enviadas.
  La segunda pasada dio NO_PENDIENTE en las 28 y OBJECION_NO_CUADRA en 2. El
  control del valor objetado frenó otra vez dos facturas que el DGH y el SIMED
  reparten distinto:
  - HUS0000563749: el DGH tiene un renglón de $122.496; en el SIMED la #1 es
    de $15.312. Como 8 × 15.312 = 122.496, se armó el Excel «según SIMED»
    con 8 objeciones de $15.312 y el mismo texto (lo propuso Claude, como el
    19-10 con la 561308 y la 566084). **Comprobado:** las 8 cuadraron y
    salió OK, con el pantallazo `HUS563749_20261110_131326.png`.
  - HUS0000567110: el DGH tiene $34.748; la #1 del SIMED es de $17.374, la
    mitad. Se armó su Excel con 2 objeciones de $17.374. El texto del DGH
    cita los $34.748, que es la suma de las dos. **Comprobado:** las 2
    cuadraron y salió OK a las 13:29, con el pantallazo
    `HUS567110_20261110_132910.png`.
- **Quedaron enviadas las 30 facturas, las 37 objeciones del DGH**, que en el
  SIMED son 45 objeciones (37 + 7 de la 563749 + 1 de la 567110). Todas recibieron «Registro de respuesta a glosa
  completado».
- Falta que Yesid confirme con una foto que el PDF quedó en la pestaña
  Soportes de alguna de ellas. El log dice que se pulsó «Iniciar subida»,
  pero eso no prueba que el archivo quedó.
