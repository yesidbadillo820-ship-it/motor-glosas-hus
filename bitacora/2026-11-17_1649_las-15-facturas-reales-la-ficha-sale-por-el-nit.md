### Las 15 facturas reales: la ficha de cada entidad sale por el NIT (17-11)

Yesid, el 17-11-2026, con el libro del día y 15 filas de la hoja INICIAL: «YA TENGO
LAS FACTURAS A TRABAJAR UNA DE CADA ENTIDAD PARA PROBAR TODO EL TRABAJO QUE SE ESTA
HACIENDO». Se trabajaron solo esas 15, no todo el libro: 13 entidades, 2.001
renglones de DGH y $ 293.737.971, que cuadran con la lista.

Se pasaron por el motor de prueba de la nube. Ese motor no tiene los contratos, las
tarifas ni los soportes del PC, y la IA es de mentira: sirve para ver el camino de
cada factura, no la calidad del escrito.

**Lo que hace el motor con cada una:**
- 2 no gastan IA: la de BOLIVAR es extemporánea (706 días) y sale con su texto
  fijo, ya calificada; la de PROTEGER sale con texto fijo.
- 6 las contesta la IA: ARL SURA, MUNDIAL, DISPENSARIO, SALUD MIA y las dos de
  FAMISANAR. La de FOMAG sale con texto fijo o con la IA, según el camino.
- 6 quedan para el gestor, porque piden soportes o son de alta cuantía: POSITIVA,
  SEGUROS DEL ESTADO, SANITAS, las dos de SALUD TOTAL y PPL 2024.

**Lo grave que salió: la pantalla mostraba el canal de otra entidad.** «Radicar
respuestas por entidad» decía, sin avisar:
- para SALUD TOTAL y para PROTEGER, el correo de CAPITAL SALUD;
- para MUNDIAL y para SEGUROS DEL ESTADO, el portal de AXA COLPATRIA.

El motor buscaba la ficha de la entidad contando palabras del nombre. «SOAT»,
«SUBSIDIADO» y «REGIMEN» son del plan, no de la entidad, y mandaban a la ficha de
otra. Estaba anotado desde el 06-11 («se equivoca en 39 de 189 nombres reales») y
solo se avisaba en «Subir Excel».

**El arreglo: la ficha sale por el NIT del pagador.** El export de DGH que viene en
el libro trae el NIT, la glosa lo guarda y la ficha también lo tiene. Medido con
los 32 nombres reales de los libros del 26-10 y del 17-11:
- 30 caen en su ficha, sin duda;
- 2 quedan «por confirmar», con el motivo en pantalla (ver PENDIENTE).

Sin NIT (un libro sin las hojas de DGH, una glosa vieja) se sigue buscando por el
nombre, ya sin esos errores: las palabras del plan no escogen ficha, y gana la
ficha cuyo nombre cabe entero en el de la entidad.

**Tres arreglos más que salieron de las 15:**
- **La ARL de SURA se guardaba como «SURA EPS»**, porque «SURA» está dentro de
  «SURAMERICANA». Con ese nombre el motor no la trataba como aseguradora. Ahora
  conserva su nombre. El SOAT del mismo grupo tenía el mismo problema.
- **FOMAG salía como «portal sin robot»** en «Radicar respuestas», y no dejaba
  mandar sus glosas al libro: la bandeja la muestra con el nombre de la
  fiduciaria, que no dice «FOMAG».
- **FAMISANAR ya no queda «por confirmar»:** tiene dos fichas con el mismo NIT y
  solo una dice por dónde se contestan las glosas (por correo, como en P-160).

La pantalla ahora dice de qué ficha salió cada canal. En «Subir Excel», las
incidencias de ficha bajaron de 5 a 2 con estas 15, y la de «entidad sin canal»
desapareció. Esa incidencia ya no dice «la arregla el motor (código)» sino «una
persona»: lo que queda se corrige en la ficha de entidades.

Cómo se comprobó: 76 pruebas nuevas, que fallan en 61 casos con el motor de antes,
y en el navegador, con las 15 facturas reales en el motor de prueba.

#### PENDIENTE

- **P-223, lo decide Yesid:**
  - PROTEGER EPS trae el NIT de la ficha «CAJACOPI EPS S.A.S.»; la ficha
    «PROTEGER» está vacía. ¿Es la misma entidad y se contesta a ese correo?
  - PPL 2024 trae el NIT de la fiduciaria, el mismo de FOMAG, y solo hay ficha de
    FOMAG. ¿Por dónde se contestan las glosas de PPL?
- **P-224, lo decide Yesid:** BOLIVAR y DISPENSARIO vienen marcadas como
  devolución («S») en el libro y el motor las contesta como glosa.
- **La IA de pago para las 15** (Yesid: «PASA ESTAS 15 POR LA IA DE PAGO PARA QUE
  SU RESPUESTA SEA MAS CERTERA»). Desde la nube no se pudo: no hay claves ni
  contratos. Queda anotado en P-200, con la cuenta en dólares.
- Las glosas de la ARL de SURA que ya están en la base del PC siguen diciendo
  «SURA EPS» hasta que se vuelva a importar su libro.
- Sin NIT, «SURA EPS» sigue cayendo en la ficha de riesgos profesionales, que no
  tiene canal: la ficha de la EPS no dice «SURA». Con NIT sale bien.

#### LO QUE SIGUE

- La acción «Re-analizar con la IA de pago», solo para administración y con el
  costo a la vista antes de gastar.
- En el PC: correr las 15 en el motor de verdad, con sus contratos y soportes.

#### CHANGELOG

- `app/services/radicacion_entidades.py`: `buscar_ficha(entidad, nit, otros_nombres,
  para=)`, `_fichas_del_nit`, `_entre_las_de_un_nit`, `_las_de_un_nombre`,
  `_por_el_nombre` y `canal_de_un_grupo`. `canal_de` recibe el NIT y devuelve
  `hallada_por`, `por_confirmar`, `candidatas` y `motivo`. `resumen` y `lote` le
  pasan el `tercero_nit` y los nombres de las glosas del grupo.
- `app/services/entrada_unica.py`: el concepto guarda el NIT y el nombre del
  pagador; `_canal` deja de tener su propia cuenta de palabras; la regla
  `FICHA_AMBIGUA` pasa de CODIGO a HUMANA.
- `app/services/recepcion_service.py`: `_normalizar_eps_canonica` no llama «SURA
  EPS» a lo que dice SEGUROS, ARL, SOAT o RIESGOS.
- `static/v2/v2-radicacion.js` y `static/v2/v2.css`: la etiqueta «Por confirmar»,
  el renglón «Ficha: …» y el motivo en el detalle.
- Pruebas: `tests/test_services/test_la_ficha_sale_por_el_nit.py` (68) y
  `tests/test_frontend/test_radicar_respuestas_dice_la_duda_de_la_ficha.py` (8).
- Los libros reales no se versionan: de ellos solo salieron nombres y NIT de
  entidades para las pruebas.
