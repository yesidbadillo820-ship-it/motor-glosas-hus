### G-73 grupo E lote 6: las fechas nuevas que vuelven extemporánea una glosa contestada (09-12)

Del grupo E del informe, Yesid escribió el 09-12-2026: «E: de acuerdo con la propuesta
de cada una». Para P-92 la propuesta era: «Manda el guardado y se muestra el cambio (hoy),
y que también se avise cuando unas fechas nuevas la vuelven extemporánea». Este lote hace
la segunda mitad. Va en la rama `opencode/g73-grupo-e-lote-6`, con su PR en borrador
contra `motor-glosas`.

**Cómo salió.** Al cotejar uno por uno los 32 puntos del grupo E con los lotes E1 a E5,
P-92 era el único que pedía algo nuevo y no estaba en ninguno. En el registro no llevaba
la marca «Falta hacerlo», como los otros que piden obra. Con los grupos R y B se hizo el
mismo cotejo:
- del R, los 33 que piden obra van en los lotes R1 a R8, y los otros 21 dicen «se queda
  así»;
- del B, los 19 que pedían obra ya se fusionaron (#1462, #1464, #1465 y #1467).

**Lo que pasaba.** El plazo de la entidad para glosar se cuenta entre la FECHA
RADICACION y la FECHA DOCUMENTO DGH: si pasan más de 20 días hábiles, la glosa es
extemporánea. Al volver a subir la recepción:
- si Cartera solo había corregido una de esas dos fechas, la fila se tomaba como repetida
  y la corrección no entraba. El «duplicado exacto» miraba el valor, la FECHA RECEPCION
  y el consecutivo, pero no esas dos fechas. La prueba que ya existía para la
  extemporánea cambiaba también la FECHA RECEPCION, y por eso no se veía;
- si la fila sí entraba por otra corrección, la glosa ya contestada recibía las fechas
  nuevas sin que nada lo dijera. Eso pasaba aunque con ellas quedara extemporánea y su
  respuesta no lo alegara.

**Lo que hay ahora.**
- La fila con otra FECHA RADICACION o con otra FECHA DOCUMENTO DGH ya no es repetida.
  Una celda vacía no cuenta como cambio, porque no borra lo guardado.
- La glosa ya contestada recibe las fechas nuevas, y su respuesta, lo aceptado y el
  estado no se tocan, como antes.
- Si con las fechas nuevas la glosa pasa de los 20 días y su respuesta no lo alega,
  «Importar recepción» lo dice en ámbar. Muestra la factura, los días de antes y los de
  ahora, las dos fechas y cómo está la glosa: «Con las fechas nuevas, una glosa ya
  contestada queda extemporánea: revísela». La respuesta no alega la extemporaneidad si
  no tiene el código RE9502 ni el estado EXTEMPORANEA. La respuesta no cambia sola.
- La glosa que nadie ha contestado se rehace como siempre:
  - si con las fechas nuevas pasa de los 20 días, queda EXTEMPORANEA con su texto fijo;
  - si ya no pasa, vuelve a quedar pendiente.

**Lo propuso Claude** (P-92 no lo precisaba), y va así en el PR:
- que cuente como corrección cambiar solo una de las dos fechas. Sin eso, el aviso casi
  nunca habría salido, porque la corrección más común era justo la que no entraba;
- no avisar en tres casos:
  - si la respuesta ya alega la extemporaneidad;
  - si con las fechas guardadas ya pasaba de los 20 días, porque entonces no son las
    nuevas las que la vuelven extemporánea;
  - si la glosa es ratificada, porque su plazo no se cuenta con esas dos fechas.

**Cómo se comprobó.**
- 31 pruebas nuevas: la importación de verdad, las dos funciones por dentro y la pantalla
  corrida con Node.
- Sin el arreglo, 15 de ellas fallan. Las 4 que pasan igual son las que no dependen de
  él: el mismo archivo, la celda vacía, la hoja R y el calendario.
- Las 80 pruebas que ya tocaban la importación de recepción siguen bien: pasan 1.780 y se
  saltan 25.

#### PENDIENTE
- **Probarlo con un libro real de Cartera en el PC**: volver a subir uno con una FECHA
  RADICACION corregida y mirar el aviso. Para eso hace falta la orden de Yesid y que el
  lote esté fusionado.
- **La pregunta para Yesid: el caso al revés.** Una glosa contestada como extemporánea
  (RE9502) puede quedar a tiempo con las fechas nuevas. En ese caso la respuesta alega
  algo que ya no es cierto, y no se avisa, porque P-92 pide solo la dirección de ida.
  ¿Se avisa también?
- **El registro:** cuando se fusione el PR, P-92 pasa a hecho, como los demás de G-73.
  Mientras tanto no se toca.

#### LO QUE SIGUE
- La batería de este lote, el push y el PR en borrador.

#### CHANGELOG
- `app/services/recepcion_service.py`:
  - funciones nuevas `fechas_del_plazo_cambiaron` y `extemporanea_por_las_fechas_nuevas`,
    que comparan el día, no la hora ni la zona;
  - el duplicado exacto también pide las mismas fechas de radicación y del DGH;
  - `registrar_contestada_para_revisar` trae el motivo «extemporanea», con los días de
    antes y de ahora y las dos fechas, y su frase en `advertencias`.
- `static/importar-recepcion.html`: el grupo nuevo en `htmlContestadasParaRevisar`, en
  singular y en plural, con todo escapado.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: el renglón del resumen y el apartado «Cuando se
  vuelve a subir el archivo con una celda corregida» (3.10).
- Prueba nueva: `tests/test_api/test_las_fechas_nuevas_la_vuelven_extemporanea.py` (31).
- `tests/test_frontend/test_glosin_el_robotcito.py`: la prueba de DAN acepta también el saludo de
  la madrugada («¡Trabajando temprano», de 0 a 5 de Bogotá). No es de este lote: con solo
  tres saludos, la batería salía ROJA en cualquier rama que corriera a esa hora (le pasó
  a R8 a las 00:0x). El mismo arreglo, idéntico, va en R8, E5 y E6.
