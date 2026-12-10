### La fecha del RIPS: por qué la IA escribe dos veces (04-12)

**04-12-2026.** Es del frente del Motor de Glosas, de la lentitud de «⚡ Analizar todos»
(P-309). Sigue la nota `2026-12-04_1105_el-bloque-c-del-lote-de-positiva-…`.

**Qué pasó.** Yesid fusionó el #1420 y corrió la medición en el PC a la 1:15 p. m., con
las grabaciones del 01-12. Ahora el bloque C dice por cuál regla del motor se le pidió a
la IA escribir otra vez:

| Regla que no pasó el primer escrito | En cuántos análisis | Sola |
|---|---|---|
| `afirma_el_contrato_sin_fecha` | 154 | 79 |
| las de la revisión de citas | 68 | 23 |
| `tarifa_sin_cifra` | 28 | 3 |
| las otras nueve | 71 | 4 |

Son 203 análisis reescritos, de 239. En 109 fue por una sola regla.

**Lo que se sacó de ahí:**

- **Pesa una sola regla.** Salta cuando a la factura le falta la fecha del servicio y el
  escrito afirma el contrato o su tarifa. La fecha del servicio es la del RIPS de la
  carpeta de la factura, no la de radicación (P-45, Yesid, 28-10).
- **Por qué la IA lo afirma.** Sin el RIPS, el primer pedido le sigue dando la ficha del
  contrato, y el molde del escrito trae la frase «…CONFORME A LA TARIFA PACTADA DE […] EN
  EL CONTRATO […] VIGENTE ENTRE…». El aviso de no afirmarlo va solo en el segundo pedido.
  Se comprobó en el código, y pasándole esa frase al detector del motor.
- **El mapa de folios no pesa.** En el lote de POSITIVA, lo demás tardó 1 min 14 s con el
  mapa (28 análisis) y 1 min 16 s sin él (56). Pedirlo una sola vez por factura no
  ahorraría nada: se tacha de la lista.
- **Varios a la vez sí ayuda.** Dos facturas analizadas al tiempo fueron a 1 min 2 s por
  análisis (34 en 34 min 20 s). Una sola, a 1 min 10 s (47 en 53 min 17 s).

**Un error de Claude.** Empezó a escribir el arreglo —que el primer pedido ya le avise a
la IA— antes de leer el registro. Una prueba del 11-11 lo frenó: eso es la pregunta
**P-185**, que está pendiente y decide Yesid. El cambio no se entregó. Quedó escrito, con
sus pruebas, en la rama `opencode/el-primer-pedido-avisa-la-fecha-que-falta`, sin PR.

**Lo que se encontró en el código.** El análisis de glosas busca el RIPS en un solo
sitio: la carpeta de radicación. Y el RIPS de cada factura vive además en otro servidor,
el de facturación electrónica, en la carpeta del mes de la factura. Lo dice el módulo que
hizo el ADRES el 08-09 (`app/services/rips_localizador.py`), que sí lo busca allá. **Sin
comprobar:** que esa sea la causa de los 154. Si lo es, el arreglo es del motor —que el
análisis busque también allá— y no hay nada que decidir: la fecha sigue siendo la del
RIPS (P-45).

**Lo que sí se hizo: la medición dice a qué facturas les faltó la fecha, y por qué.**

- En el bloque C, dos renglones nuevos:
  - cómo quedaron los escritos que se reescribieron (LISTO o NO LISTO), y en cuántos la
    IA volvió a afirmar el contrato;
  - a cuántos análisis les faltó la fecha del servicio, y de qué facturas.
- Con `--rips` al final sale el bloque D. De las 8 facturas con más análisis sin la
  fecha, busca cada una en la lista de archivos que el motor guarda en el disco, abre sus
  RIPS con el lector del motor y dice qué pasó:
  - la factura no tiene ningún RIPS en la carpeta;
  - el archivo está y no sirve (no es un RIPS, no trae la fecha, es de otra factura);
  - el servidor tardó más de los 3 segundos que el motor espera;
  - hay dos archivos `.json` y el motor abre el que no es. Eso sería un arreglo del
    motor, sin tener que decidir nada;
  - el RIPS que sirve está en el servidor de facturación electrónica. Lo busca allá
    cuando la carpeta de radicación no da la fecha, 6 meses a cada lado de la fecha del
    formulario. También sería un arreglo del motor.
- Solo lee. Del paciente no saca nada. El número de la factura sale solo en esos dos
  sitios, porque hace falta para ir a buscar su RIPS.

**Cómo se probó:**

- 66 pruebas nuevas, con datos inventados; con las que había, 190.
- Las grabaciones las escribe la grabadora del motor; la lista de archivos, el indexador
  del motor; y en el otro servidor busca el localizador del motor. Si el motor cambia un
  nombre, la prueba falla aquí y no en el PC.
- Se deshizo cada regla nueva, de 51 maneras, y las pruebas lo notaron las 51. La primera
  pasada dejó ver 6 que no se notaban: se escribieron sus pruebas.
- **Sin comprobar:** en el PC, con las grabaciones y los RIPS de verdad.

**En el mismo lote va lo de SIIFA** (los centavos de la hoja RESUMEN), que ya tenía su
nota: `2026-12-04_1242_siifa-los-centavos-de-la-hoja-resumen.md`.

#### PENDIENTE
- **Decide Yesid (P-185):** qué hace el motor cuando a la factura le falta el RIPS. Los
  tres caminos están en el registro.
- Correr en el PC, después de fusionar:
  `.\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --desde 2026-12-01 --hasta 2026-12-01 --rips`
- Con lo que salga se sabe si es un arreglo del motor (el RIPS está en el otro servidor,
  o el motor abre el archivo que no es) o si el RIPS no estaba en ninguna parte.
- Siguen igual: varios análisis a la vez, y las glosas de tarifa sin IA.

#### LO QUE SIGUE
- Leer el bloque D del PC y arreglar lo que muestre. Si el RIPS está en el servidor de
  facturación electrónica: que el análisis lo busque también allá, con tope de tiempo.
- Si Yesid escoge un camino de P-185, sacar su PR.

#### CHANGELOG
- `tools/medir_tiempos_de_analizar.py`: lee del resultado grabado la fecha del RIPS, si
  quedó NO LISTO y si fue por afirmar el contrato sin la fecha. Bloque C con los dos
  renglones nuevos. Lee de lo que entró la fecha del formulario. Opciones `--rips` e
  `--indice`, y el bloque D (`archivos_en_el_indice`, `los_rips_que_lee_el_motor`,
  `leer_un_rips`, `que_dice_el_rips`, `_en_facturacion_electronica`,
  `bloque_de_los_rips`).
- `tools/MEDIR_TIEMPOS_DE_ANALIZAR.cmd` y `docs/TIEMPOS_DE_ANALIZAR.md`: cómo se pide, la
  tabla de lo que dice el bloque D y la lectura de la 1:15 p. m.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-309 y P-185 con la medición.
- Pruebas: `tests/test_tools/test_medir_tiempos_de_analizar.py`.
