### ADRES 31126: detallados y expedientes de las 7 facturas (20-11)

**Lo que pidió Yesid el 20-11-2026.** Subió `RTA_ADRES_EVIDENCIAS_1.zip`, las
7 hojas de respuesta que sacó el motor ese día a las 9:31, y dio la ruta del
paquete: `…\00.00PROYECTO ADRES ADRES\2026\8.PAQUETE 31126- Octubre 16 -EN
TRAMITE`. Pidió: «faltaria hacerle el detallado tambien y colocarle y modificar
la portada colocandole la nueva que lleve esta hoja de respuesta, quitar valores
y todo el trabajo que siempre se hace».

**Lo que hay en el paquete** (listado del PC, 20-11). Son 7 facturas: HUS473958,
473966, 474005, 474010, 474037, 474087 y 474116.
- `2.FACTURA Y XML DIEGO`: la factura y el XML de cada una.
- `4.SOPORTES RADICA INICIAL`: una carpeta por factura, con el `_EPICRIS.pdf`,
  el `_FACTURA.pdf` y el `.xml`. La HUS473958 y la HUS474005 traen además el
  `FACOSTE`. La carpeta de la HUS473958 se llama «P NUEVO DETALLADO Y NOTA
  CREDITO». La de la HUS474116 trae sueltos `FRA.pdf` y `HOJA DE GASTOS.pdf`.
- `CERTIFICADOS TOPES SOAT`: un certificado por factura.
- `RELACION FACT. ANTERIOR PAQUETE 31126.xlsx`: de qué factura anulada viene
  cada una y con qué notas crédito se anuló. La HUS474043 la pagó entera el
  ADRES ($3.197.900): no lleva expediente.
- `1.NOTIFICACION ADRES`: el reporte de glosas del ADRES y sus inconsistencias.

**Las cifras.** El ADRES no aprobó nada en estas 7: son glosa total y suman
**$29.103.298**. Según las hojas del motor, solo la HUS473958 tiene aceptado:
**$20.254**. Son el tornillo bloqueado ($15.168 de $172.115) y el clavo de
Kirschner ($5.086 de $28.200), por mayor valor de la osteosíntesis.

**Lo que decidió Yesid** (quedó en el registro).
- La hoja de respuesta de la HUS473958 decía «SE EXPIDIÓ LA FACTURA HUS462496»,
  una factura del 31112. Escogió «Corríjala usted (Recomendado)». Se cambió solo
  ese número en una copia. La zona se comparó en imagen y el resto del texto
  quedó igual (AD-17).
- Los certificados de topes SOAT: «Sí, en OTROS» (AD-26).

**Lo que va hecho.**
- **Detallados.** Se corrió `ajustar_detallado_glosas.py` con el export de DGH
  del 12-11 (`DETALLADOS_PARA_COOSALUD.xlsx`, que trae estas 7) y el reporte
  original del ADRES (`ReporteGlosasReclam-PAQUETE 31126.xlsx`, igual a
  `ReporteGlosasReclamaciones.xlsx`). Resultado: 41 renglones, nada que quitar,
  $29.103.298. Cada uno de los 7 suma exacto el valor de su factura.
- **El bot de expedientes leía en blanco la relación de anuladas.** Buscaba
  «ANULADA» o «ANTIGUA», y la del 31126 dice «FACT. ANTERIOR». Se arregló, con
  su prueba: ahora lee las 5 facturas que traen anulada.

**Lo que se entregó** (`ENTREGA_ADRES_31126_20-11-2026.zip`), ya con el Excel
del motor del 20-11 (`RTA_GLOSA_ADRES_PAQ_31126_20-11-2026.xlsx`, las 7 CERRADAS):
- `DETALLADOS\`: los 7 en PDF, sin lo aceptado. La HUS473958 quedó en
  **$3.791.061**: el clavo en $23.114 y el tornillo en $156.947. Se amarraron
  por la descripción, porque el ADRES no trae código del material de
  osteosíntesis. Las otras 6 quedaron iguales, celda por celda. En total quedan
  **$29.083.044**.
- `RTA_ADRES_EVIDENCIAS\`: las 7 hojas de respuesta. Solo la HUS473958 cambia
  respecto a la del motor.
- `CUADRE_SIN_ACEPTADO_31126.xlsx`, con la misma forma del 31112: 7 de 7
  cuadran, y el bot de expedientes lo lee.
- `RESPALDO\` (los Excel y las bitácoras) y el LEEME.
- La orden del PC deja las respuestas y los detallados en el paquete y copia
  cada certificado a la carpeta de su factura como «CERTIFICADO TOPE SOAT
  <factura>.pdf», para que el bot lo ponga en OTROS. No pisa nada que ya
  exista; se probó dos veces en un paquete de prueba. Después corre el bot de
  expedientes en simulación.

**La copia y la simulación en el PC** (20-11, cuando volvió Prime: «ya sirve
prime»). El primer intento falló porque `Get-Item` no encontró el paquete y la
copia y el bot se quedaron sin la ruta. El segundo no vio el servidor, que
estaba caído. Al tercero salió bien:
- **La copia: 21 archivos y «LISTO».** Son las 7 respuestas, los 7 detallados y
  los 7 certificados, cada uno en la carpeta de su factura. La de la HUS473958
  ya se llama solo «HUS473958».
- **La simulación del bot.** Leyó las 5 anuladas de la relación y el CUADRE de
  las 7. Las 7 estaban unidas con la portada vieja: se les cambia por la nueva y
  les falta el folio de la factura con su detallado. Quedaron **7 listas para
  armar y 0 pendientes**.
- **Los avisos, que no frenan nada.** El bot solo frena cuando un soporte nombra
  otra factura de este mismo paquete.
  - Las epicrisis de la HUS473966, 474010, 474037, 474087 y 474116 nombran
    facturas que no están en el paquete, como la HUS268944.
  - Los certificados de la HUS473958 y de la HUS474005 nombran varias facturas.
    Lo más probable es que sean las que fueron gastando el tope del SOAT, pero
    no se comprobó.
  - El certificado de la HUS474010 no trae en su texto ni el documento del
    paciente ni el número de la factura: el bot no pudo comprobar por dentro que
    sea de ella. Entra porque el gestor lo nombró con esa factura.

**El piloto de la HUS474037** (20-11), que no tiene anulada. Se corrió con
`--solo HUS474037 --aplicar --publicar --limpiar`.
- **Resultado.** Se armó y pasó la comprobación: la epicrisis quedó de 93
  páginas y la factura de 4. En su carpeta quedaron la epicrisis y la factura
  nuevas; el XML ya era el mismo.
- **Lo que salió de la carpeta.** Las 2 que había con ese nombre y el
  certificado que se había copiado suelto pasaron a «4.SOPORTES RADICA INICIAL
  - ANTERIOR 20-11-2026». No se borró nada.
- **El certificado no se pegó otra vez.** Sus páginas ya estaban dentro de la
  epicrisis del gestor. Si hubiera entrado como nuevo, el bot habría avisado
  que «entraron estos soportes que estaban sueltos».
- **Se reprodujo aquí** con un paquete de mentiras de la misma forma, y dio lo
  mismo: 2 reemplazados y 1 sacado.

**La revisión que solo lee** (20-11, después del piloto). Yesid pegó el final
de la pantalla: faltó el comienzo, pero alcanzó.
- **HUS473958: las tres notas sí están.** Van en las hojas 5, 6 y 7 del folio de
  la factura que armó el gestor, que tiene 7 hojas: la 160017, la 219141 y la
  277774. El bot toma ese folio desde la primera nota hasta el final, así que
  entran las tres. Son las que dice su respuesta.
- **HUS474116: el certificado ya está dentro de su epicrisis.** Pero en su
  carpeta ya no están `FRA.pdf` ni `HOJA DE GASTOS.pdf`, y el listado del 20-11
  al mediodía sí los traía. Su respuesta defiende las vendas ($6.400 y $4.200)
  como «INSUMOS SOPORTADOS Y JUSTIFICADOS EN HOJA DE GASTOS». Por eso esa
  factura no se arma hasta saber dónde está la hoja de gastos.
- **HUS474037: quedó bien.** En su carpeta están los tres finales. En ANTERIOR
  están la epicrisis y la factura viejas y el certificado, con los mismos
  tamaños del listado de la mañana.
- **Las notas de las demás.** Cada respuesta dice qué notas se adjuntan, y la
  orden siguiente busca cada número en el folio final:
  - HUS474005: 219139 y 219753;
  - HUS474010: 219689;
  - HUS474087: 219132 y 219746;
  - HUS474116: 219087.
- **La HUS474037 cita un folio.** Es la única respuesta del paquete que lo hace:
  «NOTA RETROSPECTIVA FOLIO 18». Con la portada nueva y la respuesta adelante,
  las hojas del gestor se corren una página. La orden siguiente mira en qué
  hoja quedó esa nota. Si cambia, lo decide Yesid (AD-17).

**Un error del bot que habría frenado la corrida de las demás.** Se halló en la
prueba de mentiras, antes de mandarle la orden a Yesid.
- **Qué pasaba.** Después del piloto queda la carpeta «4.SOPORTES RADICA INICIAL
  - ANTERIOR 20-11-2026». El bot la tomaba por otra carpeta de soportes, y se
  detenía con «hay 2 carpetas que pueden ser «4. SOPORTES»».
- **Por qué en el 31112 no pasó.** Allá la carpeta se llamaba exactamente
  «4. SOPORTES».
- **Arreglo (versión 20-11-2026-H).** La carpeta de «… - ANTERIOR <fecha>» ya
  no cuenta, con dos pruebas.
- **Para hoy.** Mientras se fusiona, la orden le dice al bot cuál es la carpeta
  con `--soportes`.

**El armado de 5 más** (20-11 por la tarde). La orden revisó, armó y volvió a
revisar. Antes de armar confirmó que el plan de la HUS473958 trae las hojas 5
a 7 como notas.

| Factura | Folio de soportes | Folio de la factura | Notas en el folio final |
|---|---|---|---|
| HUS473958 | 141 págs. | 7 págs. | 160017 (hoja 5), 219141 (6), 277774 (7) |
| HUS473966 | 17 | 4 | no tiene anulada |
| HUS474005 | 39 | 6 | 219139 (5), 219753 (6) |
| HUS474010 | 14 | 5 | 219689 (5) |
| HUS474087 | 66 | 7 | 219132 (6), 219746 (7) |

- **Lo que dijo la revisión.** Las 5 quedaron COMPLETAS, cada una con sus
  finales en su carpeta. A cada una se le guardaron en ANTERIOR la epicrisis y
  la factura viejas, y se sacó el certificado suelto. Los 5 certificados ya
  estaban dentro de la epicrisis del gestor.
- **Las páginas cuadran.**
  - La epicrisis de la HUS473958 tenía 139 hojas. Se le quitó la portada vieja
    y se le pusieron la nueva y las 2 de su respuesta: quedó en 141.
  - Su factura quedó así: la factura, el detallado nuevo, la representación de
    la DIAN (2 hojas) y las 3 notas.
- **Las notas.** Todas las que cita cada respuesta están en el folio final. La
  revisión terminó en «TODO BIEN en las armadas».
- **El resumen del bot.** 6 completas, 1 lista para armar (la HUS474116) y
  0 pendientes.

**La HUS474116, mirada por dentro.**
- **La epicrisis no cambió.** Tiene el mismo tamaño del listado del mediodía
  (4.068.702 bytes): el gestor no la volvió a armar.
- **Los dos archivos sueltos no están.** `FRA.pdf` y `HOJA DE GASTOS.pdf` no
  aparecen en ninguna parte del paquete, tampoco en ANTERIOR.
- **Lo que dice la epicrisis.** De sus 39 hojas, la 29 y la 36 dicen «GASTO».
  La 36 cae en OTROS. Su respuesta no nombra `FRA.pdf`.

**El folio 18 de la HUS474037 no es la hoja del PDF.** La «nota retrospectiva»
está en las hojas 41 y 92 de la epicrisis vieja, y en la 42 y la 93 de la
nueva. Lo más probable es que «folio 18» sea el número de folio que trae
impreso la nota de la historia clínica. Así, no cambia al correrse las hojas.
Falta comprobarlo.

**La HUS474116, armada** (20-11, la última). La orden la armó porque una hoja de
su epicrisis dice «GASTO» y «VENDA», como se le avisó a Yesid antes de
correrla. Así quedaron las 7: todas COMPLETAS, con sus finales en su carpeta.
- **Resultado.** Quedó COMPLETA: la epicrisis de 40 hojas y la factura de 5, con
  la nota 219087 en la hoja 5. El certificado ya venía dentro de la epicrisis.
- **Lo que no se pudo asegurar: la hoja de gastos.** En el folio final, la hoja
  30 dice «HOJA DE GASTO» y «VENDA». Es la 29 del gestor, en NOTAS DE
  ENFERMERIA, pero no nombra ni la «VENDA ELASTICA» ni la «VENDA DE ALGODON»,
  que son las que defiende la respuesta. Puede ser la hoja de gastos o una nota
  que la menciona.
  - La hoja 37 (la 36 del gestor) dice «GASTO», pero no «HOJA DE GASTO» ni
    «VENDA».
  - La hoja 2 es la respuesta, que nombra las dos vendas.
- **El archivo suelto no aparece.** El `HOJA DE GASTOS.pdf` que había al
  mediodía (267.258 bytes) no está en el paquete.
- **Si aparece,** se deja en la carpeta de la HUS474116 y se vuelve a correr esa
  factura. El bot lo agrega al final, en OTROS, y la epicrisis anterior pasa a
  ANTERIOR. Se probó con un paquete de mentiras.

#### PENDIENTE

- **La hoja de gastos de la HUS474116** (ver arriba). Se le preguntó a Yesid
  quién sacó `FRA.pdf` y `HOJA DE GASTOS.pdf`. Su respuesta no nombra `FRA.pdf`.
- **El folio 18 de la HUS474037.** El paso 1 de la última orden mostró el número
  de folio impreso en las hojas de la nota retrospectiva. Yesid pegó solo el
  paso 3, así que falta ver ese dato.
- **La carpeta «4.SOPORTES RADICA INICIAL - ANTERIOR 20-11-2026».** Guarda lo
  que se reemplazó y lo que salió de las 7 carpetas. La borra Yesid, a mano,
  cuando dé todo por bueno.
- **El LEEME y la hoja REVISAR del CUADRE de la entrega** todavía dicen que
  falta la nota 277774. Ya no aplica: está en la hoja 7 del folio de la factura
  de la HUS473958.
- **La nota crédito N° 277774 del 19/11/2026, por $20.254**, de la HUS473958.
  Según Yesid, está dentro de los soportes de esa factura («el pdf de la nota
  esta dentro de los soportes de esa facturta»). El bot la toma del folio de la
  factura del gestor, junto con la 160017 y la 219141 de la anulada HUS267378.
  La simulación no lo muestra: falta comprobar en el armado que el folio de la
  factura traiga las tres. El LEEME y la hoja REVISAR del CUADRE entregados
  todavía dicen que falta.

#### LO QUE SIGUE

1. El paso 1 de la última orden, para cerrar lo del folio 18.
2. La hoja de gastos de la HUS474116, si aparece.
3. Si lo pide, el trámite en DGH del 31126, como se hizo con el 31112. Para
   eso hace falta el export de DGH de esas 7 facturas.

#### CHANGELOG

- `tools/expedientes_adres.py` (versión `20-11-2026-H`): `buscar_carpeta()` ya
  no toma por carpeta del paquete la de «… - ANTERIOR <fecha>» que deja el bot
  al publicar (`MARCA_ANTERIOR`, la misma que usa `carpeta_de_lo_anterior()`).
- `tests/test_tools/test_expedientes_adres.py`:
  `test_la_carpeta_de_lo_anterior_que_deja_el_bot_no_es_otra_de_soportes` y
  `test_despues_del_piloto_la_corrida_siguiente_halla_sola_los_soportes`.
- `tools/README_expedientes_adres.md`: la versión H y el porqué.

- `tools/expedientes_adres.py`: `leer_anuladas()` reconoce «FACT. ANTERIOR»
  como la factura anulada.
- `tests/test_tools/test_expedientes_adres.py`:
  `test_la_relacion_de_facturas_anteriores_del_31126_tambien_se_lee`.
- `docs/DECISIONES_DEL_AUDITOR.md`: AD-26 y el caso de la HUS473958 en AD-17.
