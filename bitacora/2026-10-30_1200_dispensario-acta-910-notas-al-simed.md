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

#### PENDIENTE
- Que Yesid fusione el PR del bot, corra el autodespliegue y pegue la salida
  del comando de las notas.
- Después, el piloto en «Facturas Conciliadas» con la nota de menor valor, y
  luego las demás.

#### LO QUE SIGUE
- Leer el reporte. Si alguna sale VALOR_NO_CUADRA, CUV_RECHAZADO o
  SIN_NOTA_EN_SHARE, se le dice qué hacer con ella antes de subir las demás.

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
