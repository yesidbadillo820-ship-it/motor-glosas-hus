### G-73 grupo E, lote 4: los robots cuadran, avisan y cuentan como se decidió (09-12)

Del grupo E del informe, Yesid escribió el 09-12-2026: «E: de acuerdo con la propuesta
de cada una». Este lote hace siete de los ocho puntos de E que tocan los robots de
`tools/`. El octavo, P-263 (GENESIS desde la ventana, como Horus), va en su propio lote.
Rama `opencode/g73-grupo-e-lote-4`, PR en borrador contra `motor-glosas`.

**P-81 · SALUD TOTAL: el código de 4 caracteres se completa con «01».** En el lote del
13-10 vino TA02, SO34 y CO07. Yesid los completaba a mano (TA0201…) y DGH los aceptó.
Ahora el bot lo hace, con la misma regla de SAVIA (P-22), que quedó una sola vez en el
motor común. El que ya viene de 6, o no tiene la forma de dos letras y dos números, se
deja tal cual.

**P-197 · El control del mes no sobrescribe lo que otro ya llenó.** Ya era así:
- se llena solo la celda vacía de las facturas del responsable;
- las de otro gestor no se tocan;
- las tres de MUTUAL con el GI-19-5650-2026 «se quedan».

Lo nuevo es que el informe dice cuáles son y qué traen, y no solo cuántas. Por ejemplo:
«HUS572027: a nombre de KAREN ORTIZ (ya trae GI-19-5650-2026)».

**P-09 · El reporte del robot de VCO dice qué códigos sí ofrece el portal.** Cuando el
desplegable no trae el código (RE9901 con la HUS555848, RE9502 con la HUS570220), el
robot sigue sin escoger otro. Ahora la columna «detalle» del reporte trae la lista de lo
que ofrece el portal. Antes salía solo en la consola.

**P-16 · La lista de nombres equivalentes.** Son las cuatro que aprobó Yesid:
- SODIO CLORURO = SOLUCIÓN SALINA;
- PARACETAMOL = ACETAMINOFÉN;
- METAMIZOL = DIPIRONA;
- COLECALCIFEROL = VITAMINA D3.

El cruce de todos los bots de OBJECIONES las lee como el mismo nombre. Antes quedaban
en MEDIA o en REVISAR, y ahora cruzan por el nombre. Una pareja nueva entra solo con su
aprobación, y una prueba cuenta las cuatro.

**Lo que no cuadraba, y se arregló de raíz (regla 6).** Al probar P-16 salió un
problema de antes. Cuando dos servicios DISTINTOS de la factura valen lo mismo y el nombre
se parece igual a los dos, el motor común escogía el primero de la lista: lo dejaba en
MEDIA y sin aviso. Pasaba con la bolsa de 100 ml y la de 500 ml de «SOLUCION SALINA».
La regla 6 dice que en ese caso no se adivina. Ahora el cruce no lo resuelve, y el bot lo
completa y lo marca en REVISAR, con la pista de entre cuáles. El mismo servicio bajo dos
códigos (mismo nombre en el DGH) no es un empate: se sigue repartiendo como antes. Dos
pruebas de FAMILIAR usaban justo un sinónimo de la lista para probar «el nombre no
decide». Se cambiaron por un nombre que la lista no tiene, para que sigan probando lo
mismo, y se agregaron las dos de la lista.

**P-04 · «Objeciones DGH» avisa si el total no cuadra.** Si el archivo para el DGH no
suma lo que trae la entidad, la tarjeta del resultado dice cuánto faltan o sobran.
Cuenta también lo que quedó a la vista en «Para revisar» (los dobles de FAMISANAR, las
ratificaciones de MUNDIAL). Solo avisa: no cambia ningún valor.

En EMSSANAR, el «NO CUADRA» de cada PDF contra su encabezado sale ahora en pantalla, no
solo en la consola.

**P-19 · Las otras hojas y las celdas combinadas.** El bot sigue tomando las glosas de
una sola hoja. Pero la pantalla avisa en dos casos:
- el Excel de la entidad trae otras hojas con datos (con cuántos renglones tiene cada una);
- una hoja tiene celdas combinadas hacia abajo.

No cambia lo que entra. Las celdas combinadas de una sola fila (un título) no se
avisan. En EMSSANAR, el PDF repetido de la misma factura ya no se descarta callado.

**P-172 · COOSALUD: hasta la recepción del paquete.** La factura sin la cuenta de la hoja
de Cartera (no está, o está sin días ni FECHA RECEPCION, como la de la BD) se cuenta desde
su radicación hasta la recepción del paquete, y no hasta la fecha de cada glosa. Así lo
hacen los tres que cuentan, con la misma regla:
- la planilla de VCO del PC (`consolidar_coosalud.py`);
- el MASIVO de DGH (`respuesta_tramites_dgh.py`);
- el paquete del motor.

La fecha sale de uno de dos lados:
- se da a mano, con `--recepcion-paquete DD/MM/AAAA`;
- o se toma la FECHA RECEPCION que más se repite en la hoja para las demás facturas del
  paquete.

Lo segundo es una deducción de Claude, y el aviso dice cuál fecha tomó y de dónde. Si
no hay ninguna, cuenta como antes y pide la fecha. El LOTE 03 se deja como salió.

#### PENDIENTE
- **P-263 · GENESIS desde la ventana de «Marcar radicada», como Horus.** Va en su propio
  lote: robot, motor y ventana.
- P-172: comprobar con el próximo paquete real de COOSALUD que la fecha que toma el bot es
  la de la recepción del paquete.
- P-16: la lista crece solo con las parejas que apruebe Yesid.

#### LO QUE SIGUE
- La batería de este lote, el push y el PR en borrador.

#### CHANGELOG
- `tools/_cruce_dgh.py`:
  - `completar_codigo_de_cuatro` (P-81);
  - `NOMBRES_EQUIVALENTES` en `norm_desc` (P-16);
  - en `resolver_servicio`, el empate de servicios distintos queda sin cruce (regla 6);
  - `aviso_del_total` (P-04) y `avisos_del_libro` (P-19).
- `tools/organizar_objeciones_saludtotal.py`: completa el código (P-81).
- `tools/organizar_objeciones_savia.py`: usa la regla común (sin cambio de lo que hace).
- `tools/carpeta_gi_gr.py`: el informe del control nombra las facturas con otro GI o de
  otro gestor (P-197).
- `tools/responder_glosas_coosalud.py`: `motivo_sin_el_codigo` (P-09).
- `tools/consolidar_coosalud.py`:
  - `recepciones_de_la_hoja`, `recepcion_del_paquete` y `lineas_de_la_recepcion_del_paquete`;
  - en `generar_respuestas_glosas`, `recepciones` y `recepcion_paquete`;
  - la opción `--recepcion-paquete` (P-172).
- `tools/respuesta_tramites_dgh.py`: `--recepcion-paquete` y la misma cuenta (P-172).
- `app/services/paquete_coosalud.py`: la recepción del paquete sale de los libros de Cartera
  y el aviso va al resumen (P-172).
- `app/services/objeciones_dgh_service.py`: el total contra lo leído (P-04), las hojas y
  las celdas combinadas (P-19), y el «NO CUADRA» y el PDF repetido de EMSSANAR.
- Docs:
  - `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`, 3.8: los avisos nuevos;
  - `docs/CONTEXTO_COOSALUD.md` y `tools/README_consolidar_coosalud.md`: P-172.
- Pruebas nuevas:
  - `test_saludtotal_completa_el_codigo_de_cuatro.py`;
  - `test_coosalud_reporte_dice_lo_que_ofrece_vco.py`;
  - `test_cruce_nombres_equivalentes.py`;
  - `test_el_total_cuadra_y_las_hojas_se_avisan.py`;
  - `test_coosalud_hasta_la_recepcion_del_paquete.py`;
  - una de P-197 en `test_carpeta_gi_gr.py`;
  - dos de la lista en `test_organizar_objeciones_familiar.py`.
- Pruebas ajustadas: dos de FAMILIAR que usaban un sinónimo que ahora está en la lista.
