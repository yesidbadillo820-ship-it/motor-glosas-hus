### Auditoría Guane–Comparta: lo que se puede subsanar, factura por factura (18-12)

Yesid preguntó si ya teníamos, por factura, lo que se encontró y lo que no frente a la resolución
de la acreencia, y de dónde sale. Se le dijo que sí:
`05_AUDITORIA_CLINICA\AUDITORIA_SERVICIOS_Y_SOPORTES_20261217_171449.xlsx`, con los puntos de la
resolución y lo que trae cada PDF por origen. Luego pidió: «quiero qur me saques un excel completo
donde con numero se diga que se puede subsanar y que no y de donde podemos sacar esa informacion
para subsanar con el nombre de su archivo». Quedó como GC-14.

**Lo que se le dio:** un comando de PowerShell, en sesión normal y sin administrador. Guarda en
`D:\AUDITORIA_GUANE_COMPARTA_2026\13_HERRAMIENTAS_Y_SCRIPTS\subsanar_factura_por_factura_20261218.py`
un programa y lo corre.
- El programa usa el cruce de las matrices del motor y escribe
  `SUBSANAR_FACTURA_POR_FACTURA_<fecha>.xlsx` en `10_INFORMES_POR_FACTURA`, con una copia en E:.
- El detalle está en la guía, en «Lo que se puede subsanar, factura por factura».
- Se probó con el caso inventado de las pruebas de las matrices:
  - salió con sus 3 hojas y sus fórmulas;
  - armó la frase con el nombre de cada archivo;
  - no sacó ningún nombre de paciente;
  - también corrió guardado con BOM, como lo deja PowerShell.
- En la prueba se arregló que el programa no corría en Python 3.11: tenía tildes dentro de las
  llaves de un texto con variables.

**Todas las reclamadas.** Yesid pidió enseguida: «y tambien quiero todas las facturas no solo las
que hablan de la glosa 18.1» (la 8.1). Se le dio otro comando, con el programa
`subsanar_todas_las_facturas_20261218.py`, que trae las 4.395.
- En las que no tienen la 8.1 la resolución no habla de soportes. Salen como «YA RECONOCIDA EN
  EL RECURSO», «DEPENDE DE LOS PAGOS» o «POR REVISAR SU GLOSA».
- Cada una va con lo que dicen las dos sábanas, su PDF, su radicación y sus archivos.
- Se probó con el caso inventado, que trae dos con la 8.1 y dos sin ella. No sacó ningún nombre
  de paciente.

**La corrida de verdad y la versión fácil de leer (18-12, GC-15).** Yesid subió cuatro Excel:
- el índice de las carpetas;
- los dos de lo que se puede subsanar, de las 08:54 (solo las glosadas) y de las 08:59 (las 4.395);
- el de la evidencia por origen.

Pidió: «revise el excel y hazmo mas complejo mas intuitivo mas facil de leer entender».
- **El de las 08:59 cuadra con el informe:**
  - 1.741 con la 8.1, que tienen $325.304.839 en juego, se reparten así:
    - SÍ, 397 ($27.008.491);
    - SÍ con el archivo de la Clínica, 127 ($20.509.607);
    - EN PARTE, 1.141 ($271.806.741): 1.046 recibidas por Comparta y 95 con solo la factura;
    - POR REVISAR, 1;
    - NO SE ENCONTRÓ, 75 ($5.949.100);
  - 2.654 sin la 8.1:
    - 61 ya reconocidas ($7.701.420 de $8.372.770);
    - 2.593 que dependen de los pagos ($229.702.432);
    - en total, $230.373.782 sin aceptar.
- **Se rehízo aquí mismo,** con los mismos datos, como `SUBSANAR_FACTURA_POR_FACTURA_20261218_FACIL.xlsx`.
  - Se entregó por el chat; no se cambió ninguna cifra.
  - Trae la portada con el semáforo, una fila corta por factura con las marcas ✓ y ✗ y el enlace a
    la carpeta, y las hojas por respuesta, de la de más plata a la de menos.
  - Se revisó en una vista en PDF.
- **Lo que mostró:**
  - 40 glosadas suman $222.781.680, el 68 % de lo que está en juego con la 8.1;
  - la afiliación aparece en 602 de las 1.741, la factura en 1.626, la historia en 448 y el contrato
    en ninguna;
  - la única «POR REVISAR» la nombra un documento que parece de otra IPS.
- **Privacidad (GC-03):** los cuatro Excel traen datos del caso, como facturas, valores y nombres de
  archivo. Quedan solo en el espacio de trabajo de esta sesión y no van al repositorio. El programa que
  rehízo el Excel tampoco va, porque se escribió para esos datos.

**En el motor (18-12, «Meterlo al motor»).** Lo que se puede subsanar sale ahora con
`tools\MATRICES_AUDITORIA.cmd`, con el formato fácil de leer (GC-15), y los programas dados por el
chat ya no hacen falta.
- **El programa:** `tools/auditoria_documental/subsanar_factura_por_factura.py`, versión 2026-12-18.
  Lo llama `matrices_de_la_auditoria.py`, que pasa a la versión 2026-12-18 y suma:
  - `SUBSANAR_FACTURA_POR_FACTURA_<fecha>.xlsx` en `10_INFORMES_POR_FACTURA`;
  - sus cifras en el resumen;
  - la copia del programa en `13_HERRAMIENTAS_Y_SCRIPTS`;
  - la opción `--copia-en`, que deja los dos Excel de factura por factura junto a las carpetas
    de E: (comprobados por su huella) y hace que «Abrir carpeta» apunte allá.
- **Las pruebas:** se sumaron 19 a las de las matrices, y ahora son 38. Se le hicieron 13 daños a
  propósito, y las pruebas los notaron todos.
- **El error que encontraron:** dos columnas se llamaban «Factura», la del número y la de la marca
  ✓ o ✗, y eso ya estaba en el Excel que se entregó por el chat. La de la marca se llama ahora
  «Factura y detalle», y el Excel del chat se volvió a mandar corregido.
- **El PR #1571:** la batería dio VERDE (41.452 pruebas pasan; cobertura 88,59 %). Yesid lo fusionó
  el 18-12.

**Con la herramienta, de verdad (18-12, 09:54).** Yesid la corrió en el PC con `--copia-en`, y dio
lo mismo que la corrida de las 08:59, en cada respuesta y peso por peso:
- con la 8.1, SÍ 397, SÍ con la Clínica 127, EN PARTE 1.046 + 95, POR REVISAR 1 y NO SE
  ENCONTRÓ 75: son las 1.741 glosadas y suman los $325.304.839 en juego;
- sin la 8.1, YA RECONOCIDA 61 y DEPENDE DE LOS PAGOS 2.593: suman $238.075.202, lo que falta
  para los $585.828.601 reclamados.

Los 17 hallazgos dieron lo mismo que el 17-12. Los dos Excel quedaron en E: «igual, por su huella».

**El informe, con lo que se puede subsanar (18-12).** Yesid escogió «Actualizar el informe». Se
entregó `INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261218.docx`, con el mismo nombre y la misma fecha
(GC-10). Quedó de 15 páginas y reemplaza al de 14 que se entregó antes ese día. Trae:
- el punto 10 de lo esencial;
- el apartado 5.11, con la tabla 11 y lo que no dice;
- un renglón en «Cómo se hizo», otro en el plan y otro en «Lo que este informe no dice»;
- los archivos de la corrida de las 09:54 en los anexos.

Cada cifra nueva se comparó con el resumen de las 09:54, y cada cambio se revisó en la vista en
PDF. El detalle está en la guía, en «El mismo informe, con lo que se puede subsanar».

#### PENDIENTE

- **Yesid:** llenar `[nombre]` y `[destinatario]` en la portada del informe. El de 15 páginas ya
  está guardado en `11_INFORMES_CONSOLIDADOS` (lo confirmó el 18-12: «Ya lo guardé»).
- **De lo de ayer:** correr el comando que quita la copia de D: (en la guía) y pegar la última
  línea.

#### LO QUE SIGUE

- Con el resumen de verdad, revisar una muestra de cada respuesta a mano y, si hace falta,
  ajustar las razones.
- Pasar también el Excel por origen (GC-13) a `matrices_de_la_auditoria.py`, con su prueba
  (lo propone Claude). Lo de subsanar ya está. Yesid dijo «Por ahora no» el 18-12: no se hace
  hasta que lo pida.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: GC-14.
- `docs/AUDITORIA_GUANE_COMPARTA.md`:
  - la sección «Lo que se puede subsanar, factura por factura», con «En el motor, y fácil de leer»;
  - el comando de las matrices con `--copia-en`;
  - «Con la herramienta, de verdad (18-12, 09:54)», después de fusionar el PR #1571;
  - «El mismo informe, con lo que se puede subsanar (18-12)» y la fila «6 a 11» del estado.
- `tools/auditoria_documental/subsanar_factura_por_factura.py` (nuevo, versión 2026-12-18).
- `tools/auditoria_documental/matrices_de_la_auditoria.py` (versión 2026-12-18):
  - `MATRICES["subsanar"]` y la opción `--copia-en`;
  - `copiar_y_comprobar`;
  - `armar_resumen(…, extra)`.
- `tests/test_tools/test_matrices_de_la_auditoria.py`: 19 pruebas nuevas.
- `tools/MATRICES_AUDITORIA.cmd`: el Excel nuevo y `--copia-en`, en su ayuda.
