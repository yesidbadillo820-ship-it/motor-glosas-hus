### Prueba y arreglos de «Diagnóstico» (13-11)

**Lo que pidió Yesid el 13-11-2026 (9:10 a. m.):** «arregla todo lo de sugerencias y
todo lo que salga en los botones que hacen falta». «Diagnóstico» es el primero de los
tres que faltaban. Aquí va la prueba y, de una vez, lo que se arregló.

**Qué es.** La pantalla técnica del motor, solo para administración. Dice cómo está
cada pieza (el motor, la base, el índice de soportes, las tres IA) y tiene ocho
botones: Actualizar, Reindexar soportes, el gasto de la IA, Estado de IAs, ¿Qué está
lento?, ¿Qué pantallas se usan?, Probar correo y Correos enviados. Abajo trae tres
tarjetas que llegaron de «Configuración» el 12-11.

**Cómo se probó, y su límite.**
- En la copia de prueba, con datos **ficticios**. Como administración, coordinación,
  gestor y consulta, por las rutas del motor y en el navegador a 1366, en claro y en
  oscuro.
- **La copia no tiene claves de IA ni correo.** Por eso no se llamó a ninguna IA ni
  salió ningún correo. Lo que dicen las tarjetas cuando una IA contesta, rechaza la
  clave o no tiene crédito se probó con respuestas armadas a propósito.
- **Lo que no se pudo ver aquí:** la pantalla del PC, con sus claves de verdad y su
  índice de más de un millón de archivos.

**Nota (la pone Claude): 6 de 10, como estaba.**

| Parte | Nota | Por qué |
|---|---|---|
| Lo que revisa | 7 | Abre en menos de un segundo, solo la ve administración, y es honesta con lo que mide. |
| Cómo lo dice | 5 | En oscuro no se leía, estaba en clave y de «vos», y un botón arrancaba un trabajo largo sin avisar. |

**Lo que sí estaba bien, para que conste.**
- Solo administración la ve en el menú, y las rutas le dicen que no a los demás.
- «Probar correo» manda solo al buzón de quien lo oprime.
- «Correos enviados» dice claro que muestra si el servidor aceptó el mensaje, no si
  llegó.
- No se desliza de lado y la página no dio errores.

**Lo que no cuadraba, y cómo quedó.**

| # | Cómo estaba | Cómo quedó |
|---|---|---|
| 1 | **En modo oscuro casi no se leía:** tarjetas blancas o pasteles con la letra clara. | Se lee. La causa era de toda la página de siempre (las tarjetas no tenían color para el oscuro): se arregló ahí, y de paso quedaron bien «Configuración», «Salud Total», «Contratos y tarifas» e «Importación masiva». |
| 2 | **«Reindexar soportes» arrancaba sin preguntar** y contestaba «Reindex OK · 6 facturas», con las cifras de antes, cuando apenas había arrancado. | Pregunta antes y dice que puede tardar varios minutos. Avisa si ya se estaba armando, y dice dónde se ve el avance. Es el mismo botón de «Soportes». |
| 3 | **El gasto de la IA le contestaba también a coordinación**, con los modelos y el correo de quien gastó. La pantalla es de administración. | Solo administración. Muestra el nombre, no el correo. |
| 4 | «Estado de IAs» mostraba **«API key: undefined…»**. Sin claves decía «Cadena de fallback actual:» y nada. | Dice «Clave: configurada» o «no configurada», sin mostrar nada de ella. Sin claves dice que el motor no puede redactar con IA. |
| 5 | **En clave, de «vos» y sin tildes:** «Health en vivo», «Estado global: ERROR», «Billing forense IA», «calls», «Top 10», «User», «Ping», «fallback», «build hace 0.8h», «esperá 60s», «Agrega clave», «cerrá la ventana», «juridico». | En claro y de «usted»: «Hay algo caído o sin configurar · 7 bien · 2 con aviso · 2 en rojo», «Gasto de la IA», «llamadas», «Principal» y «Respaldo», «La última revisión del servidor fue hace 2,5 horas». |
| 6 | Con **Gemini sin crédito** (así estaba el PC el 09-11) la tarjeta decía «Ping HTTP 402» y el texto crudo del proveedor. | «Gemini no tiene crédito (HTTP 402). Solo sirve para leer los PDF escaneados cuando Claude no puede…». |
| 7 | Las horas del gasto de la IA salían **5 horas corridas**. Los correos que fallaron no decían cuándo. | Salen con la hora de Bogotá, y cada correo fallido dice su fecha. |
| 8 | Con la dirección directa le decía a todos **«Pídale a coordinación el permiso»**, también a coordinación. | «Es solo de administración.» (o «Es de coordinación y administración», según la pantalla). Vale para todas las pantallas. |
| 9 | Menores: el gasto en «$8.1123» sin decir dólares; «2329.8K»; la columna «Pantalla» traía rutas; «inteligencia» con su nombre interno; «smtp_host = …». | «US$ 8,11 (dólares)», «2.329.788», «Qué se le pidió al motor», «Inteligencia», «Servidor de correo: …». |

**Lo que NO se tocó, porque lo decide Yesid (P-208 del registro).**
- **La tarjeta «Motor» muestra los primeros 10 caracteres de la clave de Groq**, y en
  «Ver detalles técnicos» los de las tres. Además, cuando una clave está mala, el
  aviso que ve **cualquier gestor** al analizar dice «la que usó: gsk_…» con esos 10
  caracteres.
- Se puso así a propósito el 04-08-2026, para poder comparar la clave en uso con la
  del archivo. Pero el 09-09-2026 se decidió lo contrario para el registro del motor:
  «una credencial no se publica "un poquito"».
- Diez caracteres no dejan usar la clave. Aun así, las dos decisiones se contradicen.
- *Lo propone Claude:* mostrar una huella (un código corto que no sale de la clave) en
  vez del pedazo. Sirve igual para ver si dos claves son distintas. No se hizo.

**Lo que se vio y no se tocó.**
- Las otras rutas del gasto de la IA (las de «Informes») también le contestan a
  coordinación, con los nombres de los modelos. Las usa una pantalla que coordinación
  sí ve: es otra decisión, y va en la misma P-208.
- «¿Qué pantallas se usan?» también le contesta a coordinación. Son cuentas por rol,
  sin nombres.
- «¿Qué está lento?» cuenta también los archivos de la página (hojas de estilo,
  dibujos), que hacen bulto en la lista.
- Las tres tarjetas de abajo siguen claras en modo oscuro. Se leen bien.

**Cómo se comprobó.**
- **62 pruebas nuevas:** 31 del motor y 31 de la pantalla. Contra el código de antes
  fallan 57: prueban los defectos. Las otras 5 vigilan lo que ya estaba bien. Se
  ajustaron 3 pruebas viejas que esperaban «build hace 1.0h», «Cerrá el sobrante» y
  «NO lo cierres».
- **En vivo**, en la copia, antes y después:
  - el resumen dice «Hay algo caído o sin configurar · 7 bien · 2 con aviso · 2 en
    rojo» (la copia no tiene claves, así que es cierto);
  - «Reindexar soportes» pregunta primero y contesta «Armando el índice»;
  - a coordinación, el gasto de la IA le contesta que no (antes le contestaba);
  - una llamada de las 12:00 UTC sale «07:00 a. m.», con el nombre de quien la hizo;
  - en oscuro, un medidor de contraste no encontró nada ilegible en «Diagnóstico»,
    «Contratos y tarifas» ni «Importación masiva»;
  - a coordinación, gestor y consulta, con la dirección: «Es solo de administración».
- **La batería completa** se corre al cerrar la tanda. El resultado va en la nota de
  cierre.

#### PENDIENTE

- **Lo que decide Yesid (P-208):** si la tarjeta «Motor» y el aviso de clave mala
  dejan de mostrar el pedazo de la clave, y si las cuentas del gasto de la IA de
  «Informes» siguen mostrándole los modelos a coordinación.
- **Abrir «Diagnóstico» en el PC** cuando esto esté desplegado y mirar que las
  tarjetas se entiendan con las claves de verdad. Si alguna dice algo raro, una foto.

#### LO QUE SIGUE

- La prueba y los arreglos de los dos de «En prueba»: «Pre-auditoría antes de
  facturar» y «Salud Total».
- Después, «Analizar glosa» a fondo.

#### CHANGELOG

- `static/index.html`:
  - `body.dark` define `--grad-card` (la causa de las tarjetas blancas en oscuro);
    reglas para `#p-contratos .card-doc` y `#im-drop-zone` en oscuro;
  - `cargarDiagnostico()`: resumen en claro con la cuenta por estado, nombres de las
    tarjetas, fondos con transparencia, errores explicados;
  - `diagReindexarSoportes()` usa `reindexarSoportes(true)`: la misma pregunta y los
    mismos avisos de «Soportes»;
  - `cargarIAStatus()` e `iaHealthCheck()` en claro, sin `api_key_prefix`;
  - `gastoDeIaHtml()` y `_usd()` (antes todo dentro de `cargarBillingForense`), con
    lo que escribe la gente como texto;
  - correos: fondo por variables, fecha de cada fallido, la configuración con su
    nombre;
  - `renderLentitud()` y `renderUsoPantallas()`: títulos, coma decimal y
    `_nombreDePantallaSuelta()`.
- `static/v2/v2-embebidas.js`: `sinPermiso()` dice de quién es la pantalla.
- `app/api/routers/sistema.py`: `GET /sistema/metricas-ia/billing-forense` pide
  administración; trae `quien` (el nombre) y la fecha con zona; el consejo, de usted.
- `app/api/routers/diagnostico.py`: los mensajes de las tarjetas (base, índice, Groq,
  Gemini con el caso 402, Anthropic, lotes, cláusulas, carpeta).
- `app/api/routers/ia_status.py`: los textos de cada IA con tildes y en claro; «no
  tiene clave configurada».
- `app/services/motor_proceso.py`: los avisos de la tarjeta «Motor», de usted.
- `app/api/routers/admin.py`: `cuando` de los correos, con zona.
- Pruebas: `tests/test_api/test_diagnostico_despues_de_la_prueba.py` (31) y
  `tests/test_frontend/test_diagnostico_los_arreglos_en_la_pantalla.py` (31);
  ajustadas `test_motor_duplicado.py` y `test_el_indexador_no_pide_que_lo_reinicien.py`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: 4.24 entera y una fila en «Qué cambió».
