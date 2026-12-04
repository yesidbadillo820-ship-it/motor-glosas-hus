### El bloque C del lote de POSITIVA, y por qué la IA escribe dos veces (04-12)

**04-12-2026.** Yesid desplegó el #1414 y corrió en el PC
`.\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --desde 2026-12-01 --hasta 2026-12-01`. Por primera
vez salieron los números del lote de POSITIVA del 01-12, sacados de las grabaciones del
motor. El registro de ese día ya no estaba.

**1. Lo que mostró el PC** (los 239 análisis grabados el 01-12):

| Qué | Cuánto |
|---|---|
| De quién | 149 del Dispensario, 85 de POSITIVA y 5 de otras |
| Escribir cada escrito | 18,1 s en promedio; el más largo, 1 min 50 s |
| Llamadas a la IA | 2,1 por análisis: 499 en total |
| El reintento por defectos | En 203 de los 239 análisis (85 %); 246 llamadas de 7,3 s |
| El refinamiento | En 17 análisis (7 %) |
| Quién contestó | Groq, en las 499; 19 con el modelo de respaldo |
| Glosas de tarifas (TA) | 199 de las 239 |
| El lote de POSITIVA | 85 análisis en 2 h 12 min: 1 min 34 s cada uno |
| De ese minuto y medio | Escribir, 19,3 s. Lo demás, 1 min 15 s: el 80 % |

**2. Lo que dicen esos números.**

- **Comprobado:**
  - el 80 % del lote de POSITIVA no fue la IA escribiendo. Fue lo de antes y lo de
    después: buscar y leer los soportes, el mapa de folios y guardar;
  - la IA escribió dos veces en el 85 % de los análisis, porque el primer escrito no pasó
    las reglas del propio motor. De los 72 minutos de escritura del día, 30 fueron
    reintentos;
  - la IA no falló ni una vez, y contesta rápido: 8,8 s la llamada principal.
- **Lo que no se sabe todavía:** de qué está hecho ese 80 %. El bloque C de ese día no
  lo separa.
- **Lo que entiende Claude, sin comprobar:** buena parte era leer los soportes. El 01-12
  el motor leía enteros todos los soportes de la factura en cada glosa; eso se arregló en
  el #1412, que Yesid desplegó el 04-12. Lo otro es el mapa de folios, que solo se pide
  en las glosas que no son de tarifas ni de cobertura (decisión de Yesid del 29-10).

**3. Lo que se le agregó al comando,** para saberlo con lo que ya está grabado y sin
esperar otro lote:

- **Por qué se le pidió a la IA escribir otra vez.** El pedido de reintento quedó
  grabado, y trae la lista de lo que el motor mandó corregir. El comando dice el nombre
  de la regla del motor de cada cosa y en cuántos análisis salió; y aparte, en cuántos el
  reintento se pidió por una sola regla. El mensaje no se imprime, porque puede traer
  datos de la glosa: se reconoce por las palabras fijas con que empieza, y esas palabras
  las saca del código del motor de la misma carpeta.
- **En cada lote, lo que no fue escribir, por tipo de glosa y con el mapa de folios.** Si
  las glosas con mapa tardan mucho más en empezar a escribirse que las de tarifas, lo que
  pesa es el mapa. Si todas tardan parecido, pesan los soportes y guardar.
- **Los tramos seguidos:** diez o más análisis de varias facturas, uno tras otro. Ese día
  hubo 149 del Dispensario, de facturas pequeñas: sirven para comparar con POSITIVA.

**Cómo se probó:**

- 29 pruebas nuevas. Las frases salen del validador de verdad del motor: si alguien les
  cambia las palabras, el comando las sigue, y si deja de reconocerlas, la prueba falla.
- Se deshizo cada regla nueva, de 24 maneras, y las pruebas lo notaron las 24.
- La batería completa, al cierre.
- **Sin comprobar:** con las grabaciones del PC.

#### PENDIENTE
- **En el PC, después de fusionar** (PowerShell normal, sin administrador):
  - `cd C:\motor-glosas\repo`
  - `.\tools\autodeploy_motor_local.cmd YA`
  - `.\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --desde 2026-12-01 --hasta 2026-12-01`
  - pegar en el chat el bloque C. Lo nuevo: «Por qué se le pidió escribir otra vez», «lo
    demás, por tipo de glosa» y «Los tramos seguidos».
- **Con la próxima factura de varias glosas:** «⚡ Analizar todos» y el mismo comando sin
  fechas. El bloque A trae cada parte por separado, ya con el arreglo de los soportes.
- **Lo decide Yesid (P-309), con esos números:** varios análisis a la vez, el mapa de
  folios una sola vez por factura, y las glosas de tarifa sin IA.

#### LO QUE SIGUE
- Con la regla que más hace reescribir, corregir lo que se le pide a la IA para que el
  primer escrito ya la cumpla. Es un dato en el pedido, no una regla más sobre el escrito.
  Si sale, ahorra una llamada en la mayoría de los análisis.

#### CHANGELOG
- `tools/medir_tiempos_de_analizar.py`: `reglas_del_motor`, `regla_de`,
  `lo_que_se_pidio_corregir`, `tramos_seguidos`; `Grabado.reglas` y `Grabado.con_mapa`; el
  bloque C dice por qué se pidió escribir otra vez, lo demás de cada lote por tipo de
  glosa y con el mapa, y los tramos seguidos.
- `tools/MEDIR_TIEMPOS_DE_ANALIZAR.cmd`: lo que saca el comando.
- `docs/TIEMPOS_DE_ANALIZAR.md`: lo nuevo del bloque C y la medida de partida del 01-12.
- `tests/test_tools/test_medir_tiempos_de_analizar.py`: 29 pruebas más.
- `docs/DECISIONES_DEL_AUDITOR.md` (P-309) y `PROYECTO.md`.
