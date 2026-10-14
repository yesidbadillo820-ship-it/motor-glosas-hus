### Revisión de unos RIPS en TXT del formato viejo: factura HUS573099, Positiva ARL (08-10)

**Qué pidió Yesid.** Un zip con 7 TXT de la «antigua resolución», para saber
si están bien. Son RIPS de la Resolución 3374 de 2000 de una sola factura,
HUS573099, cobrada a POSITIVA como ARL (contrato 000525-2017). Los archivos
son CT, AF, US, AC, AP, AM y AT del paquete 236971.

**Cómo se revisó.**
- Se cuadraron los números directamente sobre los archivos.
- Siete agentes trabajaron así:
  - dos buscaron el texto oficial de la norma: la Res. 3374 con su anexo, el
    lineamiento del Ministerio de 2019, y las resoluciones 2275/2023,
    1884/2024 y 948/2026;
  - uno revisó los archivos a ciegas;
  - cuatro intentaron tumbar cada hallazgo.
- Los archivos tienen datos del paciente: se quedaron en la máquina de
  trabajo y no entraron al repositorio.
- El informe no lleva el nombre ni el documento del paciente.

**Lo más importante.**
- **Formato que ya no aplica.** El AF dice que la factura se expidió el
  08/10/2026, y los servicios son del 17/10/2024.
  - El HUS está en el Grupo 1 del Ministerio: el RIPS en JSON es
    obligatorio desde el 01/10/2024.
  - La Res. 948 de 2026 (Diario Oficial 53.495, 19-05-2026) derogó la 2275,
    la 558 y la 1884.
  - Su art. 3 dice que el pagador no puede recibir una factura sin CUV.
  - **Conclusión:** si esa fecha es real, la factura no se radica con TXT;
    va con el RIPS JSON validado.
  - Que la norma aplique a este caso es deducción: ningún texto lo trata
    literalmente.
- **El valor no cuadra.**
  - Los servicios suman $135.904.936; el AF dice $131.291.212.
  - Sobran $4.613.724 en el detalle, sin descuento registrado.
- **Todas las fechas en un solo día.** Las 24 consultas y los 526
  procedimientos tienen el 17/10/2024, aunque se cobran 22 días de estancia
  (20 en UCI y 2 en intermedio). Quedan cientos de renglones idénticos, que
  pueden parecer cobros dobles.
- **Falta el archivo de hospitalización (AH).**
- **El ámbito dice «ambulatorio»** en los 526 procedimientos.
- **El código de la entidad dice «2415».** Debe ser de 6 caracteres; la
  guía del Ministerio de 2015 da ARL001 para Positiva.
- **El oxígeno no cabe en el campo:** 358.560 unidades (6 dígitos) en un
  campo de 5.

**Lo que se entregó.** El Excel `REVISION_RIPS_HUS573099.xlsx`, generado en la
máquina de trabajo, no en el repositorio. Trae cuatro hojas:
- **RESUMEN:** el cuadre del valor y los conteos;
- **HALLAZGOS:** 19, cada uno con prioridad, renglón, campo, norma citada,
  qué está verificado, corrección y quién decide;
- **LO_QUE_ESTA_BIEN;**
- **FUENTES.**

Ninguna corrección se hizo sobre los TXT: casi todas necesitan datos que solo
tiene el hospital (fecha real de la FEV, fechas de cada servicio, egreso,
descuento pactado).

**Segunda revisión (la versión corregida, el mismo 08-10).** El Excel es
`REVISION_2_RIPS_HUS573099.xlsx`.
- **Quedó bien:**
  - agregaron el AH (urgencias, del 17/10/2024 11:08 al 07/11/2024 23:44, vivo) y el CT lo cuenta;
  - la fecha final del AF es la del egreso;
  - los procedimientos dicen «hospitalario»;
  - las fechas ya van repartidas.
- **Lo que se dañó al corregir:**
  - los códigos 012506 y 013101 perdieron el cero (quedaron 12506 y 13101, lo que pasa al guardar el TXT en Excel);
  - la causa externa del AH es 13 (enfermedad general) y la del AC es 01 (accidente de trabajo);
  - la consulta de urgencias quedó fechada el 13/11/2024, después del egreso.
- **Sigue igual:**
  - las fechas repartidas por código: 109 terapias en un solo día;
  - diagnósticos distintos en cada archivo;
  - sobran $4.613.724;
  - el código «2415»;
  - el oxígeno con 6 dígitos;
  - y lo de fondo: la factura dice 2026 y va en TXT.

**Tercera revisión (US236971.zip, 16:35 del mismo 08-10).** El Excel es
`REVISION_3_RIPS_HUS573099.xlsx`. El AF y el US no cambiaron; los otros seis
archivos sí.
- **Quedó bien:**
  - **ya cuadra el valor:** los servicios suman $131.291.212, lo mismo que el AF. Los $4.613.724 de más estaban en el AC: 12 consultas traían $371.052 cada una, que es 12 × $30.921, el total del grupo repetido en cada renglón; y 4 traían $266.076 = 2 × $133.038;
  - los códigos 012506 y 013101 recuperaron el cero;
  - la consulta de urgencias ya dice 17/10/2024;
  - la causa externa del AH ya es 01, como el AC;
  - juntaron las dos líneas de solución salina (23 + 3 = 26 bolsas, el mismo valor) y el CT cuenta 64 renglones de AM;
  - el filtro antibacterial del AT ya tiene código (AG01009).
- **Para el médico auditor:** unificaron el diagnóstico en T07X (traumatismos múltiples, no especificados) en las consultas, los procedimientos y el ingreso del AH. El egreso sigue en A419 (sepsis). No se propone código.
- **Cambió, sin verificar:** las jeringas del AT pasaron a FMQ0174-1, FMQ0177-1, FMQ0178-1 y FMQ0179-1. Hay que ver si existen en la tabla pactada con Positiva.
- **Sigue igual:**
  - el código «2415» en el AF y el US (el validador lo rechaza);
  - el oxígeno con 358.560 unidades y el código V03AN01 (el validador lo rechaza);
  - las fechas del AP repartidas por código;
  - la fecha de 2026 con el RIPS en TXT (decisión de Cartera).

**Otra factura del mismo paciente: HUS573286 (09-10, US573286.zip).** Yesid preguntó si «esto ya se corrigió». **No es la misma factura.** Es la HUS573286 del mismo paciente y también de Positiva ARL (contrato 000525-2017), por otra hospitalización: del 14/12/2024 al 24/01/2025. El Excel es `REVISION_RIPS_HUS573286.xlsx`.
- **Está bien:**
  - cuadra el valor ($108.238.884);
  - el CT cuenta bien;
  - las fechas están dentro del período y el AP va repartido por día;
  - los códigos tienen su cero;
  - el ámbito es hospitalario;
  - el oxígeno ya cabe en el campo.
- **Error nuevo, que el validador rechaza:** el AH dice la factura **HUS346538**, no HUS573286.
- **Repite lo de la HUS573099:**
  - el código 2415 de la entidad (el validador lo rechaza);
  - el oxígeno con V03AN01, que no es CUM;
  - la fecha de 2026 con el RIPS en TXT (decisión de Cartera).
- **Para revisar:**
  - la causa externa: «1» en el AC (el campo es de 2 caracteres) y 13 en el AH, aunque paga la ARL;
  - los diagnósticos distintos: Z018, S069 y R104 (médico auditor);
  - 33 consultas con la fecha del egreso;
  - 42 días cobrados por 41 noches, con dos tarifas del 129A01.

**Segunda revisión de la HUS573286 (13-10, versión corregida del 09-10 a las 10:49).** El Excel es `REVISION_2_RIPS_HUS573286.xlsx`. Solo cambiaron el AC, el AH y el AP.
- **Quedó bien:**
  - el AH ya dice HUS573286;
  - la causa externa de las consultas ya es «01»;
  - las 33 consultas con la fecha del egreso se repartieron;
  - los 8 procedimientos con Z018 pasaron a S069;
  - sigue cuadrando: $108.238.884.
- **Error nuevo:** al repartir las fechas, la consulta del renglón 9 del AC (890602, $95.316) quedó el **10/12/2024**: 4 días antes del ingreso y fuera del período del AF.
- **Sigue igual:**
  - el código 2415, que el validador rechaza;
  - el oxígeno con V03AN01;
  - la causa externa 13 del AH frente a 01 del AC;
  - los diagnósticos distintos: Z018, S069 y R104;
  - 42 días cobrados por 41 noches;
  - la fecha de 2026 con el RIPS en TXT.

**Megaplano de Positiva para la HUS573099 (14-10).** Yesid pasó tres cosas: el instructivo del portal de cuentas médicas de Positiva (PDF, MIS-4-1-3-FR07 v13), la plantilla `megaplano_template.xlsx` y los RIPS del envío 236971 (`AP236971.zip`). Pidió llenar la plantilla con los RIPS, «lo más rápido posible».
- **El zip:** los archivos son los de la tercera revisión, salvo el AP. En el AP ya repartieron las fechas día por día, por ejemplo 5 terapias diarias durante 22 días. Era un pendiente de la tercera revisión.
- **Lo que se entregó** (en la máquina de trabajo, no en el repositorio, porque lleva datos del paciente):
  - `MEGAPLANO_POSITIVA_HUS573099.xlsx`: la plantilla con 706 renglones, uno por servicio (AC 24, AP 526, AM 64, AT 92);
  - `CONTROL_MEGAPLANO_HUS573099.xlsx`: de dónde salió cada dato y qué hay que confirmar.
- **Cómo se comprobó:**
  - la suma de los renglones da $131.291.212, igual que el AF;
  - en todos, cantidad × valor unitario = total;
  - todas las columnas se revisaron contra la longitud y la obligatoriedad de la plantilla.
- **Descripciones de consultas y procedimientos:** salen del catálogo de tarifas propias del HUS y de la homologación CUPS del motor.
- **Lo que falta (marcado en amarillo):**
  - la descripción de los códigos 937000 y 960200 (2 renglones cada uno): las tablas del motor no los tienen y no se inventó;
  - la cantidad del oxígeno: 358.560 no cabe en los 5 dígitos de la columna.
- **Lo que se supuso y hay que confirmar:**
  - código regional 28 (Oriente);
  - discapacidad «N»;
  - el código de detalle de las cirugías, vacío;
  - la fecha de la factura, 08/10/2026.
- **Algo que no cuadra:** la plantilla de Positiva da **1423** como código de ARL Positiva, y los RIPS dicen 2415.
- **El separador:** el portal pide el megaplano en .txt dentro de un .zip, y el instructivo no dice el separador.

**El megaplano, corregido con la representación de la factura (14-10).** Yesid pasó `HUS573099.xlsx`, la representación de la FEV. Con ella:
- **La fecha de la factura queda confirmada:** expedida el **08/10/2026 a las 09:35**. Ya no es un supuesto. Con esa fecha, la Res. 948/2026 pide el RIPS en JSON con su CUV.
- **Las descripciones que faltaban:** 937000 es «TERAPIA FONOAUDIOLOGICA INTEGRAL SOD» y 960200 es «INSERCION DE VIA AEREA OROFARINGEA SOD». Ahora todas las descripciones salen de la factura cuando el código coincide.
- **Las 3 cirugías van abiertas en sus componentes** (cirujano, anestesiólogo, ayudantía, sala, materiales), como las desglosa la factura:
  - el procedimiento principal va en la columna AK y el componente en la AL;
  - 012506, 013101 y 311302 suman exacto su valor;
  - el «ejemplo 1» que cita la plantilla no vino, y 3 componentes van en $0, como en la factura.
- **11 insumos traían en el AT de los RIPS otro código que el de la factura** (FMQ0182 → FMQ0182-1, FMQ3047 → FMQ2053, FMQ3609 → FMQ5223, FMQ3728 → FMQ5228, FMQ4339 → FMQ3608…), con la misma descripción, cantidad y valor. En el megaplano va el de la factura. **En los RIPS hay que corregirlo.**
- **El cruce código por código con la factura da diferencia $0.** Quedan 23 códigos que son el mismo servicio con otro código (CUPS o CUM en los RIPS, SOAT o código interno en la factura).
- **El megaplano tiene 716 renglones.** Lo único que no pasa la validación es la cantidad del oxígeno (358.560 en un campo de 5 dígitos). Así viene en la propia factura, así que cambiarla lo decide Facturación o Cartera.
- **No cuadra la hora de ingreso:** el AH de los RIPS dice 11:08 y la factura dice 07:27.

**Megaplano limpio, en .txt y .zip (14-10).** Yesid pidió «cuadrar los errores y entregar el archivo limpio en Excel, en TXT y cómo nombrar el zip». Se entregó `ENTREGA_MEGAPLANO_HUS573099.zip`, en la máquina de trabajo, con:
- el Excel;
- el CONTROL;
- un LEAME;
- dos .txt, cada uno con su .zip `HUS573099.zip`.

Lo que se corrigió:
- **El oxígeno** (358.560 × $20) va en 4 renglones de 89.640. La cantidad total, el valor y el código son los de la factura.
- **Los 3 componentes de cirugía en $0** se quitaron.
- **La fecha y hora de entrada** son las de la FEV (17/10/2024 07:27).
- **Los textos** van en mayúscula, sin tildes ni comas.

Cómo se comprobó, en los dos .txt:
- 716 renglones de 60 campos;
- la suma da $131.291.212;
- ninguna falla de largo, de campo requerido ni de cantidad × unitario.

Lo que no se pudo confirmar en el instructivo ni en la web de Positiva:
- **El separador.** Por eso van dos .txt, uno por coma y otro por pipe; se carga primero el de coma.
- **La regional** 28 (Oriente).

El portal no exige un nombre para el .zip: el instructivo usa «INST - 1». Se nombró con el número de la factura.

**Primer cargue en el portal: lote 7264197 (14-10).** El portal de Positiva devolvió 1.000 errores (el reporte se corta en 1.000) de dos clases, en todas las líneas:
- «Prefijo de la factura con tipo de dato incorrecto», en la columna 1;
- «Fecha De Salida Es Requerido», en la columna 55.

En el archivo la columna 55 sí tiene la fecha (07/11/2024). Que el portal la vea vacía, y que además tome el campo 1 como mal tipeado, quiere decir que **no partió el renglón en campos: el separador no es el que espera**. Muy probable, sin confirmar con Positiva.

Se agregó una tercera versión separada por punto y coma, el separador que usa el propio reporte de Positiva. El orden para probar es pipe y después punto y coma. Los datos no cambian.

**RIPS del envío 237022, factura HUS573286 (14-10): revisados y corregidos.** Yesid pidió «revisar estos RIPS y corregir los errores». Es la HUS573286 otra vez, ahora con los archivos del envío 237022. Se entregaron, en la máquina de trabajo, `US237022.zip` corregido y `REVISION_RIPS_US237022.xlsx`.
- **Lo que ellos ya corrigieron:**
  - la consulta del renglón 9 ya cae dentro de la hospitalización;
  - la habitación bajó de 22 a 21 días: ahora son 41 días por 41 noches, y el AF bajó a $107.627.233;
  - el AH ya tiene causa externa 01 y diagnóstico S069.
- **Lo que se corrigió aquí**, sin tocar valores, fechas, códigos de servicio ni diagnósticos:
  - el CT nombraba los archivos con 573286 y los archivos se llaman 237022: el validador no los habría encontrado;
  - el código de la entidad pasó de 2415 a 1423, el de ARL Positiva en el Anexo 2 de su plantilla. **Sin confirmar** en el validador de RIPS;
  - los textos quedaron sin tildes, «Ñ» ni «°».
- **Lo que falta:**
  - el CUM del oxígeno (V03AN01);
  - el CUM completo del Ensure Clinical (20109427 viene sin el consecutivo);
  - el diagnóstico Z018 de las 61 consultas, para el médico auditor;
  - confirmar que $107.627.233 es el valor de la FEV, o que hay nota crédito por $611.651;
  - la fecha de 2026 con el RIPS en TXT, que decide Cartera.

**Soportes de la HUS573286 (14-10).** Yesid pasó `RAN_900006037_HUS573286.zip`, con 8 PDF (CRC, EPI, FEV, HAM, HEV, PDE, PDX y RAN). Se entregaron, en la máquina de trabajo:
- `HUS_573286.zip`, listo para el cargue masivo de Positiva;
- `REVISION_SOPORTES_HUS573286.xlsx`;
- `US237022.zip`, actualizado.

Lo que se encontró:
- **La factura y los RIPS no cuadran.** La FEV vale **$108.238.884** y cobra 22 días de 129A01. Los RIPS 237022 dicen 21 días y $107.627.233. Diferencia: $611.651. Lo decide Cartera: o los RIPS vuelven a 22 días, o se hace nota crédito.
- **Riesgo de doble cobro.** El PDE traía la lista de chequeo de la factura **HUS346538** (29/01/2025, $114.334.166), de la misma hospitalización. La HUS573286 es una refacturación. Hay que confirmar que la HUS346538 está anulada.
- **Lo que se corrigió:**
  - se quitaron del PDE las 3 páginas de esa lista;
  - se sacó la descripción quirúrgica (DQX) de la HEV, páginas 1228 a 1233: 2 cirugías, el 22/12/2024 y el 02/01/2025;
  - la HEV se comprimió de 18,9 a 8,98 MB, sin perder páginas, porque Positiva admite máximo 10 MB por PDF;
  - los soportes van en la carpeta HUS_573286, como pide el cargue masivo;
  - la hora de ingreso del AH pasó de 01:18 a 00:13, según la epicrisis y la FEV.
- **Para revisar:**
  - fechas y códigos de las cirugías del AP frente a la descripción quirúrgica (021106, 867001 frente a 867002, 866701, 389105);
  - el diagnóstico de egreso de la epicrisis (Z018, J189…) frente al S069 del AH;
  - el motivo de consulta es una herida por arma de fuego causada por un tercero, y se cobra como accidente de trabajo: no viene el reporte del accidente;
  - los nombres de los PDF deben coincidir con los del módulo «Configuración» del portal.

**El portal rechazó el nombre del zip de los RIPS (14-10).** Al cargar `US237022.zip`, el portal de Positiva respondió «El formato del nombre del archivo no es válido» (error de validación de archivo, 1 error). Es un error del nombre, no del contenido.
- **Qué se sabe:** ni el instructivo de Positiva ni una búsqueda en la web dicen cómo debe llamarse el zip.
- **El único nombre que ya pasó esa revisión en el mismo portal** es el del megaplano, `HUS573099.zip`: el número de la factura. `US237022` es solo el nombre del primer archivo que se seleccionó al comprimir en Windows.
- **Lo que se entregó:** el mismo contenido con tres nombres, para probar en orden: `HUS573286.zip`, `CT237022.zip` y `237022.zip`.
- **Falta anotar cuál acepta el portal**, para dejarlo como regla fija.

**Los tres nombres de zip fallaron (14-10).** `HUS573286.zip`, `CT237022.zip` y `237022.zip` dieron el mismo «El formato del nombre del archivo no es válido». **Entonces no es el nombre del zip:** el portal objeta lo que va adentro.
- **Hipótesis, sin confirmar:**
  - el portal nuevo de Positiva (2026) no recibe el RIPS en TXT del formato viejo (Res. 3374), o espera otros nombres internos;
  - con la FEV de 2026, la Res. 948 pide el RIPS en JSON con su CUV.
- **Lo que se mandó:** una última prueba con los archivos internos en `.TXT` en mayúscula.
- **Lo que se le pidió a Yesid:**
  - la «lista de errores» que descarga el portal;
  - un pantallazo de la pantalla de cargue, con las opciones de tipo de archivo.
- **Camino alterno:** el megaplano (plano IPS) sí pasó la revisión de nombre en ese mismo portal. Se puede armar el de la HUS573286 como el de la HUS573099.

**La prueba con `.TXT` en mayúscula también falló, y se armó el megaplano de la HUS573286 (14-10).** El portal dio dos errores: «La extensión del archivo debe ser .txt» y «El formato del nombre del archivo no es válido».
- **Conclusión, por descarte:** la carga por lotes de Positiva no recibe los RIPS en TXT, con ningún nombre de zip ni de archivo interno. Lo único que ha pasado la revisión de nombre ahí es el megaplano: un zip con un solo `.txt` que se llama como la factura. No se confirmó con Positiva; se dedujo de las cinco pruebas fallidas.
- **El megaplano de la HUS573286 se armó como el de la HUS573099.** Las fuentes fueron los RIPS corregidos del envío 237022 y la representación PDF de la factura electrónica.
  - **La factura PDF se pasó a tabla:** 230 renglones que suman **$108.238.884**, igual que el total de la factura. Las 8 cirugías traen sus componentes, y cada una suma exacto.
  - **El megaplano:** 602 renglones de 60 campos. La suma es $108.238.884; diferencia con la factura: **$0**.
  - **Los insumos llevan el código de la factura**, no el de los RIPS. Ejemplos: FMQ0176 pasa a FMQ0176-1; FMQ3047, a FMQ2053; FMQ3728, a FMQ5228.
  - **Cobra los 22 días de habitación (129A01) que dice la factura.** Los RIPS dicen 21.
  - **Se revisó con la misma validación** que el de la HUS573099, en las tres versiones del separador: ninguna falla.
- **Lo entregado:**
  - `HUS573286.zip`, con `HUS573286.txt` separado por pipe (`|`): se sube primero, porque la coma ya falló con la HUS573099;
  - un paquete con las versiones en punto y coma y en coma, el Excel de la plantilla llena, el CONTROL y un LEAME.
- **Antes de radicar, Cartera decide:**
  - los $611.651 de diferencia: 22 días según la factura o 21 según los RIPS (si son 21, nota crédito y se rearma el megaplano);
  - que la HUS346538 esté anulada.
- **Falta anotar qué separador aceptó el portal**, para dejarlo como regla fija.

**Corrección: el portal sí recibe RIPS en TXT, por la opción «Plano RIPS» (14-10).** Yesid subió el megaplano por esa opción y salieron 7 errores: «Archivo AF / CT / US no encontrado», «el número de archivos debe ser entre 3 y 11», «8 caracteres más la extensión .txt», «el periodo del reporte es inválido» y «el formato del nombre del archivo no es válido». Son las revisiones del RIPS viejo. Lo anotado arriba —«la carga por lotes no recibe RIPS en TXT»— estaba mal. Yesid aclaró: «estamos trabajando en rips txt».
- **Lo que pide el nombre, muy probable y sin confirmar con Positiva:** el número de remisión (los 6 dígitos después de AF, CT, US…) es el **periodo, mes y año (MMAAAA)**. Lo dice el instructivo de RIPS de Colsanitas: «Número de remisión: corresponde al periodo reportado… noviembre de 2020… 112020, primero el mes y posterior el año, según como lo indica la resolución». Con 237022, el mes sería 23: por eso el portal decía que el nombre no era válido.
- **Lo que se entregó:** `HUS573286.zip` con los mismos RIPS corregidos, renombrados con la remisión **102026** (octubre de 2026, el mes de la fecha de remisión del CT y de la factura): CT102026.txt, AF102026.txt, US102026.txt, AC, AP, AM, AT y AH. En el CT se cambió solo el campo 3. Los demás archivos no cambiaron.
- **El nombre con la remisión MMAAAA pasó (14-10).** El portal ya abrió cada archivo: CT102026, AH102026 y AM102026 dicen «Este archivo se procesó correctamente, pero el cargue falló por errores en otros archivos del mismo paquete» (batch.related.failure). Queda confirmada la regla del nombre: tipo de archivo + mes y año de la remisión.
  - Revisados aquí, los 8 archivos cuadran entre sí: los registros que dice el CT; la suma de AC, AP, AM y AT igual al valor neto del AF ($107.627.233); la misma factura, el mismo prestador y el mismo documento del paciente en todos; las fechas dentro del periodo del AF.
  - **El error de verdad estaba en el AF:** «Valor neto no corresponde a la facturación electrónica» (línea 1, columna 5). Los otros 7 decían «se procesó correctamente». **El portal compara el AF con la factura electrónica.**
  - **Arreglo entregado:** el RIPS se igualó a la factura. En el AT, la habitación 129A01 de $611.651 pasó de 21 a 22 días ($13.456.322, renglón 94 de la factura). En el AF, el valor neto pasó a **$108.238.884**. No cambió nada más; la suma del detalle cuadra con el AF.
  - Si Cartera decide que eran 21 días, primero va la nota crédito por $611.651 a la factura, y después el RIPS con 21.
  - **Falta anotar si el portal lo aceptó.**
- Los agentes que se lanzaron para buscar el separador del plano IPS se pararon: Yesid no quiere esperar.

#### PENDIENTE

- **Del hospital (Cartera / Facturación):**
  - confirmar la fecha real de expedición de la FEV HUS573099;
  - confirmar si ya se había radicado antes;
  - averiguar por qué Positiva pidió TXT.

  Si la fecha es del 08/10/2026, la Res. 948 (art. 15) da 22 días hábiles
  para radicar con CUV.
- **De Facturación, tras la tercera revisión:**
  - el código de Positiva ARL en el AF y el US (6 caracteres);
  - el oxígeno en la unidad pactada, con su CUM;
  - la fecha real de cada terapia y de cada examen;
  - confirmar que los códigos FMQ…-1 y AG01009 son los pactados.
- **Del médico auditor:** confirmar el diagnóstico T07X con la historia clínica.
- **Defecto del motor encontrado de paso (sin arreglar).**
  `app/services/homologador_cups.py` y `app/data/cups_soat_homologacion.json.gz`
  describen distinto cinco códigos CUPS. Por ejemplo, el 903895 es «AST» en
  el primero y «creatinina» en el segundo. Los cinco son 890208, 890402,
  901225, 903866 y 903895. No se comparó todavía con la tabla CUPS oficial
  para saber cuál está bien.

#### LO QUE SIGUE

- Subir `HUS573286.zip` (pipe) y anotar qué separador aceptó el portal. Si
  falla, probar el de punto y coma. Con lo que pase, ajustar también el de la
  HUS573099.
- Si se confirma que va en JSON: armar el RIPS JSON desde estos TXT, con lo
  que sí está, y dejar marcados los datos que debe poner el hospital.
- Revisar el diccionario de `homologador_cups.py` contra la tabla CUPS
  oficial.
