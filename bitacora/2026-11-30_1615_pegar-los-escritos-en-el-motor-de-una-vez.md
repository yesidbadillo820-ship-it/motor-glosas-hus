### Los escritos de una factura se guardan de una vez, sin pegarlos uno por uno (30-11)

**Lo que pidió Yesid.** «EN LUGAR DE YO COLOCARLE ESE ESCRITO A MANO LO PUEDES COLOCAR
DIRECTAMENTE EN EL MOTOR CON UN CODIGO DE UNA VEZ» (30-11, con la HUS0000566818 de SALUD
TOTAL). Hasta ese día, cada escrito que Claude armaba con los soportes se pegaba con
«✍ Corregir a mano», un grupo de renglones a la vez.

**Lo que se hizo.** Una herramienta nueva, `tools/pegar_escritos_en_el_motor.py`:
- lee un archivo con la factura, el número de la glosa del libro y un escrito por código
  de glosa (y, si hace falta, por observación de la entidad);
- guarda cada escrito en sus grupos de renglones con el mismo código del botón: pasa por
  los mismos frenos, va a los renglones gemelos y deja versión y renglón en Auditoría;
- si el grupo ya tiene ese escrito, solo lo vuelve a pasar por los frenos de hoy, que es
  lo que le hacía falta a la HUS0000566818;
- sin `--aplicar` solo muestra, grupo por grupo, qué haría y si quedaría LISTO o NO
  LISTO, y no guarda nada.

No toca, y dice por qué, los grupos con un renglón que ya tiene la decisión de la entidad
o la nota crédito, los que aceptaron plata (el escrito del archivo es de defensa), los ya
radicados y los que no tienen escrito todavía. Si la factura tiene más de una glosa del
libro y el archivo no dice cuál, para y las nombra: no adivina.

Para no copiar el código, lo que guardaba la ruta de «Corregir a mano» pasó a
`app/services/escrito_a_mano.py`. La ruta ahora solo recibe, valida y responde, y la
pantalla sigue recibiendo lo mismo.

**Prueba.** 20 pruebas nuevas en `tests/test_tools/test_pegar_escritos_en_el_motor.py`,
con una factura inventada. Pasan, y también las de la ruta y las de los renglones
gemelos. Falta el caso real: el ensayo con la HUS0000566818 (archivo
`escritos_HUS0000566818.json`, que se entregó por el chat), primero sin `--aplicar`.

#### PENDIENTE

- **Primer caso real:** correr el ensayo con la HUS0000566818 y mirar que diga «nada que
  hacer» o «pega el escrito» en cada grupo, con el veredicto esperado.
- Lo de la HUS0000566818 de antes sigue en pie: el «código 1065» del recuadro «Servicio
  objetado» y los grupos de «Analizar todos» (8 en vez de 3).

#### LO QUE SIGUE

- Con la HUS0000568783 y la PPL: Yesid corre «Analizar todos». Claude revisa los escritos
  con los soportes y arma el archivo, y Yesid corre un solo comando, primero el ensayo y
  después `--aplicar`.

#### CHANGELOG

- `app/services/escrito_a_mano.py` (nuevo): `dictamen_con_el_escrito()` arma el
  dictamen con el escrito y las normas nuevas, y `guardar()` guarda con frenos, gemelos,
  Auditoría y versión. `NoSeGuardo` lleva el código y el motivo, y `NO_CAMBIO` es el
  aviso de «el escrito no cambió».
- `app/api/routers/glosas.py`: `guardar_el_escrito_a_mano` llama al servicio. La
  respuesta es la misma.
- `tools/pegar_escritos_en_el_motor.py` (nuevo) y su prueba.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: «✍ Corregir a mano» dice lo del aviso de
  ubicación y nombra la herramienta.
