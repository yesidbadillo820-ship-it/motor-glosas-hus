# Motor de Glosas HUS — Guía de uso paso a paso

**ESE Hospital Universitario de Santander · Cartera y Auditoría de Cuentas Médicas · SINAC SC SAS**

| | |
|---|---|
| **Qué es esta guía** | Cómo se usa el Motor de Glosas, paso a paso: cómo se entra, cómo se trabaja una glosa de principio a fin, qué hay en cada pantalla y qué hace cada botón. |
| **Para quién** | Gestores y auditores de glosas, coordinación de Cartera, administración del motor y quien llegue nuevo al área. |
| **Fecha y versión** | 28-11-2026 · versión 1.4 · trae lo del 18 al 28 de noviembre: DAN (4.26), azul noche desde el 28-11, los 17 temas de color de «Mi cuenta», «Para aprobar» en la Bandeja, «Analizar todos» una sola vez por glosa igual, «✍ Corregir a mano», el GI del día, y «Marcar radicada», que envía la respuesta por el canal de cada entidad (el correo, el robot de Horus) y resuelve ahí mismo, con «Sí quedó» o «No quedó», la que el robot dejó en duda. La 1.3 (17-11-2026): «Radicación y plazos» pasa a decir qué hay que resolver, con sus facturas, y prepara el paquete de radicación (3.3), y el paso 2 de «Radicar facturas nuevas» toma el ZIP de Y: (3.4). Ese mismo día se pasó una factura de prueba por toda la cadena: «Radicación y plazos» dice lo que el radicador ya marcó radicado (3.3), y la glosa que el motor contesta sola al importar llega calificada (3.2); y una glosa ratificada se re-analiza como ratificada (3.5). La 1.2 (13-11-2026) trajo los arreglos de las pruebas en vivo del 10 al 13 de noviembre (ver «Qué cambió en la versión 1.2»). La 1.1 (09-11-2026) trajo el menú por etapas (PN-26); la 1.0 era sobre el código de la rama `motor-glosas` después de la fusión del PR #1100. |
| **Cómo se hizo** | Se arrancó una copia del motor con datos inventados y se recorrieron las pantallas una por una, con las cuatro clases de cuenta. Los botones de esta guía son los que esa copia mostró en pantalla. Lo que no se pudo ver en vivo, como la redacción con IA, se sacó del código y se dice. |
| **Las imágenes** | Todas salen de esa copia de prueba. **Los pacientes, las facturas y los valores son ficticios.** Los nombres de las cuentas también. Donde la pantalla mostraba un dato real del hospital, como un número de contrato, se tapó. **Las figuras 2 y 3 ya muestran el menú por etapas; en las demás, el menú de la izquierda se ve como era antes del 09-11-2026.** Lo de cada pantalla es igual. |

> **Lo más importante antes de empezar.** El motor prepara el escrito de defensa,
> pero **el escrito lo revisa siempre una persona antes de radicarlo**. Y **nada se
> envía a una entidad sin la autorización de una persona**: el motor arma, revisa y
> propone; enviar, aceptar una glosa o firmar un acta lo decide usted.

---

## Contenido

- [Qué cambió en la versión 1.2](#qué-cambió-en-la-versión-12)
- [1. Antes de empezar](#1-antes-de-empezar)
- [2. El día a día, paso a paso](#2-el-día-a-día-paso-a-paso)
- [3. Las pantallas del día a día, una por una](#3-las-pantallas-del-día-a-día-una-por-una)
- [4. Las demás pantallas, una por una](#4-las-demás-pantallas-una-por-una)
- [5. Las pantallas que se abren desde otras](#5-las-pantallas-que-se-abren-desde-otras)
- [6. Preguntas frecuentes y mensajes del motor](#6-preguntas-frecuentes-y-mensajes-del-motor)
- [7. Palabras que conviene conocer](#7-palabras-que-conviene-conocer)

---

## Qué cambió en la versión 1.2

Del 10 al 13 de noviembre de 2026 cada pantalla pasó por una prueba en vivo, y lo que
salió se arregló. Lo que cambia para quien usa el motor está en la sección de cada
pantalla; aquí va el resumen.

| Pantalla | Qué cambió | Dónde está |
|---|---|---|
| **Inicio** | El embudo del dinero, las normas que más se citan y el caso del mes. | 2.1 y 3.1 |
| **Bandeja de glosas** | El aviso rojo cuenta todas las glosas; «Críticas» usa el mismo umbral del motor; la búsqueda mira en todas. Desde el 20-11-2026, la dirección recuerda la pestaña, los filtros, la página y la glosa abierta, y las teclas J y K (o «Anterior» y «Siguiente» en la ficha) pasan de una glosa a otra sin volver a la lista. Desde el 23-11-2026, la pestaña **Para aprobar** trae los escritos que dejó listos el piloto automático, con **Liberar** y **Devolver a revisión** en la ficha. | 3.2 |
| **Radicación y plazos** y **Radicar facturas nuevas** | Los arreglos de la prueba en vivo. Desde el 17-11-2026, «Radicación y plazos» empieza por lo que hay que resolver: cada cosa en una frase, con sus facturas y, de cada factura, sus soportes uno por uno. | 3.3 y 3.4 |
| **Analizar glosa** | Textos más claros y qué botones ve cada rol. Desde el 17-11-2026, el administrador puede pedir la IA de pago para un análisis, con el costo dicho antes. Desde el 19-11-2026, si la fecha de recepción viene vacía la toma del libro de recepción (ya no es obligatoria), y la IA de pago no se lanza en una factura sin soportes. Desde el 26-11-2026, **✍ Corregir a mano** cambia el escrito sin IA, y lo que devuelve **Refinar** pasa por los mismos frenos del análisis: si el escrito quedó mal, sale NO LISTO con el motivo. Desde el 01-12-2026, **Refinar** salió de la pantalla, y en su lugar está **📋 Respuesta de DGH**: pone en cada renglón la respuesta de la médica del trámite de DGH. Desde el 02-12-2026, **✅ Marcar factura como RESPONDIDA** lee los escritos de los conceptos: el texto fijo del motor, LISTO, ya no lo frena la confianza del piloto automático, y el control de calidad toma el código de respuesta de cada concepto. | 3.5 |
| **Glosas ADRES** | La tarjeta dice la misma cifra de la lista y los contadores cuentan todo. | 3.6 |
| **Conciliaciones** | El renglón sin decidir se avisa igual en todas partes y el calendario no repite mesas. Desde el 17-11-2026, la mesa muestra la respuesta que se dio a la glosa inicial y avisa al cerrar si un renglón reparte de más. Desde el 19-11-2026, la mesa en pantalla se une sola con su mesa del calendario, al cerrarla las glosas quedan CONCILIADAS con el valor del acta, y la sugerencia sabe cuándo el motor ya defendió la glosa. | 3.7 |
| **Objeciones DGH** | La celda del servicio vacía se marca como regla incumplida, y la fecha va con la hora de Bogotá. Desde el 19-11-2026, el archivo con renglones negativos o en $0 se baja solo después de aclararlos con la entidad. | 3.8 |
| **Pre-auditoría** | Los arreglos de la prueba en vivo, y las reglas para volver a cargar un envío (el del ADRES no tiene tope). | 3.9 |
| **Importar recepción** | Casilla «No enviar correos de esta importación». Desde el 19-11-2026, las glosas en $0 no van a la IA. Desde el 04-12-2026, en el texto de una glosa grande entra primero cada causal con lo mínimo, y si aun así falta algún concepto, el análisis lo avisa antes de radicar. | 3.10 |
| **6 · Consultar** | «Tarifas y normas» (antes «Normatividad») ahora tiene dos pestañas: «Liquidador de tarifas» y «Normas». Los soportes que se suben a mano se guardan en la carpeta del motor, no en el servidor. La malla contractual dice de qué fecha es. | 3.11, 4.11 y 4.20 |
| **Informes, Mando ejecutivo y Tablero** | Las tres pantallas sacan las cuentas de una sola fuente; «Export ERP» y «Auto-balancear» quedan apagados. | 3.12 y 4.15 |
| **Subir Excel** | Desde el 17-11-2026, coordinación puede quitar de la lista un proceso subido de más, y el libro repetido lo dice. Desde el 19-11-2026, la «Importación masiva» toma la fecha de recepción del libro cuando el lote no la trae, y por encima del tope de costo pide confirmarlo. Al subir un libro de recepción, las glosas sin fecha la reciben solas. Desde el 03-12-2026 recibe también el ZIP de VCO de COOSALUD y arma el paquete completo. | 2.2, 4.1, 4.21 |
| **Buzón** | La hora de Bogotá, el seguimiento que ya no se borra, y los avisos de plazo salen del Buzón. | 4.2 |
| **Vencimientos** | Desde el 19-11-2026, las glosas sin fecha de recepción reciben la de su libro, sin inventar ninguna: al analizarlas, al subir un libro o con una herramienta del PC. | 4.8 |
| **Validador RIPS y Validador ADRES** | Los arreglos de la prueba en vivo; el RIPS ya no da por vigente la Resolución 2275 de 2023. Desde el 09-12-2026, la pestaña del ADRES trae también el cuadro **Revisar el FUR y el FUR de servicios**, para revisar los dos Excel antes de subirlos. | 4.3 y 4.19 |
| **Configuración** | Ahora tiene dos pestañas: «Usuarios» y «Mi cuenta». | 4.5 |
| **Expediente** | Los diez arreglos de la prueba en vivo. | 4.10 |
| **Radicar respuestas por entidad** | «Por entidad» trae todo lo que está LISTO; el botón se apaga cuando no hay nada que radicar. Desde el 17-11-2026, el canal sale de la ficha del NIT del pagador, y dice «Por confirmar» cuando no la distingue. | 4.13 |
| **Auditoría (hoy «Registro de actividad») y Papelera** | Los arreglos de la prueba en vivo; la Papelera tiene «Restaurar». Desde el 09-12-2026 el botón se llama «Registro de actividad», anota quién entra al motor, y «Borrar para siempre» es solo de administración. | 4.16 y 4.22 |
| **Sugerencias** | El bombillo está en todas las pantallas y tiene «Mis reportes»; la pantalla es el Buzón con lo que reportó el equipo, y para cerrar un reporte hay que escribir la nota. | 1.2, 4.2 y 4.23 |
| **DAN** | Desde el 20-11-2026, un robotcito; desde el 28-11-2026, azul noche con los ojos ámbar: en «Analizar», sobre la caja de la glosa; en lo demás, en la barra de arriba. Cuenta lo de hoy y reacciona a lo que pasa. Se esconde a un clic y vuelve desde «Mi cuenta». | 4.26 |
| **Diagnóstico** | En claro y legible en modo oscuro; «Reindexar soportes» pregunta antes; «Billing forense IA» ahora se llama «Gasto de la IA» y es solo de administración. | 4.24 |
| **Pre-auditoría antes de facturar** | La hora de Bogotá; se busca por parte del número; consulta ya la puede leer; lo revisado a mano va marcado. | 4.17 |
| **Salud Total** | El archivo de extemporaneidad sale con sus 12 columnas; la fecha se pide desde que se abre; la IA avisa lo que cuesta y no se paga dos veces. Consulta ya no la tiene. Desde el 20-11-2026 opera como las demás entidades: está en «3 · Enviar», ya no en «En prueba». | 4.18 |
| **Subir Excel e Informes** | Desde el 20-11-2026 el gestor no los tiene, ni en el menú ni llamándolos por la dirección. Coordinación, administración y consulta los conservan como estaban. | 1.2, 4.1 y 3.12 |
| **Radicar respuestas a glosas** | Desde el 20-11-2026 empieza por la pestaña «Qué hacer»: el estado del robot en palabras y lo pendiente, en el orden en que conviene hacerlo. Cada gestor ve solo las facturas que le asignó el libro de recepción y puede mandar al libro las suyas. «✔ La radiqué a mano» y «Volver a enviar» una que falló ya funcionan. | 4.25, 4.13 y 4.14 |
| **Importar recepción (asignaciones)** | Desde el 20-11-2026 el resumen dice qué renglones no traen gestor, qué gestor se parece a varios usuarios y qué factura llega con dos gestores. Ninguna glosa se asigna a ciegas, y cada cambio de gestor queda en «Registro de actividad». | 3.10 |
| **Importar recepción (conceptos aparte)** | Desde el 02-12-2026, la exportación del DGH de una sola factura le pone sus conceptos a la glosa que ya está, y subirla otra vez no los repite. El resultado dice «conceptos del DGH», con la factura, en vez de «0 glosas detectadas». | 3.10 |
| **Importar recepción (fechas corregidas)** | Desde el 09-12-2026, el archivo que se vuelve a subir con la FECHA RADICACION o la FECHA DOCUMENTO DGH corregidas le corrige la glosa; antes la fila se tomaba como repetida. Si con las fechas nuevas una glosa ya contestada queda extemporánea y su respuesta no lo alega, el resultado lo avisa (P-92). | 3.10 |
| **Centro de robots** | Desde el 04-12-2026, la ficha **Radiografía de cartera**: un Excel con cinco miradas a todas las glosas (los escritos por radicar con su riesgo, la plata escondida, los contratos, la mesa por entidad y los tiempos). Solo lee la base. | 4.12 |

**Las imágenes.** Las de Inicio, el menú, Informes, el Mando, el Validador RIPS y
Configuración ya son de noviembre. En las demás, el menú de la izquierda se ve como era
antes; lo de cada pantalla es igual.

---

## 1. Antes de empezar

### 1.1 Cómo entrar

1. Abra el navegador, mejor Chrome o Edge, y entre a la dirección del motor que le dio
   coordinación.
2. Escriba su **correo** y su **clave**, los mismos de la página de siempre. El ojo que
   está al lado de la clave la muestra mientras la escribe.
3. Oprima **Ingresar**.
4. Si su cuenta tiene **doble verificación**, aparece el campo «Código de 6 dígitos de
   su aplicación»: escriba el código que le muestra la aplicación del celular.
5. **La primera vez que entra, la página le pide cambiar la clave.** Escoja una propia
   y no la comparta.

![Figura 1. La pantalla de ingreso.](guia/img/01-ingreso.png)

**Su rol lo da su cuenta**, no hay que escogerlo. El motor tiene cuatro:

| Rol en pantalla | Quién es | Qué puede hacer |
|---|---|---|
| **Gestor** | Quien trabaja las glosas | Trabajar sus glosas, escribir y aprobar escritos, armar archivos y lanzar robots con su piloto. |
| **Coordinación** | Coordinación de Cartera | Todo lo del gestor, más repartir el trabajo, ver las glosas de todos, el buzón de incidencias, los tableros, la conciliación, importar la recepción y la configuración. |
| **Administración** | Quien administra el motor | Todo lo de coordinación, más el diagnóstico, las sugerencias del equipo y las operaciones delicadas. |
| **Consulta** | Quien solo mira | Ve la bandeja, los informes y la mayoría de las pantallas, pero no puede cambiar nada. |

**La sesión dura 8 horas.** Después el motor pide entrar de nuevo. Para salir antes,
oprima **Salir**, arriba a la derecha.

### 1.2 La pantalla principal

![Figura 2. La pantalla de Inicio, con el menú por etapas a la izquierda y la barra de arriba.](guia/img/02-inicio.png)

**La barra de arriba** sirve en todas las pantallas:

| Elemento | Qué hace |
|---|---|
| **Botón del menú** (las tres rayas) | Abre o cierra el menú de la izquierda. |
| **SINAC** | La marca del motor. |
| **Buscar por factura, radicado o paciente…** | Busca una factura en la bandeja. Escriba el número y oprima Enter. |
| **E.S.E. HUS · Todas las entidades** | Escoge una sola entidad: Inicio y la bandeja muestran solo las cifras de esa entidad. El motor la recuerda mientras la pestaña esté abierta. |
| **El bombillo** | Abre «Reportar un fallo o sugerir una mejora», con la pestaña «Mis reportes» (4.23). En las pantallas de siempre va en la barra de íconos de esa pantalla. |
| **La luna** | Cambia entre modo claro y modo oscuro. |
| **Su nombre y su rol** | Dicen con qué cuenta entró. |
| **Salir** | Cierra la sesión. |

**El menú de la izquierda va por las etapas del trabajo** (desde el 09-11-2026): recibir
lo que llega, responder, enviar y cerrar, y aparte las facturas nuevas, lo que se
consulta y los informes. Cada etapa lleva su número; debajo están sus pantallas:

| Etapa | Pantallas | Capítulo |
|---|---|---|
| Arriba de todo | **Inicio**: lo primero de hoy, lo que vence, lo listo para radicar y las mesas de la semana. El gestor y consulta tienen adentro las pestañas «Mi día» y «Mi desempeño». | 3.1 y 4.9 |
| **1 · Recibir** | **Subir Excel**, con las pestañas «Recepción» (solo coordinación y administración) e «Importación masiva». Desde el 20-11-2026 el gestor no la tiene. **Buzón**, para coordinación y administración. | 4.1, 3.10, 4.21 y 4.2 |
| **2 · Responder** | **Bandeja de glosas**, con las pestañas «Mis glosas», «Vencimientos» e «Historial». **Analizar glosa**. | 3.2, 4.6 a 4.8 y 3.5 |
| **3 · Enviar** | **Objeciones DGH**. **Radicar respuestas a glosas**, con las pestañas «Qué hacer» (no la tiene consulta), «Robots en portales», «Por entidad» y «Centro de robots». **Glosas ADRES**. **Salud Total**. | 3.8, 4.25, 4.14, 4.13, 4.12, 3.6 y 4.18 |
| **4 · Cerrar** | **Conciliaciones** (el número azul cuenta las mesas de la semana) y **Radicación y plazos**. | 3.7 y 3.3 |
| **5 · Facturas nuevas** | **Pre-auditoría ↗**, que se abre en su propia página. **Radicar facturas nuevas**. **Validadores**, con las pestañas «RIPS» y «ADRES (FURIPS)». | 3.9, 3.4, 4.3 y 4.19 |
| **6 · Consultar** | **Tarifas y normas**, con las pestañas «Liquidador de tarifas» y «Normas». **Contratos y tarifas**, con la pestaña «Malla contractual». **Soportes**. | 3.11, 4.4, 4.11 y 4.20 |
| **7 · Informes** | **Informes**, con las pestañas «Gestión», «Mando ejecutivo» (coordinación y administración) y «Tablero». Desde el 20-11-2026 el gestor no la tiene. | 3.12 y 4.15 |
| **Administración** (plegado) | **Configuración**, con las pestañas «Mi cuenta» (todos) y «Usuarios» (coordinación y administración). Registro de actividad, Papelera, Expediente, Sugerencias y Diagnóstico, según el rol. | 4.5, 4.16, 4.22, 4.10, 4.23 y 4.24 |
| **En prueba** (plegado) | Pre-auditoría antes de facturar. | 4.17 |

**Las pestañas.** Las pantallas que son lo mismo con otro filtro, o que hacen el mismo
trabajo por otro camino, van juntas: en el menú hay una sola entrada y, arriba de la
pantalla, una fila de pestañas lleva a las demás. La bandeja, por ejemplo, tiene arriba
«Bandeja · Mis glosas · Vencimientos · Historial». Cada pestaña es la misma pantalla de
antes, y el menú marca la entrada de la familia.

**Las etiquetas.** «En prueba» marca lo que está hecho pero todavía no se ha probado en
el PC con casos reales. «Experimental» marca lo que todavía no es para el trabajo
diario.

**El número rojo de la bandeja** dice cuántas glosas vencen en 3 días hábiles o menos.
Las ya vencidas se ven al poner el mouse sobre «Bandeja de glosas» y en la pestaña
«Vencimientos».

Arriba del menú, **«Res. 2284/2023 · vigente»** recuerda que los códigos de glosa y los
plazos que usa el motor son los de esa resolución. El botón de al lado del logo
**pliega o despliega el menú**, para ganar espacio. «Administración» y «En prueba» se
abren y se cierran con un clic; el motor recuerda cómo los dejó.

**Cada rol ve sus pantallas, y con el menú por etapas nadie perdió ninguna:**

| Rol | Pantallas | Entradas del menú | Las que no ve |
|---|---|---|---|
| Gestor | 28 | 15 a la vista y 2 plegadas | Subir Excel con su Importación masiva, Importar recepción, Buzón, Informes (Gestión), la pestaña «Usuarios» de Configuración, Expediente, Mando ejecutivo, Tablero, Registro de actividad, Pre-auditoría antes de facturar, Sugerencias y Diagnóstico |
| Coordinación | 37 | 18 y 5 | Sugerencias y Diagnóstico. «Mi día» y «Mi desempeño» los abre desde «Expediente». |
| Administración | 39 | 18 y 7 | «Mi día» y «Mi desempeño», que abre desde «Expediente» |
| Consulta | 26 | 13 y 2 | Importar recepción, Buzón, la pestaña «Usuarios» de Configuración, Registro de actividad, Papelera, Expediente, Mando ejecutivo, Sugerencias y Diagnóstico. Tampoco las de trabajo: «Analizar glosa», «Qué hacer» de «Radicar respuestas a glosas», «Radicar facturas nuevas», «Validadores» (RIPS y ADRES) y «Salud Total». |

Desde el 12-11-2026 todos tienen «Mi cuenta» (su tema, sus atajos de texto, sus
vacaciones y su doble clave): es la primera pestaña de «Configuración».

Desde el 20-11-2026 el gestor no tiene «Subir Excel» ni «Informes» (PN-63). Si
escribe la dirección de una pantalla que su menú no le da, la página le dice que esa
función es de coordinación y administración, con un botón para volver al inicio; y
si llama sus rutas a mano, el motor le contesta lo mismo. Ese mismo día ganó «Qué
hacer» (4.25).

![Figura 3. El menú por etapas, con «Administración» y «En prueba» abiertos, como lo ve administración.](guia/img/03-menu-etapas.png)

### 1.3 Tres cosas que conviene saber

1. **Todo pasa en una sola página.** Algunas pantallas, como «Analizar glosa» o
   «Conciliaciones», son de la página de siempre, pero se abren aquí mismo, dentro de
   la página nueva. No se sale a otro lado. Esas pantallas traen su propia barra de
   íconos arriba. La única que se abre aparte es la pre-auditoría.
2. **Nada sale sin su autorización.** Las acciones que escriben en un portal, cargan
   glosas a la bandeja con IA o mandan correos piden confirmación, y quedan anotadas
   con su nombre, la fecha y la hora.
3. **El motor se actualiza solo.** Cuando llega una versión nueva, la página se
   recarga sola. Si ve el aviso «El motor se está actualizando», espere unos segundos.

---

## 2. El día a día, paso a paso

Este es el recorrido de un día normal. Cada paso dice en qué pantalla se hace; el
detalle de cada pantalla está en los capítulos 3, 4 y 5.

### 2.1 Empezar el día: Inicio

1. Entre al motor. Lo primero que sale es **Inicio** (figura 2).
2. Lea **«Lo primero de hoy»**: dice si hay glosas que vencen en 3 días hábiles o
   menos, mesas de conciliación hoy, escritos detenidos o escritos listos para radicar.
   Si no hay nada urgente, lo dice en verde.
3. Mire las **cuatro tarjetas**:
   - **Glosas abiertas**: cuántas y por cuánto, con **Ver bandeja →**;
   - **Vencen en ≤ 3 días hábiles**, con **Priorizar hoy →**;
   - **Listas para radicar**: los escritos que el motor no detuvo, con **Revisar →**;
   - **En conciliación esta semana**: las mesas de lunes a domingo, con
     **Cronograma →**.
4. Revise la tabla **«Lo que vence primero»**: las glosas abiertas, de la que menos
   tiempo le queda a la que más, con los días hábiles contados hoy. Haga clic en una
   para abrirla.

### 2.2 Recibir el libro de Cartera: «Subir Excel»

Cuando Cartera manda el libro GLOSAS_Y_DEVOLUCIONES:

1. Abra **1 · Recibir → Subir Excel**.
2. Arrastre el libro al recuadro, o haga clic en él para escogerlo.
3. El motor lo revisa en segundos, **sin cargar nada**:
   - reconoce las hojas;
   - cruza la lista de Cartera con los conceptos de DGH;
   - revisa los plazos y los valores.
4. Lea el resultado:
   - las **cinco tarjetas**: facturas, vencidas, vencen hoy, margen crítico e
     incidencias;
   - la tabla **«Lo que encontró»**: una fila por cada problema, con quién lo arregla
     y qué hacer.
5. Los problemas quedan en el **buzón**. Coordinación los reparte desde allí.
6. Si todo está bien, se oprime **«Importar a la bandeja…»** para cargarlas. Al
   terminar, la IA prepara las respuestas, lo que tiene costo, y a cada gestor le
   llega su Excel por correo. Por eso pide autorización, y queda anotado quién la dio.

El detalle está en el capítulo 4.1.

> Mientras se termina de probar «Subir Excel» en el PC, coordinación puede seguir
> cargando la recepción como siempre, con **Importar recepción** (capítulo 3.10).

#### El paquete de COOSALUD: el ZIP de VCO (desde el 03-12-2026)

En la misma casilla se sube el ZIP que se baja del portal VCO de COOSALUD, con la hoja de
Cartera del día y la fecha del cargue. El motor arma el paquete y lo muestra por pasos
(CO-32):

1. **El paquete.** La planilla de VCO revisada contra el portal (VERDE o ROJO), los
   plazos, las listas, el piloto, los SOPORTES y la CALIDAD. Si falta la hoja de Cartera,
   lo dice, y **«Volver a armar»** lo arma con ella sin subir otra vez el ZIP.
2. **Contestar en VCO.** **«Mandar el piloto a VCO»** y, revisado el piloto en el portal,
   **«Mandar el resto»**.
3. **OBJECIONES para DGH.** **«Buscar la base en el PC»** o **«Subir la base»**. El lote
   en ROJO no se deja bajar.
4. **MASIVO para el Ing.** Con el export de SEGUIMIENTO de DGH, y el correo para copiar.
5. **El GI y su carpeta.** Se escribe el GI, y el robot del PC arma SOPORTES y el PDF.
6. **La bandeja del motor.** **«Anotar en la bandeja»** le pone a cada concepto el código
   y el texto que fueron a VCO. Con el GI y el pantallazo de cierre de VCO, la glosa queda
   radicada ante la entidad y sale del reloj de Vencimientos (P-300).
7. **«Guardar en el PC».** Todo junto en Documentos, en «COOSALUD <fecha del cargue>».

Lo suelto (facturas por régimen, en qué GI quedó una factura y el índice de soportes) está
en el Centro de robots. El detalle, en `docs/CONTEXTO_COOSALUD.md` (sección 3.0).

### 2.3 Trabajar una glosa de la bandeja

1. Abra la **Bandeja de glosas**.
2. Escoja la pestaña. La más usada es **«Abiertas»**. Para lo urgente, use
   **«Vencidas»** o **«Vencen en ≤ 3 días»**.
3. Haga clic en una glosa: **a la derecha sale su ficha**. Ahí están el caso, los
   valores, lo que glosa la entidad, los soportes que necesita, el escrito y lo que ya
   se le envió a la entidad.
4. Lea la **banda del veredicto**, arriba de la ficha:
   - **LISTO**: el motor no le encontró defectos al escrito;
   - **LISTO — antes de radicar, complete**: le falta un dato, y la lista dice cuál;
   - **NO LISTO**: el motor lo detuvo, y dice por qué;
   - **Sin calificar**: el escrito no tiene veredicto guardado.
5. Oprima **«Responder en Analizar»**, o **«Abrir en Analizar»** si ya tiene escrito,
   para escribir o revisar la respuesta (paso 2.4).
6. Cuando el escrito esté bien:
   - **PDF radicable**: baja el escrito listo para radicar;
   - **Marcar respondida**: la glosa pasa a respondidas;
   - **Marcar radicada**: cuando ya se radicó ante la entidad.

### 2.4 Escribir la respuesta en «Analizar glosa»

1. Abra **Analizar glosa**, desde el menú, desde la ficha de la bandeja o con
   **«Nueva respuesta a glosa»** en Inicio.
2. **Pegue la glosa** en el recuadro: el texto, la fila del Excel o el correo de la
   entidad. El motor reconoce la entidad, el código y el valor.
3. Si quiere, use el botón **+**:
   - subir los PDF de soporte;
   - una foto de la glosa;
   - el correo de la entidad;
   - buscar un CUPS.
4. Revise las **pastillas** de debajo: factura, fechas, etapa, valor aceptado y tono.
   Haga clic en una para cambiarla. El valor aceptado va en números (5000 o 5.000), y
   las fechas no pueden ser de después de hoy.
5. Oprima la **flecha naranja**, o Ctrl+Enter.
6. **Si falta un dato, el motor pregunta antes de escribir:** por ejemplo, la factura,
   las fechas o la etapa. Puede darlo o seguir sin él.
7. Lea el **resultado**:
   - lo que el motor leyó;
   - el contrato y la tarifa;
   - el **veredicto**;
   - el escrito.
8. **Revise el escrito como si fuera el auditor de la entidad.** El motor trae debajo
   la lista de los puntos por los que la entidad lo tumbaría.
9. Si está bien:
   - **Imprimir / PDF radicable**;
   - **Copiar texto**: copia solo el escrito, sin los avisos internos, para pegarlo
     en el portal de la entidad;
   - **Marcar respondida**.

   Si no, corríjalo o vuelva a pedirlo.

**Una factura con varios renglones: «⚡ Analizar todos».** Al abrir la factura
desde la bandeja salen sus conceptos a la izquierda, cada uno en «⚖ Defender».
«⚡ Analizar todos» los contesta en fila. Desde el 24-11-2026 (MG-24) analiza **una
sola vez** los renglones que traen la misma glosa:
- es la misma glosa si trae el mismo código y la misma observación de la entidad;
  en las de tarifa (TA), también el mismo servicio;
- ese análisis nombra todos sus servicios y el valor de todos, y la respuesta
  queda en cada renglón, con la plata de cada uno;
- el aviso antes de empezar dice cuántos análisis serán;
- el PDF lleva una hoja por glosa, con la suma de sus renglones;
- si después refina ese escrito, el cambio pasa también a los demás renglones de
  su glosa.

Un renglón sin observación, o que no va en «⚖ Defender», se analiza solo.

Desde el 01-12-2026 (MG-34), **lo que ya está respondido no se vuelve a analizar**:
- antes de empezar, el motor mira qué renglones ya tienen su respuesta guardada, la
  misma que muestra la Bandeja: la de la médica, la escrita a mano o la de la IA;
- esos se traen como están, sin IA y con su veredicto, y quedan en el lote junto con
  los que se analizan;
- el aviso antes de empezar dice cuántos se traen y cuántos se analizan;
- si usted le cambió la acción a un renglón en la lista (por ejemplo, «✓ Aceptar
  100%»), ese sí se analiza, con la acción nueva;
- para volver a analizar uno con IA, ábralo en la lista y use «Analizar».

Si el motor no alcanza a leer lo que está guardado, no analiza nada y lo dice: la IA
cambiaría la respuesta de la médica por la suya.

Al abrir desde la Bandeja una factura que ya está contestada, «Analizar» muestra el
escrito de sus conceptos, el mismo de la Bandeja (01-12-2026). Antes salía el letrero
de «requiere soportes» de la glosa de la factura.

El detalle está en el capítulo 3.5.

### 2.5 Armar el archivo de OBJECIONES para Dinámica Gerencial

1. Abra **Objeciones DGH**.
2. Suba los dos archivos:
   1. las glosas de la entidad, el Excel que mandó;
   2. los servicios facturados, el export de DGH.
3. Escoja la entidad, o deje «Reconocerla sola», y la fecha de la objeción.
4. Oprima **Armar el archivo**.
5. Salen dos archivos:
   - **OBJECIONES**, el que se carga en DGH;
   - **CRUCE**, el respaldo, con la hoja **REVISAR** para lo que el auditor debe mirar.

El detalle está en el capítulo 3.8.

### 2.6 Responder en el portal de la entidad con un robot

- **MUTUAL SER, desde «Subir Excel»:**
  1. Escoja las facturas y oprima **«Revisión previa de las escogidas»**: el robot
     solo lee el portal.
  2. Mire qué glosas bloquea el portal y qué códigos no tienen texto.
  3. Envíe **de a una factura**, con **«Enviar…»** y la casilla **«Autorizo»**.

  El detalle está en el capítulo 4.1.
- **Lo que tiene pendiente, en orden, en la pestaña «Qué hacer» de «Radicar
  respuestas a glosas»** (capítulo 4.25): ahí manda sus respuestas a radicación,
  pide el robot y resuelve lo que quedó a medias. Solo salen sus facturas.
- **COOSALUD y SIMED (Dispensario), desde «Radicar respuestas a glosas», pestaña
  «Robots en portales»:** primero un piloto de una factura y después el resto
  (capítulo 4.14).
- **FOMAG (Horus), en la misma pestaña, desde el 27-11-2026:** el robot escribe la
  respuesta en Horus renglón por renglón:
  - el código de respuesta;
  - el escrito;
  - $ 0 aceptado;
  - el PDF radicable.

  Después la guarda. Primero va **«🧪 Ensayo sin guardar»**, con la factura: llena el
  formulario, deja el pantallazo y el texto de cada renglón, y no guarda nada. Después
  va el piloto de una factura. Si Horus pide «No soy un robot», márquelo en la
  ventana que se abre: el robot espera 4 minutos. Detalle en
  `tools/README_radicar_glosas_fomag.md`.
- **Cualquier otro bot, desde la pestaña «Centro de robots»** de la misma pantalla
  (la de «Automatización»): cada uno con su tarjeta (capítulo 4.12).

> **Regla de oro de los robots:** primero un piloto de una factura. Nada se envía sin
> autorización, y lo que el robot hace queda con su evidencia.

> **Desde el 27-11-2026, nada sale con un escrito que hoy no pase los frenos (G-62).**
> Antes de que el robot radique o de que salga el correo, el motor vuelve a revisar el
> escrito, sin IA. Si dice **«El escrito no pasa los frenos de hoy: …»**, la glosa
> queda NO LISTO en la Bandeja con ese motivo. Corríjala con «✍ Corregir a mano» o
> vuelva a analizarla.

### 2.7 La conciliación

1. Abra **Conciliaciones**.
2. En el **calendario** vea las mesas del mes o de la semana, o agende una con
   **+ Agendar mesa**.
3. **Antes de la mesa:** en «Armar el acta», suba los Excel de los radicados y oprima
   **Armar y descargar acta**.
4. **En la mesa:** use **Abrir mesa en pantalla** para llevar el acta en vivo.
5. **Al final:**
   - **Revisar cuadre**;
   - **Descargar Excel optimizado**;
   - **Acta firmable (PDF)**.

El detalle está en el capítulo 3.7.

### 2.8 Radicar facturas nuevas y seguir los plazos

1. En **Radicación y plazos**, oprima **Armar el informe** (o **Actualizar el
   informe**, si ya hay uno): recorre las carpetas de Y: y tarda varios minutos. Puede
   seguir trabajando mientras tanto.
   - Cuando termina, la pantalla dice **qué hay que resolver**, cada cosa en una frase:
     «Hay 17 facturas listas para radicar», «Hay 18 facturas por radicar a las que les
     falta algo»…
   - **Ver las facturas** abre la lista de esa frase. **Revisar soportes**, en cada
     factura, muestra sus documentos uno por uno: cómo se llama cada archivo, cómo se
     debería llamar, dónde está y por qué quedó marcado.
2. En **Radicar facturas nuevas** (5 · Facturas nuevas):
   - **Paso 1:** escoja la entidad y el mes, y vea qué facturas están LISTAS o NO
     LISTAS, con el porqué. Las que ya tienen paquete o ya se marcaron radicadas
     salen aparte.
   - **Paso 2:** arme el paquete de las LISTAS que faltan. La primera vez, arme los
     pilotos: una factura falsa por cada entidad.
   - **Paso 3:** radique a mano, por el canal de la entidad, y marque lo que ya subió,
     con la fecha y el número de radicado.

   Si el informe del paso 1 no es de hoy, la pantalla lo avisa en amarillo: actualícelo
   antes de armar.

**Nada de esta pantalla se envía a una entidad.** El detalle está en los capítulos 3.3 y
3.4.

---

## 3. Las pantallas del día a día, una por una

Son las doce que iban arriba en el menú hasta el 09-11-2026; desde ese día cada una
está en su etapa o es pestaña de otra (1.2). Cada pantalla trae lo mismo: para qué sirve, quién la ve, cómo se usa y qué hace cada
botón. Los botones van con el nombre que muestra la pantalla.

### 3.1 Inicio

**En el menú:** arriba de todo.

**Para qué sirve:** ver de un vistazo lo urgente de hoy en todo el hospital, o en la
entidad que escoja arriba. **Quién la ve:** todos los roles. El gestor ve lo suyo;
coordinación y consulta ven lo de todos.

| Botón o elemento | Qué hace |
|---|---|
| **Radicación y plazos** | Abre la pantalla de radicación y plazos (3.3). |
| **Nueva respuesta a glosa** | Abre «Analizar glosa» para escribir una respuesta nueva (3.5). |
| **Lo primero de hoy** | Dice lo urgente: escritos detenidos, glosas que vencen en 3 días hábiles o menos, mesas de hoy, escritos listos para radicar. Cada aviso trae su botón, por ejemplo **Radicar →**. |
| **Ver bandeja →** (tarjeta «Glosas abiertas») | Abre la bandeja con las glosas abiertas. |
| **Priorizar hoy →** (tarjeta «Vencen en ≤ 3 días hábiles») | Abre la bandeja con las que vencen pronto. |
| **Revisar →** (tarjeta «Listas para radicar») | Abre la bandeja con los escritos que el motor no detuvo. |
| **Cronograma →** (tarjeta «En conciliación esta semana») | Abre el calendario de conciliaciones. |
| **Filtrar por factura o radicado…** | Busca dentro de la tabla «Lo que vence primero». |
| **CSV** | Baja esa lista, hasta 100 glosas, para abrirla en Excel. |
| **‹ ›** | Pasan de página en la tabla. |
| **Una fila de la tabla** | Abre esa glosa en la bandeja. |

**Las cifras del mes**, debajo de las tarjetas (las pidió Yesid el 10-11-2026). Son de
todo el hospital, o de la entidad escogida arriba; no de cada gestor.
- **El embudo del dinero:** facturado, glosado, respondido dentro del plazo,
  levantado en conciliación y la glosa que se sostuvo, cada uno con su porcentaje.
  Al pie dice lo que aún no tiene mesa agendada. Lo que el motor no tiene dice «sin
  dato»; por ejemplo, lo facturado, mientras no se cargue la Radicación de Cuentas del
  DGH en Pre-auditoría.
- **Las normas que más se citan** en los escritos del mes.
- **El caso del mes, contado completo:** la glosa con más plata en discusión entre las
  que llegaron este mes, paso por paso. Su número la abre en la bandeja.

Más abajo están **«Mesas de esta semana»**, **«Validaciones pendientes»** (los escritos
NO LISTO) y **«Valor glosado por entidad»**. **Si pasa el ratón por una cifra, dice de
dónde sale.**

### 3.2 Bandeja de glosas

**En el menú:** 2 · Responder.

**Para qué sirve:** es la mesa de trabajo. Todas las glosas, con su ficha a la derecha
y todo lo que se puede hacer con cada una. **Quién la ve:** todos los roles.
Coordinación abre con «Todas»; el gestor, con «Las mías». Desde el 20-11-2026 su letra
es más grande (15 px en vez de 14), en la lista, en la ficha y en sus ventanas; el menú
y la barra de arriba siguen igual.

![Figura 4. La bandeja: la lista a la izquierda y la ficha a la derecha.](guia/img/04-bandeja.png)

**Arriba de la lista:**

| Botón o elemento | Qué hace |
|---|---|
| **Pegar facturas** | Desde el 16-12-2026. Se pega la columna de facturas de un Excel, tal cual (HUS0000585496, HUS585496 o 585496; una por renglón o separadas por coma o espacio; hasta 300), y la bandeja muestra solo esas, con las pestañas y los filtros de siempre. Una franja arriba dice cuántas salen en esa pestaña, cuántas están en otra pestaña o con otro filtro (con **Ver en «Todas»**) y cuáles no están en la bandeja (con **Copiar las que no están**). **Quitar la lista** vuelve a mostrar todas. La lista queda en la dirección de la página: al volver de «Analizar», sigue puesta. Desde la misma franja, **Analizar estas N** abre en «Analizar», una tras otra, las glosas de esa pestaña y corre en cada una «Analizar todos», sin preguntar en cada una: lo que ya tiene respuesta se trae como está, sin la IA. Abajo a la derecha sale un letrero con cómo va, con **Detener** (para al terminar la glosa que va), y al final dice cuáles no se pudieron analizar y por qué. Puede tardar varios minutos por glosa. Después, **Radicar estas por entidad** abre «Radicar respuestas por entidad» (4.13) con solo las facturas de la lista. |
| **Bajar la lista** | Baja la lista que se está viendo, con los filtros puestos, para abrirla en Excel. |
| **Analizar una glosa nueva** | Abre «Analizar glosa» en blanco. |
| **Las pestañas** | Cada una es un filtro, con su número al lado: **Abiertas**, **Vencidas**, **Vencen en ≤ 3 días**, **Listas para radicar**, **No listas**, **Sin calificar**, **Para aprobar** (desde el 23-11-2026: los escritos que dejó listos el piloto automático, ver abajo), **Ratificadas** (la entidad sostuvo la glosa: sigue la mesa de conciliación), **Cerradas** y **Todas**. Desde el 20-11-2026 se ven las cinco que más se usan (Abiertas, Vencidas, Vencen pronto, Listas y Sin calificar) y las demás salen con **Más (5) ▾**; la que está escogida se ve siempre, y «Para aprobar» también, cuando tiene algo. |
| **Las mías / Todas** | Solo las glosas a su nombre, o las de todos. Desde el 20-11-2026, «las mías» son las del correo suyo o de alguien de su equipo y, si la glosa no tiene correo, las que traen exactamente su nombre o el de alguien de su equipo (no importan las mayúsculas ni los espacios de más; las tildes sí). Ya no cuentan los parecidos. Es la misma regla de «Mis glosas» y «Mi día». |
| **Todas las causales** | Filtra por la familia del código: FA facturación, TA tarifas, SO soportes, AU autorización, CO cobertura, CL calidad o pertinencia, SA seguimiento de acuerdos. |
| **Entidad** | Filtra por entidad. Desde el 20-11-2026 trae la lista de las entidades que el motor conoce: se escoge de ahí o se escribe una parte del nombre. |
| **Factura, radicado, paciente, NIT o #glosa** | Busca en la lista. Desde el 20-11-2026 acepta también el NIT de la entidad y el número de la glosa con numeral (**#8814**, el que sale en la ficha como «Glosa #8814»). Si en la pestaña abierta no está, dice en qué estado quedó y lleva a «Todas» con el botón **Ver en «Todas»**. |
| **Calificar sin IA** (en la pestaña «Sin calificar») | Califica en lote las glosas que ya tienen escrito: el motor revisa sus marcas y sus citas de normas. Los folios contra los PDF solo se revisan al analizar. |

**Lo que llega ya calificado** (desde el 17-11-2026). La glosa que el motor contesta sola al importar el libro o la recepción llega con su veredicto: LISTO o NO LISTO, con el motivo. Antes llegaba «Sin calificar» y había que oprimir **Calificar sin IA**. Si la respuesta salió de un texto fijo (una extemporánea o una que llegó ratificada), la ficha dice que se calificó sin IA. El veredicto dice que el motor no le encontró defectos al escrito: **revisarlo antes de radicar sigue siendo de una persona.**

**Si «Abiertas» sale vacía y hay glosas ratificadas,** la pantalla lo dice y manda a la pestaña «Ratificadas»: ya no dice «¡Todo al día!».

**Para aprobar** (desde el 23-11-2026). Es el primer paso del motor como agente de
auditoría de glosas. El piloto automático revisa las glosas que ya tienen escrito y deja
como **borrador** las que pasan sus reglas (confianza alta, riesgo bajo, valor bajo).
Un borrador nunca sale solo: espera que una persona lo apruebe. Antes eso se hacía en
otra pantalla, y cualquiera aprobaba los de cualquiera. Ahora:
- la pestaña trae los borradores, con su número; cuando hay alguno se ve sin abrir «Más»;
- la ficha dice **lo que decidió el piloto**: la regla, la confianza, el riesgo y con qué
  se escribió el escrito;
- **Liberar: queda respondida** pasa la glosa a respondidas a nombre de quien hizo el
  clic. **Devolver a revisión** la saca de los borradores sin responderla, con el porqué
  si se escribe uno. Las dos cosas quedan en la bitácora del piloto;
- el gestor ve, libera y devuelve solo los suyos (la misma regla de «Las mías»);
  coordinación y administración, los de todos;
- si el corte del OCR detuvo la glosa (los soportes no se leyeron completos), la ficha
  lo dice en amarillo. Si no tiene escrito, **no** ofrece «Liberar»: se contesta en
  «Analizar» o se devuelve a revisión, y el motor tampoco deja liberarla. Si el corte
  fue al volver a analizarla, se ve el escrito que tenía de antes, y ese sí se puede
  liberar después de revisarlo.

**La bandeja recuerda dónde estaba** (desde el 20-11-2026). La dirección de la página
(#/bandeja?…) lleva la pestaña, la causal, la entidad, «Las mías / Todas», lo buscado,
la página y la glosa abierta. Al recargar, al volver de «Analizar glosa» o al pasarle
el enlace a un compañero, la bandeja abre ahí mismo, con la fila de la glosa a la
vista. Antes caía siempre en «Abiertas», página 1. Cinco cosas que conviene saber:
- si se cambia la entidad en la barra de arriba, esa manda sobre la que traía el
  enlace;
- desde el 23-11-2026, la casilla de la entidad de la bandeja y la barra de arriba
  dicen lo mismo. Si en la casilla se escoge o se escribe una entidad completa de la
  lista (no importan las mayúsculas ni las tildes), la barra la toma. Si se escribe
  solo una parte del nombre, la bandeja busca por esa parte y la barra queda en
  «Todas las entidades», porque solo tiene nombres completos;
- desde el 23-11-2026, al entrar por el menú o por el buscador de arriba (sin pestaña
  en la dirección), la bandeja abre en «Abiertas», aunque la última vez se hubiera
  quedado en otra. El enlace que se copia de la bandeja sí trae su pestaña;
- los enlaces de antes (los de Inicio y los de correos viejos) siguen sirviendo;
- «Atrás» sale de la bandeja: lo que se hace adentro no suma pasos.

El gestor que abre un enlace con «Todas» ve las suyas, como siempre.

**La glosa del enlace aparece aunque esté en otra página** (desde el 23-11-2026). Si
el enlace dice página 1 y la glosa quedó en la 3 (porque entraron glosas nuevas, por
ejemplo), la bandeja va a la página 3 y la marca. Si con esa pestaña y esos filtros la
glosa no está en la lista (porque ya se cerró, o es de otra causal), lo dice arriba de
la lista, y su ficha sigue abierta a la derecha.

**Cada glosa de la lista** muestra:
- la factura, la entidad, el código, el servicio y el valor;
- los días hábiles que le quedan;
- el radicado, el paciente y el veredicto del escrito.

Un clic abre su ficha.

**Con el teclado** (desde el 20-11-2026): la tecla **J** abre la glosa siguiente de la
lista y la **K** la anterior, sin volver a la lista; al llegar al final de la página
siguen con la página de al lado. **Enter** sobre una fila la abre. Mientras se escribe
en un campo (el buscador, la entidad), J y K son letras y no mueven nada. La tecla **?**
muestra todos los atajos.

Desde el 23-11-2026, la lista también se recorre con las flechas:
- **↑** y **↓** pasan de fila en fila;
- **Inicio** y **Fin** van a la primera y a la última;
- la **barra espaciadora** abre la ficha, igual que Enter.

El lector de pantalla dice en qué fila va. **Tab** sigue saltando como siempre.

**Las páginas** (desde el 20-11-2026): abajo de la lista van los números («1 2 3 … 24»)
para saltar a una página, además de las flechas. Desde el 23-11-2026, al lado está
**Ir a la página**: se escribe el número y se oprime Enter. Si el número pasa de la
última página, va a la última. La dirección guarda la página, así que al recargar se
queda ahí.

**La ficha de la glosa:**

![Figura 5. La ficha de una glosa (datos ficticios).](guia/img/05-bandeja-ficha.png)

En la primera línea de la ficha van **‹ Anterior** y **Siguiente ›**, con el puesto de la
glosa en la lista («12 de 78»): pasan a la glosa de al lado sin volver a la lista, igual
que las teclas K y J. En la primera de todas, «Anterior» está apagado; en la última,
«Siguiente».

Arriba van la factura, el radicado, el número de la glosa, cuánto le queda y la
**banda del veredicto**. La banda dice LISTO, LISTO con datos por completar, NO LISTO o
Sin calificar, con la confianza en porcentaje y lo que falta antes de radicar. Desde el
23-11-2026, al lado de la confianza sale **¿Qué es?**: de qué piezas está hecha (la
cláusula del contrato, las normas verificadas, un precedente, la calidad del escrito, los
soportes, los datos y los valores), los niveles y para qué sirve: **para priorizar la
revisión, no para decidir si se radica**. Eso lo dice la banda.

| Botón | Qué hace | Quién lo ve |
|---|---|---|
| **Responder en Analizar** | Abre la glosa en «Analizar glosa» para escribir la respuesta. | Gestor, coordinación y administración |
| **Abrir en Analizar** | Igual, cuando la glosa ya tiene escrito o ya está respondida. | Gestor, coordinación y administración |
| **PDF radicable** | Baja el escrito en PDF, listo para radicar. Desde el 09-12-2026 (P-158), quien no ve al paciente (consulta, o el gestor de una glosa que no es suya) lo baja con las iniciales del paciente, y cada descarga queda en el registro de actividad. Lo que el motor envía a la entidad sigue con el nombre completo. | Todos, si hay escrito |
| **Liberar: queda respondida** | Solo en los borradores del piloto automático (pestaña «Para aprobar»): la glosa pasa a respondidas, a nombre de quien hizo el clic. En esos borradores reemplaza a «Marcar respondida». | El gestor de la glosa, coordinación y administración, si hay escrito |
| **Devolver a revisión** | Solo en los borradores del piloto automático: la glosa sale de «Para aprobar» sin quedar respondida, con el porqué si se escribe uno. | El gestor de la glosa, coordinación y administración |
| **Marcar respondida** | Pasa la glosa a respondidas. | Gestor, coordinación y administración, si hay escrito y no está respondida (y no es un borrador del piloto) |
| **Marcar radicada** | Anota que ya se radicó ante la entidad, con el número que dio la entidad. Desde el 20-11-2026, si la glosa no tiene respuesta en el motor (ni escrito ni la marca de respondida), pide además el **motivo**, que queda en «Registro de actividad»; por ejemplo, «se respondió por fuera del motor». Desde el 27-11-2026 la ventana **envía la respuesta ella misma** por el canal de la entidad (ver abajo). | Gestor, coordinación y administración |
| **⋮ (Más acciones)** | Abre las demás acciones (tabla de abajo). | Todos |

**La ventana de «Marcar radicada», según la entidad (27-11-2026).** Yesid: «la idea es que todas queden como hicimos proteger que desde hay mismo el boton de marcar radicada se envie la respuesta sin entrar a otros lados».

- **Por correo** (FAMISANAR, SANITAS, ASMET SALUD, COMPENSAR, CAPITAL SALUD, COMFACHOCO, PONAL, SOS y SSS): el GI, el correo listo y «Enviar a …» desde el buzón del hospital. Las direcciones que salen de la ficha de Cartera van con su casilla, y con ellas solo sale la prueba al buzón: el envío de verdad queda apagado hasta que Cartera las revise y pasen a la plantilla del correo, como las de FAMISANAR (P-264, G-73: «No se manda nada "como está"»). Hoy son COMPENSAR, CAPITAL SALUD, COMFACHOCO, PONAL, SOS y SSS. FAMISANAR, SANITAS y ASMET SALUD (desde el 09-12-2026, PN-98) van sin casillas y sí salen de verdad: sus direcciones las confirmó un correo que Cartera ya había enviado. Con el envío, la glosa queda radicada con el GI y se arma su carpeta. Si el escrito está NO LISTO, «Enviar a …» se apaga y aparece «Enviar igual a …»: el motor lo envía igual, por decisión del gestor, y lo deja anotado en la radicación y en la auditoría (G-79, 17-12-2026). Con el robot del portal (SIMED, Horus, SIE, GENESIS) es igual: aparece «🤖 Radicar igual en …», y el robot la radica con la decisión anotada. **SANITAS** (17-12-2026): si su Excel (900006037.xlsx) trae varias facturas que están en la Bandeja, salen todas en el mismo correo. Van con el mismo GI, un PDF por factura con el número de la factura por nombre y el Excel lleno de todas, y todas quedan radicadas. Si a una le falta respuesta o no está en la Bandeja, no sale nada y la ventana dice cuál. «Enviar igual» también llena el Excel. Si una factura del Excel ya se contestó en DGH y no en el motor (la HUS581265, 17-12-2026, PN-99), sus renglones se llenan con la respuesta del trámite de DGH: `venv\Scripts\python.exe tools\llenar_excel_sanitas_con_dgh.py --excel "…\900006037.xlsx" --dgh "…\HUS0000581265.xlsx"` (sesión normal, sin administrador), con el reporte CRRPTRAMITEOBJECION de esa factura. Deja el Excel lleno en la carpeta `LLENO_CON_DGH`, al lado del de SANITAS, y dice renglón por renglón qué puso y qué no cuadra. Ese Excel se sube en «El Excel para SANITAS» de la otra factura, y el motor lo envía. Si la contestada en DGH no está en la Bandeja, va en el Excel como quedó, sin su PDF; si está en la Bandeja, sale también con su PDF y queda radicada con el mismo GI, y sus renglones van como vinieron. Si un renglón del Excel trae un código que en la Bandeja quedó con otro (la toracostomía de la HUS581265: SO2103 en SANITAS, SO0801 en DGH), el motor lo cruza por el mismo servicio y el mismo valor, solo si hay uno, y lo avisa en «🔎 Revisar qué va».
- **FOMAG (Horus)**: el GI y «🤖 Radicar en Horus». El robot corre en el PC del HUS que tenga abierto el agente de bots (`tools\AGENTE_BOTS.cmd`, sesión normal); si Horus pide «No soy un robot», hay que marcarlo en la ventana que abre el robot en ese PC. La ventana dice cómo va. Cuando Horus confirma, la glosa queda radicada con el GI y la carpeta lleva el pantallazo y el PDF. Si es la primera vez, primero «🧪 Ensayo sin guardar». **Si el robot la deja en duda** (envió y Horus no confirmó), la misma ventana lo dice, con lo que vio el robot, y trae **«✔ Sí quedó»** y **«✖ No quedó»** (desde el 28-11-2026, G-63): usted mira el portal y lo dice ahí mismo, sin ir a «Radicar respuestas». «Sí quedó» pide el número de radicado que muestra el portal (si no lo tiene a la vista, queda «verificado a mano», con su nombre y la hora) y la deja radicada con el GI y su carpeta; «No quedó» la devuelve a la cola para que el robot la intente otra vez. Hasta que alguien lo diga, nadie la vuelve a mandar: así no se radica dos veces.
- **DUSAKAWI (SIE)**, desde el 09-12-2026: el GI y «🤖 Radicar en SIE (DUSAKAWI)», con «🧪 Ensayo sin guardar» la primera vez, como en Horus. Yesid: «no, la idea es que se radique todo desde el motor como ya se habia quedado claro en la bitacora» (G-63). El robot abre la factura en «Respuesta Glosa 1», pone en cada renglón «Glosa 996 (GI = 0)» y, como observación, solo el párrafo de la extemporaneidad, el mismo en todos; sube el PDF en «Soportes Adicionales» con el tipo «Detalles de cargos» y oprime «Enviar». Antes de escribir mira la columna «Envio Respuesta» de la búsqueda de SIE: si ya trae fecha, no envía otra vez. Después de «Enviar», esa fecha es la que dice que quedó, y el pantallazo de la búsqueda es el comprobante. Hoy solo radica la extemporánea (RE9502), con la misma observación en todos los renglones: otra respuesta, plata aceptada o renglones que no cuadran con SIE quedan para una persona. La clave de SIE se guarda en el PC (`tools/README_radicar_glosas_dusakawi.md`), y el robot entra siempre con ella por la entrada de prestadores de SIE: sin la clave, SIE muestra «Respuesta Glosa 1» pero no encuentra ninguna factura («Error no manejado»). Si SIE no confirma, la ventana trae «✔ Sí quedó» y «✖ No quedó», como en Horus. El SIMED (Dispensario) también tiene su robot en esta ventana desde el 03-12-2026.
- **PROTEGER (GENESIS)**, desde el 09-12-2026 (P-263, G-73: «Se construye, como el de Horus»): el GI y «🤖 Radicar en GENESIS (PROTEGER)», con «🧪 Ensayo sin guardar» la primera vez. Antes de oprimirlo, abra en el PC el Chrome de GENESIS (`tools\ABRIR_CHROME_GENESIS.cmd`, sesión normal) y entre con su usuario: el robot usa esa sesión y nunca ve la clave. El robot busca la NG de la factura en «Notificación Glosa», abre «Gestionar Glosa», mira que el valor de GENESIS sea el del motor, pone lo aceptado, el escrito (sin el «$», que GENESIS borra), el CUV y el .json del RIPS que el motor encuentra en el servidor de radicación o en el de facturación electrónica, y el PDF en un .zip, y guarda. Hoy radica las glosas de un solo servicio en GENESIS y con un solo escrito; si la factura sale en dos NG, si el valor no cuadra o si el motor no encuentra el CUV y el RIPS, queda para una persona y la ventana dice por qué. Si GENESIS no confirma, la ventana trae «✔ Sí quedó» y «✖ No quedó», como en Horus. La de PROTEGER cuyo nombre no dice PROTEGER (por ejemplo, «CAJACOPI EPS S.A.S.») no la toma el robot: la ventana lo dice y pide la evidencia.
- **Donde el motor todavía no la envía solo**, la ventana dice por dónde se radica y por qué, y pide el número y la evidencia como siempre: SALUD TOTAL (envío por FileZilla), COOSALUD y Mutual Ser (su robot cierra lo que cargó el paquete), NUEVA EPS y DGH (las radica una persona) y los portales que todavía no tienen robot.

**Las fichas de una misma glosa (18-12-2026, P-343).** A veces el motor tiene dos fichas de la misma glosa: la del libro de Cartera y la de «Analizar glosa». Pasa cuando la glosa trae varios códigos, porque «Analizar glosa» solo aprovecha la ficha que ya existe si hay un código. Desde el 18-12, cuando una de las dos queda radicada (por el correo, el robot o «Marcar radicada»), la otra queda radicada con ella: lleva el mismo número, la misma fecha y una observación que dice con cuál salió («Radicada junto con la glosa …»). Las que ya estaban así se corrigen solas al arrancar el motor, cada una con su renglón en la auditoría. Solo se juntan si son de la misma factura, de la misma recepción (el mismo día) y del mismo valor, y una de las dos es la suelta de «Analizar glosa». La inicial y la ratificada de una factura no se juntan nunca, porque llegan en días distintos. En el Excel de control de envíos el envío sale una sola vez. Caso real: la HUS0000576726 de FAMISANAR salió por correo el 02-12 y POR_VENCER la seguía dando por vencida el 18-12.

![Figura 6. «Más acciones» de la ficha, como lo ve coordinación.](guia/img/06-bandeja-mas.png)

| Acción del menú «⋮» | Qué hace | Quién la ve |
|---|---|---|
| **Copiar el escrito** | Copia el escrito para pegarlo en otro lado. | Todos, si hay escrito |
| **Enviar a revisión** | Pasa el escrito de borrador a revisión. | Gestor, coordinación y administración, si está en borrador |
| **Aprobar** | Aprueba el escrito que está en revisión. | Coordinación y administración |
| **Devolver a borrador** | Lo devuelve para que se corrija. | Coordinación y administración |
| **Agregar la nota crédito** (o **Editar la nota crédito**) | Anota la nota crédito cuando se aceptó una parte. | Gestor, coordinación y administración, si hay valor aceptado |
| **Mesa de conciliación ↗** | Abre la pantalla de conciliaciones, con el calendario filtrado por la entidad de la glosa (desde el 19-11-2026). | Todos |
| **Reasignar** | Le pasa la glosa a otro gestor. | Coordinación y administración |
| **Eliminar (a la papelera)** | La manda a la papelera, de donde coordinación puede restaurarla. Antes dice cuál glosa es, avisa lo que hay que saber (si ya se radicó, si la entidad ya decidió…) y pide la razón, que es obligatoria (4.22). Desde el 23-11-2026 pide además escribir el número de la factura (o el de la glosa, si no tiene factura): con otro número no borra nada. Y durante 10 segundos sale **Deshacer**, que la devuelve a la bandeja con su mismo número. | Coordinación y administración |

Desde el 23-11-2026, **Reasignar** y **Eliminar** siguen al final del menú, pero debajo
de una raya con el rótulo **Zona delicada**, para que no se escojan por error. Hacen lo
mismo de antes. El gestor no las tiene, así que tampoco ve el rótulo.

**Más abajo, la ficha trae:**

| Parte | Qué muestra | Botones |
|---|---|---|
| **El caso** | Paciente, entidad, responsable, fecha de la glosa, radicación de la factura y código de respuesta | **Ver el documento (RIPS)** |
| **Los valores** | Lo **facturado** (o «sin dato», si la hoja de recepción no lo trajo: no se supone), lo **glosado** con lo que sigue en disputa, y lo **aceptado** con lo recuperado o la nota crédito. Desde el 01-12-2026, si la factura se contestó por conceptos, lo glosado, lo aceptado y el código de respuesta son los de sus conceptos, los mismos del PDF y del correo. Si los conceptos van con códigos distintos, salen todos, cada uno con sus conceptos (por ejemplo «RE9801 en CL0701; RE9901 en FA0101 y SO5801») | — |
| **Lo que glosa la entidad** | Cada concepto con su código, su servicio, su valor y el motivo que escribió la entidad | — |
| **Los soportes que necesita esta glosa** | Los PDF del servidor de radicación que pide esa glosa | **Ver** abre el PDF en la página que cita el escrito. **Bajar** lo baja con el nombre que pide la Res. 2284. |
| **El escrito** | El texto de la respuesta | **Copiar**, **PDF** y **Escribirlo en Analizar** (o **Volver a escribirlo en Analizar**) |
| **Lo que ya se le envió a la entidad (Z:)** | Lo que el servidor Z: tiene de esa factura | **Buscar lo ya enviado**, y **Bajar** en cada archivo |

### 3.3 Radicación y plazos

**En el menú:** 4 · Cerrar.

**Para qué sirve:** saber qué hay que resolver en la radicación de las facturas
—cuáles son, qué les pasa y qué se puede hacer— y, debajo, ver las cifras de lo radicado
en Y:, lo que vence y las glosas en riesgo. **Quién la ve:** todos los roles ven lo que
vence; lo de las facturas, gestor, coordinación y administración.

![Figura 7. Radicación y plazos.](guia/img/16-plazos.png)

> La figura 7 es de antes del 17-11-2026. Hoy la pantalla empieza por **«Lo que hay que
> resolver en la radicación»**, y las cifras de la figura quedan debajo, plegadas, en
> **«Las cifras del informe»**.

**Lo que hay que resolver en la radicación.** Sale del informe de lo radicado en Y:.
Cada cosa va en una frase que dice cuántas facturas son, con lo que se puede hacer, y en
este orden:

| Grupo | Qué trae |
|---|---|
| **Se puede resolver ya** | Las facturas listas para radicar y las que están por radicar y les falta algo. |
| **Necesita una decisión suya** | Las que siguen sin radicar y ya pasaron los 22 días hábiles, las que no tienen fecha y las de «Con inconvenientes». El motor no decide por usted. |
| **Para revisar** | Las radicadas sin la evidencia de que se subieron y las que tienen soportes mal nombrados. |
| **Depende de Facturación** | Las expedidas que no tienen carpeta en Y: y las que les falta algo en el servidor de Facturación (net22). |
| **Para saber** | Las radicadas tarde, las radicadas sin el XML, el RIPS o el CUV en Y:, y las que están en carpetas de manejo interno. |

| Botón o elemento | Qué hace |
|---|---|
| **Armar el informe** / **Actualizar el informe** | Vuelve a leer las carpetas de Y:, el DGH y net22. **Tarda varios minutos**, y se puede seguir trabajando mientras tanto. Arriba dice de cuándo es el informe; si tiene más de un día, lo avisa. **Si el motor no alcanza el servidor de soportes, no lo actualiza:** lo dice, y sigue valiendo el informe anterior (desde el 18-11-2026). |
| **Número de factura** → **Revisar sus soportes** | Abre los soportes de esa factura, esté o no en alguna lista. |
| **Ver las facturas** | Abre la lista de esa frase. |
| **De esas:** (los óvalos) | Parten la cifra. Por ejemplo, de las que les falta algo en net22: «El RIPS 6.129». Al oprimir uno, la lista sale solo con esas. |
| **De esas, N ya las marcó el radicador…** | Sale en lo que falta por radicar (las listas, las que les falta algo, las que pasaron los 22 días y las que no tienen fecha). Son las que el radicador ya marcó radicadas en el paso 3 de «Radicar facturas nuevas». Siguen en la lista hasta que el informe de Y: las vea radicadas; en la lista y en «Revisar soportes» salen con la fecha y el número de radicado, para no radicarlas dos veces. |
| **Descargar el listado** | Baja esa lista en Excel. Trae la hoja LEAME, que dice qué es y de qué informe salió. La de soportes mal nombrados trae además la hoja DOCUMENTOS, con cada archivo y cómo se debería llamar. |
| **Qué pasa y dónde se buscó** | Explica la frase y dice en qué carpetas se miró. |
| **Armar sus paquetes** | Solo en las listas para radicar: abre «Radicar facturas nuevas» (3.4). |
| **Las cifras del informe** | Lo que la pantalla mostraba antes, plegado: lo radicado y en qué se convirtió, la evidencia, el recorrido, lo pendiente y las tablas por entidad, por quién radicó y por mes. Ahí está **Bajar el informe completo (Excel)**. |
| **Vencimientos** | Abre la pantalla de vencimientos, con todos sus filtros (4.8). |
| **Radicar por entidad** | Abre «Radicar respuestas por entidad» (4.13). |

**La lista de una frase.** Trae 50 facturas por página, primero las que más días
llevan. Se puede escoger la entidad, el mes, el estado, quién radicó y qué les pasa, y
buscar por el número de la factura o por el nombre de la entidad. Con **Descargar este
listado** baja en Excel lo que está escogido.

**Revisar soportes (una factura).** Se lee en ese momento de las carpetas de Y:, no del
informe guardado: si ya corrigieron algo, se ve.

| Parte | Qué dice |
|---|---|
| **Sus soportes** | COMPLETOS, INCOMPLETOS, PARA REVISAR, SIN ARCHIVOS EN Y: o **NO SE PUDO REVISAR**, con lo que está pendiente. Con un documento obligatorio pendiente nunca dice COMPLETOS. |
| **Lo que la norma exige siempre** | El XML de la factura, el RIPS y el CUV: si se encontró, si va dentro del ZIP o si falta, y dónde se buscó. Los tres se abren para ver de qué factura dicen ser: uno que es de otra factura no cuenta. |
| **Los documentos, uno por uno** | Por cada archivo: el estado, **cómo se llama hoy**, **cómo se debería llamar** y **por qué**. Arriba va la carpeta, con **Copiar la ruta** para pegarla en el Explorador de archivos. |
| **La evidencia de que se subió** | Solo de las radicadas: lo que hay en la carpeta del envío. |
| **En el servidor de Facturación (net22)** | Lo que le falta allá. De una factura que no ha llegado a Y: se mira en ese momento. |
| **Mirar por dentro los PDF que no se reconocen** | Abre los PDF que el nombre no deja reconocer y lee el título de la primera página. Tarda más. |
| **Volver a leer** | Lee otra vez las carpetas. |

Los estados de un documento:

| Estado | Qué quiere decir |
|---|---|
| **VALIDADO** | Es de la factura y su nombre no tiene reparo. El XML, el RIPS y el CUV, además, dicen por dentro que son de esa factura. |
| **CON OBSERVACIÓN** | Sirve, pero hay algo que anotar, o no se pudo abrir para comprobarlo. |
| **MAL NOMBRADO** | No se llama como pide el Anexo Técnico 2 de la Res. 2284 de 2023 (`ABREVIATURA_NIT_FACTURA.pdf`). |
| **DUPLICADO** | Tiene el mismo contenido de otro archivo de la misma carpeta. |
| **REVISIÓN HUMANA** | Lo tiene que mirar una persona: dice ser de otra factura, está en la carpeta de otra, o es un comprimido que no abre. |

> **El motor no cambia nada en Y:.** No renombra, no mueve y no borra. «Cómo se debería
> llamar» es una guía: cuando dice «Propuesta», el motor lo dedujo del nombre o del
> título de la primera página, y hay que abrir el archivo para confirmarlo.
>
> **Si dice «NO SE PUDO REVISAR»** (desde el 18-11-2026): el motor no pudo abrir la
> carpeta de la factura en el servidor, y dice lo que contestó Windows. **No quiere
> decir que a la factura le falte algo.** Se ve lo que el motor ya conocía de ella: los
> nombres sí se revisan, pero no se abrió ningún archivo, y en el XML, el RIPS y el CUV
> dice «NO SE PUDO MIRAR» en vez de «FALTA». Oprima **Volver a leer** cuando el
> servidor conteste. Antes, en ese caso, salía «INCOMPLETO» en rojo.
>
> **Lo que no mira:** los soportes médicos que le tocan a cada factura. Y de un PDF que
> se llama solo con el número de la factura no dice qué es: puede ser la factura o la
> historia clínica.

**Preparar paquete de radicación (una factura o varias).** Arma una **copia
organizada** de la factura en la carpeta de los paquetes (la misma del paso 2 de
«Radicar facturas nuevas»: `<ENTIDAD>\<fecha>\HUS…`), la revisa y deja su comprimido y
su validación. Los originales de Y: no se tocan, y nada se envía a la entidad.

| Botón o elemento | Qué hace |
|---|---|
| **Preparar paquete de radicación** (en «Revisar soportes») | Copia de Y: lo que hay en ese momento de la factura, saca lo del ZIP de Facturación y lo revisa. Mientras trabaja dice por dónde va. |
| **Casillas de la lista** y **Preparar paquete de las marcadas** | Lo mismo para varias facturas de una vez (hasta 100). Las marcas se conservan al cambiar de página o de filtro. |
| **Bajar el comprimido** | El ZIP del paquete. Solo sale si al paquete no le falta nada obligatorio. |
| **Bajar la validación (Excel)** | El informe de validación de esa factura: el estado, lo pendiente, lo que pide la entidad, lo que el motor cambió en la copia, y el **índice**: cada archivo del paquete, cómo se llamaba y en qué ruta está el original. |
| **Bajar el informe de validación** y **Bajar todo (ZIP)** (cuando son varias) | Una fila por factura con su estado y lo pendiente; y, en un solo archivo, los comprimidos y las validaciones de todas. |
| **Armar de nuevo desde Y:** | Sale cuando la factura ya tiene paquete. Sin marcarla, un paquete al que alguien le cambió algo a mano **se revisa como está** (no se pierde lo que se le agregó). Con la casilla, se vuelve a copiar de Y: y eso se pierde. |
| **Copiar la ruta** | La carpeta del paquete, para pegarla en el Explorador de archivos. |

Cómo queda el paquete:

| Dice | Quiere decir |
|---|---|
| **COMPLETO** | Tiene el XML, el RIPS y el CUV de esa factura (comprobados por dentro) y ningún documento quedó para revisar. |
| **PARA REVISAR** | Hay algo que una persona tiene que mirar o decidir: un nombre que el motor no pudo corregir, un soporte que en Y: está en la carpeta de otra factura, o una factura que ya pasó los 22 días hábiles. Sale el comprimido, con el aviso. |
| **INCOMPLETO** | Le falta algo obligatorio. **No sale comprimido**: se consigue lo que falta y se prepara otra vez. |
| **SIN ARCHIVOS EN Y:** o **NO SE PREPARÓ** | No había con qué armarlo, la factura no está en el último informe, el radicador ya la marcó radicada, o **el motor no alcanza el servidor de soportes**. Dice cuál. Si es por el servidor, no se arma nada y **el paquete que ya tenía queda como estaba**: se prepara otra vez cuando conteste. |

Lo que el motor cambia, y solo en la copia:

- **Corrige la forma del nombre** de los soportes que ya traen su abreviatura del Anexo
  Técnico 2 (un espacio de más, el NIT mal escrito). Lo que es una «Propuesta» no lo
  cambia: lo confirma una persona.
- **Deja por fuera** el archivo repetido, el que por dentro dice ser de otra factura y
  el que trae en el nombre el número de otra factura. La validación dice cuáles y por qué.
- **Aplica lo que pide la entidad en su instructivo**, cuando lo dice con todas las
  letras: cómo se llama el PDF de la factura, las extensiones en minúscula y el nombre
  y el contenido del comprimido. Hoy hay instructivo de ASMET SALUD, MUTUAL SER,
  COMPENSAR, CAPITAL SALUD, CAJACOPI / PROTEGER, AIC, SUMIMEDICAL, SALUD TOTAL y la UIS.
  Lo que el instructivo pide y el motor no hace sale como «Se hace a mano». De las demás
  entidades el paquete es la carpeta, con los nombres del Anexo Técnico 2.

> **COMPLETO no quiere decir que estén todos los soportes médicos:** cuáles le tocan a
> cada factura lo mira quien radica.
>
> El paquete preparado aquí se ve después en el **paso 3 de «Radicar facturas
> nuevas»**. Si quedó con algo pendiente, allá sale con «REVISAR» y dice qué es. La
> factura que el radicador ya marcó radicada no se vuelve a preparar.

**Lo que vence y las glosas en riesgo**

| Botón o elemento | Qué hace |
|---|---|
| **Las mías / Todas** | Desde el 09-12-2026 (P-182), como en la Bandeja: el gestor ve sus glosas y las de su equipo, y coordinación y administración escogen (abre en «Todas»). Debajo del título dice de quién se cuenta. Vale para «Lo que vence» y para «Glosas en riesgo». |
| **Lo que vence** | Cuatro grupos: **Vencidas** (con el plazo cumplido), **Críticas** (hasta 3 días hábiles), **Altas** (hasta 5) y **Preventivas** (hasta 10). Además, el **valor en riesgo** y las glosas **sin plazo**, que no tienen fecha para contar. Debajo dice cuántas glosas hay en riesgo y las reparte **por estado**; al oprimir un estado, la tabla muestra solo esas. |
| **Glosas en riesgo** | La lista, con el filtro por nivel y la búsqueda por entidad, factura o responsable. La columna **Vence** es el último día del plazo que cuenta el motor. Si el libro de Cartera traía otra fecha, sale debajo, en pequeño: «Cartera: …». |
| **Cola del robot de radicación** | Lo que el robot de radicación tiene pendiente en los portales. |

> **El plazo que cuenta el motor:** 15 días hábiles para contestar, en todas las
> entidades, con los festivos de Colombia. Las críticas son las que tienen 3 días
> hábiles o menos.
>
> **Por qué «en riesgo» son más que las «Glosas abiertas» del Inicio:** aquí corre
> también el plazo de las respondidas que no se han radicado en la entidad y el de las
> ratificadas. Las que ya se cerraron no cuentan: levantadas, aceptadas, conciliadas,
> archivadas y anuladas.

### 3.4 Radicar facturas nuevas

**En el menú:** 5 · Facturas nuevas. Antes se llamaba «Radicar facturas»: el nombre
nuevo dice que son las facturas nuevas, los servicios, y no las respuestas a glosas.
**Para qué sirve:** radicar las facturas ante cada entidad, como lo pide la Res. 2284
de 2023, en un solo flujo de cuatro pasos. **Nada de esta pantalla se envía a una
entidad.** **Quién la ve:** gestor, coordinación y administración. Es una pantalla de
trabajo: el rol de consulta no la tiene en el menú.

![Figura 8. Radicar facturas nuevas: los cuatro pasos. La foto es de antes del cambio de nombre.](guia/img/17-radicar-facturas.png)

| Paso | Qué se hace | Botones |
|---|---|---|
| **1. Revisar** | Escoja la entidad y el mes: cada factura sale LISTA o NO LISTA, con el porqué. La que ya tiene paquete sale **ARMADA** y la que el radicador ya marcó, **RADICADA SEGÚN EL RADICADOR**: ninguna de las dos se arma otra vez. Las facturas salen del último informe de lo radicado en Y:, con los días hábiles contados a hoy. | Los filtros de entidad, de mes y de «Ver». **Buscar una factura por su número**. **Bajar a Excel**: baja todas las de lo escogido, sin el tope de 3.000 de la pantalla. |
| **2. Armar paquete** | Arma una carpeta por cada factura LISTA que todavía no tiene paquete, con lo del ZIP de la factura y sus soportes de Y:, en `D:\USUARIO CARTERA\Documents\PRUEBAS PILOTOS\RADICACION\<ENTIDAD>\<fecha>`. El ZIP se toma de la carpeta de la factura en Y: y, si ahí no está, de net22, el servidor de Facturación. Trabaja por detrás y va diciendo cómo va. Se arma uno a la vez: si otra persona está armando, la pantalla dice quién y para qué entidad. | El botón de armar. **Volver a armar**: una casilla que arma otra vez las que ya tienen paquete, en la carpeta de hoy, para cuando Facturación corrigió algo. La lista para el radicador. **Pilotos con las facturas falsas de todas las entidades**, que arma una factura falsa por cada entidad de la ficha, en la carpeta de cada una, para medir los pasos 2 y 3; ninguna se radica. |
| **3. Radicar** | El radicador radica a mano, por el canal que dice la ficha de la entidad, y marca aquí lo que ya subió. | Marcar como radicada, con la fecha, el número de radicado y una nota; si son más de 500, la pantalla las marca de a 500. **Bajar la lista para el radicador**: la más nueva de esa entidad. **Quitar la marca** no la borra. |
| **4. Seguimiento** | Todavía no está. Mientras llega, el recorrido de cada factura está en «Radicación y plazos». | — |

**Lo que conviene saber:**

- **LISTA quiere decir** que la factura:
  - está en la carpeta de Facturación de Y:;
  - trae el XML, el RIPS y el CUV;
  - sus nombres cumplen el Anexo Técnico 2;
  - y no han pasado 22 días hábiles desde su fecha.

  El motor no mira los soportes médicos ni lo que pide cada entidad.
- **El envío y las urgentes primero** (desde el 09-12-2026, P-184). La pantalla, el
  Excel del paso 1 y la lista para el radicador dicen de qué envío es cada factura,
  porque en Y: y en el DGH el trabajo va por envío. Las LISTAS a las que les quedan 3
  días hábiles o menos para los 22 salen primero y en amarillo, con los días que les
  quedan, y arriba un aviso dice cuántas son.
- **Sin la fecha de la factura no sale LISTA** (desde el 17-11-2026). Si ni el DGH ni
  el XML de net22 la traen, el motor no puede decir si está a tiempo: sale NO LISTA,
  con el motivo «No se sabe la fecha de la factura», para que alguien la confirme.
- **Si el motor no alcanza el servidor de soportes, «Armar paquete» no arma** (desde el
  18-11-2026). Dice «El motor no alcanza el servidor de soportes…» con lo que contestó
  Windows, y los paquetes que ya había quedan como estaban. Si el servidor se cae a la
  mitad, arma los que alcanzó y dice cuántos faltaron: al volver a oprimir el botón se
  arman solo esos. Antes dejaba cada paquete **sin los soportes de Y:** y anotado como
  ya armado.
- **Una carpeta de manejo interno no es una entidad.** Lo que está fuera de las
  carpetas de mes («Radicacion Digital - Carpeta 2», por ejemplo) sale «(sin entidad)»
  si su carpeta no es también una entidad en alguna carpeta de mes.
- **Si el informe de Y: no es de hoy,** un aviso amarillo dice de cuándo es. Los días
  hábiles sí se cuentan a hoy, pero lo que Facturación dejó en Y: o lo que se radicó
  después de ese día no sale. Actualice el informe en «Radicación y plazos» antes de
  armar.
- **Cada entidad sale una sola vez,** con el nombre de su NIT en la ficha de
  entidades. La carpeta de Y: y el DGH pueden nombrarla distinto: el motor las junta
  por el NIT de la factura, nunca por el parecido del nombre.
- **En la carpeta de cada día quedan:**
  - una carpeta por factura, solo con sus soportes: es la que se sube;
  - la lista, `LISTA_PARA_RADICAR_<ENTIDAD>_<fecha>.xlsx`, con todos los paquetes de
    ese día. La columna «Qué mirar» trae solo lo que hay que revisar antes de
    radicar;
  - la carpeta `_MOTOR_NO_SUBIR`, donde el motor anota lo que armó. Esa no se sube a
    ninguna entidad.
- **De dónde sale el ZIP de cada factura** (desde el 17-11-2026): de su carpeta en
  Y:, donde está al lado de los soportes. Solo si ahí no está se toma el de net22.
  La lista lo dice en la columna «El ZIP salió de». Un ZIP cifrado o dañado no se
  abre: queda tal cual en la carpeta, con REVISAR.
- **Los pilotos** (desde el 17-11-2026) son una factura falsa por cada entidad de la
  ficha. Su número empieza por `HUS99`, y cada entidad tiene el suyo.
  - Quedan en la carpeta de cada entidad, con un `LEAME_PILOTO.txt`.
  - En la lista y en el paso 3 salen con la palabra **PILOTO**.
  - Se pueden marcar como radicadas, para probar el paso, y quitarles la marca.
  - **No se suben a ninguna entidad.**
- **La marca del paso 3** sale «según el radicador» hasta que el informe de Y: vea la
  factura radicada.

### 3.5 Analizar glosa

**En el menú:** 2 · Responder.

**Para qué sirve:** escribir la respuesta técnico-jurídica a una glosa, con el
contrato, la tarifa, la norma y el soporte, y saber si se puede radicar. **Quién la
ve:** gestor, coordinación y administración. El usuario de consulta no la tiene en el
menú (desde el 12-11-2026): no puede analizar.

**La glosa que analiza un gestor queda a su nombre**, si no tenía gestor. Le sale en
«Mis glosas» y le cuenta en Informes.

![Figura 9. Analizar glosa: el recuadro para pegar la glosa.](guia/img/07-analizar.png)

**El recuadro de arriba:**

| Botón o elemento | Qué hace |
|---|---|
| **El recuadro de texto** | Pegue ahí la glosa de la entidad: el texto, la fila del Excel o el correo. El motor reconoce la entidad, el código y el valor. |
| **+** | Abre el menú de herramientas (tabla de abajo). |
| **La entidad** (por ejemplo, «NUEVA EPS») | La que el motor reconoció en el texto. Un clic para cambiarla. |
| **El micrófono** | Dicta la glosa con la voz, en Chrome o Edge. |
| **Automático** | Quién redacta la respuesta. Si dice «La redacción automática no está configurada en este equipo», avise a administración. Desde el 09-12-2026, si la redacción que no se paga (Groq) no contesta, la IA de pago ya no escribe de respaldo: solo escribe el caso complejo o la «IA de pago» que escoge el administrador (P-85). El mensaje lo dice; vuelva a intentar en unos minutos. Lo mismo con los escaneados del servidor de radicación: su lectura se paga, y solo se hace en el caso difícil (lo que el administrador pide con «IA de pago», lo que sube con «Lectura PDF avanzada» y la glosa que el motor marca difícil: desde $ 10 millones, tres códigos o más, un texto muy largo o palabras como «tutela»). En lo demás se lee lo que usted sube y el texto que los PDF del servidor ya traen; «Revisado» dice qué escaneados no se leyeron, y el mapa de folios lo arma Groq con ese texto (P-87). |
| **Que escriba la IA de pago** (dentro de «Automático»; solo el administrador) | **Es para el caso difícil, cuando hace falta que la IA lea el soporte y saque un buen concepto** (así lo pidió Cartera el 18-11-2026). La respuesta de ese análisis la escribe Claude. **Cuesta entre US$ 0,30 y US$ 1 por glosa**, y la pantalla lo pregunta antes de gastar. Vale para un análisis y vuelve sola a «Automático». Con texto fijo (extemporánea, ratificada) no usa IA y no cuesta. «Analizar todos» no la usa. **Si el motor no alcanza el servidor de soportes y usted no adjuntó los PDF, no se lanza y no se gasta:** el aviso dice por qué. Adjunte los PDF del caso, espere, o use «Automático». **Tampoco se lanza si el servidor contesta pero la factura no tiene ningún soporte guardado** (desde el 19-11-2026): no hay nada que leer. |
| **La flecha naranja** | Analiza la glosa. Atajo: **Ctrl+Enter**. |

![Figura 10. El menú «+» de Analizar glosa.](guia/img/08-analizar-mas.png)

| Opción del menú «+» | Qué hace |
|---|---|
| **Subir soportes en PDF** | Hasta 10 archivos, de 15 MB cada uno. |
| **Preguntarle a los PDF** | Pregunta dónde dice algo en los soportes: el archivo, la página y la fecha. |
| **Foto de la glosa** | El motor transcribe el texto de la imagen. |
| **Pegar el correo de la entidad** | Saca la entidad, la factura y el radicado, y deja el correo completo en el recuadro para analizarlo. No usa IA. Si el correo ya está pegado en el recuadro, lo lee de ahí. |
| **Buscar un CUPS por su nombre** | Por ejemplo, «hemograma» o «TAC cráneo». |
| **Que el motor me pregunte dato por dato** | Una guía que pide los datos uno a uno. |
| **Ver todos los campos** | Muestra el formulario completo (tabla de abajo). |
| **Empezar de nuevo** | Limpia todo. |

**Las pastillas de debajo del recuadro** dicen lo que el motor sabe y lo que falta.
Por ejemplo:
- «Sin factura»: el motor solo mira el servidor de radicación si el texto trae una
  factura que el servidor reconozca;
- «Faltan las fechas»: las fechas deciden si la glosa llegó a tiempo;
- **Etapa**, **Acepta** (el valor que se acepta; en $0 se defiende todo) y **Tono**.

Un clic en cada una la cambia.

**Una glosa que la entidad ratificó** (desde el 17-11-2026) se abre con la pastilla
**«Etapa: Ratificación»**, y la flecha la rehace con la respuesta de ratificada del área:
se mantiene la respuesta inicial y se pide la conciliación. Antes salía como «Respuesta
a glosa» y la flecha le cambiaba ese texto por una defensa de respuesta inicial. Vale
también después de marcarla respondida, y para las ratificadas que ya estaban en el
motor. Con las aseguradoras, el motor analiza el motivo de la ratificación, como
siempre. El modo «Auditoría previa» del panel «Reanalizar» no cambia: sigue dando el
diagnóstico interno de la glosa, que no es una respuesta.

**La ratificada de una aseguradora o una ARL** (desde el 09-12-2026, P-254 y P-275):
- **La contesta el motor.** La importación del libro y «⚡ Preparar el día» ya no le
  escriben la plantilla de ratificada: entra como RATIFICADA, sin escrito, y va al
  análisis como las iniciales. Antes se la ponían sin mirar la entidad.
- **Si la ratificación no trae motivo**, va la plantilla de ratificada, sin la IA. Es el
  caso de POSITIVA, que ratifica solo con la fórmula «…ha sido ratificado… entra al
  PROCESO DE CONCILIACIÓN». En «Revisado» queda dicho.
- **Si la observación dice algo más**, o llegó recortada, la IA analiza el motivo, como
  antes.
- Las que ya tenían la plantilla de antes quedan como están. Para rehacer una, se usa
  «Re-analizar».

**La glosa que llegó ratificada conserva lo de su primera etapa** (desde el
18-11-2026; así lo pidió Cartera: «todo porque es lo que se va a llevar a conciliar»).
La fecha en que se radicó la factura, el número de radicado, el tipo de glosa y el
médico ya no se borran al llegar la ratificación, y la ficha de la bandeja los sigue
mostrando. Al abrirla en «Analizar», **«F. Radicación» sale vacía a propósito**: la
recepción guardada ya es la de la ratificación, y contar los días entre las dos daría
una extemporaneidad que no es. Por eso el motor no cuenta ese plazo en una ratificada.

**Rehacer el escrito de una glosa guardada ya no se corta a los 100 segundos** (desde
el 19-11-2026). Con la glosa abierta, la flecha, **Re-analizar con IA** y el panel
**Reanalizar** le piden el trabajo al motor y van preguntando cómo va, como al analizar
una glosa nueva. Mientras espera, la tarjeta dice lo que está haciendo el motor; por
ejemplo, que está actualizando la lista de soportes del servidor (recién arrancado
puede tardar varios minutos).
- Si el motor frena el pedido (falta un dato, la IA no respondió…), la pantalla dice
  por qué y que **el escrito anterior sigue igual**.
- Si se corta la comunicación, **ya no dice que el escrito anterior sigue**, porque no
  se sabe: el motor pudo terminar. Antes de volver a intentar, abra la glosa en «Mis
  glosas» y mire la fecha del escrito. Con la IA de pago, avisa que ese análisis pudo
  cobrarse.
- Una glosa no se rehace dos veces a la vez: si ya se está rehaciendo, el motor lo dice
  y no lanza otro.

**Rehacer el escrito lee los soportes de la factura**, con «Automático» y con la IA de
pago (desde el 19-11-2026). Antes, al rehacer, la IA solo sabía cómo se llamaban los
archivos, no lo que decían. Ahora lee los mismos soportes que al analizar una glosa
nueva:
- Mientras los lee, la tarjeta de espera lo dice. Al terminar, arriba del escrito sale
  la tarjeta **Los soportes de este re-análisis**: cuántos documentos leyó y lo que no
  pudo leer.
- Si el índice no tiene ningún documento de la factura, lo dice así. Si los tiene pero
  el motor no pudo abrirlos (por ejemplo, el servidor no contesta), no dice que no hay:
  dice que no leyó ninguno, y por qué.
- **Tarda más que antes.** Si la glosa se defiende con la historia clínica, el motor
  lee sus folios con el auditor forense, que lleva 1 o 2 minutos.
- **Puede costar, como «Analizar».** Esa lectura de folios es una llamada a la IA de
  Anthropic, que se cobra también con «Automático». La misma factura con la misma glosa
  no se vuelve a cobrar en 14 días. Las glosas de tarifas o de cobertura no la hacen.
- Sin el servidor, «Automático» rehace el escrito igual, y esa tarjeta dice que no pudo
  abrir los soportes. Con la IA de pago no se lanza, como al analizar.
- La tarjeta sale con la flecha y con **Re-analizar con IA**. El panel **Reanalizar**
  del detalle de la glosa también los lee, pero no muestra esa tarjeta.

**Antes de escribir, el motor pregunta lo que falta.** Si falta la factura, las fechas
o la etapa, sale una pregunta con opciones. Por ejemplo:
- **Continuar** o **Seguir sin la factura**;
- **Seguir sin este dato** (para lo que se puede dejar en blanco);
- **Respuesta inicial**, **Ratificación** o **Segunda respuesta**;
- **Cancelar**.

**La fecha de recepción de la glosa no es obligatoria** (PN-60, desde la tarde del
19-11-2026). Si «F. Recepción» queda vacía, el motor la busca en el libro de recepción
que ya se subió, por la factura, antes de escribir: así el escrito también puede decir
si la entidad glosó tarde.
- Si la encuentra, la glosa se guarda con ella, y en «Revise» sale de dónde salió
  (la glosa del libro). Queda también en «Registro de actividad».
- Si no la encuentra (o la glosa no tiene número de factura), la glosa se guarda sin
  fecha y sin plazo, y «Revise» dice por qué.
- La que se escribe a mano manda, y la del libro no cambia la que la glosa ya tenía.
- La pregunta de las fechas se puede saltar con **Seguir sin este dato**.

Por la mañana del mismo día (PN-51) «Analizar» no guardaba la glosa sin esa fecha;
Yesid pidió quitarlo por la tarde.

**Re-analizar** una glosa ya guardada sin fecha no se frena.

![Figura 11. El motor pregunta lo que falta antes de escribir.](guia/img/09-analizar-pregunta.png)

**El formulario completo**, con «Ver todos los campos»:

| Campo o botón | Qué es |
|---|---|
| **Texto de la glosa** (obligatorio) | Lo que dice la entidad. |
| **EPS / entidad pagadora** | La entidad que glosa. |
| **N° factura** | Enciende los soportes: con ella, el motor busca los PDF en el servidor. |
| **F. radicación** y **F. recepción** | Las fechas que deciden si la glosa llegó a tiempo. No pueden ser de después de hoy: el motor lo avisa y no analiza. |
| **N° radicado** | El radicado de la glosa. |
| **Valor aceptado** | Lo que el hospital acepta, en números (5000 o 5.000); si es 0, se defiende todo. Si lo escrito no es un número claro («5mil», «cinco mil»), el motor lo pregunta y no guarda nada. |
| **CUPS** | Búsqueda por descripción. |
| **Soportes PDF** | Hasta 10, de 15 MB cada uno. **Quitar todos los PDF** los saca. Si alguno no se pudo leer (no es un PDF, está vacío, pesa de más o es el número 11), el resultado lo dice en «Revise», con el motivo. |
| **Etapa: Inicial, Ratificación o Respuesta** | En qué momento va la glosa. |
| **Tono: Conciliador, Neutral o Firme** | Conciliador busca el levantamiento en la etapa inicial. Neutral es estrictamente técnico-jurídico. Firme es para la ratificación o la segunda respuesta. |
| **Cerrar** | Vuelve al recuadro sencillo. |

**El resultado:**

![Figura 12. El resultado de un análisis (glosa ratificada ficticia; los datos del contrato están tapados).](guia/img/10-analizar-resultado.png)

| Parte | Qué muestra |
|---|---|
| **Lo que el motor leyó en la glosa** | El código, el concepto y el valor objetado. |
| **Contrato y tarifa** | El contrato que rige y la tarifa pactada, o por qué no se puede afirmar. Desde el 01-12-2026 dice «Contrato vigente» solo si hay uno que rige; si terminó o no hay contrato, dice «Contrato». Desde el 09-12-2026 (P-60), en una glosa de tarifa con la fecha del servicio del RIPS, si lo que reconoce la entidad es exactamente la tarifa SOAT de otro nivel del mismo servicio (por ejemplo, la incubadora de primer nivel, 38715, en vez de la de tercer nivel, 38735), el escrito dice con qué código liquidó la entidad y cuál le corresponde al hospital, que es de tercer y cuarto nivel. La frase la arma el motor con su tabla SOAT, no la IA. Si la IA no la copia, sale un aviso con la frase para pegarla con «✍ Corregir a mano». Desde el 17-12-2026, el recuadro «📋 Tarifa pactada encontrada en el contrato» y el panel «Lo que usted va a auditar» usan la misma fecha del servicio que el escrito. Si el contrato no regía ese día (el 440 del Dispensario terminó el 30-07-2026), muestran la tarifa del catálogo oficial como referencia y no como pactada, y dicen qué contrato se apartó y por qué. |
| **Patrón** | Si la glosa tiene un texto fijo, por ejemplo una ratificación o una extemporánea. |
| **Defensa técnica** | El resumen: código, etapa, términos, valor y paciente. Si el texto de la glosa dice que es ratificación («RATIFICA», «MANTIENE LA GLOSA») y se marcó «Inicial», manda el texto, y desde el 09-12-2026 (P-105) el letrero lo dice: «⚠️ ETAPA: RATIFICACIÓN DETECTADA · se tomó como ratificación, aunque se marcó «Inicial»». Si no lo es, corrija el texto y vuelva a analizar. |
| **El veredicto** | LISTO, «LISTO — antes de radicar, complete» o NO LISTO, con lo que falta. Si la glosa trae varios códigos y alguno quedó sin contestar, es NO LISTO y la glosa queda «en revisión», no «respondida». |
| **El dictamen** | El escrito completo, con su fecha. Debajo, **«Antes de radicar, léalo como el auditor de la entidad»**: los puntos por los que la entidad lo tumbaría. Y los recuadros amarillos **«… LO DECIDE EL AUDITOR»** (un cobro doble, una diferencia de cantidades, una tarifa que le da la razón a la entidad, la aseguradora del SOAT que dice que ya agotó la póliza): son para usted. Se ven en pantalla, pero no salen en el PDF, ni en el Excel, ni en el Formato DGH, ni en lo que se copia. |
| **Revise** | Avisos: por ejemplo, cuando ya hay otra glosa guardada con el mismo texto, o los PDF que usted subió y no se leyeron. |

| Botón del resultado | Qué hace |
|---|---|
| **Imprimir / PDF radicable** | Saca el escrito en PDF, listo para radicar. Si el escrito está **NO LISTO**, antes pregunta, con el motivo: el PDF sirve para revisarlo, no para radicarlo. |
| **Copiar texto** | Copia solo el escrito, para pegarlo en el portal de la entidad. Los avisos internos («No radicar todavía», «Léalo como el auditor de la entidad», los recuadros «… LO DECIDE EL AUDITOR») y la nota del pie no se copian. Si el escrito está **NO LISTO**, lo copia igual y el aviso lo dice. |
| **Marcar respondida** | Pasa la glosa a respondidas en «Mis glosas». El dictamen ya quedó guardado. Con el escrito NO LISTO no sale (decisión del 06-10-2026). |
| **Nueva glosa** | Deja el recuadro listo para la siguiente. |
| **Por qué este veredicto** | Explica por qué salió LISTO o NO LISTO. |
| **Herramientas**, **Ver desglose** y **Ver detalle** | Abren más información del análisis. En «Herramientas» están **📋 Respuesta de DGH** y **✍ Corregir a mano**; **⭐ Guardar como Gold** es de coordinación y administración. |
| **📋 Respuesta de DGH** | Desde el 01-12-2026, en el lugar donde estaba **Refinar**, que salió de la pantalla. Yesid: «colocaque reescribir ditamen con soporte de DGH o algo asi no crees? y quita refinar mejor». Usted sube el trámite de DGH de la factura, el Excel que baja DGH desde el trámite de objeción con «Exportar». El motor pone la respuesta de la médica en el escrito de cada renglón, tal cual y sin IA (MG-26). Cada renglón del trámite va al renglón de la factura con el mismo código y el mismo valor; si dos quedan iguales, desempata el nombre del servicio. Primero sale un ensayo: la caja dice qué pasa con cada renglón, y solo **Guardar** cambia algo. Se guarda como **✍ Corregir a mano**: pasa por los frenos, queda LISTO o NO LISTO con el motivo, y deja su versión y su renglón en «Registro de actividad». No pega, y dice por qué, si el trámite no está «Confirmado» en DGH, si la médica aceptó plata, si respondió con otro código o si el renglón no tiene escrito todavía. En ese último caso use «Analizar» primero. Está en cada concepto del lote, en «Herramientas», en la tarjeta «Dictamen ya generado» y en la ventana del dictamen. |
| **✍ Corregir a mano** | Desde el 26-11-2026. Usted cambia el escrito, sin IA: se abre el escrito guardado, lo corrige y lo guarda. Queda tal cual lo escribió, con su versión en «📜 Versiones» y su renglón en «Registro de actividad». Pasa por los mismos frenos que «Refinar», y los recuadros de esos frenos se ponen o se quitan según lo que escribió. Los avisos que el análisis puso con lo que leyó de los soportes no se pueden volver a mirar desde aquí: si el escrito estaba NO LISTO por uno de esos, sigue así, y la pantalla lo dice. Desde el 30-11-2026 hay una excepción: el aviso «la IA escribió una ubicación que el motor no halló» sí se vuelve a mirar. Si usted quitó la frase, el aviso sale. Desde el 17-12-2026 también se vuelve a mirar el aviso «NO SE IDENTIFICÓ LA ENTIDAD PAGADORA», que deja el análisis cuando se hizo sin la entidad (HUS0000582761): si el escrito es de una persona (a mano, la médica de «📋 Respuesta de DGH» o la herramienta de pegar) y la factura dice cuál es la entidad, el aviso sale y ya no hay que volver a analizar. Con un escrito de la IA se queda. Ese mismo día del 30-11 salió `tools\pegar_escritos_en_el_motor.py`, que guarda de una vez los escritos de una factura que se arman fuera de la pantalla, con este mismo código: frenos, renglones gemelos, versión y Registro de actividad. Primero muestra lo que va a hacer, y con `--aplicar` lo guarda. También pone la respuesta de la médica que acepta una parte de una CL, si en el motor ya está hecho «◐ Aceptar parcial» por ese valor; si no, dice qué falta. Está también en cada concepto del lote, en la tarjeta «Dictamen ya generado» y en la ventana del dictamen («✍ A mano»). Si el dictamen trae un escrito por código, corrige el primero, el mismo que cambia «Refinar». |

**💬 Comentarios del equipo** (desde el 09-12-2026, P-114). Están en «Herramientas»,
al final: la caja se abre con un clic y el número dice cuántos comentarios tiene la
glosa. Se escribe la nota y se oprime **Enviar**; queda con el nombre de quien la
escribió. Son los mismos comentarios que se ven en la mesa de conciliación.

**«📜 Versiones» → Restaurar** (P-91, 09-12-2026). Una versión vieja solo se restaura
si dice la misma plata que la glosa de hoy: el mismo código de respuesta y la misma
cifra, con un peso de tolerancia. Desde ese día eso vale también para las defensas
(RE9901 y los demás códigos que no aceptan): la cifra que el cuadro de la versión
dice objetada tiene que cuadrar con lo objetado hoy. Si no cuadra, sale «No se
restauró» con las dos platas, y se usa «Re-analizar». Una defensa vieja que no trae
la cifra se compara solo por el código, como antes.

**Los atajos del pie de la pantalla:**

| Atajo | Qué hace |
|---|---|
| **📋 Mis glosas** | Las glosas asignadas a usted (4.6). |
| **⚡ Preparar el día** (coordinación y administración) | Les pone el texto fijo a las ratificadas y a las extemporáneas que no están contestadas, con el mismo texto y el mismo código de «Analizar». Primero dice a cuántas se lo pondría y pide confirmar. Cada cambio queda en el registro de actividad. |
| **📤 Borradores del piloto automático** | Lo que el piloto automático dejó esperando su aprobación. Nada sale sin su clic. Desde el 23-11-2026 el gestor ve aquí solo los suyos, y los mismos borradores están en la pestaña «Para aprobar» de la Bandeja (3.2). |
| **📮 En espera de EPS** | El libro de radicación: lo que ya se subió al portal de la entidad con su comprobante, y lo que quedó atorado esperando que usted mire el portal. |
| **📥 Importar Excel masivo** (coordinación y administración) | Sube un Excel con muchas glosas, y el motor procesa cada una. |

> **El escrito siempre se revisa.** En la última medición calificada a mano, del 28-10-2026,
> el 18 % de los escritos se podía radicar sin tocar. El veredicto ayuda, pero no
> reemplaza la lectura de una persona.

**Lo que cambió en los escritos el 09-12-2026** (G-73, P-43 y P-48):

- Un escrito que **reconoce que lo facturado supera la tarifa de referencia y aun así
  pide el pago completo** queda **NO LISTO**, con un recuadro rojo que copia la frase.
  Se contradice en la cifra, y eso le da a la entidad el argumento para ratificar.
  Se corrige con «✍ Corregir a mano»: se quita la frase que reconoce el excedente, o
  se revisa la cifra con el auditor.
- **Extemporánea:** ahora dice «SIN QUE **DENTRO DE ESE PLAZO** NUESTRA INSTITUCIÓN
  RECIBIERA NOTIFICACIÓN FORMAL…». Antes negaba la notificación que el mismo texto
  fechaba.
- **Ratificación:** el cierre que se le pide a la IA ya no es «la ESE HUS se reserva el
  derecho de acudir ante las autoridades competentes», sino la frase de MG-07: «DE NO
  HACERLO, SE ACUDIRÁ A LA CONCILIACIÓN Y, DE SER NECESARIO, A LA SUPERINTENDENCIA
  NACIONAL DE SALUD».
- **Salud Total:** los textos de TARIFA y de SOPORTE del TXT ya no terminan con «SE DARÁ
  POR LEVANTADA LA OBJECIÓN», sino con esa misma frase. Siguen por debajo de los 500
  caracteres que acepta el archivo.
- **Dispensario:** el texto fijo de tarifa dice «EL MANUAL TARIFARIO SOAT RIGE
  SUPLETORIAMENTE», sin «A FALTA DE CONTRATO» (DS-09). En las demás entidades sin
  contrato la frase sigue completa (MG-06). Y «DISPENSARIO MÉDICO», escrito con tilde,
  ya se reconoce como el Dispensario: antes se contestaba como una entidad sin contrato.

### 3.6 Glosas ADRES

**En el menú:** 3 · Enviar.

**Para qué sirve:** trabajar las glosas del ADRES por paquete. Se escribe una factura y
salen sus glosas clasificadas, el detallado cruzado y la respuesta sugerida. **Quién la
ve:** todos los roles.

![Figura 13. Glosas ADRES.](guia/img/18-glosas-adres.png)

| Botón o elemento | Qué hace |
|---|---|
| **El selector de paquete** | Escoge el paquete cargado. |
| **Cargar paquete** | Sube el reporte del ADRES. |
| **Número de factura** y **Buscar** | Trae las glosas de esa factura. |
| **Ver todas las facturas** | Vuelve a la lista entera, sin filtro de estado. |
| **⬇ Exportar Excel** | Baja el paquete completo: la Hoja1 de siempre, con las 26 columnas de la macro, y encima el informe por causal, por área, por gestor y factura por factura. |
| **📦 PDF de todas (ZIP)** | Un PDF de evidencia por factura, todos en un ZIP. |
| **Todas · Pendientes · En proceso · Cerradas** | Filtran la lista. Cada uno dice cuántas facturas del paquete hay en ese estado, con o sin filtro. |
| **Valor glosado** (al abrir una factura) | Todo lo que glosó el ADRES en la factura, la misma cifra de la lista. Si trae glosa total, dice cuánto es: esa parte no se responde renglón por renglón. |
| **Responder las N juntas** (en el aviso de las causales que se repiten) | Abre la ventana «Responder N glosas de una vez», que le pone la misma observación técnica, y si se quiere la misma decisión, a varias glosas de la misma causal. No toca valores ni cantidades. |
| **Marcar todas**, **Solo las que faltan** y **Mayús + clic** (en esa ventana) | Al abrir, salen marcadas solo las glosas que no tienen decisión. **Marcar todas** marca también las que ya la tienen. **Solo las que faltan** vuelve a lo de antes. Con **Mayús + clic** se marca un tramo seguido. Arriba dice cuántas van marcadas y cuántas de esas ya tenían decisión. Antes de cambiarlas, pregunta. Si son más de 200, las guarda por partes. |

### 3.7 Conciliaciones

**En el menú:** 4 · Cerrar.

**Para qué sirve:** llevar el calendario de las mesas de conciliación, armar el acta
antes de la mesa, llevar la mesa en pantalla y sacar el acta para firmar. **Quién la
ve:** todos los roles.

![Figura 14. Conciliaciones: el calendario de las mesas.](guia/img/19-conciliacion.png)

**El calendario de las mesas:**

| Botón | Qué hace |
|---|---|
| **Cargar el cronograma de Excel** | Sube el cronograma de mesas. Primero muestra lo que cargaría. No repite las mesas que ya están en el calendario (el mismo día, la misma entidad y el mismo tipo), aunque el archivo sea el que bajó **Bajar en Excel**. |
| **Bajar en Excel** | Baja el calendario. |
| **‹ Hoy ›** | Mueve el calendario. |
| **Mes · Semana · Lista** | Cambia la vista. |
| **Entidad**, **tipo** (Glosas, SOAT, Cartera, Devoluciones, Covid, Circular 030 y Otro) y **Responsable** | Filtran las mesas. |
| **Ficha de la mesa** | Abre los datos de una mesa: fecha, hora, enlace, responsable y acta. |
| **+ Agendar mesa** | Crea una mesa nueva. |
| **Notas del mes** y **Guardar la nota** | Anotaciones del mes. |

**Armar el acta (antes de la mesa):**
1. Llene **NIT de la entidad**, **razón social**, **número de acta**, **periodo** y
   **fecha de conciliación**.
2. En la **casilla 1** suba la **hoja de trabajo** que manda el ingeniero, o un acta
   ya empezada. Es la única obligatoria.
3. Las otras dos casillas son opcionales:
   - **casilla 2:** el archivo de la EPS, si mandó su propio consolidado;
   - **casilla 3:** las mallas de la entidad, si mandó su trabajo de conciliación ya
     hecho. **Escoger carpeta** toma la carpeta con las carpetas de cada radicado y
     sube solo los Excel; **Escoger archivos** acepta varios Excel o un .zip.
4. **Ver qué sale** muestra el resultado antes de bajarlo.
5. **Armar y descargar acta** la baja. Con mallas en la casilla 3 se usa **Abrir
   mesa en pantalla**: la mesa abre ya llena y de ahí se baja el acta.

**La mesa de conciliación:**

| Botón | Qué hace |
|---|---|
| **Abrir mesa en pantalla** | Lleva el acta en vivo, durante la mesa. |
| **Retomar una mesa…** | Vuelve a una mesa que quedó abierta. |
| **Actualizar** | Recarga la lista. |
| **Mesas eliminadas** | Las mesas que se quitaron de la lista, para recuperarlas. |

En una mesa cerrada, **Ratificado** dice lo mismo que el acta: incluye lo que quedó
sin decidir, que el acta firma como ratificado.

Desde el 09-12-2026 (P-260), **la sugerencia de la mesa ya no dice «Aceptar» ni
«Aceptar solo $ …»**, como la respuesta a la glosa (MG-25). Si en el trámite el hospital
ya aceptó la glosa, o una parte, dice **«Revisar (ya se aceptó)»**, y la razón cuenta
cuánto se aceptó y con qué código. Lo que se acepte en la mesa, y por cuánto, lo escribe
usted.

Desde el 17-11-2026:
- El filtro de **Entidad** del calendario encuentra la mesa aunque se haya agendado
  con el nombre corto («MUTUAL SER») y se busque con el largo («MUTUAL SER EPS»).
- En **Gestionar**, el panel del renglón trae **«La respuesta que se dio a la glosa
  inicial»** cuando la glosa llegó ratificada: el escrito de esa primera respuesta,
  con su número de radicado y sus fechas. Desde el 18-11-2026 la nota de abajo dice
  además cuándo se recibió la glosa inicial, el valor objetado y **lo que se aceptó
  en esa respuesta**, y el código con que se contestó.
- La mesa encuentra la glosa del motor aunque el código de la glosa esté solo en sus
  conceptos de DGH.
- Al **cerrar la mesa**, el aviso dice cuántos renglones quedan sin decidir y cuántos
  reparten más de lo que entró a la mesa. Con uno de esos, el acta no cuadra.

Desde el 19-11-2026:
- **La mesa en pantalla se une sola con su mesa del calendario.** Al abrirla, o al
  escribir después su fecha y su entidad, el motor busca la mesa agendada ese mismo
  día con esa entidad (por el NIT, o por el nombre si falta el NIT). Si hay una sola,
  las une, y arriba de la mesa se ve la mesa agendada: fecha, hora, estado,
  responsable y **Abrir el enlace de la reunión**. Si hay varias, no adivina: lo dice,
  y se une a mano desde la ficha de la mesa en el calendario.
- **Al cerrar la mesa, las glosas del motor que entraron a ella quedan CONCILIADAS.**
  Su valor aceptado pasa a ser lo que aceptó el hospital en el acta: lo aceptado al
  responder más lo aceptado en la mesa.
  - La pregunta antes de cerrar lo dice.
  - Al terminar, el aviso dice cuántas quedaron conciliadas y con cuánto en total.
  - Las que tienen renglones sin decidir siguen como estaban.
  - El cambio queda en el registro de cada glosa, con lo de antes y lo de ahora.
  - Si una glosa tenía nota crédito y lo aceptado cambió, el aviso pide revisarla.
  - Inicio deja de contarlas entre las que «esperan la mesa de conciliación».
  - La glosa que la entidad sostuvo completa en la mesa (sin acuerdo) también queda
    CONCILIADA, con lo que el hospital había aceptado antes de la mesa (PN-52).
- **La sugerencia de la mesa sabe que el hospital ya defendió la glosa que el motor
  contestó solo.** Esa respuesta no guarda el código de respuesta. Ahora, si la glosa
  tiene su escrito, no aceptó nada y está respondida o ratificada, la mesa sugiere
  «No aceptar» y dice de qué día es el escrito (PN-54). A la glosa no se le escribe
  ningún código. Desde el 04-12-2026 el escrito se reconoce por su texto: si el motor
  no guardó su fecha, la razón lo dice, y el letrero de «pendiente de análisis» o
  «requiere soportes» no cuenta como escrito.

Desde el 09-12-2026 (P-73), **la casilla «Tipo de entidad» de «Datos del acta»** (la
palabra EPS o ASEGURADORA de la frase del acta) la sugiere el motor por el NIT de la
mesa en la ficha de entidades, y si el NIT no está, por la razón social. Las dos con
la regla del motor para aseguradoras y ARL: ARL SURA, ARL COLMENA, POSITIVA, LA
PREVISORA, MAPFRE, MUNDIAL, BOLÍVAR o LA EQUIDAD salen ASEGURADORA, y las EPS siguen
siendo EPS. La casilla dice de dónde salió («Según la ficha de entidades» o «Según la
razón social»), y usted la puede cambiar.

**El acta de la mesa (Excel):**

| Botón | Qué hace |
|---|---|
| **Revisar cuadre** | Comprueba que los totales del acta cuadren y dice, fila por fila, lo que no cuadra. También avisa las líneas que siguen **sin decidir**: el acta las firma como ratificadas, porque la fórmula del modelo da por ratificado lo que no se acepta ni se levanta. «Lista para firmar» sale solo cuando cuadra todo y no queda nada sin decidir. |
| **Descargar Excel optimizado** | Baja el acta en Excel, con el resultado de cada línea y la hoja REVISION (los hallazgos y las líneas sin decidir). |
| **Acta firmable (PDF)** | Baja el acta para firmar, en PDF. Si quedan líneas sin decidir, lo avisa. |

> **Firmar el acta es de una persona.** El motor arma el documento; lo que se acepta en
> la mesa lo deciden las partes.

### 3.8 Objeciones DGH

**En el menú:** 3 · Enviar.

**Para qué sirve:** armar el archivo de OBJECIONES que se carga en Dinámica Gerencial,
cruzando lo que glosó la entidad con los servicios facturados en DGH. **Quién la ve:**
todos los roles.

![Figura 15. Objeciones DGH.](guia/img/20-objeciones-dgh.png)

**Paso a paso:**
1. **1. Glosas de la entidad:** suba el Excel que mandó la entidad, o el acta del
   portal VCO. El motor reconoce de qué entidad es.
2. **2. Servicios facturados del DGH:** suba el export con la factura y los servicios.
   **Sin él no hay cruce.**
3. **Entidad:** déjela en «Reconocerla sola» o escójala.
4. **Fecha de la objeción.** Propone la de hoy, que es la del cargue.
5. Oprima **Armar el archivo**. El botón se activa cuando están los archivos.
6. Salen **dos archivos**:
   - **OBJECIONES_ENTIDAD_FECHA.xlsx**, el que se sube a DGH, con 16 columnas;
   - **CRUCE_ENTIDAD_FECHA.xlsx**, el respaldo, con la hoja **REVISAR**. Ahí queda lo
     que no cruzó, lo de confianza baja o media y lo que tiene alerta.
7. Debajo de los botones dice cuántos renglones van **sin el código del servicio** y
   cuántos se completaron con un servicio de la misma factura. Los dos están en
   «Para revisar». Los que van sin código hay que completarlos antes de subir el
   archivo.
8. **Renglones con valor negativo, en cero o que no es un número.** Si el archivo
   trae alguno, la pantalla los lista en **Por aclarar con la entidad** (factura, glosa,
   servicio y valor). El que no es un número («abc», un texto pegado) sale con su texto
   tal cual, desde el 09-12-2026 (P-266); antes se quedaba por fuera, callado. Los tres botones se bajan igual, sin marcar nada (desde el 09-12-2026;
   antes, el archivo de OBJECIONES y el ZIP salían apagados hasta marcar una
   casilla). Aclárelos con la entidad antes de subir el archivo a DGH: si los
   corrige, arme el archivo otra vez con el corregido. El archivo no se cambia:
   lleva todos sus renglones con sus valores.
9. **Avisos de la tarjeta del resultado** (desde el 09-12-2026). Ninguno cambia el archivo:
   - **«El total NO CUADRA»** (P-04): lo que trae la entidad suma una cosa y el archivo
     para el DGH otra. Dice cuánto faltan o sobran. Si un aviso de arriba lo explica
     (una doble glosa juntada, el tope del copago), está bien; si no, falta o sobra un
     renglón.
   - **Otras hojas con datos** (P-19): el Excel de la entidad trae más de una hoja con
     datos, y el bot toma las glosas de una sola. Revise las otras.
   - **Celdas combinadas hacia abajo** (P-19): una factura combinada solo vale en su
     primera fila.
   - En **EMSSANAR**, el PDF cuyos renglones no suman lo que dice su encabezado («NO
     CUADRA») y el PDF repetido de la misma factura, que no se toma dos veces.
   - Los nombres equivalentes (P-16): el cruce sabe que SODIO CLORURO = SOLUCIÓN SALINA,
     PARACETAMOL = ACETAMINOFÉN, METAMIZOL = DIPIRONA y COLECALCIFEROL = VITAMINA D3. Una
     pareja nueva entra solo con la aprobación de Yesid.
   - Cuando dos servicios distintos de la factura valen lo mismo y el nombre se parece
     igual a los dos (la bolsa de 100 ml y la de 500 ml), el cruce ya no escoge el
     primero: lo completa y lo deja en «Para revisar» (regla 6).

**Las reglas fijas del área, que el motor aplica y comprueba en cada archivo:**

| Regla | Qué significa |
|---|---|
| **CTNCENCOS vacía** | Siempre, sin excepción. |
| **CROTIPOBJ por factura** | 0 si la factura es solo administrativa, 1 si es solo médica (CL) y 2 si es mixta. |
| **SLNSERPRO: nada inventado y ninguna celda vacía** | El código sale de la fuente; en el ADRES, del código SOAT que nombra la glosa. Lo que no cruza se completa con un servicio de esa misma factura y queda marcado en REVISAR, en las entidades cuyo bot ya lo hace (DGH-06). Si una celda queda vacía, el resumen lo dice en rojo, con sus facturas: el DGH devuelve el archivo así. |
| **El código de glosa, limpio** | Por ejemplo, `TA0801`. |
| **El 100 % de los renglones** | No se borran filas ni se cambian valores. Tampoco se toca lo que el auditor ya llenó. |

> **Si el cargue en DGH sale con error, se vuelve a subir el archivo COMPLETO**, nunca
> solo la parte corregida.

### 3.9 Pre-auditoría

**En el menú:** 5 · Facturas nuevas. Se abre en su propia página.

**Para qué sirve:** revisar las facturas antes de radicarlas, registrar las
devoluciones y armar el oficio de devolución. **Se abre en su propia página**, con su
encabezado. Para volver, use **← Motor de Glosas**. **Quién la ve:** está en el menú de
todos; la usa el equipo de pre-auditoría.

![Figura 16. La página de pre-auditoría.](guia/img/28-preauditoria.png)

| Elemento | Qué hace |
|---|---|
| **Las tarjetas** | Facturas en la pre-auditoría, pendientes de auditar, listas para radicar, devueltas y sin enviar por Facturación. Se actualizan solas después de subir una fuente, cargar un envío o auditar una factura. |
| **El semáforo de los oficios** | Cuenta 3 días hábiles desde el día siguiente al recibo, sin sábados, domingos ni festivos: verde, amarillo, rojo, vencidos y completados. Un oficio queda completado cuando no le queda nada pendiente. |
| **Las pestañas** | **Fuentes**, **Oficios y envíos**, **Consolidado**, **Oficios de devolución** y **Estadísticas**. |
| **Alimentar las fuentes** | Se suben los dos reportes de Dinámica Gerencial: **Radicación de Cuentas** (**Subir Radicación**) y **Formato Facturación Electrónica** (**Subir Formato F.E.**). Si se vuelve a subir un archivo corregido, los datos se actualizan solos, sin duplicarse. Cada caja recibe solo su reporte: si se sube el otro, lo dice y no cambia nada. |
| **Facturas que Facturación aún no ha enviado** | Las que ya se generaron y no han llegado a ningún oficio. En rojo, las que pasaron los 12 días hábiles. |
| **Exportar Excel** e **Informe de gestión** | Descargan el consolidado y el informe, cada uno con su nombre y la fecha. Con muchas facturas tardan cerca de medio minuto: el botón dice «Armando el Excel…» mientras tanto. Desde el 09-12-2026 (P-270) el consolidado sale ordenado, como el del 27-11; ver abajo. |
| **Cargar un envío** | En **Oficios y envíos**, se escribe el número del envío y se oprime **Ver antes** para saber qué va a pasar, y luego **Cargar envío**. El resultado (cuántas entraron y las alertas) queda a la vista en la misma ventana. |
| **Volver a cargar un envío** | Cuando la entidad devuelve un envío, se carga en el oficio nuevo con el mismo número. Un mismo envío entra en **máximo 3 oficios**, más los que coordinación autorice como excepción. **El envío del ADRES no tiene ese tope**: el ADRES devuelve el paquete completo y se vuelve a cargar cada vez, y sus facturas ya radicadas vuelven a entrar para auditarse. Si un envío trae facturas del ADRES y de otra entidad, conserva el tope, y el aviso dice cuáles son de la otra entidad. |
| **El tope de devoluciones** | Una factura se devuelve **máximo 3 veces**, también en el ADRES. La cuarta solo con la excepción que autoriza coordinación. |
| **Quitar una factura o un envío** | Lo hacen coordinación o administración, con la 🗑 de la factura o la ✕ del envío, cuando algo entró por error. Si la factura nació en ese oficio, se borra; si venía de un oficio anterior, vuelve al estado que tenía allá, **con su cupo de devoluciones**. El aviso dice el estado en que quedó. |
| **Factura pendiente en otro oficio** | Si el envío trae una factura que sigue sin auditar en otro oficio, aquí no entra. Se resuelve allá (radicar o devolver) y después coordinación quita el envío de este oficio con la ✕ y se vuelve a cargar. |
| **Dejar pendiente** | Deshace una auditoría. Si la factura ya salió en un oficio de devolución, coordinación o administración elimina primero ese oficio en la pestaña **Oficios de devolución**. |
| **Cerrar sesión** | Sale de la cuenta. |

**El Excel del consolidado** (desde el 09-12-2026, P-270). La primera hoja, **CÓMO
LEER**, explica todo el libro. Lo principal:

- **FACTURAS** va en seis bloques de colores: la factura, el resultado, de dónde viene,
  quién la trabajó, los plazos y lo que escribió el gestor.
  - La factura, la entidad y el valor quedan fijos a la izquierda.
  - Arriba dice cuántas facturas y cuánta plata se ven con el filtro puesto.
  - «Lo que escribió el gestor» y «Observaciones» son ahora una sola columna. Si dicen
    cosas distintas, van las dos.
  - Cada plazo trae su estado (VENCIDA, VIGENTE, A TIEMPO, TARDÍA…) y sus días en
    columnas aparte, para filtrar con un clic.
  - La entidad sale con la razón social sin la forma legal. La razón social completa y
    el NIT van al lado.
- **RESUMEN** trae además los plazos y las facturas devueltas al menos una vez. Las
  tardías de Facturación también se cuentan solo desde el 23-09-2026, el día del
  acuerdo. La tasa de devolución cuenta solo las revisadas.
- **POR GESTOR** y **POR ENTIDAD** traen las pendientes y la fila de total, que cuadra
  con el RESUMEN.
- **CÓMO LEER** avisa lo que no cuadra en los datos: facturas sin gestor o sin entidad,
  y un NIT con dos nombres. Se avisa y no se corrige.

Las columnas de FACTURAS cambiaron de puesto, que no se movían desde el 22-09 «para no
descuadrar a nadie». Lo decidió Yesid con el P-270. Si alguien tiene un Excel que lee
esa hoja por la letra de la columna, hay que revisarlo.

**Si en Fuentes sale un aviso amarillo** de facturas «con factura electrónica» que
entraron sin CUFE y sin fecha de correo (solo lo ven coordinación y administración):
puede ser que alguna vez se haya subido en la caja 2 un archivo que no era el Formato
Facturación Electrónica. El aviso dice con qué archivo entraron, quién lo subió y
cuándo. Antes de seguir radicando esas facturas, mande la pantalla al chat.

### 3.10 Importar recepción

**En el menú:** pestaña «Recepción» de «Subir Excel» (1 · Recibir).

**Para qué sirve:** cargar a la bandeja las glosas del Excel de la recepción. El motor
lee el libro de Cartera, reparte por gestor y avisa por correo. **Quién la ve:**
coordinación y administración.

![Figura 17. Importar recepción.](guia/img/21-importar-recepcion.png)

1. Escoja el **Archivo Excel de la recepción (.xlsx)**.
2. Si no quiere que salga correo, marque **No enviar correos de esta
   importación**. El botón pasa a decir «Subir y procesar (sin correo)».
3. Oprima **Subir y procesar**.
4. Abajo, en **Importaciones recientes**, se ve cada carga con su resultado.

**Con correo o sin correo.** Sin la casilla, el motor manda dos correos: el
resumen de lo que llegó, a los gestores que nombra el Excel, y al terminar la IA, el
Excel-respuesta a cada uno. Con la casilla marcada (desde el 11-11-2026) no sale
ninguno, a nadie, y todo lo demás se hace igual: las glosas se registran, se reparten
y la IA las contesta. La importación queda marcada «sin correo (así se pidió)», y el
Excel se baja de ahí mismo con **Excel-respuesta**. «Retomar la IA» de una
importación así tampoco manda correo.

**Las glosas en $0 no van a la IA** (desde el 19-11-2026). La que llega en una hoja
sin la columna del valor entra en $0, con su letrero. Ni «Retomar la IA» ni el
rescate de las 6 a. m. la mandan a la IA hasta que tenga su valor: cada escrito
cuesta.

**El texto de las glosas grandes** (desde el 01-12-2026, MG-35). El texto que lee la IA
junta en un bloque los renglones con la misma glosa, y no pasa de 30.000 letras.
- Si aun así no cabe, desde el 04-12-2026 entra primero cada causal con lo mínimo: su
  código, cuántos renglones trae, el total y el comienzo de la observación, que avisa que
  sigue. Con lo que sobra se completan las observaciones, y después los servicios.
- Si ni así caben todas, el análisis lo dice en «antes de radicar, complete»: cuántos
  conceptos no leyó la IA, para que el auditor los revise en los conceptos de la glosa.
  El aviso sigue aunque el escrito se corrija a mano.
- En una glosa que ya estaba en la base, el texto se rehace en el PC con
  `tools/recomponer_texto_de_conceptos.py`. Con `--aplicar` deja en Documentos la lista
  para volver a analizarlas, sin las de COOSALUD.
- El escrito no cambia solo: se rehace con `tools/reanalizar_glosas.py`, que hace lo del
  botón «Re-analizar con IA» con una lista de glosas. Cada glosa es una llamada a la IA.

**Las devoluciones no son glosas** (desde el 18-11-2026; así lo pidió Cartera). El
libro trae sus hojas: INICIAL y RATIFICADA para las glosas, y DEVOLUCIONES (con la
hoja D) para las facturas devueltas. El motor ya las distingue:
- la hoja DEVOLUCIONES **no entra a la bandeja** y no se le arma respuesta de glosa.
  El resultado dice cuántas son, con su causal (por ejemplo DE1601 o DE5601), la
  entidad y cuándo vencen. Se trabajan aparte;
- ya no salen los avisos rojos «fechas VENCE/RECEPCION inválidas», uno por cada
  devolución, ni sus conceptos quedan colgados de una glosa de la misma factura;
- si una fila de la hoja de glosas viene marcada **«S» en «DEVOLUCION S/N»**, entra
  como glosa, porque viene en la hoja de glosas, y el resultado avisa cuántas son para
  que se revisen antes de enviarlas. Desde el 23-11-2026 cuenta como glosa también en
  Inicio y en el informe de Y:: la devolución se reconoce por su causal (DE…).

**Cuando se vuelve a subir el archivo con una celda corregida:**
- **La glosa que nadie ha contestado** se rehace con los datos nuevos. Si con las fechas
  corregidas pasan más de 20 días hábiles entre la radicación de la factura y el documento
  del DGH, queda EXTEMPORÁNEA con su texto fijo; si ya no pasan, vuelve a quedar
  pendiente.
- **A la glosa ya contestada** solo se le corrigen las fechas, el gestor, el radicado y
  los días. La respuesta, lo aceptado y el estado no se tocan. Si la entidad cambió el
  valor, manda el guardado y el resultado muestra las dos cifras.
- **Desde el 09-12-2026 (P-92)** cuenta también la corrección de la FECHA RADICACION o
  de la FECHA DOCUMENTO DGH sola, que antes se tomaba como fila repetida. Una celda vacía
  no borra la fecha guardada.
- Si con las fechas nuevas **una glosa ya contestada queda extemporánea** y su respuesta
  no lo alega (no tiene el código RE9502 ni el estado EXTEMPORÁNEA), el resultado lo dice
  en ámbar: la factura, los días de antes y los de ahora, y cómo está. La respuesta no
  cambia sola: el gestor la revisa. A la ratificada no se le hace esta cuenta, porque su
  plazo no se cuenta con esas dos fechas.

**Cuando una glosa llega ratificada** (desde el 18-11-2026), lo que la hoja RATIFICADA
no trae **no se borra**: la fecha en que se radicó la factura, el radicado, el tipo de
glosa, el médico y los días que tardó la entidad en glosar. Lo que sí cambia (la
recepción, quién la tiene, el vencimiento) queda anotado en el historial de la glosa,
junto con el escrito de la primera respuesta y lo que se aceptó en ella.

**Cuando los conceptos llegan aparte** (desde el 02-12-2026). A veces la lista de
Cartera llega sola, con la factura, el valor y las fechas, y los conceptos de cada
factura vienen en otro archivo: la exportación del DGH de esa factura (hoja
«CRRPRECEPCIONOBJECION»). Primero se sube la lista y después cada exportación, por esta
misma pantalla.
- El resultado dice **«conceptos del DGH»**: cuántos entraron y de qué factura. Ya no
  dice «0 glosas detectadas»: el archivo no trae glosas nuevas, y eso está bien.
- **Subirla otra vez no repite los conceptos.** Esa exportación no trae el número (Oid)
  de cada concepto, así que el motor reconoce cada uno por su causal, su servicio, su
  centro de costo y su valor. Si después llega el libro de siempre, con el Oid, el
  concepto lo recibe y tampoco se repite.
- Si la exportación se sube antes que la lista, los conceptos no encuentran su glosa, y
  el resultado lo dice en ámbar. Se sube la lista y después, otra vez, la exportación.
- **Lo que no se adivina:** si el DGH cambió el valor de un concepto, el renglón con el
  valor nuevo entra como otro concepto, porque sin el Oid no hay cómo saber que es el
  mismo. Revise la suma en la ficha de la glosa.

Así llegaron la HUS0000577354 y la HUS0000576726 de FAMISANAR el 02-12-2026: la lista
creó las glosas sin causal, sin motivo y sin servicio, y la exportación de cada
factura les puso sus 7 y 6 conceptos.

### 3.11 Tarifas y normas

**En el menú:** 6 · Consultar. Tiene dos pestañas: «Liquidador de tarifas» y «Normas».
(Hasta el 11-11-2026 se llamaba «Normatividad (Res. 2284)» y las normas iban al fondo
de la misma pantalla.)

**Para qué sirve:** liquidar tarifas SOAT y las propias del HUS, y consultar las normas
que el motor usa al contestar una glosa. **Quién la ve:** todos los roles.

![Figura 18. Tarifas y normas: el liquidador de tarifas.](guia/img/22-normatividad.png)

**Pestaña «Liquidador de tarifas»:**

| Botón o campo | Qué hace |
|---|---|
| **Código o nombre / Grupo quirúrgico** | Cómo buscar. |
| **Código o descripción** | Por ejemplo, 873420, 21102 o «radiografía de rodilla». |
| **Modalidad** | SOAT + propias HUS, solo SOAT o solo propias HUS. |
| **% contractual** | El porcentaje del contrato, entre -100 y 200. |
| **Año en que se prestó el servicio** | 2026 o 2025. |
| **🔎 Buscar y liquidar** | Hace la cuenta. |
| **SOAT pleno · SOAT -5% · SOAT +10%** | Ajustes rápidos de la tarifa. |
| **Tarifas más consultadas** | Un clic en un código lo liquida en la calculadora. |
| **Las guías desplegables** | De dónde salen las tarifas y cuándo se verificaron; los datos clave de 2026 y 2025 (UVB, circulares, topes, redondeo y SMDLV); los topes de cobertura SOAT; UVB y UVT; los errores frecuentes al liquidar; qué incluye y qué no; y las preguntas frecuentes. |

**El salario mínimo que usa el motor** (09-12-2026, P-100 y P-104). Es uno solo, con su
decreto: $1.423.500 en 2025 (Decreto 1572 de 2024) y $1.750.905 en 2026 (Decreto 1469 de
2025; el Decreto 0159 de 2026 lo fijó igual mientras se decide su demanda). El diario es
el mensual entre 30: $58.364 en 2026. Antes el liquidador usaba $58.375, sacado de los
ejemplos de la Res. 124 de 2026, que están redondeados. Por eso, en las tarifas propias
del HUS manda el valor en pesos de la resolución: el escrito dice que sale de ahí y no
muestra la multiplicación del factor por el SMDLV, que no da exacta.

**Pestaña «Normas»:**

Busca en las mismas normas que el motor usa al escribir la respuesta de una glosa. No
es una lista aparte.

1. Escriba una **pregunta**, el **número de una norma** o un **tema**. Por ejemplo:
   «plazo para responder una glosa», «art. 57 de la Ley 1438», «resolución 2284» o
   «historia clínica».
2. Oprima **Buscar** (o la tecla Enter).
3. Cada resultado trae:
   - la norma y el artículo;
   - la etiqueta **Vigente** o **No vigente**. Si no rige, dice quién la derogó y
     desde cuándo;
   - el **texto del artículo**, cuando el motor lo tiene, con el botón **Copiar el
     texto**;
   - **para qué sirve** ese artículo al contestar una glosa.
4. **Ver todas las normas** muestra la lista completa, por grupos (leyes, decretos,
   resoluciones, circulares, sentencias). Un clic en una norma la abre.

> **Lo que el motor no tiene, lo dice.** Si pregunta por una norma o un artículo que no
> está cargado, la pantalla avisa «El motor no tiene…» y no inventa el texto. Si falta
> una norma, pídala para que se verifique y se cargue.

### 3.12 Informes

**En el menú:** 7 · Informes. Es la pestaña «Gestión».

**Para qué sirve:** las cifras de gestión, con filtros, para ver en pantalla, imprimir
o bajar. **Quién la ve:** todos los roles.

![Figura 19. Informes.](guia/img/23-informes.png)

| Botón o campo | Qué hace |
|---|---|
| **Período** | Este mes, últimos 3 meses, este año, todo o fechas escogidas. Si escribe las fechas al revés, el motor las voltea y lo avisa. |
| **Entidad · Gestor · Causal (Res. 2284) · Estado** | Filtros. El estado puede ser sin contestar, contestadas o ratificadas. En **Gestor** (solo coordinación) están todas las personas de la tabla «Por gestor», también las que el motor conoce solo por el nombre que vino en el Excel. |
| **Restablecer filtros** | Vuelve a los filtros de entrada. |
| **Las cuatro tarjetas** | Valor glosado, valor contestado, aceptado por el hospital y valor recuperado. Al pasar el mouse sobre una cifra dice de dónde sale. |
| **Las secciones** | Por entidad, causales de la glosa, recibidas y contestadas por semana, y por gestor. |
| **Ver como tabla** | Muestra la gráfica como tabla. |
| **Cómo se cuenta cada cifra** | Explica de dónde sale cada número. |
| **Imprimir** | Saca la pantalla en papel o en PDF. Arriba del papel va un renglón con el período, la entidad, el gestor, la causal y el estado escogidos. |
| **Bajar en Excel** | El mismo informe en Excel, una hoja por bloque de la pantalla. La hoja «Resumen» dice el período, los filtros, de quién son las glosas y las anuladas. Trae todas las entidades, no solo las que caben en pantalla. |
| **Otros informes para bajar** | Más informes, cada uno con su botón **Bajar**. Al rol de solo consulta no le salen los dos que el motor no le deja bajar. |
| **Informe ejecutivo del mes** | Escoja el mes y el año, y oprima **Abrir el informe ejecutivo**. Trae las mismas cifras de esta pantalla para ese mes. Al gestor le sale solo con sus glosas. |

**Cómo se cuenta** (lo mismo en Gestión, en el Mando ejecutivo, en el Tablero y en el
informe ejecutivo):

- **El período** es la fecha en que llegó la glosa. Si la glosa no la tiene, el día en
  que se cargó al motor.
- **No entran** las duplicadas ocultas ni las anuladas. Las anuladas del período se
  dicen aparte, con su número y su valor.
- **Recuperado** es lo que la entidad levantó. **Aceptado**, lo que el hospital aceptó.
- **Efectividad** es lo recuperado sobre lo recuperado más lo aceptado, en pesos. Si
  todavía no hay nada decidido, sale una raya, no un porcentaje.

---

## 4. Las demás pantallas, una por una

Son las que iban en «Más herramientas» hasta el 09-11-2026. Desde ese día cada una
está en su etapa del menú o es pestaña de otra, según el cuadro del capítulo 1.2, que
también dice quién la ve. Van en el orden en que salían en «Más herramientas».

### 4.1 Subir Excel

**En el menú:** 1 · Recibir.

**Para qué sirve:** subir el libro GLOSAS_Y_DEVOLUCIONES que manda Cartera. El motor
lo revisa solo:
- reconoce las hojas;
- cruza la lista de Cartera con los conceptos de DGH;
- revisa los plazos y los valores;
- dice qué encontró y qué sigue;
- deja los problemas en el buzón.

**No envía nada ni carga nada sin su autorización.**

**Quién la ve:** todos los roles. El gestor ve sus procesos; coordinación y
administración ven los de todos.

> **Es nueva (06-11-2026).** Se probó con libros reales en una copia del motor, pero
> **falta su primera prueba en el PC de Cartera**. Mientras tanto, la recepción se
> sigue cargando como siempre, con «Importar recepción».

![Figura 20. Subir Excel: el recuadro para el libro.](guia/img/11-subir-excel.png)

**Cómo se usa:**
1. Arrastre el libro al recuadro, o haga clic para escogerlo. Es el Excel (.xlsx) como
   lo manda Cartera, con las hojas INICIAL, RATIFICADA, DEVOLUCIONES, I, R y D.
2. En segundos sale **el proceso**, con su número (por ejemplo, PRC-20261109-…).

![Figura 21. El resultado de un libro ficticio: los pasos, las tarjetas y lo que encontró.](guia/img/12-subir-excel-proceso.png)

| Parte del proceso | Qué dice |
|---|---|
| **Los pasos** | Recibido → Reconocido → Revisado (cuántas reglas) → Al buzón (cuántas incidencias) → Reporte. |
| **Facturas** | Cuántas facturas, por cuánto, y cuántas glosas y conceptos de DGH. |
| **Vencidas** | Las que vencieron sin estar trabajadas en el motor. |
| **Vencen hoy** | Las que están en su último día hábil. |
| **Margen crítico** | Las que tienen 3 días hábiles o menos. |
| **Vencimientos** (en esas tres tarjetas) | Lleva a Vencimientos, donde se trabajan. Los plazos se cuentan con 15 días hábiles desde la recepción, y no van al buzón (10-11-2026). |
| **Incidencias** | Cuántos problemas encontró, agrupados por causa. |
| **Lo que encontró** | Una fila por cada causa: la gravedad, la incidencia y quién la arregla (el archivo, una persona o el motor). Además, los casos, qué hacer y su estado en el buzón. |
| **Por entidad: qué hay y qué sigue** | Cada entidad con sus facturas, su valor, sus plazos, su canal y cómo se le responde. El canal sale de la ficha de entidades, buscada por el NIT del pagador que trae el libro. Si dice «Por confirmar», el motor no pudo distinguir la ficha: el motivo está en «Responder a la entidad» y queda en el buzón para que una persona corrija la ficha. |

| Botón | Qué hace |
|---|---|
| **Ver el buzón** | Abre el buzón (4.2). |
| **Reporte en Excel** | Baja el reporte del proceso. Trae la hoja ENVIOS, con el estado de cada envío, su evidencia y quién lo autorizó. |
| **Historial del proceso** | Quién hizo qué, y cuándo. |
| **Procesos anteriores** | La lista de los libros subidos antes, con su estado. Si un libro ya se había subido, su renglón dice «Mismo libro que PRC-…». |
| **Quitar** (en cada proceso; solo coordinación y administración) | Quita ese proceso de la lista de todos. **No lo borra:** queda en «procesos quitados», con quién lo quitó, cuándo y por qué. No toca las glosas de la bandeja ni el buzón. No se puede quitar el que todavía revisa el libro ni el que tiene un robot trabajando. Desde un proceso quitado no se lanza el robot: se usa el otro proceso del libro. |
| **Ver los procesos quitados** y **Devolver** (solo coordinación y administración) | Muestra lo que se quitó, y lo devuelve a la lista. |

**Si se sube dos veces el mismo libro** (desde el 17-11-2026), el motor lo dice al
terminar: «Este mismo libro ya se había subido», con el proceso, la fecha y quién lo
subió. El resultado es el mismo y el buzón no se duplica. El gestor no puede quitar
el repetido: le avisa a coordinación, que lo quita con **Quitar**.

**MUTUAL SER, factura por factura.** Debajo de «Por entidad», cada factura de MUTUAL
SER del libro trae su fila:
- las glosas y los conceptos de DGH;
- el valor y el vencimiento;
- **su estado en el portal**;
- qué pasa con ella;
- el botón **Enviar…**.

![Figura 22. MUTUAL SER dentro del proceso: una fila por factura.](guia/img/13-subir-excel-mutual.png)

1. **Antes, en el PC de Cartera:** abra `tools\ABRIR_CHROME_ZONASER.cmd` con doble clic,
   en sesión normal. Entre a Zona Ser en esa ventana, por el menú.
2. Escoja las facturas, hasta 30, y oprima **Revisión previa de las escogidas**. El
   robot abre cada factura y **solo lee**. Mira:
   - qué glosas se pueden contestar;
   - cuáles bloquea el portal;
   - qué códigos no tienen texto;
   - si DGH cuadra en valor.

   No escribe nada, así que no pide autorización.
3. Para responder, oprima **Enviar…** en una factura. En la ventana:
   - marque **«Autorizo el envío…»**: sin esa casilla no sale. Queda en el historial
     con su usuario, la fecha y la hora.
   - **«Enviar sin Nota de Ajuste»** es otra casilla, solo para esa factura.
   - Revise la carpeta de los PDF de soporte, el código de respuesta y el Chrome del
     robot, que salen sugeridos y se pueden cambiar.
4. El robot llena cada glosa, sube el soporte, envía y **guarda la foto del aviso del
   portal**. El PDF del aviso se baja desde la fila de la factura.

**Los estados de cada factura:**

| Estado | Qué significa |
|---|---|
| **En revisión** | La revisión previa está en cola o corriendo, o ya terminó y faltan los textos. |
| **Pendiente de autorización** | Está lista, o el portal pide la nota de ajuste: falta que una persona decida. |
| **En ejecución** | El envío autorizado está en cola o corriendo. |
| **Preparada** | Llena en el portal, sin enviar. |
| **Enviada** | El robot vio el aviso «Respuesta de glosa enviada» y guardó su foto. |
| **Enviada parcialmente** | Igual, pero quedaron glosas sin contestar porque el portal no deja llenarlas. |
| **Bloqueada por el portal** | El portal no deja llenar ninguna glosa, o bloqueó al robot. |
| **Error** | El robot falló, o los datos no permiten contestarla con seguridad. Va al buzón. |
| **Pendiente de comprobación** | Se pulsó enviar y no salió el aviso, o el robot se cayó a mitad del envío. **Hay que mirarla en Zona Ser.** |

> **«Enviada» solo con evidencia.** Si el motor no tiene la foto del aviso, la factura
> queda «pendiente de comprobación», nunca «enviada».
>
> **La factura «Enviada» deja radicadas sus glosas** (desde el 09-12-2026, P-192). Sus
> glosas quedan radicadas ante la entidad con la fecha del envío y la foto del aviso,
> salen del reloj de los plazos y cuentan en «contestadas a tiempo». Queda anotado en el
> «Registro de actividad». «Enviada parcialmente» no las toca, y a la que ya estaba
> radicada se le deja su fecha.

![Figura 23. «Lo que espera su autorización».](guia/img/14-subir-excel-autorizacion.png)

**Lo que espera su autorización**, al final del proceso:

| Acción | Qué hace |
|---|---|
| **Importar a la bandeja…** | Carga las glosas a la bandeja, con la importación de recepción de siempre. Al terminar, la IA prepara las respuestas, lo que tiene costo, y a cada gestor le llega su Excel por correo. Queda anotado quién lo autorizó. |
| **Automatización** | Para responder a las demás entidades, en la tarjeta de su robot (4.12). |

### 4.2 Buzón

**En el menú:** 1 · Recibir.

**Para qué sirve:** reunir los problemas que encuentran el motor, los robots y el
equipo, **una incidencia por causa** y no un aviso por cada caso. Cada una dice quién la
arregla: el archivo, una persona o el motor (código). **Quién la ve:** coordinación y
administración.

Los avisos de plazo (vencidas, vencen hoy y críticas) no llegan aquí: se trabajan en
Inicio y en Vencimientos. Lo decidió Yesid el 10-11-2026.

![Figura 24. El buzón, con las incidencias del libro ficticio.](guia/img/15-buzon.png)

| Botón o filtro | Qué hace |
|---|---|
| **Subir Excel** | Abre «Subir Excel» (4.1). |
| **Estado** | Abiertas y en revisión, todas, resueltas, verificadas o descartadas. |
| **Quién la arregla** | Todos, el archivo, una persona o el motor (código). |
| **Gravedad** | Todas, ALTA, MEDIA o BAJA. |
| **De dónde viene** | De bots y de personas, solo de los bots o solo del equipo. |
| **Solo tareas de mejora** | Muestra solo las que se volvieron tarea de mejora. |
| **Ver los casos y su evidencia** | Abre cada caso de esa incidencia, con su evidencia. |
| **En revisión** | Marca que alguien la está mirando. Queda en el seguimiento quién y a qué hora. |
| **Resuelta…** | La cierra. Pide qué se hizo; si el problema vuelve a aparecer, se reabre sola. |
| **Volverla tarea de mejora…** | Pide qué hay que cambiar en el motor. La tarea sigue el mismo camino: resuelta y verificada. |
| **Descartar…** | Pide por qué no hay que hacer nada. Si sigue apareciendo, no se reabre: un renglón del seguimiento dice cuántas veces volvió a salir y en qué proceso. |
| **Volver a abrir** | Solo en los reportes del equipo ya cerrados: lo deja abierto otra vez. El seguimiento no se borra. |
| **Abrir la glosa que tenía abierta** | En un reporte del equipo, lleva a la glosa desde la que se reportó. |

> Una incidencia que se queda sin casos, porque el problema ya no aparece, **queda
> verificada sola**.

La lista trae hasta 200 filas. Si con los filtros puestos hay más, lo dice arriba:
«Hay N con esos filtros. Aquí van las 200 primeras».

### 4.3 Validador RIPS

**En el menú:** pestaña «RIPS» de «Validadores» (5 · Facturas nuevas).

**Para qué sirve:** revisar el RIPS de una factura antes de radicarla, y buscar los
números de autorización en los RIPS.
**Quién la ve:** gestor, coordinación y administración.

![Figura 25. Validador RIPS.](guia/img/24-validador-rips.png)

| Parte | Cómo se usa |
|---|---|
| **RIPS de una factura** | Escoja el archivo JSON del RIPS (puede escoger varios) y oprima **Revisar el RIPS**. |
| **Números de autorización en los RIPS** | Suba los RIPS, el ZIP de la carpeta o escoja la carpeta completa, y oprima **Buscar y bajar el Excel**. |

**Lo que contesta la revisión del RIPS:**
- Una de tres cosas: **Sin reparos en lo que se pudo revisar**, **Con advertencias** o
  **Hay que corregir antes de radicar**.
- Debajo, lo que encontró:
  - los errores de estructura: en qué campo, qué pasa y cómo se arregla;
  - lo que no puede ser: la factura en $ 0, los valores negativos y las fechas futuras;
  - los reparos de la cuenta, con la plata en riesgo.
- Y siempre, **qué se revisó y qué no**. Hoy no revisa la tarifa ni el contrato, porque
  el RIPS no dice a qué entidad se le cobra, ni cruza con el XML de la factura ni con
  el CUV.
- La estructura se revisa con las reglas del anexo técnico de la Res. 2275 de 2023. A
  esa resolución la derogó la Res. 948 del 14 de mayo de 2026, y el motor todavía no
  tiene los documentos técnicos de la nueva: el resultado lo dice en «No se revisó».

**Lo que conviene saber:**
- Si escoge el CUV en vez del RIPS, la pantalla se lo dice.
- Cada revisión queda anotada con su nombre. En las cifras de la Pre-auditoría se
  cuenta aparte de lo que manda el sistema de facturación.
- El Excel de autorizaciones dice cuántos RIPS leyó y cuántos archivos no lo eran.
  Esos van al final de la hoja RESUMEN.

### 4.4 Contratos y tarifas

**En el menú:** 6 · Consultar.

**Para qué sirve:** ver los contratos y las tarifas de cada entidad, que el motor usa
al escribir la respuesta. **Quién la ve:** todos los roles. **Quién cambia algo:**
coordinación y administración. El gestor y el usuario de solo consulta ven los mismos
datos, pero sin los botones de guardar, cargar ni archivar.

| Parte | Botones y campos | Qué hace |
|---|---|---|
| **Contratos y tarifas del share** | **Volver a leer el share** (no le sale al de solo consulta) | Lee la carpeta de contratos del servidor de cartera, por entidad. El motor propone el contrato y la tarifa vigente, y coordinación los confirma. |
| **Datos del contrato que cita el escrito** | Entidad pagadora y, para coordinación, **Guardar los datos** | El número de contrato, los NIT y el proceso SECOP que el escrito cita. |
| **Contratos cargados en el motor** | — | Una tarjeta por entidad, con el texto que el motor tiene guardado. Debajo de cada una va lo que dice **la malla**: si rige y hasta cuándo, si venció, o «venció después de la fecha de la malla: confirme con Contratación si hubo prórroga». |
| **Subir el Excel de tarifas** (coordinación) | Entidad (opcional), archivo Excel, número del contrato (opcional), rigen desde y hasta, **Importar el Excel** | Carga las tarifas pactadas. |
| **Cláusulas del contrato** | Entidad y **Ver las cláusulas cargadas** | Muestra las cláusulas que el motor ya tiene de ese contrato. |
| **Otra forma: subir un CSV** (coordinación) | **Importar el CSV** y **Bajar la plantilla** | Carga por CSV. Una fila con la vigencia al revés no se carga, y el motor dice cuál. |
| **La tabla de tarifas** | Filtros por entidad y por código, **Buscar** y, para coordinación, **Archivar** | Muestra hasta 500. Si hay más, lo dice («Se muestran 500 de 22.002») y hay que filtrar para ver las demás. |

> **Ojo con «Reemplazar las tarifas que ya tiene esta entidad».** Si se marca al subir
> el Excel, **borra las tarifas anteriores de esa entidad**.

> **«Subir PDF del contrato» ya no está.** Mandaba el contrato completo a la IA para
> sacar las cláusulas, sin decir antes cuánto costaba. Queda apagado hasta la fase de
> las cláusulas: solo sobre los contratos que coordinación confirme, y con la cuenta
> antes de enviar nada. Las cláusulas que ya estaban cargadas se siguen usando.

### 4.5 Configuración

**En el menú:** Administración (plegado). Tiene dos pestañas.

**Para qué sirve:** «Mi cuenta» es lo personal de cada quien; «Usuarios» son las
cuentas del motor. **Quién la ve:** «Mi cuenta», todos los roles. «Usuarios»,
coordinación y administración.

![Figura 26. Configuración → Mi cuenta.](guia/img/30-mi-cuenta.png)

**Mi cuenta:**

| Parte | Botones y campos | Qué hace |
|---|---|---|
| **Tema de temporada** | La lista de temas; **✕ Desactivar tema**; **Sonidos de aviso** | Escoge o quita el tema de temporada y los sonidos. Queda guardado en ese navegador y no cambia el de nadie más. |
| **Tema de colores** (desde el 28-11-2026, PN-88) | Una muestra de cada uno: **El de siempre (SINAC)**, Azul noche, Océano, Turquesa, Pino, Cielo, Cobalto, Índigo, Lavanda, Uva, Orquídea, Rosa, Café de Santander, Arena, Grafito, Pizarra, Acero y **Alto contraste** | Cambia el fondo, las tarjetas, la letra, los botones y la barra de arriba, en la página nueva, en la de siempre y en la Pre-auditoría. Los colores que avisan (verde listo, ámbar vence, rojo vencido) son los mismos en todos. Queda guardado en ese navegador; los temas de temporada se ponen encima. |
| **Atajos de texto** | **Ver y editar mis atajos** | Sus frases de siempre: por ejemplo, escribir `/ratif` y Tab en una caja de texto lo cambia por la frase completa. |
| **Vacaciones o licencia** | Desde, hasta, quién recibe sus glosas (un gestor activo; opcional) y motivo; **Guardar** y **Quitar el periodo** | Mientras no está, las glosas que el motor le asigne le llegan al gestor que escoja. No recibe periodos que ya pasaron. |
| **Doble clave** | **Activar la doble clave** | Al entrar, además de la clave, el motor pide un código de 6 cifras de una aplicación del celular. Se recomienda para administración. |

![Figura 27. Configuración → Usuarios (con cuentas ficticias).](guia/img/27-configuracion.png)

**Usuarios:**

| Parte | Botones y campos | Qué hace |
|---|---|---|
| **Crear una cuenta** (solo administración) | Nombre, correo, rol y clave para el primer ingreso; **Crear la cuenta** | Crea la cuenta con el rol que se escoja: Gestor, Coordinación, Administración o Consulta. La clave lleva mínimo 8, con una letra y un número, y la persona la cambia al entrar. |
| **Cuentas** | El buscador; **Ver también las inactivas**; **Actualizar** | La lista de cuentas, con su rol y si está activa. Busca por nombre, correo o rol. |
| En cada cuenta (administración) | **Editar**, **Rol** y **Clave** | **Editar** cambia el nombre o el correo; si cambia el correo, las glosas pasan al correo nuevo. **Rol** se escoge de una lista. **Clave** pone una clave nueva, que la persona debe cambiar al entrar. |
| En cada cuenta (coordinación y administración) | **Desactivar** o **Activar** | **Desactivar** le quita la entrada al motor. Antes dice cuántas glosas tiene esa persona y cuántas sin contestar, y pregunta a qué gestor se le pasan. Coordinación no puede desactivar cuentas de administración, y nadie la propia. |

> **Las cuentas no se borran: se desactivan.** Una cuenta inactiva no puede entrar,
> pero sus glosas siguen teniendo dueño y lo que hizo sigue a su nombre en el registro
> de actividad. Se ve marcando «Ver también las inactivas» y se puede volver a
> activar.

> **Lo que ya no está aquí** (desde el 12-11-2026). «Borrar todo», «Rellenar datos
> antiguos» y «Enviar alertas vencimiento» se quitaron de la pantalla y quedaron
> apagados. La llave del programa de soportes, los conteos y «Por qué la confianza no
> sube» pasaron a «Diagnóstico» (4.24).

### 4.6 Mis glosas

**En el menú:** pestaña «Mis glosas» de la bandeja (2 · Responder).

**Para qué sirve:** la lista de trabajo del gestor, con vistas rápidas. **Quién la
ve:** todos los roles. Salen las suyas y las de su equipo, con la regla de «Las mías» de
la Bandeja (3.2).

| Botón | Qué hace |
|---|---|
| **📋 Pendientes · ✓ Respondidas · 🔍 Todas** | Qué glosas ver. |
| **Lista · Kanban** | Ver como lista o como tablero por columnas. |
| **Filas compactas** | Más filas en la pantalla. |
| **＋ Guardar** | Guarda la combinación de filtros como un atajo propio. |
| **🗂 Todas** | Sin vista rápida. |
| **🔥 Urgentes** | Las de urgencia 85 o más. |
| **⏰ Vencidas o ≤ 24 h** | Las vencidas y las que vencen hoy o mañana. |
| **✓ Aprobadas (radicar)** | Aprobadas que falta radicar. |
| **📄 Requieren soportes** | Las que necesitan PDF del expediente. |
| **💰 TA sin contrato** | Glosas de tarifas de entidades sin contrato. |
| **💎 Alta cuantía** | Valor objetado de $5.000.000 o más. |
| **⚠ Dictamen obsoleto** | Escritos que niegan el contrato cuando sí hay tarifa cargada, o que usan RE9602 cuando debería ser RE9901. También los que hablan de tarifas (una glosa TA, o un escrito que nombra la tarifa, el manual o el valor pactado) cuando se cargaron tarifas de esa entidad después de escribirlos: esos no se dejan radicar hasta volver a analizarlos. Un escrito que no habla de tarifas no se frena por eso, y el motor mira todas las tarifas cargadas, no solo las primeras (P-194, 09-12-2026). Hay que volver a analizarlos. |
| **📥 Importar recepción** | Sube el Excel del DGH para crear glosas. |
| **🔄 Recargar** y **Actualizar** | Vuelven a cargar la lista. |
| **Ver todas (admin)** | Coordinación y administración ven las de todos. |
| **⋯ → Eliminar** (en cada renglón) | Solo coordinación y administración. Manda la glosa a la papelera. Hace la misma pregunta que la bandeja: dice cuál es, avisa lo que hay que saber y pide la razón, que es obligatoria (4.22). |

> **¿No le salen glosas?** Pídale a administración que revise el **nombre** de su
> usuario: tiene que coincidir con la columna GESTOR del Excel de recepción.

> **El aviso rojo de arriba** cuenta las glosas **sin responder**: cuántas ya
> están vencidas y cuántas vencen hoy o mañana, con su valor. Desde el
> 10-11-2026 cuenta todas, y no solo las primeras 200. Vencimientos (4.8) da una
> cifra mayor, porque cuenta además las respondidas sin radicar: a esas el plazo
> les sigue corriendo hasta que se radican.

### 4.7 Historial

**En el menú:** pestaña «Historial» de la bandeja (2 · Responder).

**Para qué sirve:** buscar y bajar las glosas ya trabajadas. **Quién la ve:** todos
los roles.

| Botón o filtro | Qué hace |
|---|---|
| **Buscar** | Busca por paciente, entidad, código o CUPS. |
| **Las entidades** y **los estados** | Filtran la lista. Los estados son sin responder, requiere soportes, ratificada, conciliada y otros. |
| **Filtros avanzados ▾** | Más filtros. |
| **📥 Formato DGH** | Baja el Excel con la estructura exacta que exige el DGH para cargar: 26 columnas y el dictamen limpio en OBSERVACIÓN. Desde el 09-12-2026 (P-83), las glosas ACEPTADAS y PARCIALMENTE ACEPTADAS, con su código (RE9702, RE9801) y su valor aceptado, van en una hoja aparte, «ACEPTADAS», con las mismas columnas y los mismos filtros: así no se pierden y no se mezclan con lo defendido. Si se escoge un estado en el filtro, esa hoja no sale. Desde el 19-11-2026 no lleva la glosa cuyo escrito trae instrucciones del motor (la que está NO LISTO con «⛔ EL ESCRITO TRAE INSTRUCCIONES DEL MOTOR»): al bajarlo, un aviso dice cuántas quedaron por fuera y de qué facturas. Se corrigen y se vuelve a bajar. Desde el 01-12-2026, **sin fechas baja lo que se respondió hoy**, por el día en que se respondió cada glosa o su concepto; para otro rango se ponen «Desde» y «Hasta» en «Filtros avanzados» (esas son las del día en que la glosa entró al motor). El aviso dice cuántas glosas trae el archivo. También desde el 01-12-2026, **cada concepto contestado en «Analizar» lleva su código y lo aceptado**, como en el PDF: antes llevaba los de la glosa entera, y un concepto que aceptaba plata salía con RE9901 y $ 0. Y si una glosa va con renglones sin el Oid de DGH (las que se crearon en «Analizar glosa» sin quedar unidas a un concepto del libro), un aviso dice de qué facturas: DGH no los puede cargar, así que se quitan antes de subirlo. Para el Ing., el archivo es el de «⬇ MASIVO para el Ing.», en «Subir Excel». |
| **Exportar XLSX** | Baja el Excel radicable para la entidad, con los filtros puestos. No lleva las glosas que siguen sin respuesta, ni, desde el 23-11-2026, las que traen instrucciones del motor (como el Formato DGH): un aviso dice cuántas quedaron por fuera y de qué facturas. Desde el 01-12-2026 tampoco lleva las copias que «Analizar» deja ocultas (PN-82), que antes salían sin factura; en «Historial» tampoco salen. |
| **CSV** | La lista en CSV. |

**Lo aceptado de cada concepto en el Formato DGH** (09-12-2026, P-50). El DGH pide lo aceptado
renglón por renglón. Cuando los conceptos de una glosa no tienen respuesta propia, cada
renglón repetía lo aceptado de toda la glosa, y el DGH lo sumaba tantas veces como
renglones. Ahora, si no se aceptó nada, cada renglón va en $ 0; si se aceptó todo, cada
uno con su valor objetado. Si se aceptó una parte de toda la glosa en un solo escrito, no
hay de dónde saber cuánto le toca a cada concepto: esa glosa no va en el archivo, y un
aviso dice de qué facturas son. Se contesta cada concepto con su aceptado en «Analizar» y
se vuelve a bajar. Con un solo concepto, todo lo aceptado es de ese concepto.

### 4.8 Vencimientos

**En el menú:** pestaña «Vencimientos» de la bandeja (2 · Responder).

**Para qué sirve:** ver todos los vencimientos con filtros finos. **Quién la ve:**
todos los roles. Desde el 09-12-2026 (P-182), como en la Bandeja, el gestor ve sus
glosas y las de su equipo; coordinación y administración escogen **Las mías** o
**Todas**, y la pantalla abre en «Todas». El aviso de «Lo que vence» del Inicio dice de
quién cuenta: «En sus glosas» o «En el hospital».

| Botón o filtro | Qué hace |
|---|---|
| **Urgencia** | Todas, vencidas, críticas, alerta alta o preventivas. |
| **Pagador**, **Responsable** y **Estado** | Filtran la lista. |
| **Días desde / hasta** y **fechas** | Un rango. |
| **Actualizar** | Vuelve a consultar. |
| **Simular notificaciones** | Muestra los avisos que saldrían, sin mandarlos. |
| **Limpiar** | Quita los filtros. |

Cada tarjeta (vencidas, críticas, alerta alta, preventivas) dice su umbral en días
hábiles. Lo toma del motor, el mismo que sale arriba: «3 días o menos» para las
críticas desde el 04-11-2026 (PN-24).

**La glosa que no tiene fecha de recepción pero sí la de radicación de la factura** se
cuenta desde la radicación, del lado prudente: puede salir crítica antes de tiempo, nunca
tarde. Desde el 09-12-2026 (P-95) su fecha en la tabla lleva debajo el rótulo **«sin fecha
de recepción»**, y al pasar el mouse dice de dónde se contó. Al ponerle la fecha de
recepción, el plazo cuenta desde ahí y el rótulo se quita. Lo mismo en «Lo que vence» de la
página nueva.

**Las glosas sin fecha de recepción ni de radicación, y sin el plazo que guardó el
análisis, no tienen plazo** (no salen vencidas ni por vencer). Si el análisis dejó su
plazo guardado, se cuentan con ese y también llevan el rótulo. El 13-11-2026 eran 3.082, contestadas en «Analizar glosa» cuando la fecha era
opcional. Para ponerles la de su libro de recepción, sin inventar ninguna (PN-53),
está la herramienta `tools\fecha_de_recepcion_del_libro.py`, que corre en el PC del
motor en PowerShell, con la sesión normal y sin administrador:

```
cd C:\motor-glosas\repo
venv\Scripts\python.exe tools\fecha_de_recepcion_del_libro.py
```

Sin opciones solo lee: dice a cuántas les encontró la fecha, cuántas quedarían
vencidas con ella y deja la lista en Excel en Documentos (las que tienen fecha en el
libro y las que no, con el porqué). Con `--piloto` pone la fecha a una sola glosa,
para abrirla y mirarla; con `--arreglar`, a todas las que se encontraron. Cada fecha
puesta queda en «Registro de actividad» como «Le puso a la glosa la fecha de recepción de su
libro».

A una glosa sin número de factura no le busca fecha: sin número no hay con qué
compararla, y sale en la lista con «La glosa no tiene número de factura». El
19-11-2026, en el PC, eran 2.892 de las 3.085 sin fecha (P-233).

Desde la tarde del 19-11-2026 (PN-60) no hace falta correr la herramienta para lo
nuevo: cada vez que se sube un libro de recepción, el motor les pone la fecha a las
glosas que seguían sin ella y ya la encuentran, y el resultado de la carga dice
cuántas. La herramienta sigue sirviendo para ver la lista.

**Las glosas sin número de factura** (PN-61). Muchas se contestaron copiando el
renglón de la hoja de conceptos del DGH, y su texto trae en la segunda columna el
número interno del concepto. La herramienta `tools\factura_del_concepto_dgh.py` les
pone la factura de ese concepto (y la fecha de su libro, si les falta), solo si el
concepto es de una sola factura y tiene el mismo código de glosa. Se corre igual que
la de la fecha:

```
cd C:\motor-glosas\repo
venv\Scripts\python.exe tools\factura_del_concepto_dgh.py
```

Sin opciones solo lee y deja la lista en Excel en Documentos; con `--piloto` lo hace
con una glosa y con `--arreglar`, con todas. Cada cambio queda en «Registro de actividad» como «Le
puso a la glosa la factura del concepto del DGH que nombra su texto».

Las listas de estas herramientas llevan en el nombre el día y la hora (por ejemplo,
`FACTURA_DEL_CONCEPTO_DGH_19112026_1712.xlsx`), para que una corrida no pise la lista
de la anterior.

**La glosa del libro cuenta una sola vez** (PN-62). Cuando un gestor pega en «Analizar
glosa» un renglón de la hoja de conceptos del DGH, el motor guarda una glosa aparte
por ese concepto. Esa «glosa del concepto» se suma a la glosa del libro, que ya trae
todos sus conceptos, y la misma plata se cuenta dos veces en la plata en juego y en
«Vencimientos». El 20-11-2026 eran 2.214 sobre 413 glosas del libro. La herramienta
`tools\concepto_en_su_glosa_del_libro.py` pasa la respuesta de cada glosa del
concepto a su concepto, dentro de la glosa del libro, y deja de contarla aparte. No
se borra: queda como duplicada oculta.

```
cd C:\motor-glosas\repo
venv\Scripts\python.exe tools\concepto_en_su_glosa_del_libro.py
```

Sin opciones solo lee y deja la lista en Excel en Documentos; con `--piloto` lo hace
con una glosa, con `--arreglar` con todas y con `--deshacer` lo devuelve todo. Para
mirar el piloto, en «Analizar glosa» se escribe la factura que dice la herramienta:
ese concepto sale con su respuesta (✓). La respuesta no pisa la que el concepto ya
tenía, y si el mismo concepto se contestó varias veces queda la más reciente. La
glosa que tiene una factura distinta de la de su concepto no se toca: sale en la
hoja «NO SE TOCAN», para Cartera. Cada cambio queda en «Registro de actividad» como «Pasó la
glosa del concepto a su glosa del libro: deja de contarse aparte». Lo que se pegue
después en «Analizar glosa» vuelve a quedar aparte: la herramienta se puede volver a
correr.

### 4.9 Mi día y Mi desempeño

**En el menú:** pestañas de Inicio, para el gestor y consulta.

**Quién las ve:** el gestor y consulta, como pestañas de Inicio. Coordinación y
administración las abren desde «Expediente».

| Pantalla | Para qué sirve | Botones |
|---|---|---|
| **☀️ Mi día** | Lo que le toca hoy, ordenado por lo que más urge | **Actualizar**, **📝 Responder lo que llegó**, **🔎 Revisar lo que el motor marcó** y **📤 Radicar lo que está listo** |
| **🏆 Mi desempeño** | Sus cifras personales, sus logros y el ranking del equipo | El período: últimos 7, 30, 90 o 180 días, o el último año |

### 4.10 Expediente

**En el menú:** Administración (plegado).

**Para qué sirve:** ver todo lo de una glosa en una sola pantalla: de qué factura es,
con qué contrato se defiende, sus documentos y lo que ha pasado con ella. **Quién la
ve:** coordinación y administración, desde el menú. El gestor y consulta la abren con
el botón **📜 Línea de tiempo** de la ventana de una glosa, y ven lo mismo menos tres
cosas: desde qué equipo se hizo cada cosa, lo que costó cada llamada a la IA y quién
miró los documentos (eso es de «Registro de actividad»).

| Botón o campo | Qué hace |
|---|---|
| **Número de la factura** y **Buscar** | Busca por factura: el número completo o una parte (mínimo dos letras o números), con o sin «HUS» y los ceros. Si hay varias facturas, las lista con su entidad, cuántas glosas tienen y cuánto suman; muestra las 20 más recientes y dice cuántas hay en total. Si lo escrito es además el número interno de una glosa, la ofrece aparte. |
| **El aviso 🗑** | Si la glosa que se busca fue eliminada, lo dice: quién la eliminó, cuándo, por qué y cuántos días quedan para restaurarla. Trae el botón **Ir a la papelera** (no para consulta). |
| **✏ Abrir en Analizar** | Lleva esa glosa a «Analizar glosa». No le sale a consulta. |
| **📄 Ver toda la factura** | Junta arriba todas las glosas de esa factura, con sus totales y un botón por glosa. Al tocar una, su expediente se abre debajo y el resumen de la factura se queda. |
| **El renglón ⚖️ Contrato** | Lo que dijo la verificación del contrato al analizar. Si la glosa todavía no se ha analizado, dice qué contrato regía según la malla **y con qué fecha se miró** (la de radicación de la factura, la de recepción de la glosa o la de hoy): no es la fecha del servicio. |
| **Centro documental** | El PDF radicable, el escrito en texto y el paquete de evidencia, cada uno con **Abrir**. |
| **Línea de tiempo** | Lo que ha pasado con la glosa, de lo más reciente a lo más viejo, con las mismas palabras de «Registro de actividad» y el nombre de quien lo hizo. **Más datos** abre el detalle de ese renglón. Los botones de arriba (Cambios, Escrito, Constancias del contrato, Comentarios, IA…) dejan solo lo de esa clase. |
| **Mi día · Mi desempeño · Inteligencia** | Abren esas pantallas con «Expediente» marcado en el menú. Arriba traen **← Volver al expediente**, que regresa a lo que estaba abierto. |

> **«Inteligencia» volvió a cargar el 12-11-2026.** Estuvo caída desde el 19-08. Cuenta
> las vencidas y las que están por vencer con la misma regla de Inicio, la Bandeja y
> «Vencimientos»: da los mismos números.

### 4.11 Malla contractual

**En el menú:** pestaña «Malla contractual» de «Contratos y tarifas» (6 · Consultar).

**Para qué sirve:** ver qué contrato tiene cada pagador y hasta cuándo, según la malla
de Contratación. **Quién la ve:** todos los roles.

> **La malla tiene fecha.** Arriba dice de cuándo es («Según la malla de Contratación
> del 28-07-2026 (hace 106 días)»). Lo que se haya prorrogado o firmado después de esa
> fecha no está en la pantalla.

| Botón o campo | Qué hace |
|---|---|
| **¿Qué contrato regía el día de la atención?** | Escoja el pagador y la fecha, y oprima **Consultar**. Dice el contrato que regía ese día y su tarifa, o que ninguno regía. Es lo que hay que mirar antes de defender una glosa por tarifa. |
| **Vencidos** | Ya estaban vencidos cuando se hizo la malla. Un clic muestra solo ese grupo, igual que en los demás. |
| **Vencieron después de la malla** | Terminaron después de la fecha de la malla. **La malla no sabe si se prorrogaron:** confirme con Contratación antes de darlos por vencidos. |
| **Se acaban pronto** | En 60 días o menos. |
| **Vigentes** | Con plazo por delante. |
| **Indeterminados** | Sin fecha de terminación. |
| **Buscar pagador, contrato o tarifa…** | Busca en la malla. |

**Material de osteosíntesis: precio institucional** (en la misma pantalla):

1. Escriba el **código FMO** o la **descripción** («tornillo cortical 3.5») y, si la
   tiene, la **fecha** del servicio o de la factura. Oprima **Buscar**.
2. La tabla trae el código, la descripción, el **juego al que pertenece** y el precio.
   La misma descripción puede salir varias veces con precios distintos: lo que cambia
   es el juego. Si hay más de 20, lo dice («Se muestran 20 de 24») y **Ver los 24** los
   trae todos.
3. Para el párrafo de la respuesta, escriba la **entidad a la que se le contesta** y
   oprima **Defensa**. El párrafo dice que la resolución se le comunicó por correo solo
   si esa entidad está entre los destinatarios del correo del 10 de marzo de 2026. La
   pantalla dice cuál de los dos casos es. **Copiar** lo deja listo para pegar.

### 4.12 Automatización

**En el menú:** pestaña «Centro de robots» de «Radicar respuestas a glosas» (3 · Enviar).

**Para qué sirve:** lanzar los bots del hospital desde la página, sin abrir una
consola. **Quién la ve:** todos los roles. Lanzar un bot es de gestor, coordinación y
administración.

![Figura 28. El Centro de Automatización.](guia/img/25-automatizacion.png)

| Botón | Qué hace |
|---|---|
| **🤖 Bots del hospital** | Las tarjetas de los bots. |
| **🧰 Herramientas PDF · 🔎 Visor JSON / XML · 📄 Conversores** | Las otras pestañas. |
| **Todos · Los que uso** | Todos los bots, o solo los que usted ha usado. |
| **Buscar un bot por su nombre…** | Busca. |
| **Bots que nunca ha usado desde la plataforma** | La lista de los que no ha probado. |

**Cómo corre un bot lanzado desde aquí:**
1. Usted llena la tarjeta del bot y lo lanza.
2. El motor lo deja en la cola.
3. El **agente del PC** pregunta cada pocos segundos, lo toma y lo corre.
4. El resultado, el estado de cada factura y la evidencia vuelven al motor.

**Las claves de los portales nunca viajan en la cola.** Primero se corre un piloto de
una factura.

**La Radiografía de cartera (desde el 04-12-2026).** Es la ficha «Radiografía de
cartera», en el grupo «Informes». Mira todas las glosas del motor a la vez, con las mismas
reglas que el motor usa glosa por glosa, y deja un Excel en Documentos, con la fecha y la
hora en el nombre. Las hojas:

1. **La EPS lee primero.** Los escritos hechos que todavía no han salido, con su estado
   en el motor, el riesgo de que la entidad ratifique y por dónde la tumbaría. Si el
   veredicto es NO LISTO, el riesgo sube a ALTO, como en «Analizar glosa».
2. **Plata escondida.** Nueve hallazgos, cada uno con la regla de donde sale. El
   letrero de «pendiente de análisis» o «requiere soportes» no cuenta como escrito, y
   la glosa del libro se lee con el escrito de sus conceptos, como en el control de
   calidad:
   - extemporáneas que el HUS aceptó, o que contestó sin alegarlo;
   - plazos del HUS vencidos, en tres: sin escrito; el escrito espera soportes; y el
     escrito hecho sin fecha de radicación en el motor. El plazo solo se da por cumplido
     con la fecha en que la respuesta se radicó ante la entidad. Si ya se radicó por
     fuera del motor, se anota con su fecha («Marcar radicada», o «Radicar respuestas por
     entidad» para varias con el mismo GI) y sale de la lista;
   - la misma glosa en dos documentos;
   - lo glosado por encima del valor de la factura;
   - notas crédito que no están o no cuadran con lo aceptado.
3. **Contratos.** Por entidad: qué dice la malla, qué tiene cargado el motor (el PDF, las
   cláusulas, las tarifas pactadas) y qué falta. La hoja 3b trae los contratos que se
   acaban pronto.
4. **La mesa, por entidad.** La sugerencia de la mesa para cada glosa en disputa:
   defender, ya aceptada, la decide el médico o revisar. Trae también lo que pasó en las
   mesas cerradas con esa entidad. La hoja 4b va glosa por glosa.
5. **Los tiempos.** Los plazos del HUS y de la entidad, por entidad y por gestor (hoja
   5b). «Glosó después de los 20 días» sale del reloj de los plazos; al lado va cuántas de
   esas son extemporáneas también por los días de Cartera, que es la regla con que el
   motor contesta.

Solo lee la base: no cambia nada. No cuenta las anuladas ni las copias ocultas, igual que
«Informes». No lleva nombres de pacientes, pero sí números de factura y nombres de
gestores: es para el área. Lo que sugiere no decide nada: lo decide el auditor. Las cifras
estimadas lo dicen en su columna. También se corre en el PC, en PowerShell, en sesión
normal y sin administrador:

```
cd C:\motor-glosas\repo
.\tools\RADIOGRAFIA_DE_CARTERA.cmd
```

### 4.13 Radicar respuestas por entidad

**En el menú:** pestaña «Por entidad» de «Radicar respuestas a glosas» (3 · Enviar).
Antes se llamaba «Radicación ante entidades». Son las respuestas a glosas, no las
facturas nuevas. **Para qué sirve:** ver, por entidad, lo calificado LISTO, lo que vence
primero y por dónde se radica: un portal con robot, un portal que hace una persona o
el correo. **Quién la ve:** todos los roles. Desde el 20-11-2026 el gestor ve solo las
facturas que el libro de recepción le asignó, aunque pida «todas».

**No envía nada, salvo el correo de la entidad que se contesta por correo** (hoy
FAMISANAR), y solo si el motor tiene la autorización del buzón del hospital. Desde el
26-11-2026 (PN-87) ese correo sale uno solo, con todas las calificadas LISTO y un PDF por
factura, como el del 06-11. Cada factura queda radicada con el GI. El GI que usted ya usó
hoy con esa entidad sale escrito. Detalle en `docs/ENVIO_DEL_CORREO_DESDE_EL_BUZON.md`.

| Botón | Qué hace |
|---|---|
| **Radicación y plazos** | Abre esa pantalla (3.3). |
| **Abrir** (en cada entidad) | Abre el detalle de esa entidad. |
| **Bajar el paquete de las calificadas LISTO** | Los PDF radicables de todas las calificadas LISTO que no están en el libro ni radicadas, en ZIP de a 50. |
| **Mandar las calificadas LISTO al libro** | Coordinación, administración y, desde el 20-11-2026, el gestor con sus facturas. Solo si la entidad tiene robot o portal con persona. |
| **Enviar una prueba al buzón** (en la caja del correo) | El correo de todas las facturas, con «[PRUEBA]», solo a glosasydevoluciones@. No radica nada. |
| **Enviar a FAMISANAR (N facturas)** | Un solo correo a la entidad con un PDF por factura. Cada factura queda radicada con el GI y se arma la carpeta del GI. Solo con `GLOSAS_CORREO_MODO=real`. |
| **Ya las radiqué: marcarlas con un GI** | Desde el 01-12-2026. Para lo que usted ya radicó por fuera del motor: en el portal sin robot, en físico o con un correo que mandó usted. Escoja las facturas (hasta 30 por vez), escriba el GI y la fecha, suba la evidencia (el pantallazo del portal o del correo, el recibido) y confirme. Cada una queda radicada con el GI, como «Marcar radicada», y se baja la carpeta del GI con el PDF de cada factura y la evidencia. **No envía nada.** Si una no pasa los frenos (NO LISTO, ya radicada, de otra entidad o sin respuesta), no se marca ninguna y la ventana dice cuál y por qué. |

**Con la lista pegada en la Bandeja** (desde el 16-12-2026): el botón **Radicar estas
por entidad** de la franja de la lista abre esta pantalla con solo esas facturas. Arriba
sale «Solo las facturas de la lista pegada en la Bandeja», y cada entidad cuenta y trae
solo lo de esas facturas: la tabla, el paquete, el correo, el libro y «Ya las radiqué».
**Ver todas las facturas** quita la lista. Si ninguna factura de la lista tiene glosas
abiertas, la pantalla lo dice.

El canal sale de la ficha de entidades de la Suite Cartera y de la matriz de portales
del libro. Desde el 17-11-2026 la ficha se busca por el **NIT del pagador** que trae
DGH, y debajo del canal sale de qué ficha se tomó.

**«Por confirmar»** quiere decir que el motor no pudo distinguir la ficha. Pase el
cursor por la etiqueta, o abra la entidad, para leer el motivo: por ejemplo, que la
ficha de ese NIT tiene otro nombre. **Mientras diga «Por confirmar», revise el canal
antes de enviar,** y pídale a Cartera que corrija la ficha.

**Dos casos que Cartera ya confirmó** (18-11-2026) y que dejaron de salir «Por
confirmar»:
- **PROTEGER** es el nombre de hoy de la que se llamaba CAJACOPI: es la misma entidad
  y se le contesta a PROTEGER. Debajo del canal sale esa nota.
- **PPL** puede ser de FOMAG o de la Policía: **manda el NIT del pagador**. La
  pantalla muestra la ficha de ese NIT y lo dice. A una glosa de PPL no se le ofrece
  el robot del portal de FOMAG: se radica a mano por el canal de la ficha.

**«Calificadas LISTO»** es el veredicto guardado en la bandeja. No es lo mismo
que **«Respondidas sin radicar»** de «Robots en portales»: el libro de radicación solo
recibe las que ya están RESPONDIDAS.

### 4.14 Radicar respuestas en portales

**En el menú:** «Radicar respuestas a glosas» (3 · Enviar), pestaña «Robots en
portales». Antes se llamaba «Radicar en portales». **Para qué sirve:** subir las respondidas sin radicar a los portales de COOSALUD, SIMED
(Dispensario) y MUTUAL SER con su robot, y llevar el libro de lo que se subió. **Quién
la ve:** todos los roles. Lanzar un robot es de gestor, coordinación y
administración.

**Desde el 20-11-2026, el gestor trabaja aquí solo con sus facturas** (las que le
asignó el libro de recepción): ve sus respondidas sin radicar y su parte del libro,
manda al libro las suyas, y un Excel de respuestas que traiga una factura de otro
gestor no se sube (el motor dice cuál). El robot que lanza un gestor radica solo lo
de ese gestor; lo de los demás sigue en el libro, sin perderse, hasta que lo lance su
gestor o coordinación. El letrero del robot se lee en palabras; lo técnico (el PC, el
.cmd, la llave) lo ven coordinación y administración.

| Botón o campo | Qué hace |
|---|---|
| **⟳ Actualizar** | Recarga las cifras de cada portal. |
| **📮 Ver el libro completo** | El libro de radicación: lo subido, con su comprobante. |
| **▶ Radicar 1 de piloto** | Sube una sola factura, para comprobar antes del resto. |
| **Radicar más…** | Sube las demás, después del piloto. |
| **📤 COOSALUD · 📤 SIMED (Dispensario Médico)** | Escoja el Excel de respuestas y la hoja, y oprima **Subir y mandar al robot**. |
| **Incluir también las glosas de CALIDAD** | Suma las de pertinencia. |
| **Piloto: subir solo 1 factura (la más chica) y revisar** | La casilla del piloto. |
| **📊 Generar informe** | El informe de lo subido. |
| **Portales que hace una persona** | Las entidades sin robot: allí sube la respuesta una persona. |

### 4.15 Mando ejecutivo y Tablero

**En el menú:** pestañas «Mando ejecutivo» y «Tablero» de «Informes» (7 · Informes).

**Quién los ve:** el Mando, coordinación y administración. El Tablero, coordinación,
administración y consulta.

Las dos pantallas cuentan igual que «Gestión» (capítulo 3.12). Si una cifra del mes
no coincide con la de Gestión en «Este mes», es un defecto: avise.

![Figura 29. El Mando ejecutivo (datos ficticios).](guia/img/26-mando.png)

**⚡ Mando ejecutivo.** Es la foto de hoy para coordinación. Se actualiza sola cada 30
segundos mientras esté a la vista. Si no carga, lo dice arriba, en un letrero, con la
hora de lo último que sí cargó.

| Parte | Qué muestra |
|---|---|
| **Avisos** | Cuántas glosas están vencidas, cuántas son críticas y cuántas de las que faltan por contestar no tienen gestor. |
| **Este mes** | Glosado, recuperado, aceptado y efectividad: las mismas cifras de Gestión en «Este mes». |
| **Hoy** | Sin contestar (como en Gestión), críticas, vencidas y abiertas (como en Inicio y en Vencimientos) y las glosas cargadas hoy. |
| **En qué estado están las glosas abiertas** | Cuántas hay en cada estado, cuánta plata y hace cuánto llegó la más vieja. |
| **Carga por gestor** | Por persona: sin contestar, críticas, vencidas, abiertas y valor abierto. Críticas y vencidas se cuentan como en Vencimientos, que también incluye las respondidas sin radicar y las ratificadas: por eso alguien puede tener más vencidas que abiertas. |
| **Quién recuperó más** y **Entidades que más ratificaron** | Lo que las entidades decidieron este mes, por la fecha de la decisión. |
| **Sin entrar al motor** | Quiénes tienen glosas sin contestar y llevan 3 días o más sin entrar. |
| **Sin contestar desde hace 7 días o más** y **Alto valor en riesgo** | Las diez primeras de cada lista. Un clic en el renglón abre la glosa. |
| **Lo que ha costado la IA, por persona** | En dólares, del último día, de 7 o de 30 días. |

| Botón | Qué hace |
|---|---|
| **Pasar a otro** | Está en cada fila de «Carga por gestor». Pasa a otro gestor las glosas de esa persona que faltan por contestar. Pregunta a quién y pide confirmar. Pasa hasta 100 por vez, las más viejas primero, y dice cuántas quedan. Queda anotado en el registro de actividad. |
| **🖨️ Imprimir** | Saca el Mando completo en papel o en PDF, con la hora de la foto. |
| **Actualizar** | Vuelve a pedir la foto ya mismo. |

> **«Pasar a otro» mueve trabajo de una persona a otra.** Úselo solo cuando
> coordinación lo decida.

**📊 Tablero.** Las cifras del mes y de todas las glosas, con gráficas.

| Parte | Qué muestra |
|---|---|
| **Glosas contra el reloj** | Vencidas, críticas, alerta alta y preventivas, con su plata. Un clic lleva a Vencimientos. Al rol de solo consulta no le sale. |
| **Las seis tarjetas** | Glosas del mes, glosado, recuperado, efectividad, promedio por glosa y sin contestar. |
| **Las gráficas** | Glosas por entidad, por estado y por causal, y la línea de glosado, recuperado y aceptado por mes de llegada. |
| **Plata recuperada** | Recuperado, glosado, aceptado y efectividad de todas las glosas, por entidad, por código y por mes. |
| **Las glosas que llegaron en los últimos días** | Qué pasó con ellas, por entidad, por código y por causal. Se escoge 30, 90, 180 o 365 días, o 2 años. Son cuentas de lo que ya pasó: no predicen ni recomiendan. |
| **Cuánto se levanta, por entidad y código** | De lo que cada entidad ya decidió, cuánto levantó, y si va mejor o peor que antes. |
| **Uso de la IA** | Cuántas veces se usó, cuánto costó en dólares y cuánto tarda. Solo coordinación y administración. El detalle por modelo, y con qué modelo escribió cada llamada (aquí, en lo que costó una glosa y en su línea de tiempo), solo lo ve administración: coordinación ve el gasto sin el nombre del modelo (P-208, 09-12-2026). |
| **Informe ejecutivo del mes** | Escoja el mes y el año, y oprima **Abrir el informe ejecutivo**: abre la hoja de ese mes en otra ventana, lista para imprimir. |

**Dos botones que ya no están (11-11-2026).** Se apagaron después de probarlos:

- **«Auto-balancear»** (Mando). Repartía entre los gestores glosas que ya tenían
  gestor, y no se podía deshacer.
- **«Export ERP»** (Tablero). Bajaba un archivo para contabilidad con cifras que no
  coincidían con las del motor, y nadie lo había pedido.

Si los necesita, dígalo: se rehacen con las reglas que usted fije.

### 4.16 Registro de actividad

**En el menú:** Administración (plegado).

**Para qué sirve:** es el **registro de actividad** del motor: quién hizo qué y cuándo.
Hasta el 09-12-2026 el botón se llamaba «Auditoría», y se confundía con la auditoría de
cuentas médicas (P-198). **Quién la ve:** coordinación y administración.

La hora es la de Bogotá. Cada renglón dice quién fue y con qué rol, qué hizo, sobre qué
(con la factura, si es de una glosa) y un resumen. Con un clic en el renglón sale todo:
el valor de antes y el de después, el detalle completo y desde qué equipo se hizo.

| Botón o filtro | Qué hace |
|---|---|
| **Qué mostrar** | «Cambios y acciones», que es como abre; «Quién miró documentos»; «Constancias de contrato», la que el motor deja en cada análisis; «Robots»; «Entradas al motor»; o «Todo». |
| **Qué hizo** y **Sobre qué** | Listas con lo que de verdad hay anotado, y cuántos renglones tiene cada una. |
| **Quién** | Una parte del nombre o del correo. |
| **Factura** | Lo que se le hizo a esa factura, también si la glosa ya se borró. |
| **Desde** y **Hasta** | Días de Bogotá. |
| **Quitar filtros** | Vuelve a la vista de entrada. |
| **Actualizar** | Recarga. |
| **Descargar en Excel** | Baja lo mismo que está filtrado en pantalla. Si son más de 50.000 renglones lleva los más nuevos, y lo dice. |
| **Descargar datos (JSON)** | Solo administración. Glosas, contratos, cuentas (sin claves) y el registro de 90 días. **No es la copia de seguridad:** esa la saca el motor cada noche, y este archivo no se puede volver a cargar. |

- Si con un filtro no sale nada en «Cambios y acciones», la pantalla dice cuántos
  renglones hay en «Todo» y deja ir a verlos.
- Queda anotado, entre otras cosas: borrar, restaurar o purgar una glosa, con su
  factura; los cambios de las cuentas; cada descarga de este registro; y lo que el
  motor saca de la papelera a los 30 días.
- **Las entradas al motor** (desde el 09-12-2026, P-198). En «Entradas al motor» sale
  cada vez que alguien entra, con su cuenta y desde qué equipo, y cada intento que
  falla: la clave que no es, el código de la doble clave que no sirvió o un correo que
  no es de ninguna cuenta. De ese último no se guarda lo que se escribió, porque puede
  ser una clave puesta en la casilla del correo.

### 4.17 Pre-auditoría antes de facturar

**En el menú:** «En prueba», con la etiqueta «Experimental». Antes se llamaba
«Pre-auditoría concurrente» y se confundía con «Pre-auditoría». **Es experimental:** existe, pero no está conectada con el sistema del hospital.
**Para qué sirve:** ver lo que el sistema del hospital le consulta al motor antes de
expedir cada factura, y lo que el motor le contestó. **Quién la ve:**
coordinación, administración y consulta. Solo se lee: aquí no se cambia nada.

Arriba van cuatro tarjetas: el dinero salvado (facturas bloqueadas que se corrigieron y
volvieron a pasar), el riesgo sin resolver, las evaluaciones y las facturas bloqueadas.

| Botón o filtro | Qué hace |
|---|---|
| **Los resultados** | Todos, solo las bloqueadas, solo con advertencia o solo las aprobadas. |
| **Factura o parte del número** | Busca por un pedazo del número, sin importar mayúsculas. Se oprime Enter o «Buscar y actualizar». |
| **⟳ Buscar y actualizar** | Busca con lo escrito y vuelve a leer las cifras. |
| **Una fila de la tabla** | Abre los reparos de esa evaluación: qué regla los encontró y cuánto está en riesgo. Se cierra con «Cerrar», con Esc o tocando afuera. |

La marca **«a mano»** en una fila quiere decir que la revisó una persona en
«Validadores»: esas no cuentan en las cifras de arriba. La tabla trae las 300 más
recientes; si hay más, lo dice.

### 4.18 Salud Total

**En el menú:** 3 · Enviar. Hasta el 20-11-2026 estaba en «En prueba»; desde ese día
opera como las demás entidades (PN-64). En el libro de radicación sale con su nombre,
«SALUD TOTAL»: no tiene robot, así que la radica una persona (por envío: tres carpetas
y un Excel con la relación).

**Para qué sirve:** armar el archivo de respuesta a las glosas de Salud Total EPS, a
partir del TXT de la notificación. Es el archivo que se carga en el portal de la
entidad. **Quién la ve:** gestor, coordinación y administración.

1. Escoja **cómo se responde**:
   - **Extemporánea, o de fondo si está en términos**: con la fecha en que Salud Total
     recibió la factura, el motor cuenta los días hábiles hasta la glosa. Si pasan de
     20, alega extemporaneidad (RE9502). Si no, o si falta la fecha, responde de fondo:
     tarifas con RE9602 y soportes con RE9901;
   - **Ratificada**: responde a una glosa que la entidad ratificó (RE9602);
   - **Analizar con IA**: la IA escribe cada respuesta. Tarda varios minutos y gasta
     cupo de la IA: el motor pregunta antes de empezar.
2. Suba el **archivo TXT** de la notificación.
3. Ponga la **fecha en que Salud Total recibió la factura** (no se pide en
   «Ratificada»). Tiene que ser anterior a la fecha de la glosa.
4. Oprima **Vista previa** y revise las respuestas. Debajo de los botones queda dicho
   si no se alegó extemporaneidad y por qué, cuántas filas se ven y si a alguna
   respuesta se le recortó el final para caber en las 500 letras que admite la entidad.
5. Oprima **Descargar respuesta**. Con «Analizar con IA», descarga lo mismo que se vio
   en la vista previa (el motor lo guarda 30 minutos), sin volver a analizar.

### 4.19 Validador ADRES

**En el menú:** pestaña «ADRES (FURIPS)» de «Validadores» (5 · Facturas nuevas).

**Para qué sirve:** tiene dos cuadros. El primero valida las reclamaciones del ADRES
(FURIPS 1 y 2) contra la Circular 022 de 2023 y cruza cada una con sus soportes. El
segundo, desde el 09-12-2026, revisa el Excel del FUR y el del FUR de servicios antes de
subirlos al ADRES.
**Quién la ve:** gestor, coordinación y administración.

**Validar las reclamaciones (FURIPS 1 y 2)**

1. Suba los `FURIPS1*.txt` y `FURIPS2*.txt`, o el ZIP de la carpeta con los soportes
   adentro (RIPS, CUV, XML de la factura, factura y epicrisis).
2. Oprima **Validar**. La validación corre por detrás, y la pantalla va diciendo por
   dónde va: validando, armando el Excel y listo.
3. Oprima **Bajar el Excel del resultado**. Trae siete hojas: el resumen por factura,
   los hallazgos con su regla, los campos del FURIPS 1, las líneas del FURIPS 2, el
   cruce con los soportes, los soportes y la leyenda.

**Lo que conviene saber:**
- Si los FURIPS están vacíos, la pantalla lo dice: «no traen ninguna reclamación».
- Si subió un archivo que no sirve, dice cuál no se tuvo en cuenta. Si es el Excel del
  FUR o del FUR de servicios, dice que se revisa en el cuadro de abajo.
- Puede pasar a otra pantalla mientras valida. Al volver, el resultado sigue ahí.
- El motor guarda las últimas validaciones. Si se reinicia, hay que volver a subir
  los archivos, y la pantalla lo dice.

**Revisar el FUR y el FUR de servicios (Excel)**

Yesid lo pidió el 09-12-2026 porque no encontró la pantalla del prevalidador del ADRES:
«si hagalo porque no encontre esa pantalla de prevalidador».

1. Escoja el **FUR** (la plantilla de primera vez, hoja «Prevalidador»), el **FUR de
   servicios** (la plantilla de hoja «Hoja», la que arma el robot
   `tools/adres/generar_fur_servicios.py`) o los dos. Solo Excel .xlsx, de hasta 5 MB
   cada uno.
2. Oprima **Revisar**. En unos segundos dice «Sin reparos en lo que se pudo revisar»,
   «Con avisos» o «Con errores». Debajo va cada hallazgo: dónde está (la columna y las
   filas), qué pasa y cómo se arregla.

Lo que revisa:
- **La forma de los dos:** el nombre de la hoja, que los títulos sean los de la plantilla
  y estén en su orden, y que no haya renglones vacíos en medio.
- **El FUR:** que traiga el NIT y la factura. Las fechas tienen que ser fechas
  (AAAA-MM-DD) y no pueden ser del futuro, y la vigencia de la póliza no puede estar al
  revés. La hora va como HH:MM.
- **El FUR de servicios:**
  - la cantidad es mayor que cero, y cantidad por valor unitario da el total;
  - lo reclamado no pasa de lo facturado;
  - el código SOAT de consultas y procedimientos es el de la tabla oficial CUPS→SOAT
    del motor (AD-30);
  - todo es de una sola factura y un solo NIT.
- **Entre los dos:** que sean de la misma factura y del mismo NIT.
- **Con el RIPS:** si el motor alcanza el servidor de facturación electrónica (net22),
  compara lo facturado con el RIPS de la factura: que sume lo mismo y que los CUPS estén
  en él.

Lo que no revisa, y lo dice en «No se revisó»: los valores permitidos de cada campo del
FUR (por ejemplo, qué códigos admite la naturaleza del evento). El motor no tiene el
diccionario oficial del FUR; cuando lo tenga, se agregan.

**Lo que conviene saber:**
- No guarda nada: revisa lo que se sube y lo muestra.
- Si el motor no alcanza el servidor de facturación electrónica, el cruce con el RIPS
  sale en «No se revisó», con el porqué.
- Un archivo que no abre como Excel lo dice, y pide guardarlo de nuevo como «Libro de
  Excel».
- Al pasar a otra pantalla y volver, el resultado sigue ahí.

### 4.20 Soportes

**En el menú:** 6 · Consultar.

**Para qué sirve:** buscar y abrir los PDF y los archivos que se radicaron con cada
factura. El motor los lee del servidor de radicación y **no cambia nada en ese
servidor**. **Quién la ve:** todos los roles. El usuario de solo consulta no ve «Volver a
armar el índice» ni «Subir un .zip», y desde el 09-12-2026 (P-159) tampoco abre los
soportes ni los lista por factura: son la historia clínica y la epicrisis del paciente.
Los abren el gestor, coordinación y administración, y cada apertura queda en el «Registro
de actividad».

| Parte | Botones | Qué hace |
|---|---|---|
| **Índice de soportes** | **Actualizar** y **Volver a armar el índice** | Dice si el motor alcanza el servidor, cuántas facturas y archivos tiene el índice y cuándo se armó. El motor lo vuelve a armar solo cada madrugada; **un despliegue no lo vuelve a armar** (desde el 19-11-2026). |
| **Buscar soportes** | Factura, envío o entidad, y **Buscar** | Por el número de la factura (HUS487175, HUS0000487175 o 487175), por el envío (ENV-189840) o por el nombre de la entidad. Los soportes de una factura salen agrupados por envío, con el mes y la entidad, y cada archivo tiene su botón **Abrir**. |
| **Subir un .zip de soportes** | Archivo .zip, mes y entidad (opcional), y **Subir** | Para anexar soportes a mano. Se guardan **en la carpeta del motor, no en el servidor**, y aparecen al buscar de una vez. |

**Cuándo se arma el índice** (desde el 19-11-2026). Una vez al día, a las 2 de la
madrugada. De día no se vuelve a recorrer el servidor: ni por un despliegue, ni porque
alguien analice una glosa o busque soportes. Solo se recorre de día si el de la
madrugada no se hizo (el motor estaba apagado, por ejemplo) o si alguien oprime
**Volver a armar el índice**. Por eso lo que se suba al servidor durante el día aparece
al otro día, o después de oprimir ese botón.

Antes, a las 6 horas del recorrido de la madrugada, el motor lo daba por viejo: el
primer análisis o la primera búsqueda de la mañana recorría el servidor entero (más de
129.000 facturas por la red) y se quedaba esperando. Un despliegue a mitad lo hacía
empezar otra vez.

**Mientras se arma**, las cifras de la tarjeta son las del índice que se sigue usando,
y el aviso de abajo dice cuántos archivos lleva revisados el recorrido. Antes «Archivos
en el índice» mostraba esa cuenta, que empieza en cero, y parecía que el índice se
estaba haciendo desde el principio.

**Si el motor no alcanza el servidor** (desde el 18-11-2026). La tarjeta dice «El
motor no lo alcanza» y, debajo, lo que contestó Windows (por ejemplo: «El nombre de la
cuenta destino es incorrecto»). Mientras dure:

- se puede seguir buscando, con lo que el motor ya conocía;
- los archivos no se pueden abrir: **Abrir** contesta que el motor no alcanza el
  servidor;
- la ficha de cada glosa muestra los soportes que el motor ya conocía, con el aviso;
- **un análisis sale sin leer los soportes**, y lo dice en «Revisado». Conviene
  esperar, o adjuntar los PDF a mano;
- el índice no se borra. Si el servidor se cae a mitad del recorrido de la madrugada,
  el motor conserva lo que sabía de las carpetas que no pudo leer, y la tarjeta dice
  cuántas fueron;
- **la IA de pago no se lanza**, salvo que se adjunten los PDF del caso: es para que
  lea el soporte, y así no se gasta sin que lo vea (3.5);
- en «Radicación y plazos», **Revisar soportes** dice «NO SE PUDO REVISAR» y no que
  falte algo; **Preparar paquete** y **Armar paquete** no arman, y **Actualizar el
  informe** no reemplaza el informe (3.3 y 3.4).

No es un daño de la página: es la conexión entre el PC del motor y el servidor. Se
avisa a sistemas, con lo que contestó Windows.

**Lo que dice el motor al subir un .zip:**

- cuántos archivos guardó y de qué facturas;
- a cuáles les puso el número de la factura en el nombre, porque solo venía en la
  carpeta (`FACTURA_HUS487233/FEV.pdf` queda como `FEV_HUS487233.pdf`);
- cuáles no guardó y por qué. Por ejemplo: «ni el archivo ni su carpeta dicen de qué
  factura es», o «ese tipo de archivo no se guarda».

### 4.21 Importación masiva

**En el menú:** pestaña «Importación masiva» de «Subir Excel» (1 · Recibir).

**Para qué sirve:** cargar muchas glosas de una vez, desde un Excel o un CSV, para que
el motor procese cada una. **Quién la ve:** todos los roles.

> Funciona, pero **no hay constancia de uso con un lote real grande**. Empiece con
> pocas filas.

![Figura 30. Importación masiva.](guia/img/29-importacion-masiva.png)

| Botón o campo | Qué hace |
|---|---|
| **📋 Plantilla** | Baja la plantilla con las columnas correctas. |
| **📜 Historial** | Los lotes anteriores. |
| **Subir archivo Excel o CSV** | El motor detecta solo las columnas: entidad, factura, valor, código, concepto, CUPS, servicio y motivo. |
| **Entidad pagadora** | Detectarla automáticamente, o escogerla. |
| **Fecha de radicación** y **fecha de recepción** | Las del lote. **La de recepción no es obligatoria** (PN-60): si se deja vacía, cada fila la toma del libro de recepción por su factura, y la vista previa dice para cuántas la encontró. La fila que no la encuentra se guarda sin fecha y sin plazo. |
| **Asignar a (gestor)** | Un gestor, o «sin asignar»: el lote queda en el buzón colectivo. |
| **📋 Alternativa: pegar filas manualmente** | Pegar las filas del Excel. |
| **👁 Previsualizar lote** | Muestra qué va a cargar, antes de cargar, y el costo estimado de la IA. Si pasa del tope ($20 de dólar), el botón **Confirmar y procesar** sale en rojo y, antes de empezar, pregunta si acepta ese costo (desde el 19-11-2026). |
| **🗑 Limpiar** | Empieza de nuevo. |

### 4.22 Papelera

**En el menú:** Administración (plegado).

**Para qué sirve:** las glosas que se eliminaron. De cada una dice la entidad, la
factura, el código, el estado que tenía, el valor, **quién la eliminó y a qué hora**
(hora de Bogotá), **por qué** y cuántos días le quedan. **Quién la ve:** gestor,
coordinación y administración. El usuario de consulta no la tiene en el menú.

| Botón o campo | Qué hace |
|---|---|
| **Buscar** | Por una parte de la factura, de la entidad, del código, de la razón o de quien la eliminó. No importan las tildes ni las mayúsculas. Al lado dice cuántas hay. |
| **Restaurar** | Devuelve la glosa a la bandeja. La pregunta dice cuál es: factura, entidad y valor. Solo coordinación y administración. |
| **Borrar para siempre** (antes «Purgar») | La saca de la papelera: ya no se puede restaurar. Queda anotado en «Registro de actividad». **Solo administración** (desde el 09-12-2026, P-201); coordinación restaura, pero no la ve. |
| **Actualizar** | Recarga la lista. |

- El gestor ve la papelera **solo para leer**.
- **Qué vuelve al restaurar** (desde el 12-11-2026): la glosa y lo que colgaba de ella,
  que son sus conceptos, las versiones del escrito, los comentarios y su conciliación.
  Vuelve con su mismo número, si nadie lo tomó. Las glosas borradas antes de esa fecha
  vuelven sin eso: de ellas no se guardó.
- **Si la factura ya tiene otra glosa en la bandeja**, con el mismo código y de la
  misma entidad (pasa cuando la factura se volvió a cargar), el renglón dice «Ya hay
  otra en la bandeja» y al restaurar el motor avisa que quedarían dos. Se restaura
  solo si se confirma, y queda anotado.
- **A los 30 días** el motor la saca de la papelera para siempre, cada noche. Queda
  anotado en «Registro de actividad», con la factura y con quién la había borrado.
- Borrar una glosa también queda anotado en «Registro de actividad». Si el motor no puede guardar
  la copia en la papelera, no la borra.

**Cómo se elimina una glosa** (coordinación y administración): desde la ficha de la
bandeja, en «Más acciones → Eliminar (a la papelera)», o desde «Mis glosas», en el
menú «⋯ → Eliminar». En los dos sitios la pregunta es la misma:

- dice cuál glosa es: la factura, la entidad, el código y el valor;
- **avisa** si la respuesta ya se radicó ante la entidad, si la entidad ya decidió, si
  está en conciliación o si tiene nota crédito. Avisa, no impide: se puede eliminar;
- **pide la razón, y es obligatoria** (al menos 3 letras). Queda en la papelera y en
  «Registro de actividad».

### 4.23 Sugerencias

**En el menú:** Administración (plegado).

**Para qué sirve:** atender lo que el equipo reporta sobre el motor, y que quien
reporta sepa qué pasó con su reporte. Son dos partes.

**1. Reportar: el bombillo.** Lo tiene cualquiera que entre al motor, en la barra de
arriba. Abre la ventana «Reportar un fallo o sugerir una mejora»:

| Parte | Cómo se usa |
|---|---|
| **Qué es** | Fallo, mejora, idea u otro. |
| **Título** y **Qué pasó** | El título lleva al menos 4 letras y la descripción al menos 10, y máximo 5.000. Los espacios de los bordes no cuentan. |
| **Enviar** | Guarda el reporte con su nombre, la pantalla en la que está y, si tenía una glosa abierta, cuál. |
| **Mis reportes** | Sus reportes, del más nuevo al más viejo, con el estado de cada uno y lo que le contestaron: cuándo, quién y la nota. |

**2. Atender: la pantalla «Sugerencias».** **Quién la ve:** administración, en el menú.
Es el Buzón (4.2) con lo que reportó el equipo: las mismas reglas, sin los avisos de los
bots. Coordinación ve lo mismo en el Buzón, con el filtro «Solo del equipo».

| Botón o filtro | Qué hace |
|---|---|
| **Las cinco tarjetas** | Por atender, en revisión, resueltos, descartados y reportes en total. Cuentan solo lo que reportó la gente. |
| **Estado** | Abiertas y en revisión, todas, resueltas, verificadas o descartadas. |
| **Ver todo el buzón** | Abre el Buzón completo. |
| **En revisión** | Marca que alguien lo está mirando. |
| **Resuelta…** y **Descartar…** | Piden la nota: qué se hizo o por qué no se va a hacer. **Es obligatoria**, y es lo que lee quien reportó en «Mis reportes». «Cancelar» no cambia nada. |
| **Verificada…** | En un reporte resuelto: cómo se comprobó que quedó bien. |
| **Volver a abrir** | Deja abierto otra vez un reporte cerrado. El seguimiento no se borra. |
| **Abrir la glosa que tenía abierta** | Lleva a la glosa desde la que se reportó. |

Cada tarjeta dice quién reportó, a qué hora de Bogotá y desde qué pantalla.

### 4.24 Diagnóstico

**En el menú:** Administración (plegado).

**Para qué sirve:** ver cómo está cada pieza del motor, en vivo. Sirve para saber por
qué algo no carga. **Quién la ve:** administración.

Arriba dice el estado general («Todo está bien», «Funciona, pero hay avisos» o «Hay
algo caído o sin configurar») y cuántas piezas hay en cada estado. Debajo trae una
tarjeta por pieza, en verde, amarillo o rojo:
- el motor que está atendiendo y la versión;
- el archivo de configuración y la base de datos;
- el índice de soportes y la carpeta de los soportes;
- cada IA: Anthropic (Claude), Groq y Gemini;
- las importaciones por lotes y las cláusulas de los contratos.

| Botón | Qué hace |
|---|---|
| **Actualizar** | Vuelve a revisar todo. |
| **Reindexar soportes** | Vuelve a armar el índice de los soportes. **Pregunta antes**: puede tardar varios minutos, y mientras tanto se sigue buscando con el índice de antes. El avance sale en la tarjeta «Índice de soportes», con «Actualizar». |
| **Gasto de la IA** | Lo que gastó la IA en los últimos 30 días, en dólares: el total, por modelo y las 10 llamadas más caras, con quién las hizo. |
| **Estado de IAs** | Las tres IA del motor: para qué sirve cada una, si tiene clave, con qué modelo trabaja y en qué orden se intentan. La clave nunca se muestra. **Probar las tres ahora** le hace una pregunta mínima a cada una para ver si contesta. |
| **⏱️ ¿Qué está lento?** | Cuánto tarda el motor en contestar cada cosa que se le pide. **Poner en cero** sirve para medir un rato concreto. No cuenta el viaje por internet. |
| **📊 ¿Qué pantallas se usan?** | Cuántas veces abrió cada rol cada pantalla, sin el nombre de nadie. |
| **📧 Probar correo** | Manda un correo de prueba al buzón de quien lo oprime. |
| **📬 Correos enviados** | Los últimos envíos: cuántos aceptó el servidor de correo y cuáles fallaron, con la fecha. No dice si llegaron al buzón. |
| **Ver detalles técnicos** | El detalle de cada tarjeta. |

Al final de la pantalla hay dos tarjetas que antes estaban en «Configuración»:

| Tarjeta | Qué hace |
|---|---|
| **Por qué la confianza no sube** | Explica, con los números de la base, por qué el motor califica con poca confianza. Solo lee. |
| **Cuánto hay guardado** | **Ver los conteos**: cuántas cuentas, glosas, conciliaciones y renglones del registro de actividad hay. Solo lee. |

Había una tercera, **Llave para el programa de soportes**, que generaba una llave de
hasta 730 días que entraba al motor sin clave. Se quitó el 09-12-2026 por decisión de
Yesid (P-199): «quite el escritorio remoto y la llave de larga duración». Una llave que
se haya generado antes ya no entra. Ese mismo día se fue el botón **🖥️ Conectar** de la
lista de cuentas y **Configurar RustDesk** de la búsqueda rápida (el escritorio remoto).

---

### 4.25 «Qué hacer» en Radicar respuestas a glosas

**En el menú:** «Radicar respuestas a glosas» (3 · Enviar): es la primera pestaña.
**Para qué sirve:** decirle a cada quien qué tiene pendiente para que sus respuestas
queden radicadas, en el orden en que conviene hacerlo, y cómo está el robot. **Quién
la ve:** gestor, coordinación y administración. El gestor ve solo las facturas que le
asignó el libro de recepción; coordinación y administración, todas. Consulta no la
tiene, porque no radica.

**Arriba, las cifras:** por mirar en el portal, las que no se pudieron radicar, las que
son para radicar a mano, las listas para enviar, las que están en la cola del robot y
las radicadas.

**El servicio de radicación automática**, en palabras: «Disponible», «Trabajando», «Con
tareas en turno» o «Sin conexión», y debajo cada robot (COOSALUD, Dispensario y MUTUAL
SER) con su estado, cuántas suyas tiene en la cola y cuándo corrió por última vez.
Cuando no hay un PC escuchando dice: «El servicio de radicación automática no está
disponible en este momento. Las respuestas que envíe a la cola permanecerán
pendientes hasta que el servicio se encuentre disponible. No es necesario volver a
cargar sus archivos.» Coordinación y administración tienen además, plegado,
«Detalles técnicos (para soporte)»: el PC, la versión del agente y cómo encenderlo.

**Lo que tiene que hacer**, en este orden (solo sale lo que tiene algo):

| Tarea | Qué hacer |
|---|---|
| **Mire el portal** | El robot pulsó «radicar» y no alcanzó a leer el comprobante. Entre al portal y diga **Sí quedó** (con el número de radicado) o **No quedó** (vuelve a la cola). Mientras no lo diga, nadie la vuelve a enviar: así no se radica dos veces. |
| **No se pudieron radicar** | No se alcanzó a enviar nada. Lea «Qué pasó», corrija y oprima **Volver a enviar**: usa la misma fila del libro, no la duplica. |
| **Para radicar a mano** | Entidades sin robot (o con captcha), como FOMAG o Salud Total. Radíquela por su canal y oprima **Ya la radiqué** con el número de radicado. |
| **Respuestas listas para enviar a radicación** | Marque las que quiere enviar y oprima **Enviar a radicación**. Las que no pasan los escudos vuelven con el motivo y un enlace a la glosa. |
| **En la cola, esperando al robot** | **Radicar 1 de piloto**; después de revisarla en el portal, marque la casilla y **Radicar las demás**. «Ver cuáles están en la cola» las lista. |
| **¿Sus respuestas están en un Excel?** | Lleva a «Robots en portales», donde se sube el Excel de COOSALUD o del Dispensario. |

**Abajo, lo ya radicado:** cada respuesta con su número de radicado y la fecha, y los
Excel de respuestas que subió.

La pantalla se pone al día sola cada 10 segundos mientras el robot trabaja, y cada
minuto cuando no.

### 4.26 DAN, el robotcito

Se llamó Glosín hasta que Yesid, el mismo 20-11-2026, pidió: «quiero que glosin se llame
DAN» (PN-72).

**Dónde está:** en «Analizar glosa», sentado sobre la caja donde se pega la glosa (con
una glosa abierta, al lado de la caja, porque encima no cabe); en
las demás pantallas, su carita va en la barra de arriba, al lado del bombillo. **Quién lo
ve:** todos, desde el 20-11-2026 (PN-68). Desde el 28-11-2026 es azul noche, con casco
blanco, visor negro y los ojos ámbar (PN-88; Yesid: «Seguimos con dan noche azul hojos
ámbar»). En Navidad lleva su gorro.

**Tóquelo** (o llegue a él con Tab y oprima Enter): le salen corazones y le cuenta lo de
hoy:
- lo suyo vencido y lo que vence pronto, con un botón que lleva a esas glosas;
- un consejo útil (por ejemplo, las teclas J y K de la Bandeja);
- lo recuperado en la semana y su racha de días respondiendo.

**Otra cosa** pasa al siguiente mensaje y **Escape** cierra el globo.

**Lo que hace solo:**

| Qué pasa | Qué hace DAN |
|---|---|
| Entra al motor | Saluda con la mano. |
| El motor está trabajando: analiza una glosa (empiece como empiece: la flecha, la guía, Ctrl+Enter o «Analizar todos»), regenera el escrito o le pregunta a los soportes | Piensa (tres puntitos) mientras dura la espera. |
| Sale el escrito | Se alegra: «¡Listo! Ya está el escrito. Revíselo antes de radicar». |
| El análisis falla | Se preocupa (una gotita) y dice que abajo está qué pasó. |
| Marca una glosa radicada en la Bandeja | Celebra con corazones. |
| Pasan 5 minutos sin usar el motor | Se duerme; despierta con cualquier movimiento. |

**Esconder a DAN** (en su globo) lo quita de las dos páginas. Para traerlo de vuelta:
«Mi cuenta» → casilla **🤖 DAN, el robotcito**. Queda guardado en ese navegador: quien
lo escondió cuando se llamaba Glosín lo sigue teniendo escondido. Si el equipo tiene
activado «reducir el movimiento», DAN se queda quieto.

## 5. Las pantallas que se abren desde otras

No están en el menú: se abren con un botón o un enlace de otra pantalla, por ejemplo
desde «Expediente». Todas se abren dentro de la misma página.

| Pantalla | Para qué sirve | Botones |
|---|---|---|
| **Centro de Inteligencia** | El barrido de toda la operación: qué hacer hoy, por cuánta plata y en qué pantalla. | **Actualizar** |
| **Plata recuperada** | La plata glosada y en qué terminó, mes a mes y entidad por entidad: glosado, respondido a tiempo, levantado, ratificado y perdido por vencimiento. | El período (3, 6, 12 o 24 meses) y **Actualizar** |
| **Alertas** | Las glosas que vencen en los próximos 10 días. | — |
| **Plantillas Gold** | La biblioteca de los argumentos que ganaron. | Filtrar por entidad o por código, **Ver completo**, **Copiar**, **Eliminar** y **Actualizar** |
| **Resumen del mes** | El resumen del mes, en el grupo Mando, Tablero y Glosas ADRES. | **Actualizar** |
| **Gobierno de IA** | Cómo se usa la IA en el motor. El desglose por modelo solo lo ve administración (P-208). | **🔌 Probar proveedores de IA** y **Actualizar** |

---

## 6. Preguntas frecuentes y mensajes del motor

| Lo que pasa | Qué hacer |
|---|---|
| **Es la primera vez que entro** | La página le pide cambiar la clave. Escoja una propia. |
| **No me deja entrar y lo intenté varias veces** | El motor frena más de 5 intentos por minuto. Espere un minuto y vuelva a intentar. |
| **Olvidé la clave** | Pídale a administración que se la cambie, en Configuración → Usuarios registrados → **Pass**. |
| **La sesión se cerró sola** | La sesión dura 8 horas. Entre de nuevo. |
| **«El motor se está actualizando. La página se recarga sola en … segundos»** | Llegó una versión nueva. Espere: la página se recarga sola. |
| **«La página no terminó de cargar. Oprima F5 en un momento.»** | Espere un momento y oprima F5. |
| **«El motor no alcanza el servidor de soportes…»** o **«El motor no pudo abrir una carpeta o un archivo del servidor del hospital…»** | El PC del motor perdió la entrada al servidor de archivos. No es algo que usted haya hecho mal. Avise a sistemas con lo que dice el aviso después de «Windows contestó». Mientras tanto, lea 4.20. |
| **«No llegó el resultado del re-análisis de la glosa #…»** | Se cortó la comunicación con el motor, o falló por dentro. El motor pudo terminar: abra la glosa en «Mis glosas» y mire la fecha del escrito antes de volver a intentar. Con la IA de pago, ese análisis pudo cobrarse. |
| **«La glosa #… ya se está re-analizando desde hace … s»** | Hay otro re-análisis de esa glosa corriendo. Espere a que termine y ábrala de nuevo: el escrito nuevo queda guardado en la glosa. |
| **«Su rol (…) no tiene permiso para esto.»** | Esa acción es de otro rol. Pídasela a coordinación. |
| **«La redacción automática no está configurada en este equipo. Avise a administración.»** | El motor no tiene proveedor de IA en ese equipo. Avise a administración. |
| **No me salen glosas en «Mis glosas»** | El nombre de su usuario debe coincidir con la columna GESTOR del Excel de recepción. Lo revisa administración. |
| **El escrito salió NO LISTO** | Lea los motivos y oprima «Por qué este veredicto». Corrija el dato que falta, o reescríbalo. |
| **¿El robot sí envió?** | Solo si la factura quedó **Enviada**, con la foto del aviso. Si dice «Pendiente de comprobación», mírela en el portal. |
| **Marqué radicada una factura por error** | En «Radicar facturas nuevas», paso 3, use **Quitar la marca**. |
| **Eliminé una glosa por error** | Coordinación la restaura desde la **Papelera**. |
| **Quiero quitar el tema de temporada** | **Quitar tema**, en el aviso de arriba, lo apaga en esta temporada y en este navegador. En **Configuración → Tema festivo → Desactivar tema** se apagan todos. |
| **No veo una pantalla que ve un compañero** | Depende del rol (capítulo 1.2). |

---

## 7. Palabras que conviene conocer

| Palabra | Qué significa |
|---|---|
| **Glosa** | La objeción de una entidad a un valor de la factura. |
| **Devolución** | La entidad devuelve la factura entera, sin pagarla. |
| **Ratificación** | La entidad sostiene la glosa después de la respuesta del hospital. |
| **Levantar una glosa** | La entidad acepta la respuesta y paga. |
| **Conciliación** | La mesa entre el hospital y la entidad para acordar lo que sigue en disputa. Termina en un acta. |
| **Radicar** | Entregar formalmente la factura o la respuesta a la entidad. |
| **Veredicto** | Lo que el motor dice del escrito: LISTO, LISTO con datos por completar, NO LISTO o Sin calificar. |
| **Texto fijo** | La respuesta de siempre para las glosas ratificadas o extemporáneas, sin IA. |
| **Bandeja** | La lista de glosas con su ficha. |
| **Buzón** | Los problemas encontrados, uno por causa, con quién los arregla. |
| **Proceso** | Cada libro subido en «Subir Excel», con su historial. |
| **Revisión previa** | El robot lee el portal sin escribir nada. |
| **Piloto** | Una sola factura de prueba antes del resto. |
| **Agente del PC** | El programa del PC de Cartera que corre los robots que pide la página. |
| **DGH** | Dinámica Gerencial, el ERP del hospital. |
| **OBJECIONES y CRUCE** | El archivo que se carga en DGH y su respaldo con la hoja REVISAR. |
| **Y:, Z: y net22** | El servidor de lo radicado, el archivo de glosas enviadas y la facturación electrónica con los RIPS. |
| **RIPS y FURIPS** | Los registros de los servicios prestados; los FURIPS son los del ADRES. |
| **CUPS y SOAT** | La clasificación de procedimientos y el manual tarifario SOAT. |
| **Res. 2284 de 2023** | La norma de los códigos de glosa y de los plazos. |

---

*Guía preparada el 09-11-2026 sobre el código del motor. Las imágenes son de una copia
de prueba con datos ficticios. Si algo de la guía no coincide con lo que ve en su
pantalla, avise a coordinación para corregirla.*
