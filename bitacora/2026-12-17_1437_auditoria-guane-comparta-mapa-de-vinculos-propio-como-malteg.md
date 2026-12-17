### auditoria guane comparta: mapa de vinculos propio, como maltego (17-12)

Frente: auditoría Clínica Guane – Comparta (sección 5.12 de las decisiones). Sigue a
`2026-12-17_1400_auditoria-guane-comparta-el-cruce-de-radicacion-casi-complet.md`. Lo trabajó
el chat de los GI de Yesid (`claude/invoice-audit-bot-qa2koy`).

**Lo que pidió Yesid (17-12-2026).**
- Preguntó: «que sabes de la herramienta MALTEGO?».
- Claude le explicó qué es y le ofreció armarle un Excel para cargarle, sin datos de pacientes.
  Él contestó: «SI HAGALO».
- Enseguida preguntó: «PODRIAMOS HACER ALGO COMO MALTEGO ACA?».

**Lo que se hizo: `MAPA_DE_VINCULOS_COMPARTA.py`** (versión 2026-12-17.1, huella SHA-256 que
empieza por `a4baf3e83915`). Se entregó por el chat y no está en el repositorio. Hace las dos
cosas con el Excel del cruce de radicación más nuevo, y deja todo en
`08_CRUCE_DEMANDA_FACTURAS_SOPORTES\MAPA_DE_VINCULOS_<fecha>\`:
- **Un mapa de vínculos propio**, `MAPA_DE_VINCULOS.html`, que se abre con doble clic y no usa
  internet.
  - Las glosadas van unidas a sus fechas de radicación de Comparta, a la fecha de la hoja
    ESCANER, a los consecutivos compartidos, a los NIT de otra IPS con el mismo número y a
    las hojas sin NIT.
  - Tiene cinco vistas, buscador, doble clic para abrir vecinos y una ficha con el archivo, la
    hoja y el renglón de cada dato.
  - Marca con ⚠ las fechas en día no hábil y los NIT de otra IPS con las mismas letras de
    factura que la Clínica.
- **Las tablas para Maltego**: `MALTEGO_COMPARTA.xlsx`, con su hoja LEEME, y dos CSV. Se
  revisó en la documentación de Maltego cómo se importa una tabla: «Import a 3rd Party
  Table», conexión «Tree». La versión de navegador no importa archivos.
- Lo que cuida:
  - no lleva nombres de pacientes;
  - la librería del mapa (vis-network 9.1.9, licencia Apache 2.0 o MIT) va adentro de la
    página, así que los datos no salen del PC (GC-03);
  - solo lee el Excel del cruce.
- Los colores de las glosadas se validaron con el comprobador de daltonismo, en modo claro y
  oscuro.

**Cómo se probó:**
- Con los dos Excel de prueba de la revisión: las cuentas cuadran a mano.
- Con un Excel inventado del tamaño del real (1.741 glosadas), abierto en Chromium:
  - cada vista tarda de medio segundo a 4 segundos;
  - no hubo errores de la página;
  - no hubo pedidos a internet.
- Casos de daño: un Excel sin glosadas, una columna cambiada, uno que no es del cruce, uno
  que no existe y una glosada con el número repetido. Cada uno lo dice.
- **No probado:** con el Excel de verdad.

**Lo que se le explicó de Maltego (para no repetirlo):**
- El plan gratis se llama Basic: la Community Edition, con 200 créditos al mes y hasta 24
  resultados por consulta. Entry cuesta €3.000 al año y Professional €7.500, según su página
  del 17-12.
- Cada consulta («Transform») sale a los servidores de Maltego y de sus proveedores. Por eso
  no se le meten datos de pacientes (GC-03, Ley 1581 de 2012).
- Una búsqueda mencionó una falla de seguridad en su instalador de Windows. No aparecía en las
  páginas oficiales, así que no se dio por cierta.

#### PENDIENTE

- **Yesid** (PowerShell, sesión normal, sin administrador): guardar el programa en Descargas,
  correrlo y contar qué tal se ve con los datos de verdad. Tarda uno o dos minutos y abre el
  mapa al final.

  ```
  cd C:\motor-glosas\repo
  venv\Scripts\python.exe -I "D:\USUARIO CARTERA\Downloads\MAPA_DE_VINCULOS_COMPARTA.py"
  ```

#### LO QUE SIGUE

- Con el mapa de verdad:
  - mirar si algún NIT de otra IPS toca muchas de las 599 glosadas;
  - mirar si alguno lleva las mismas letras de factura de la Clínica.

  Eso diría si Comparta anotó facturas de la Clínica con otro NIT. Lo decide Yesid con el
  apoderado.
- Si le sirve, pasar el programa al repositorio (`tools/auditoria_documental/`), con su `.cmd` y
  sus pruebas, para que llegue con el autodespliegue. El PR va solo al 100 % (G-77).

#### CHANGELOG

- `docs/AUDITORIA_GUANE_COMPARTA.md`: «El mapa de vínculos, como Maltego (17-12)».
- Fuera del repositorio: `MAPA_DE_VINCULOS_COMPARTA.py` (versión 2026-12-17.1), entregado por el
  chat.
