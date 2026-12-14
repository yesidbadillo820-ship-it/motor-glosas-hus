### POLICÍA NACIONAL: OBJECIONES para DGH por consola y en la pantalla (14-12)

**Qué se pidió.** Yesid mandó dos archivos: la certificación de auditoría
médica de la POLICÍA NACIONAL, del radicado 4436 del 04-12-2026 (formato
1LF-FR-0131, hoja «CONTRATOS»), y el export de servicios del DGH.
Pidió tres cosas:

- «vamos a trabajr esta que es de policia»;
- «pasamelo»: el archivo;
- «coloca todas estas configuraciones para que se pueda hacer desde el motor de
  glosas»: que lo mismo se pueda hacer desde la pantalla.

Era la primera vez que llegaba esta entidad. Según la regla DGH-16, una entidad
nueva lleva su propio bot, armado con el lote real que trajo.

**Lo que se entregó del lote 4436:**

- `OBJECIONES_POLICIA_04122026.xlsx` (el que se sube): 19 renglones de 12
  facturas, por $1.934.400. Cuadra con el total de la certificación. Todas las
  celdas obligatorias quedaron llenas y las reglas fijas se comprobaron sobre el
  archivo terminado.
- `CRUCE_POLICIA_04122026.xlsx` (el respaldo): los 19 cruzaron en confianza
  ALTA. Queda un solo renglón en `REVISAR`: la factura HUS0000604016. Su texto
  dice «* 5 = $43.800», pero 21.900 × 5 = 109.500; los $43.800 son 2 días, y la
  factura tiene 2. El renglón lleva lo que dice la columna VR. GLOSA, sin
  cambiarlo.
- El LEEME del lote.

**Cómo arma el archivo el bot** (`tools/organizar_objeciones_policia.py`):

- **Una glosa por renglón.** Cada glosa que nombra el MOTIVO (TA0101, FA0602…)
  va en su propio renglón.
- **La hoja de gastos (FA0602), ítem por ítem.** Cada ítem va con su código del
  DGH, pero solo si las piezas suman lo de la columna VR. GLOSA. Si no suman, o
  si quedó un renglón que no se pudo leer, la factura va en un solo renglón con
  el valor de la columna y un aviso.
- **Códigos mal escritos.** La Policía escribió FMQ01114 y FMQ01113, y en el DGH
  son FMQ0114 y FMQ0113, con el mismo nombre y el mismo valor. Va el código del
  DGH, y el aviso dice cuál se cambió por cuál.
- **La «H» del código.** Las líneas 129A02H están en el DGH como 129A02. Va el
  del DGH, también con aviso.
- **Lo que no se cambia.** Nunca se cambian los valores. El SLNSERPRO sale
  siempre del DGH de esa misma factura; nunca se inventa y nunca queda vacío.

**En la pantalla «Objeciones DGH».** La pantalla reconoce la certificación por
su membrete («POLICÍA NACIONAL», «CERTIFICACIÓN DE AUDITORÍA MÉDICA»), aunque
el primer renglón venga en blanco, y saca los mismos dos archivos con el mismo
cruce. Comprobado con los archivos reales: 19 renglones, $1.934.400, las reglas
en verde y el mismo archivo que sale por consola. La única diferencia es la
fecha del nombre. La pantalla pone la del cargue (G-01, por ejemplo
`OBJECIONES_POLICIA_14122026.xlsx`), y la consola pone la del lote
(`04122026`).

**Lo que la hacía lenta.** La certificación trae pegada, de 86,8 MB, una copia
de otro libro de Excel con el que estaba vinculada. Abrirla con el vínculo
tomaba 13 segundos. En la pantalla, reconocerla tardaba 24,7 s y armar el
archivo, 75,1 s. Ahora se abre sin el vínculo en tres lugares: en el bot, en la
lectura de encabezados de la pantalla y en el aviso de celdas combinadas del
motor común. Con eso, reconocerla tarda 0,15 s y armar el archivo, 18,1 s. Casi
todo ese tiempo es leer el export del DGH, que trae 195.000 renglones. El
archivo que sale es el mismo. Una prueba con un vínculo roto comprueba que ya
no se intenta abrir.

#### PENDIENTE

- **Subir a DGH** `OBJECIONES_POLICIA_04122026.xlsx` y contar qué respondió.
- **P-324:** ¿la hoja de gastos va ítem por ítem, como quedó, o en un solo
  renglón por glosa? Lo propuso Claude; Yesid decide.
- **P-325:** el aviso de celdas combinadas también nombra las del membrete
  (D1:K2, D3:K4, L1:M3), y eso es ruido. La propuesta es avisar solo por las
  que tocan la tabla. Toca el motor común, así que necesita el visto bueno de
  la regla DGH-17.
- **La diferencia de tarifa del TA0101:** aceptarla o no es decisión del
  auditor.
- **El trámite** (las respuestas a la Policía) viene después.

#### LO QUE SIGUE

Cuando se fusione el PR, la pantalla queda lista en el PC de cartera con el
autodespliegue. Si se necesita ya, se corre con la sesión normal, sin
administrador:

```
cd C:\motor-glosas\repo
tools\autodeploy_motor_local.cmd YA
```

#### CHANGELOG

- `tools/organizar_objeciones_policia.py` (nuevo): el bot por consola, con
  `--entrada`, `--servicios-dgh`, `--salida`, `--reporte-cruce` y `--fecha`.
- `app/services/objeciones_dgh_service.py`:
  - la entidad `policia`;
  - el reconocimiento por membrete antes del aviso de «archivo vacío»;
  - `_filas_policia`;
  - `keep_links=False` al leer los encabezados.
- `tools/_cruce_dgh.py`: `avisos_del_libro` abre el libro con
  `keep_links=False`. Solo cambia la velocidad, no el criterio.
- Pruebas:
  - `tests/test_tools/test_organizar_objeciones_policia.py` (nuevo, 30
    pruebas);
  - 5 más en `tests/test_services/test_objeciones_dgh_service.py`: reconoce la
    certificación, no le quita el archivo a otra entidad, lee una certificación
    con un vínculo roto y la arma de punta a punta.
  - corridas juntas con `-n 4`, las del bot y todas las del servicio de la
    pantalla: 116 pasaron.
- Verificador completo (`bash scripts/verificar.sh`), con todo lo de esta
  sesión: **VERDE**, 40.333 pruebas pasaron y 259 se saltaron, en 18 min 45 s.
- El mismo verificador después de traer `motor-glosas` al día (con el #1523 y
  el #1525): **VERDE**, 40.475 pruebas pasaron y 259 se saltaron, en 21 min
  46 s.
- Documentos:
  - `docs/DECISIONES_DEL_AUDITOR.md`: la Policía en DGH-16, más P-324 y P-325;
  - `docs/OBJECIONES_DGH_WEB.md`: el renglón de la Policía.
