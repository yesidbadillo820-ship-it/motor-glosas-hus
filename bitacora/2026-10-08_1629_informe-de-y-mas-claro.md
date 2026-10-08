### El informe de lo radicado en Y:, más claro y sin ruido (08-10)

Yesid sacó el primer informe real a las 15:59: 112.321 facturas en 24 MB. Al verlo pidió: «ayúdame a que sea más entendible sin tanto ruido visual». El Excel se rehízo así:

- **RESUMEN de una pantalla:**
  - siete cifras grandes: facturas, valor, glosado, ratificado, devuelto, radicadas tarde y con soportes mal nombrados;
  - las 10 entidades de mayor valor y quién radicó;
  - una lista corta de lo que hay que revisar;
  - en gris, de dónde sale cada número.
- **Una sola cifra de glosa.** Antes cada valor salía dos veces: lo notificado en `Z:` y lo cargado en el motor. Ahora sale lo de `Z:`. Si `Z:` no se pudo leer, sale lo del motor, y el RESUMEN lo dice.
- **FACTURAS:**
  - pasa de 41 columnas a 19 a la vista;
  - las otras 20 (envío del DGH, cifras del motor, carpeta…) quedan plegadas y se abren con el «+»;
  - los ceros no se escriben.
- **SOPORTES_MAL_NOMBRADOS** trae solo lo que **no cumple**, con un motivo corto («Sin abreviatura del Anexo 2», «Espacios en el nombre»…). Las observaciones menores, como el `.PDF` en mayúscula, se cuentan en NORMA_Y_FUENTES y ya no se listan una por una (eran 16.655).
- **PARA_REVISAR** junta en una sola lista lo que antes estaba en tres hojas (NO_CRUZAN, NO_SE_LEYERON y la de fuera de las carpetas de mes).
- **POR_ENTIDAD** empieza por el TOTAL. **POR_QUIEN** y **POR_MES** traen el subtotal de cada persona o mes y debajo sus entidades.
- **Impresión:** todas las hojas salen horizontales, a una página de ancho y con el encabezado en cada página.
- **Formato:**
  - los números de las notas van como en Colombia (2.676 · 11,7 %);
  - septiembre sale «SEPTIEMBRE (sin año)», más corto que antes.

**Cómo se comprobó:**
- Con el Excel real de las 15:59 se rearmaron los datos y se escribieron con el diseño nuevo:
  - tardó 67 s y pesa 19 MB;
  - se le mandó a Yesid como vista previa del diseño, con las cifras de esa corrida.
- Se convirtió a PDF con LibreOffice y se miró página por página.
- 7 pruebas nuevas:
  - una sola cifra de glosa a la vista, la del motor plegada;
  - sin `Z:`, las del motor y el aviso;
  - solo lo que no cumple;
  - números como en Colombia;
  - impresión horizontal;
  - el TOTAL primero;
  - informe vacío.
- Se ajustaron las 3 pruebas que leían los nombres viejos de las hojas.

#### PENDIENTE

- Las anomalías que se vieron en las cifras de la corrida real están en revisión:
  - 56.778 facturas «sin XML, RIPS o CUV», casi todas de NUEVA EPS;
  - COOSALUD sale con 43,5 % glosado y SURA Vida con más glosado que radicado;
  - carpetas como XML, JSON o RADICAR tomadas como persona;
  - facturas con número muy corto.

#### LO QUE SIGUE

- Corregir esas anomalías con su prueba y volver a sacar el informe real en el motor.

#### CHANGELOG

- `app/services/informe_radicacion_y.py`:
  - `escribir_excel` rehecho: hojas RESUMEN, POR_ENTIDAD, POR_QUIEN, POR_MES, FACTURAS (con detalle plegado), SOPORTES_MAL_NOMBRADOS, GLOSAS_Y_DEVOLUCIONES, PARA_REVISAR y NORMA_Y_FUENTES;
  - `_vista`, `_metricas`, `_motivo_corto` y `_es` (número en formato colombiano);
  - formato de pesos sin ceros (`_PESOS_0`);
  - `mes_texto` de septiembre más corto.
- `tests/test_services/test_informe_radicacion_y.py`: clase `TestElExcelClaro` y nombres de hojas nuevos.
- `tests/test_api/test_informe_radicacion_y_api.py`: POR_QUIEN con el subtotal «(todas)».
- `docs/INFORME_RADICACION_Y.md`: sección «Cómo está armado el Excel».
