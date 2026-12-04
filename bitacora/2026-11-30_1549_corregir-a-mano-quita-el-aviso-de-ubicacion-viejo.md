### «Corregir a mano» ya no deja pegado el aviso de una ubicación que no se halló (30-11)

**El caso real.** En la HUS0000566818 de SALUD TOTAL quedaron tres respuestas SO3601
(conceptos 398, 444 y 671, que suman 53 renglones) en NO LISTO. Yesid pegó con
«✍ Corregir a mano» el texto armado con los soportes, y siguieron NO LISTO con «El
escrito da por cierto un dato que el motor no pudo confirmar». La pantalla decía que
«solo se quita volviendo a analizar el concepto», y volver a analizar borra el texto
pegado a mano. Con esos tres en NO LISTO, la factura no entra en el archivo de Salud
Total ni se puede marcar respondida.

**La causa.** En el análisis, la IA había escrito una frase con archivos que el motor
no halló en Y: («…ESTÁN DISPONIBLES EN LOS ARCHIVOS HEV_… Y EPI_…»). El motor puso su
aviso «⛔ CONFIRME ESTE DATO ANTES DE RADICAR: la IA escribió una ubicación que el
motor no halló…», con esa frase entre comillas. Al corregir a mano, la revisión no
volvía a mirar ese aviso. La frase ya no estaba en el escrito, y el aviso seguía
frenando.

**El arreglo.** Al corregir a mano o con «Refinar», el motor vuelve a buscar en el
escrito nuevo cada frase que señalaba el aviso:
- si ninguna sigue, el aviso sale y deja de frenar;
- si alguna sigue, el aviso vuelve solo con esas. El escrito queda NO LISTO, sin la
  nota de «vuelva a analizar», porque ya se revisó.

Los otros avisos «CONFIRME ESTE DATO», como el del artículo que no existe o el de la
factura de compra, se quedan como estaban. Es el mismo arreglo que el del 30-11 para
el documento que no se aportó (HUS0000570465).

**Prueba.** Hay 6 pruebas nuevas en `tests/test_services/test_escrito_cambiado.py`.
Sin el arreglo fallan 4, y con él pasan las 40 del archivo. Falta el caso real: que
Yesid vuelva a pegar el texto en esos tres conceptos y salgan LISTO.

#### PENDIENTE

- **HUS0000566818, conceptos 398, 444 y 671:** después de fusionar y desplegar, volver
  a pegar el texto con «Corregir a mano». Si el texto es exactamente el mismo, el
  motor contesta «El escrito no cambió: no se guardó nada», así que hay que cambiarle
  algo. Se le dio una versión con «LEVANTAMIENTO TOTAL». Al guardar, también pasa a
  los renglones del mismo grupo.
- En el concepto 189, el recuadro «Servicio objetado» dice «QUIRÚRGICA (DQX) – código
  1065», y 1065 es la cantidad de renglones del grupo. Ese recuadro no se cambia con
  «Corregir a mano». Va al PDF interno, no al archivo que se sube a Salud Total.
- Sigue en la lista de arreglos del motor: «Analizar todos» parte en grupos de más una
  glosa cuya observación trae otra pegada con un valor por dentro (566818: 8 análisis
  en vez de 3).

#### LO QUE SIGUE

- Fusionar el PR, correr `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` y
  pegar el texto en los tres conceptos. Después, «Marcar respondida» de la 566818 y el
  archivo de Salud Total con la 568783.

#### CHANGELOG

- `app/services/ubicacion_soportes.py`: `quitar_el_aviso_de_ubicaciones()` (saca el
  aviso, en su recuadro rojo o suelto, y devuelve sus frases) y `frases_que_siguen()`
  (las busca como `siguen_en_el_escrito`).
- `app/services/escrito_cambiado.py`, `revisar()`: quita el aviso de antes, lo vuelve
  a poner solo con las frases que siguen en el escrito, y no lo cuenta en
  `sin_revisar`.
- `tests/test_services/test_escrito_cambiado.py`: clase
  `TestElAvisoDeUnaUbicacionQueNoSeHallo` (6 pruebas).
