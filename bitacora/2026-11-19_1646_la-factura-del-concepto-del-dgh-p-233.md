### la factura del concepto del DGH (P-233) (19-11)

Al buscarles la fecha de recepción, 2.896 glosas no tenían número de factura (P-233).
Yesid escogió primero revisar el texto. Tres revisiones de solo lectura en el PC
mostraron:

| Revisión | Lo que salió |
|---|---|
| ¿El texto trae la factura con su «HUS»? | Ninguna. |
| ¿Sin el «HUS», o en otro campo de la glosa? | No: los campos de factura, radicado, referencia y consecutivo van vacíos. |
| La segunda columna del texto (7 cifras), contra los conceptos del DGH del motor | 2.206 son el número interno (Oid) de un concepto del DGH, de una sola factura, con el mismo código de glosa y con su glosa del libro fechada. |

El texto de esas glosas se copió de la hoja de conceptos del DGH: código de glosa,
número del concepto, descripción, código del servicio, valor y centro de costo. Para las
2.206, Yesid escogió «Sí, con ensayo y piloto» (PN-61).

**Lo que se hizo.** La herramienta `tools/factura_del_concepto_dgh.py`, como la de la
fecha: sin opciones solo lee y deja la lista en Excel; `--piloto` lo hace con una glosa;
`--arreglar`, con todas. A cada glosa le pone la factura del concepto y, si no tiene
fecha de recepción, la de la glosa del libro de ese concepto (no si es posterior al
escrito o futura). Cada cambio queda en «Auditoría».

**Lo que hay que mirar al correrla.** El ensayo cuenta cuántas tienen «su glosa del
libro sigue en juego». La misma glosa puede estar dos veces: la del libro, factura por
factura, y la contestada aparte, concepto por concepto. Si son muchas, puede haber plata
contada dos veces en los totales, y hay que revisarlo con Yesid.

**Cómo se comprobó.** 36 pruebas: cada regla (número, concepto, una sola factura, mismo
código), las fechas que no sirven, el piloto, que no pise lo que alguien puso, las notas
de «Auditoría» y el comando con su lista. Sin comprobar con lo real: el lunes, en el PC.

#### PENDIENTE

- **En el PC (Yesid), el lunes 23-11:** fusionar el PR, `autodeploy_motor_local.cmd YA`
  y correr la herramienta: primero sin opciones (mandar lo que diga), luego `--piloto`,
  mirar la glosa, y `--arreglar`.
- P-233 sigue abierta para las otras 690: 634 con un número que no está entre los
  conceptos del motor (su libro quizá no se subió) y 56 sin número.
- Si el ensayo muestra muchas con «su glosa del libro sigue en juego», revisar si la
  plata se cuenta dos veces.

#### LO QUE SIGUE

- **Lunes 23-11-2026: empiezan las pruebas con facturas reales.** Yesid, el 19-11: «esta
  semana ibamos a empezar con las facturas de prueba reales pero no me alcanzo el tiempo
  esperemos con todos estos ajustes que hemos echo para el lunes de la otra semana ya
  empezar con todo».

#### CHANGELOG

- `app/services/factura_del_concepto_dgh.py`: `numero_del_concepto`,
  `codigo_de_la_fila`, `glosas_sin_factura`, `buscar`, `diagnostico` y `poner_facturas`.
- `tools/factura_del_concepto_dgh.py`: el comando del PC (ensayo, `--piloto`,
  `--arreglar`, lista en Excel en Documentos).
- `app/services/registro_actividad.py`: el nombre en claro de la acción
  `FACTURA_DEL_CONCEPTO_DGH`.
- `tests/test_services/test_factura_del_concepto_dgh.py` (36 pruebas).
- Registro: PN-61 y la nota en P-233. Guía, 4.8 Vencimientos.
