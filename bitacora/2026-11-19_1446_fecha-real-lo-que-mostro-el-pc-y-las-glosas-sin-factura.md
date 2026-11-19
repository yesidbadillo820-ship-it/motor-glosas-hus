### fecha real: lo que mostró el PC y las glosas sin factura (19-11)

Yesid corrió en el PC la herramienta de la fecha real de recepción (PN-53), sin
opciones (solo lee), y mandó lo que dijo y la lista en Excel.

**Lo que mostró.**

| | Glosas | Valor |
|---|---|---|
| Sin fecha de recepción | 3.085 | $ 894.428.983 |
| Con fecha en el libro (por la factura) | 164 | $ 171.159.600 |
| Sin número de factura | 2.892 | $ 706.254.579 |
| Con factura, pero sin glosa del libro de esa factura | 29 | $ 17.014.804 |

- Las 164 salen de 17 facturas HUS de verdad. Con esa fecha quedan vencidas las 164:
  el libro dice que llegaron entre el 23-07 y el 26-10, y el motor no las tiene como
  radicadas en la EPS. Al ponerlas no sale ningún correo: el aviso de plazos por correo
  solo se manda con su botón, y arranca en simulación.
- Las 2.892 sin factura: Famisanar 1.576, Dispensario 873, Proteger 205 y «OTRA / SIN
  DEFINIR» 210. Una revisión de solo lectura en el PC mostró que todas tienen su texto
  guardado, pero ninguno trae la factura con su «HUS», y ningún escrito nombra una sola
  factura HUS. 2.699 las escribió la IA y 165 son de texto fijo. Quedó como P-233.
- Lo que Claude supuso primero («la factura venía en el texto pegado y no se escribió
  en el campo») resultó falso con esa revisión.

**Una falla de la herramienta, arreglada.** Una glosa sin número de factura (vacío o
«N/A») tomaba la fecha de cualquier glosa del libro que tampoco lo tuviera. En la lista
del PC no pasó, porque no había glosas del libro sin factura. Pero con 2.892 glosas sin
factura, un solo renglón del libro sin ella les habría puesto a todas su fecha. Ahora no
se busca, ni se usa una glosa del libro sin número, y la lista dice «La glosa no tiene
número de factura». Se comprobó con 7 pruebas que fallaban con el código anterior.

**Lo que no cuadra en la lista (para Cartera).**
- 6 glosas con el número de factura igual al valor objetado: GL-4599, GL-4814, GL-4831,
  GL-5006, GL-5010 y GL-6043 ($ 2.618.370 entre las seis). Uno de los dos datos está
  mal.
- 2 facturas que parecen de prueba: HUS0000999901 (GL-4685) y HUS0000999902 (GL-4686).
- Facturas con forma rara: HUS9901404000 (GL-4893 y GL-4894), HUS9903204000 (GL-4895) y
  «21000» (GL-6145).
- 232 glosas con la entidad «OTRA / SIN DEFINIR».

#### PENDIENTE

- **En el PC (Yesid):** fusionar el PR de este arreglo, correr
  `autodeploy_motor_local.cmd YA` y entonces `--piloto`, mirar la glosa y `--arreglar`
  (las 164).
- P-233: de dónde sale la factura de las 2.892 y quién la completa. Falta la segunda
  revisión de solo lectura: si el número está escrito sin el «HUS» o en otro campo.
- Revisar las 6 glosas con la factura igual al valor y las 2 de prueba.

#### LO QUE SIGUE

- Lo que diga la segunda revisión del PC; con eso, la pregunta P-233 con sus opciones.

#### CHANGELOG

- `app/services/fecha_de_recepcion_del_libro.py`: `_tiene_factura`, el motivo
  `SIN_FACTURA` en `buscar`, y `_del_libro` deja por fuera las glosas del libro sin
  número.
- `tests/test_services/test_fecha_de_recepcion_del_libro.py`: `TestSinNumeroDeFactura`
  (7 pruebas).
- Registro: nota en PN-53 (la corrección y lo que mostró el PC) y P-233. Guía, 4.8
  Vencimientos: la glosa sin número de factura.
