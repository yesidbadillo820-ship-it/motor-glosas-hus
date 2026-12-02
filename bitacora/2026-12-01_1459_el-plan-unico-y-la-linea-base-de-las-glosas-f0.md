### El plan único y la línea base de las glosas, F0 (01-12)

**01-12-2026, 14:59.** Yesid mandó el plan único de trabajo del motor: quince frentes
(F0 a F14), una rama por frente y uno a la vez, con sus reglas. Pidió primero cerrar lo
que estaba en vuelo. Después, hacerle cinco preguntas en un solo mensaje y arrancar la
línea base (F0) sin esperar la respuesta.

**Lo que estaba en vuelo, cerrado.**
- La nota en el PR #1361: las pruebas de GitHub no corrieron por el pago de la cuenta.
- La batería sobre la versión exacta del #1361 (0b4f117b, el mismo árbol de la fusión
  af8b5334) salió VERDE: 35.200 pruebas pasan, 59 saltadas y 0 fallas, más las 347 del
  juego dorado. Yesid lo fusionó a las 14:25.

**Las preguntas y lo que contestó.** Se le hicieron las cinco en un mensaje. Contestó el
mismo día, y todo quedó en el registro, sección 5.18:
- PU-07 a PU-11: las cinco decisiones, con la letra de cada pregunta y su razón;
- PU-12: los siete indicadores, que según él «están escritos en el plan, Parte V,
  sección 17»;
- PU-13: los tres cuadres y la medición única;
- PU-14 a PU-16: sus reglas para una pregunta nueva, una falla previa y lo que se hace
  después del PR.

Su respuesta va copiada tal cual al final de `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`.

**Lo que no cuadra, y se le preguntó (P-283).** El plan que llegó al chat es el de los
puntos 1 a 8, sin la Parte V. Por eso no se sabe qué campos lee cada consulta (A, B, C,
D y la de casos) ni qué son exactamente los «ítems» del cuadre 2. Claude propuso
contarlas con las cuentas que el motor ya tiene, y la línea base no se congela hasta que
Yesid lo confirme.

**Lo que se hizo en F0.**
- `tools/linea_base_glosas.py` y su lanzador `tools/LINEA_BASE_GLOSAS.cmd`, que se
  corre en la sesión normal, sin administrador:
  - abre la base del `.env` en solo lectura: no le cambia ni un byte y, si no existe, no
    la crea;
  - muestra las siete cifras del plan. Las seis primeras salen de la base, con su
    número. La 3 da 0 % hasta F2, porque hoy ningún ítem lleva el sello de evidencia, y
    el detalle lo dice. La 7 va rotulada «sin cifra todavía (pendiente del informe de
    F4)», no en cero;
  - hace los tres cuadres del plan:
    1. el total por pagador es igual al informe de Gestión;
    2. la suma de los ítems (los conceptos) es igual al total de las glosas;
    3. el estado de cada glosa cierra con su fecha;
  - hace las dos comprobaciones de F0: contra SELECT COUNT(*) de toda la tabla y contra
    CONTAR_GLOSAS_POR_FAMILIA con `--dias 365`;
  - solo cuenta y suma: ni nombres, ni cédulas, ni facturas, ni correos;
  - sin `--congelar` es un ensayo y no guarda nada. Con `--congelar` deja el CSV, el JSON
    (fecha de corte, rango, total de registros y huella del CSV) y el `.sha256`, y al
    final comprueba la huella como `sha256sum -c`;
  - `--intermedia` guarda con otro nombre, `medicion_intermedia_glosas_…`, y el JSON
    dice que no es la línea base;
  - no guarda nada si un cuadre o una comprobación no da, ni congela otra vez si ya hay
    una línea base.
- `data/linea_base/LEAME.md` dice qué es, de dónde sale y cómo se congela. La carpeta
  entra al repositorio (excepción en `.gitignore`).
- El plan quedó en `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md` y los quince frentes en
  `PROYECTO.md`.

**Probado.**
- 30 pruebas nuevas, con una base de juguete que trae todos los casos. Antes eran 21;
  subieron con las cifras y los cuadres del plan. Con el código de antes, sin el
  programa, la prueba falla.
- Sobre la base de juguete, congelado y con la huella comprobada, el `.sha256` da OK con
  los dos archivos.
- La primera batería salió ROJA por una sola prueba, la guardia de «un solo lector de
  pesos». Había un formateador de pesos propio, y quedó el de siempre, `_dinero.a_texto`.
  Un `.replace` de la fecha del corte también la confundía, y salió a su propia función.
  No se tocó la guardia.
- La batería completa (`bash scripts/verificar.sh`, Python 3.11.18), sobre la rama ya
  unida con `motor-glosas` al día (29c650eb, con el #1362 del oro), salió VERDE: 35.236
  pruebas pasan, 59 saltadas y 0 fallas, más las 347 del juego dorado.
- No se ha corrido contra la base real (mandamiento 12). Eso se hace en el PC.

**Falla previa, reproducida sola, no relacionada.**
`tests/test_api/test_la_clave_inicial_no_sirve_para_todo.py`, corrida sola, falla con
«no such table: usuarios». Con la versión de antes (0b4f117b) pasa lo mismo, y en la
batería completa pasa. No se saltó, no se escondió y no se arregló en esta rama: si se
arregla, va en su propio frente con su propia prueba (PU-15).

#### PENDIENTE
- **Yesid:** contestar P-283, cómo cuenta cada consulta (o mandar el texto de la Parte V).
- **Yesid:** fusionar el PR, correr `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (PowerShell normal, sin administrador, sin bots corriendo) y confirmar que el motor
  arranca (PU-16).
- **En el PC, el caso real:**
  - el ensayo;
  - CONTAR_GLOSAS_POR_FAMILIA con `--dias 365`, para compararlo con la comprobación 2;
  - con P-283 resuelta, congelar con `--salida` fuera del repositorio y subir los tres
    archivos al chat.
- **Claude:** revisar los tres archivos (que no traigan datos personales y que la huella
  coincida) y dejarlos en `data/linea_base/`.

#### LO QUE SIGUE
- Cuando Yesid despliegue y confirme que el motor arranca: F1 (el reloj de los cinco
  hitos) y F3 (la ficha del pagador, con los cinco servicios de pagador que ya existen,
  sin crear un sexto).

#### CHANGELOG
- Nuevos `tools/linea_base_glosas.py` y `tools/LINEA_BASE_GLOSAS.cmd` (finales CRLF).
- Nuevo `data/linea_base/LEAME.md`, y en `.gitignore` la excepción `!data/linea_base/`.
- Nuevo `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`, con la respuesta de Yesid al final.
- `docs/DECISIONES_DEL_AUDITOR.md`: la sección 5.18 (PU-01 a PU-16) y P-283. P-277 a
  P-282 salieron de la sección 7, porque ya están decididas.
- `PROYECTO.md`: la sección «El plan único».
- Pruebas: nuevo `tests/test_tools/test_linea_base_glosas.py` (30).
