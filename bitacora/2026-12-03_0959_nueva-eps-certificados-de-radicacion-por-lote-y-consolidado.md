### NUEVA EPS: los certificados de radicación de FACTRAMED, uno por lote, y su consolidado en Excel (03-12)

**Qué pidió Yesid.**
- Primero: «tenemos un trabajo urgente por realizar de nueva eps de la pagina
  https://neps.auditoriavco.com/cuentas/». Hay tres cuentas de radicación, y se
  necesitan «todos lo que se tengan de 2025 a la fecha». El camino es Radicación → Mis
  Radicaciones → «Resumen» de cada lote → «Acciones» → «Descargar certificado», y los
  PDF van «por carpetas con el numero del lote». Mandó los pantallazos de cada pantalla.
- Después mandó el certificado del lote 657906 y pidió «un consolidado en excel donde me
  traiga el numero del lote - numero de radicado - numero de factura - valor radicado».

Los usuarios de las cuentas los dio en el chat y no se escriben en el repositorio. El
usuario de Liliana lo confirmó: es el que escribió él, sin la «es» que se veía en el
pantallazo.

**Qué se hizo (NE-08 y NE-09 en `docs/DECISIONES_DEL_AUDITOR.md`).**
- **El robot que baja los certificados** (`tools/descargar_certificados_nueva_eps.py`,
  con el lanzador de doble clic `tools/DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd` y la guía
  `tools/LEEME_certificados_nueva_eps.txt`). Hace lo mismo que una persona:
  - cada uno entra a mano en la ventana del robot, que no escribe ni guarda claves, y el
    robot atiende «Confirmo lectura»;
  - filtra Mis Radicaciones mes por mes, desde el 01-01-2025 hasta hoy, y anota todos los
    lotes de todas las páginas. Si el portal no deja un mes entero, lo parte en dos;
  - abre el «Resumen» de cada lote, oprime «Acciones» → «Descargar certificado» y guarda
    el PDF en `<carpeta>\<número del lote>\`. Comprueba que sea PDF y que sea de ese lote;
  - después de dos lotes con el botón, si la dirección de la descarga lleva el código del
    lote, la pide directo para los demás, que es más rápido, y comprueba cada PDF igual;
  - si se corta, el mismo comando sigue donde iba. Si el portal cierra la sesión, espera a
    que vuelvan a entrar. Si el portal no contesta (mantenimiento de 12:00 a 12:30 y de
    5:00 a 5:30), hace pausas de 10 minutos;
  - un mes en que se cayó la sesión, o en que el portal dijo algo que no se esperaba, no
    queda como revisado: se vuelve a filtrar (versión B, la del segundo ZIP);
  - las tres cuentas pueden correr al mismo tiempo, cada una en su ventana.
  - en la revisión antes de cerrar el PR se le agregó:
    - un error del navegador en un lote (un tiempo de espera, un clic que no entra) se
      anota en ese lote y la corrida sigue;
    - si el portal no responde a «Filtrar», o la tabla trae lotes de otras fechas, el mes
      queda por revisar en la próxima corrida;
    - si el certificado se abre en una pestaña en vez de bajarse, se pide otra vez con la
      misma sesión;
    - las pestañas que abre el portal se cierran;
    - la corrida siempre termina diciendo qué pasó.

  Todo queda en `D:\USUARIO CARTERA\Documents\NUEVA EPS CERTIFICADOS DE RADICACION\`.
- **El consolidado** (`tools/consolidar_certificados_nueva_eps.py`). El robot lo arma solo
  al final de cada corrida, y también se puede correr aparte:
  `CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_<fecha>.xlsx`. Hojas:
  - FACTURAS RADICADAS: las cuatro columnas pedidas y, para rastrear, la fecha de
    radicación, la factura como en Dinámica y el certificado de donde salió;
  - RESUMEN POR LOTE: cada certificado con su cuadre, en amarillo si no cuadra;
  - NO RADICADAS, REVISAR y LEEME.
- Se le entregó el ZIP en el chat con los comandos para el PC.

**El caso real.** El certificado del lote 657906 sale con sus 18 facturas, y suman
$ 6.516.200, lo mismo que dice el certificado. El certificado trae la fecha y la plata en
formato de Estados Unidos («11/5/2026 7:45:53 AM», «$ 6,516,200.00»). Mis Radicaciones
dice 5/11/2026 para ese lote, así que la fecha es el 5 de noviembre. **El portal de verdad (03-12, desde las 10 a. m.).** Yesid lo corrió con `--todos` en el
PC, con la primera versión del ZIP. Una sola cuenta tenía 3.322 lotes. Después de los dos
primeros lotes con el botón, el robot pasó a pedir cada certificado directo, a cerca de 1
segundo por lote. Cada PDF salió leído, con sus facturas. A las 10:38 iba en el 1.626, y le
faltaban unos 33 minutos para esa cuenta. Se le dijo que arrancara las otras dos cuentas en
otras ventanas.

#### PENDIENTE

- Que terminen las tres cuentas y revisar el resumen de cada ventana: lotes con error o sin
  certificado. Si algo falla, se arregla con lo que deje `_robot\` (registro y
  pantallazos).
- Con el primer consolidado real: revisar la hoja REVISAR y las «FACTURAS NO RADICADAS».

#### LO QUE SIGUE

- Si quiere también «Descargar registro de información transaccional» o «Descargar
  liquidaciones» del mismo menú, es la misma pieza con otro texto.

#### CHANGELOG

- `tools/descargar_certificados_nueva_eps.py`: nuevo. Usa del robot de respuestas
  (`responder_glosas_nueva_eps.py`) la apertura del navegador, las esperas, «Confirmo
  lectura» y los avisos.
- `tools/consolidar_certificados_nueva_eps.py`: nuevo. Lee el certificado con pdfplumber
  hasta la sección SOPORTES y guarda cada lectura en `_robot\lecturas\` para no releer.
  La plata la lee el lector único de pesos (`tools/_dinero.py`), que por eso va también en
  el ZIP (lo exige `tests/test_tools/test_un_solo_lector_de_pesos.py`).
- `tools/DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd` (CRLF) y
  `tools/LEEME_certificados_nueva_eps.txt`: nuevos.
- `tests/test_tools/test_certificados_nueva_eps.py`: 62 pruebas.
  - el certificado real del lote 657906, sin el nombre de quien radicó;
  - certificados armados con reportlab;
  - ocho corridas del robot completo con un Chromium de verdad contra un portal de
    mentiras en 127.0.0.1: todos los lotes y el consolidado, seguir donde iba, el piloto,
    el mes que el portal no deja, el tope de la tabla, la sesión que se cierra al bajar y
    al filtrar, y el mes con un aviso raro. Estas ocho se saltan si no está instalado
    playwright.
- `docs/DECISIONES_DEL_AUDITOR.md`: sección 5.19, NE-08 y NE-09.
