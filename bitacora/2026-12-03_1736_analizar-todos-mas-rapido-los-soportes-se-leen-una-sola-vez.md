### «⚡ Analizar todos» más rápido: los soportes se leen una sola vez (03-12)

**03-12-2026.** Yesid fusionó y desplegó el #1408 y dijo «sigue con lo pendiente». Se tomó
lo que más pesa en el día a día: el 01-12 «⚡ Analizar todos» iba a 1,6 minutos por
análisis en la factura de POSITIVA (163 análisis para 330 renglones) y no alcanzó a
terminar antes de las 5. Otro chat había propuesto dos arreglos (varios análisis a la vez
y escribir sin IA las glosas de tarifa) y había quedado esperando una respuesta. Ningún
chat lo estaba trabajando.

**Lo que se encontró, leyendo el recorrido de un análisis.** Una parte del tiempo no
tiene que ver con la IA:

- Cada glosa de una factura lee los mismos soportes del servidor, hasta cinco archivos.
- De cada archivo, el motor sacaba el texto de **todas** las hojas y se quedaba con unas
  7.000 letras: las dos primeras hojas, el comienzo de las del medio y las dos últimas.
- Y eso lo repetía en cada glosa. Por lo que dice el código, en la factura de POSITIVA
  fueron 163 veces.

Se midió aquí con un PDF armado de 300 hojas: 24 segundos para quedarse con 7.070 letras.
Es un PDF sencillo, hecho a propósito: no se sabe cuánto tarda una historia clínica de
verdad.

**Lo que se arregló:**

1. **El motor lee solo las hojas que usa.** El mismo PDF de 300 hojas pasó de 24 segundos
   a 0,4. El texto que sale es el mismo, letra por letra: se comprobó contra la forma de
   antes con 23 PDF armados, de 1 a 40 hojas, con tablas y sin ellas.
2. **Lo que ya leyó de un archivo no lo vuelve a leer** mientras el motor esté prendido.
   La segunda glosa de la factura ya no paga esa lectura. Si el archivo cambia en el
   servidor, se lee el nuevo.
3. **El OCR que ya respondió tampoco se repite** (es una llamada de pago). Lo que salió
   vacío y el OCR que no respondió no se recuerdan: se vuelven a intentar.

**La medición, para saber qué sigue.** Nadie podía decir en qué se iban los 1,6 minutos:
el motor no lo anotaba. La duración de las llamadas a la IA solo queda en la base cuando
contesta Anthropic, y el PC trabaja con Groq.

- Desde hoy cada análisis deja un renglón en el registro del motor con lo que tardó cada
  parte: revisar, leer lo subido, el índice, los soportes, el mapa de folios, la tarifa,
  escribir con la IA y guardar. Son solo segundos, sin nada de la glosa.
- `tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd` lee ese registro y dice en qué se va el tiempo.
  Los análisis de antes los reconstruye con lo que el motor ya escribía, así que muestra
  el antes y el después. Solo lee: no abre la base ni llama a la IA.
- La guía es `docs/TIEMPOS_DE_ANALIZAR.md`.

**Lo que NO se hizo, y por qué:**

- **Varios análisis a la vez.** Cuando Groq contesta «límite de uso», el motor pasa al
  modelo siguiente de su lista. Con varios análisis a la vez eso pasaría más seguido, y
  el escrito lo haría otro modelo. Primero hay que ver en el PC cuánto pesa la IA y qué
  modelos están contestando. Además, «Analizar todos» corre en la página, de a uno, con la
  misma función del botón «Analizar»: ponerlo en paralelo es rehacer esa parte.
- **El mapa de folios** se pide una vez por cada glosa distinta de la factura (las de
  tarifas y cobertura no lo piden). Pedirlo una sola vez por factura cambia lo que recibe
  la IA: hay que probarlo con casos reales.
- **Las glosas de tarifa sin IA.** El texto que va para la entidad lo decide Yesid.

**Cómo se probó:**

- 72 pruebas nuevas: 37 de la lectura de los soportes, 11 del cronómetro y 24 del comando.
- Se deshizo el arreglo de cinco maneras y las pruebas lo notaron las cinco veces.
- Las pruebas vecinas del análisis y de los soportes pasaron: 3.904.
- La batería completa, al cierre.
- **Sin comprobar:** cuánto baja en el PC. Los PDF de las pruebas son armados a
  propósito; el tiempo real depende de los soportes de cada factura.

#### PENDIENTE
- **En el PC, después de fusionar y desplegar:**
  - correr `.\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd` y pegar lo que salga en el chat. Sirve
    desde ya: el bloque «B) De antes» sale del registro que ya está en el disco;
  - después, con una factura que tenga varias glosas, darle «⚡ Analizar todos», volver a
    correr el comando y pegar el bloque «A)».
- Con esos números se decide lo que sigue: varios a la vez, el mapa de folios por factura
  o las tarifas sin IA.
- **Lo propuso Claude y falta que Yesid lo confirme (P-309):**
  - lo leído se recuerda en la memoria del motor, hasta 256 archivos, y se borra al
    reiniciarlo;
  - el OCR que ya respondió no se vuelve a pedir para el mismo archivo hasta reiniciar;
  - si el lector principal falla en una hoja que no se usa, ya no entra el lector de
    respaldo, porque esa hoja no se lee.

#### LO QUE SIGUE
- Leer los números del PC y escoger el siguiente arreglo de velocidad.
- Siguen sin tocar los cinco pendientes que piden el caso real (nota de las 15:56).

#### CHANGELOG
- `app/services/pdf_service.py`: `_armar_el_texto` (solo las hojas que entran),
  `_con_pdfplumber`, `_con_pypdf2`, y lo recordado por la huella del archivo
  (`_ya_leido`, `_recordar`, `olvidar_lo_leido`).
- `app/services/tiempos_del_analisis.py` (nuevo): el cronómetro y el renglón `[TIEMPOS]`.
- `app/api/routers/analizar.py`: las ocho marcas del cronómetro en `_analizar_impl` y en
  `_sumar_los_soportes_del_servidor`.
- `tools/medir_tiempos_de_analizar.py` y `tools/MEDIR_TIEMPOS_DE_ANALIZAR.cmd` (nuevos).
- `docs/TIEMPOS_DE_ANALIZAR.md` (nuevo).
- `tests/conftest.py`: cada prueba empieza sin nada leído.
- Pruebas: `test_los_soportes_se_leen_una_sola_vez.py`, `test_tiempos_del_analisis.py` y
  `test_medir_tiempos_de_analizar.py`.
