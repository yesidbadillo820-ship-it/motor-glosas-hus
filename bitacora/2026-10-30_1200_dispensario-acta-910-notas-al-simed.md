### Dispensario: acta 910 y sus 6 notas para el SIMED (30-10)

**Qué llegó.** Yesid mandó el acta N° 910 (ESE HUS – Dispensario BGA, del
29-10-2026) y 6 PDF de notas crédito:
`D:\USUARIO CARTERA\Downloads\NC277060.pdf`, `NC277064`, `NC277065`,
`NC277115`, `NC277116` y `NC248222`. Pidió subir las facturas a la página y
cargarles las notas.

**El acta:** 6 facturas en 86 renglones, por $46.864.446. La IPS acepta
$11.829.726 y la entidad levanta $35.034.720; no hay nada ratificado ni por
refacturar. El área anotó la nota a la derecha de cada factura:

| Factura | Acepta la IPS | Nota en el acta |
|---|---|---|
| HUS0000486731 | $227.055 | 248222 |
| HUS0000523846 | $3.871.287 | 277060 |
| HUS0000523847 | $1.051.720 | 277064 |
| HUS0000523882 | $1.399.011 | 277065 |
| HUS0000523897 | $443.987 | 277115 |
| HUS0000524009 | $4.836.666 | 277116 |

- **El número que anotó el área no es la Nota Electrónica.** El 14-10 la Nota
  Electrónica ya iba en la NCDGH336292, y estas notas son de finales de
  octubre: el 277060 tiene que ser el número interno del CRRP. Es la trampa
  de DS-25. El número que va al SIMED se saca del contenido del PDF.
- **La 248222 es de abril.** El acta dice que esa factura ya se aceptó en el
  trámite inicial N° 165334 del 20-04-2026, con esa nota.
- **Las hojas GLOSAS y TRAMITES del mismo libro son de otra acta:** las 147
  facturas del acta 879. Ninguna de las 6 está ahí, así que se trabajó solo la
  hoja ACTA.

**Lo que se hizo.** Se armó `tools/notas_acta_dispensario.py`, que hace en un
solo comando los pasos 1 a 4 de DS-23 para las notas de un acta:
- lee el acta con el lector del motor;
- lee de cada PDF la Nota Electrónica y la factura;
- busca la nota en el share;
- solo deja lista la nota que tiene CUV, es de la misma factura y vale lo que
  la IPS acepta en el acta.

Las listas quedan en la carpeta y en la lista que lee `cargar_soportes_simed.py`.
No se probó con PowerShell: aquí no se pudo instalar.

**Primera corrida en el PC (03-11-2026, PR #1048 fusionado).** El bot leyó
el acta y los 6 PDF:
- Las notas reales son las 306287, 337384, 337388, 337389, 337442 y 337443.
  Los números del acta (248222, 277060…) eran el número interno del CRRP,
  como se sospechaba (DS-25).
- **Ninguna quedó lista**, así que no se subió nada.
- **Las 5 de octubre** salieron CUV_RECHAZADO con RVG01 «Execution Timeout
  Expired». Es una falla del validador, no de los RIPS (DS-24). Se le redactó
  a Yesid el correo para SISTEMAS: que las vuelvan a validar sin corregir nada.
- **La 306287 (la 248222 de abril, HUS0000486731)** salió SIN_RIPS: su
  carpeta del share no tiene un RIPS legible. Se le pidió el listado de esa
  carpeta.

**Cómo saber qué está validado y qué está cargado (03-11).** Yesid pidió
los comandos.
- **El CUV (validada o rechazada):** se vuelve a correr el bot y se lee su
  reporte. También se pueden listar los ResultadosDoker de cada nota con su
  fecha, para ver si SISTEMAS ya la revalidó.
- **El cargue:** `buscar_gi_facturas.py` con las 6 facturas, y a mano en
  «Facturas Conciliadas». No hay un robot que solo consulte el SIMED.
- **Lo que no cuadraba:** el comando del piloto de la guía no llevaba
  `--evidencias-dir`. Sin eso, el robot no toma el pantallazo de cierre, y la
  nota nunca aparece como subida. Se le agregó a la guía, junto con
  `--reporte` fuera del repositorio.

**Lo que salió en el PC (03-11, 8:54).**
- **CUV:** ninguna nota está lista. Las 5 de octubre siguen con RVG01.
- **Revalidación:** el último ResultadosDoker es del 30-10 a las 8:24 a. m.,
  así que SISTEMAS todavía no las ha vuelto a validar.
- **La 306287:** sigue SIN_RIPS, y su carpeta no tiene ningún
  ResultadosDoker.
- **`buscar_gi_facturas.py` engaña con las notas.** Dio SUBIDA a 5 facturas
  por pantallazos del 06 y 10-07-2026. Esos pantallazos son de la respuesta a
  la glosa (GI-33-5219-2026), no de la nota: las notas son del 29 y 30-10.
  Ninguna nota del acta se ha subido con el robot. Si alguien la subió a
  mano, no se puede saber desde aquí. Se corrigió la guía.
- **El robot del piloto:** Yesid lo corrió con la palabra «NUMERO» tal cual.
  No pasó nada: la carpeta NOTAS está vacía y el robot salió antes de abrir
  el navegador.
- **Lección (lo propuso Claude):** es la segunda vez que un comando con
  marcador se corre literal; la primera fue `<NE>`. Desde ahora, el comando
  va con el número real (el piloto es la 337442, la de menor valor), aunque
  todavía no esté lista. Sin la nota lista, el robot no encuentra la carpeta
  y sale sin tocar el portal.

**La causal completa (03-11, comprobada en el PC).** Con el último
ResultadosDoker de cada nota:
- **Las 5 de octubre:** tienen una sola causal, RVG01 con «Execution Timeout
  Expired… the server is not responding». Fueron validadas entre el 29-10 a
  las 4:00 p. m. y el 30-10 a las 8:24 a. m. No hay ningún error de
  estructura que corregir.
- **La 306287:** nunca se validó.

El comando quedó en la guía.

#### PENDIENTE
- Que SISTEMAS revalide las 5 notas de octubre.
- Ver qué tiene la carpeta de la 306287 en el share. Sigue abierto si esa
  nota de abril va en «Facturas Conciliadas» o si ya quedó cargada en abril
  con el trámite inicial: lo decide Yesid.

#### LO QUE SIGUE
- Cuando SISTEMAS avise, volver a correr el mismo comando del bot, que no
  repite nada. Con las notas en LISTA: el piloto en «Facturas Conciliadas»
  con la de menor valor, y luego las demás con la lista.

#### CHANGELOG
- `tools/notas_acta_dispensario.py` (nuevo): toma el acta, los PDF y el share,
  y deja la carpeta NOTAS, la lista para el robot y el reporte.
  Reutiliza `leer_acta` (`app/services/acta_conciliacion_excel.py`), el lector
  de PDF de `renombrar_y_organizar_notas.py`, `_rips_match` y
  `_resultados_json` de `verificar_cuv_notas.py`, y `valor_nota_xml` de
  `cargar_soportes_simed.py`.
- Una revisión en contra (3 revisores y un escéptico por hallazgo) encontró
  esto, y todo se arregló:
  - un PDF dañado, un archivo abierto o el share caído tumbaban la corrida
    sin reporte;
  - una nota sin RIPS pasaba como «de la misma factura»;
  - el chequeo de la nota del acta aceptaba el nombre del archivo (DS-25);
  - el PDF de una factura sin aceptado desaparecía;
  - la 248222 de abril salía de piloto;
  - se toleraba un peso de diferencia;
  - se subía el XML crudo si faltaba el AttachedDocument;
  - la ayuda partía las líneas con «^» (G-08).

  Ahora el veredicto del CUV sale de `verificar_cuv_notas.procesar_carpeta_ne`,
  y cada periodo del share se lista una sola vez.
- `tests/test_tools/test_notas_acta_dispensario.py`: 25 pruebas, incluida una
  que comprueba que el robot del SIMED encuentra lo que se armó.
- `docs/CONTEXTO_DISPENSARIO_NOTAS.md`: sección de las notas de un acta.
