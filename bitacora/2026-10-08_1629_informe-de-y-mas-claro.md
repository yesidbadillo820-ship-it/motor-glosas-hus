### El informe de lo radicado en Y:: más claro, con el recorrido de las facturas y sin las cifras infladas de la primera corrida (08-10)

Yesid sacó el primer informe real a las 15:59: 112.321 facturas en 24 MB. Pidió dos cosas.
- Primero: «ayúdame a que sea más entendible sin tanto ruido visual».
- Después, con el diseño limpio en la mano: «no me dice se radicaron 10.000 facturas y de estas se glosaron 5000 que son tales y se ratifican 200 que son tales, que es lo que yo realmente necesito».

**Lo que dice ahora el Excel:**
- **El RESUMEN arranca con el recorrido:** radicadas → de ellas glosadas → ratificadas → devueltas.
  - Cada paso dice cuántas facturas, cuánto valen, qué porcentaje de las radicadas son y cuánto se glosó, ratificó o devolvió.
  - Cada paso tiene un vínculo «Ver cuáles →» a su hoja.
  - Con las cifras de las 15:59 quedaba: 92.372 radicadas → 22.242 glosadas → 827 ratificadas → 2.670 devueltas.
- **Una hoja con la lista de cada paso:** RADICADAS, GLOSADAS, RATIFICADAS y DEVUELTAS.
- **Por entidad y por quién radicó**, cuántas facturas se glosaron y cuántas se ratificaron, no solo la plata.
- **La pantalla del motor** muestra el mismo recorrido en una línea.

**Lo que se le quitó de ruido:**
- **Una sola cifra de glosa:** la de las notificaciones de `Z:`. Lo del motor queda plegado.
- **RADICADAS:** 19 columnas a la vista, antes 41; las otras se abren con el «+». Los ceros no se escriben.
- **Cada hoja dice en su primera fila qué es y cuánto suma.**
- **SOPORTES_MAL_NOMBRADOS:** solo lo que no cumple, con un motivo corto.
- **PARA_REVISAR:** una sola lista con todo lo que no cruza.
- **Impresión:** horizontal y a una página de ancho.
- **Números en las notas:** como en Colombia (2.676 · 11,7 %).

**Las cifras raras de la primera corrida.** Tres agentes revisaron el Excel real contra los listados de `Y:` y de `Z:`. Lo que encontraron y cómo quedó:
- **«Sin XML, RIPS o CUV»: 76.727 facturas. Estaba inflado.**
  - 19.949 eran de «Radicacion Digital» y «Con inconvenientes». Ya se arregló en el #934: van aparte y no se suman.
  - 46.441 de NUEVA EPS tienen el RIPS y la validación del Ministerio, pero el XML no está guardado en `Y:`. Ahora se dice así, con su propio conteo.
  - En la Policía (4.574), el RIPS va en TXT del formato viejo, en la carpeta de RIPS del envío. Ahora se busca ahí; se dice que ese RIPS no trae CUV, y no se cuenta como faltante.
  - Unas 3.000 lo tienen dentro de un .zip (POSITIVA, SANITAS, FAMISANAR). Ahora se mira la lista de lo que trae el .zip, sin descomprimirlo, y solo cuando falta algo.
- **Facturas fantasma por número mal escrito.**
  - Había 122 con 4, 5 o 7 dígitos, por ejemplo «CRC_900006037_HUS17256.PDF» dentro de la carpeta HUS517256.
  - La factura buena quedaba contada dos veces, y 39 salían «sin XML» sin que les faltara.
  - Ahora el archivo se junta con la factura de su carpeta solo si el número de la carpeta está en el DGH y el del nombre no. Sale «NO CUMPLE» y se nombra en PARA_REVISAR.
  - La regla «el número del nombre no es el de la carpeta» nunca se activaba (0 de 48.045). Ahora compara contra la carpeta.
- **Glosado:**
  - El 43,5 % de COOSALUD **no es un error de suma**: ninguna factura tiene dos documentos de glosa, y 2.785 de 2.787 cuadran al peso con el motor. El porcentaje sube porque septiembre y octubre todavía no tienen glosa; de marzo a agosto da 50,1 %. Que esa glosa sea real solo se comprueba con un export del DGH o del portal de COOSALUD.
  - Lo que sí estaba mal: **182 facturas de otras entidades tenían la misma glosa notificada dos veces**, en otra entrega y con otro consecutivo. Eran unos $456 millones de más. Ahora se cuenta una vez y la repetida se nombra.
  - Cuando el glosado pasa el valor de la factura, se avisa. No se recorta: lo decide el auditor.
- **«Quién radicó».** XML, JSON, CUV-JSON, RADICAR, PENDT ABRIL y EXTEMPORANEAS no son personas: son subcarpetas de paquetes. Ya no salen. «DISPENSARIO 2024» se junta con DISPENSARIO.
- **La carpeta que no se pudo leer** (una de COMFAORIENTE) ahora dice por qué: que ya no existe, o que el motor no tiene permiso.

**Cómo se comprobó:**
- 101 pruebas del informe y de su pantalla en verde. Entre ellas:
  - 7 del diseño limpio;
  - 4 del recorrido;
  - 12 de lo que mostró la corrida real;
  - 4 de la glosa repetida;
  - 6 de lo obligatorio.
- Con el Excel real de las 15:59 se rearmaron los datos y se escribieron con el diseño nuevo:
  - se pasaron a PDF y se miraron página por página;
  - a Yesid se le mandó la imagen del RESUMEN.
- Los arreglos de las anomalías se probaron con carpetas armadas con la forma real. **Falta la corrida real con el código nuevo** (mandamiento 12).

#### PENDIENTE

- **Generar otra vez el informe en el motor**, después de desplegar, y comparar con el de las 15:59. Lo esperado:
  - que «sin XML/RIPS/CUV» baje mucho;
  - que no salgan facturas de 4 o 5 dígitos;
  - que las glosas repetidas aparezcan en PARA_REVISAR.
- **Mirar adentro de los .zip cuesta un viaje por la red por cada uno**: unos 3.000 en la corrida real. Medir cuánto suma al tiempo del informe.
- **El buscador de soportes del motor** (`soportes_autodiscovery_service`) tampoco encuentra un archivo con el número mal escrito: busca por el número del nombre. Sin arreglar; es aparte.
- **Para comprobar el glosado de COOSALUD** hace falta un export del DGH de objeciones de marzo a agosto, o el reporte del portal.

#### LO QUE SIGUE

- La corrida real con el código nuevo y, con ella, ajustar lo que todavía no cuadre.

#### CHANGELOG

- `app/services/informe_radicacion_y.py`:
  - `escribir_excel` rehecho: RESUMEN con el recorrido y vínculos; hojas RADICADAS, GLOSADAS, RATIFICADAS, DEVUELTAS, POR_ENTIDAD, POR_QUIEN, POR_MES, SOPORTES_MAL_NOMBRADOS, PARA_REVISAR y NORMA_Y_FUENTES; título en la fila 1 de cada hoja;
  - `_metricas` cuenta glosadas, ratificadas y devueltas;
  - `_es`, `_pesos`, `_pct` (números como en Colombia);
  - `juntar_numeros_mal_escritos` y la revisión del nombre contra la carpeta;
  - `rips_txt_por_envio`, `mirar_comprimido` y `_obligatorios` con notas de dónde está lo demás;
  - en `leer_notificaciones`, la glosa repetida en otra entrega se cuenta una vez; se agrega el aviso de glosado mayor que la factura;
  - `listar_carpetas` guarda el motivo de la carpeta ilegible;
  - `_NO_PERSONA` con XML, JSON, CUV, PENDT, RADICAR, EXTEMPORANEAS…;
  - `limpiar_entidad` quita el año del final;
  - septiembre sale «(sin año)»;
  - el resumen de la pantalla trae glosadas y ratificadas.
- `static/index.html`: `radYPintar` muestra el recorrido.
- `tests/test_services/test_informe_radicacion_y.py`: clases `TestElExcelClaro`, `TestElRecorridoDeLasFacturas`, `TestLoQueMostroLaCorridaReal`, `TestLaGlosaRepetida` y `TestLoObligatorioSegunLaCorridaReal`.
- `tests/test_api/test_informe_radicacion_y_api.py`: POR_QUIEN con título y subtotal; resumen con el recorrido.
- `docs/INFORME_RADICACION_Y.md`: cómo está armado el Excel, lo obligatorio, los números mal escritos y la glosa repetida.
