### NUEVA EPS: el último día de cada mes en el listado de lotes (03-12)

**Qué se vio.** El robot de certificados filtra Mis Radicaciones mes por mes, del día 1
al último. Se le pidió a Yesid un comando que mira, en lo que el robot ya anotó, cuántos
lotes hay del último día de cada mes. Lo que salió, con las tres cuentas (1.300, 3.048 y
3.323 lotes; 7.671 en total):

- cada mes cuadra: los lotes listados son los que tienen fecha de ese mes;
- **ningún lote cae en el último día de ningún mes**, en los 46 meses con lotes. Tampoco
  hay ninguno del 3 de diciembre, el día en que se listó;
- el día 1 sí trae muchos: hasta 65 lotes el 1 de diciembre de 2026 en una sola cuenta.

Nueve de esos fines de mes son días hábiles. Es lo que pasa si el «Hasta» del portal
compara contra las 00:00 de ese día y lo deja por fuera. No está probado: también puede
ser que a fin de mes no se radique. Pero si es lo primero, a las tres cuentas les faltan
los lotes del último día de cada mes.

**Qué se hizo (versión 03-12-2026-E del robot).**
- **Cada mes se filtra hasta el día siguiente a su último día.** Así el mes sale completo
  de las dos formas. Si el portal sí incluye el «Hasta», llegan además los lotes del día
  1 del mes siguiente, que se anotan una sola vez y se cuentan con su mes.
- **El robot dice si el portal incluye o no ese día.** Lo deduce de lo que el portal
  devuelve: si los lotes del día 1 de un mes solo salen al filtrar ese mes, y no al
  filtrar el anterior hasta ese día, el «Hasta» no lo incluye. Queda en el registro y en
  el avance (`hasta_incluye_el_dia`).
- **Los meses listados por una versión anterior se vuelven a filtrar solos**, sin
  `--relistar`: el avance marca cada mes listado con el día de más.
- **El mes en curso se pide hasta mañana.** Si el portal no lo acepta (un cartel, el
  campo que devuelve la fecha, una página de error), se filtra hasta hoy, como antes.
- **Una página de error no es «0 lotes».** Si al filtrar no aparece la tabla de lotes, el
  mes no se da por revisado y se vuelve a filtrar en la próxima corrida. Antes quedaba
  anotado con cero.

**Qué quedó comprobado y qué no.**
- Comprobado aquí: con un portal de pruebas que no incluye el «Hasta», la versión
  anterior pierde los lotes del último día y la nueva no. Con uno que sí lo incluye, nada
  se baja dos veces.
- Sin comprobar: cuál de las dos formas es la del portal de verdad. Lo dirá el robot al
  volver a listar. Tampoco se sabe qué hace el portal con un «Hasta» de mañana.

#### PENDIENTE

- **En el PC:** volver a correr `--todos` en cada cuenta con la versión E. Vuelve a
  filtrar todos los meses (unos 2 minutos por cuenta), dice si el «Hasta» incluye el día
  y baja solo los lotes que falten. Después, el consolidado.
- **Los lotes de hoy:** si el portal no incluye el «Hasta» y tampoco acepta la fecha de
  mañana, los lotes del día de la corrida salen al correr otro día.

#### LO QUE SIGUE

- Mirar lo que diga el robot al volver a listar las tres cuentas: si faltaban lotes del
  último día, cuántos eran.

#### CHANGELOG

- `tools/descargar_certificados_nueva_eps.py` (versión 03-12-2026-E):
  - `filtrar(..., hasta=)` y `filtrar_con_un_dia_de_mas`; `Filtrado.hasta` y `tope`;
    `dia_de`;
  - `PistaDelHasta` («si», «no», «a medias»);
  - `listar` cuenta en cada mes solo sus lotes, sin repetidos;
  - `Avance.mes_listado` marca `dia_de_mas`, y `falta_listar` vuelve a listar el mes que
    no la tiene;
  - `filtrar` vuelve a Mis Radicaciones si la pantalla ya no es esa; `listar_periodo` deja
    con dudas el mes sin tabla de lotes.
- `tools/LEEME_certificados_nueva_eps.txt`: versión E y lo del día de más.
- `tests/test_tools/test_certificados_nueva_eps.py`: el portal de pruebas con el «Hasta»
  que no incluye el día y con el que no acepta mañana; pruebas sin navegador del listado.
