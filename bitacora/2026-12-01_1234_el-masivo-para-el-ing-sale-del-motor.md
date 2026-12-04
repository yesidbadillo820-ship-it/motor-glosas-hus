### El MASIVO para el Ing. Nelson sale del motor (01-12)

**01-12-2026.** Yesid, con las fotos de «Historial»: «RECUERDA LO QUE HEMOS ECHO CUANDO
TENEMOS QUE ENVIAR EL MASIVO A EL ING DE TRAMITE CON LA RESPUESTA AL DIA DE HOY». Luego:
«SI SE PODRIA COLOCAR ESE EXPORT CON LOS OID EN EL MOTOR». Se le propuso un botón en cada
libro de «Subir Excel», y contestó: «dale, hágalo primero y después la 3».

**Por qué se podía.** El libro GLOSAS_Y_DEVOLUCIONES que manda Cartera trae, en sus hojas
I y R, el export de SEGUIMIENTO de DGH con el Oid de cada concepto. El motor guarda ese
libro al subirlo (los últimos 50). También guarda el Oid de cada concepto al importarlo a
la bandeja. Faltaba juntar las dos cosas. Hasta hoy el masivo se armaba en el chat con
`tools/masivo_tramites_dgh.py` (el del Dispensario del 23-11).

**Lo que se hizo.**
- **«⬇ MASIVO para el Ing.»**, al pie de «Cómo va cada entidad» de cada libro. Es para la
  coordinación. Pide la FECHA DE CARGUE, que trae la de hoy, y baja un ZIP con:
  - `MASIVO <ENTIDAD> <ddmmaaaa>.xlsx` por entidad, como el de CO-26:
    - la hoja `CRRPSEGUIMIENTORECEPCIONOBJECIO`, con los renglones de las hojas I y R tal
      cual;
    - más FECHA DE CARGUE, CODIGO RESPUESTA, VALOR ACEPTADO en 0 y OBSERVACION;
    - máximo 400 facturas por archivo, sin partir ninguna (CO-27);
  - el correo para el Ing. Nelson de cada entidad (CO-30);
  - `MASIVO <ddmmaaaa> - REVISAR (no se sube).xlsx`, con lo que no va, renglón por
    renglón, con su motivo y la respuesta del motor cuando la hay;
  - un LEAME, que dice qué es cada archivo, de dónde salió y cómo se comprobó.
- **«MASIVO con un export»**, arriba, para las glosas que no entraron por «Subir Excel»:
  se sube el export de SEGUIMIENTO de DGH, y sale lo mismo.
- **La respuesta de cada renglón** es la que tiene el motor para su Oid:
  - es la misma del PDF radicable y del robot de los portales;
  - va limpia, como en el Formato DGH;
  - sin código guardado ni en el escrito, va RE9901 (DGH-18).
- **Cada archivo se vuelve a leer al escribirlo.** Las columnas del export no deben
  cambiar, las cuatro del cargue deben ir llenas y ningún Oid puede repetirse. Si algo
  no cuadra, el LEAME y el aviso de la pantalla dicen «no lo mande así».
- **Lo que salió queda anotado en el proceso**, con su línea en el historial. El
  siguiente MASIVO del mismo libro no repite esas facturas, salvo que se marque
  «Incluir también las que ya salieron», por ejemplo si el cargue falló.

**Lo propuso Claude, y queda en el registro como P-276 hasta que Yesid lo confirme.**
- **Una factura va solo si todos sus renglones están listos.** Si a uno le falta algo,
  toda la factura queda en el REVISAR. Es «una factura no se parte» (CO-27), y lo que va
  a medias se termina a mano (DS-28).
- **Listo** es: radicada, respondida, LISTO, o el texto fijo de la ratificada o de la
  extemporánea. NO LISTO, sin calificar, sin respuesta, cerrada o sin importar no van.
- **La calidad (CL) a tiempo no va.** Queda en el REVISAR, con el texto que tenga el
  motor. MG-26 dice que en el MASIVO va la respuesta de la médica, y DS-28 que la
  factura que las médicas ya trabajaron en DGH no va. Desde el motor no se pueden
  cumplir las dos, porque no se ve DGH. Decide él.
- **Lo que acepta plata o trae otro código** que no sea RE9901 o RE9502 va a mano: el
  masivo va con aceptado 0 (CO-28).
- Lo que ya salió no se repite, como se dijo arriba.

**Algo que se vio en el código y se dice (mandamiento 8).** El Formato DGH limpia el
escrito de cada concepto con la glosa del libro (`exportar_dgh.generar_filas_dgh`). Si
esa glosa entró como ratificada y un concepto se contestó después en «Analizar», el
Formato DGH le pondría el texto fijo de la ratificada, y no la respuesta del concepto.
Se ve leyendo el código; no se probó con un caso real. El masivo no tiene ese problema,
porque limpia cada escrito con la glosa que lo contestó. El Formato DGH no se tocó,
porque no era el pedido. Queda en PENDIENTE.

**La batería local** (`bash scripts/verificar.sh`, Python 3.11.18, sobre la base 11168928)
salió **VERDE**: 35.037 pruebas pasan, 59 saltadas y 0 fallas, más las 297 del juego
dorado. Tardó 18 minutos.

#### PENDIENTE
- **Yesid:** fusionar el PR y correr `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (PowerShell normal, sin administrador, sin bots corriendo).
- **La primera vez, un caso real (mandamiento 12):** bajar el MASIVO de un libro ya
  trabajado y compararlo con uno que se haya mandado al Ing.:
  - que sean las mismas 34 columnas y la misma hoja;
  - que cada Oid lleve la respuesta que se dio;
  - que el REVISAR diga por qué quedó afuera lo que no va.

  Si el libro trae otras columnas, el LEAME lo avisa.
- **Que Yesid confirme P-276:** la factura completa, la calidad al REVISAR y que no se
  repita lo que ya salió.
- **Revisar si el Formato DGH debe limpiar el escrito de cada concepto con la glosa que
  lo contestó**, como el masivo. Con una glosa ratificada que tenga un concepto
  contestado en «Analizar», hoy saldría el texto fijo.

#### LO QUE SIGUE
- La 3 del 01-12: radicar por entidad (todo lo LISTO de una entidad, con un GI, en un
  paso), con su piloto y la orden de Yesid.

#### CHANGELOG
- `app/services/masivo_del_ing.py` (nuevo). Lee el export (`leer_export`), busca la
  respuesta de cada Oid en pocas consultas (`respuestas_por_oid`) y decide qué va
  (`calificar`). Arma los archivos (`armar`, `escribir_masivo`), los vuelve a leer
  (`comprobar`), escribe el correo de CO-30, el REVISAR y el LEAME, y empaca el ZIP.
  Lo que salió queda en el proceso (`masivos_del_ing`) y en su historial (`MASIVO_ING`).
- `app/services/respuesta_del_concepto.py`: la elección del escrito, el código y lo
  aceptado de cada renglón pasó a `escritos_de_los_renglones`, sin ir a la base. La
  usan `renglones_para_el_portal` (el robot de los portales, sin cambios) y el masivo.
- `app/services/procesos_entrada.py`: el detalle del proceso dice qué MASIVO salieron,
  sin la lista de facturas.
- `app/api/routers/entrada_unica.py`: `POST /entrada-unica/procesos/{id}/masivo-del-ing`
  y `POST /entrada-unica/masivo-del-ing`, con lo que trae el ZIP en las cabeceras
  `X-Masivo-*`.
- `static/v2/v2-entrada.js`: los dos botones, la ventana y el aviso al bajarlo.
- `docs/ENTRADA_UNICA.md`: la sección del masivo.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-276.
- Pruebas: `tests/test_services/test_masivo_del_ing.py` (15),
  `tests/test_api/test_masivo_del_ing_api.py` (6) y
  `tests/test_frontend/test_subir_excel_masivo_del_ing.py` (6).
