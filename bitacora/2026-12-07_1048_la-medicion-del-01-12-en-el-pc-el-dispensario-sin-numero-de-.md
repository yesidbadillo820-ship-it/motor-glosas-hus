### La medición del 01-12 en el PC: el Dispensario sin número de factura y la factura «HUS» (07-12)

**07-12-2026.** Es del frente del Motor de Glosas (P-309, la medición de «Analizar»). Yesid
corrió en el PC `MEDIR_TIEMPOS_DE_ANALIZAR.cmd --desde 2026-12-01 --hasta 2026-12-01
--rips` y los dos `POR_VENCER.cmd`, y pegó lo que salió.

**Lo que mostró la medición del 01-12.** De 239 análisis, a 235 les faltó la fecha del
servicio. Por eso a 154 se les pidió escribir otra vez («afirma el contrato sin fecha»), y
99 quedaron NO LISTO por lo mismo.

- POSITIVA (HUS0000573099, 85 análisis) y SALUD MÍA (HUS0000577180, 1): el RIPS está en
  el servidor de facturación electrónica. El arreglo del 04-12 ya lo busca allá.
- **El Dispensario, 148 análisis, llegó sin número de factura.** El motor busca el RIPS
  con ese número. Si el campo llega vacío, lo saca del texto de la glosa, pero solo si el
  servidor de radicación tiene archivos de esa factura. Falta saber si el texto la traía.
- **Uno de FAMISANAR llegó con «HUS» en el campo**, sin número: el motor la tomó por
  factura, no buscó la del texto y buscó el RIPS de «HUS».
- **La HUS0000573099:** su RIPS dice que la primera atención fue el 17/10/2024, y está en
  la carpeta de octubre de 2026. O junta servicios de dos años, o una fecha está mal
  escrita: con esa fecha el motor escoge el contrato de 2024. Se le dijo a Yesid.

**Qué se hizo** (rama `opencode/medicion-sin-factura`):

- Una factura escrita sin un solo número («HUS», «N/A», «s/n») va como vacía, igual que el
  campo sin llenar, y el motor la toma del texto de la glosa. El campo en blanco se deja
  como venía: de eso depende que volver a analizar una fila sin factura no la duplique.
- La medición dice ahora, de los análisis sin número de factura, de qué entidad son y si
  el texto de la glosa nombraba la factura (una, varias o ninguna). Con `--rips`, por cada
  factura que nombraba el texto, si el servidor de radicación la tiene, si su RIPS está en
  facturación electrónica y si con ese número el motor habría sacado la fecha.

**Lo que mostró POR_VENCER**, para Yesid (no se tocó nada): seis vencidas sin «Marcar
radicada» (la mayor, POSITIVA HUS0000573099, $ 66.792.617, NO LISTO); 13 por vencer,
$ 127,6 millones, diez sin escrito, la primera tanda con margen de Cartera el 11/12; la
HUS0000576726 de FAMISANAR salió el 02/12 en el GI-33-5803 y la glosa sigue abierta; y las
808 de COOSALUD vencidas el 01/12 son las de VCO sin anotar en la Bandeja (P-300).

**Cómo se probó:** pruebas nuevas en `tests/test_api/test_factura_sin_numero.py` (la
factura «HUS» se rescata del texto con la fecha de su RIPS) y en
`tests/test_tools/test_medir_tiempos_de_analizar.py` (qué facturas nombra el texto, el
renglón de los sin número y el bloque D). Se deshizo cada parte, a propósito, y las
pruebas lo notaron (7 de 7). **Sin comprobar:** en el PC.

#### PENDIENTE
- Que Yesid corra la medición nueva con el 01-12, para saber si el texto de los 148 del
  Dispensario traía la factura.
- Que Yesid mire el RIPS de la HUS0000573099 (la fecha de 2024) antes de volver a
  analizarla.
- Lo vencido de POR_VENCER: radicar o «Marcar radicada» (decide y hace Yesid).

#### LO QUE SIGUE
- Si la medición dice que el texto del Dispensario traía la factura y que su RIPS está en
  facturación electrónica, proponerle a Yesid que el motor la tome del texto aunque el
  servidor de radicación no la tenga. *Lo propone Claude*: no se hace sin los números.

#### CHANGELOG
- `app/models/schemas.py`: `GlosaInput.factura_sin_numero_es_vacia`.
- `app/api/routers/analizar.py`: `_analizar_impl` toma la factura sin número como vacía.
- `tools/medir_tiempos_de_analizar.py`: `facturas_que_nombra`, `Grabado.facturas_del_texto`,
  el renglón de los sin número, `sueltas_por_factura` y `_de_una_factura_sin_numero` en el
  bloque D.
- `docs/TIEMPOS_DE_ANALIZAR.md` y `PROYECTO.md`.
- Pruebas: `tests/test_api/test_factura_sin_numero.py` (nueva) y
  `tests/test_tools/test_medir_tiempos_de_analizar.py`.
