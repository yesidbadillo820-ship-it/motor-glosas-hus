### nueva eps robot de radicacion en factramed (16-12)

**16-12-2026.** Quedó armado el robot que radica en FACTRAMED (NUEVA EPS), envío
por envío. Lo pidió Yesid ese día: «la idea es analizar todo bien antes de radicar
sacar el informe de los errores o de lo que se envia y enviar a radicar». También
aprobó las propuestas: «de acuerdo con sus propuestas, arranque el robot rapido»
(NE-16, NE-17 y NE-18 de la sección 5.20 de `docs/DECISIONES_DEL_AUDITOR.md`).

- Qué hace con cada carpeta ENV-…:
  1. La revisión previa: RIPS, CUV, PDF (con OCR) y autorizaciones. Deja su Excel.
  2. Arma una copia de lo que se sube, solo de las facturas LISTAS. Las RETENIDAS se
     quedan por fuera, con su «Qué hacer» (NE-16). El RIPS en .txt va como .json
     (NE-18). En Z: no cambia nada.
  3. En el portal hace lo mismo que la guía del 16-12: Radicar JSON → RIPS y CUV →
     Validar → Guardar → Subir soportes → Cerrar radicación → Descargar certificado.
  4. Deja el Excel `RADICACION_NUEVA_EPS_<fecha>.xlsx` con el lote de cada factura, o
     por qué no se subió.
- Los modos:
  - revisar: no abre el portal;
  - piloto: una factura, y pregunta antes de «Guardar» y antes de cerrar;
  - masivo: pide el piloto cerrado hoy;
  - reconocer: solo pantallazos, sin subir nada.
- Si se corta:
  - sigue donde iba;
  - si se cortó justo al guardar, no sigue a ciegas: pide decir si quedó lote
    (opción 5 del lanzador);
  - si algo no cuadra después de «Guardar», deja el lote abierto y no lo cierra.
- En las horas de mantenimiento del portal espera solo y avisa.
- No escribe, no lee y no guarda usuarios ni claves: cada persona entra a mano
  (NE-05).
- Lanzador de doble clic `RADICAR_NUEVA_EPS.cmd`. Corre en sesión normal e instala
  Python, los paquetes, el lector de escaneados y el navegador. La guía es
  `LEEME_radicar_nueva_eps.txt`.
- Se probó contra una copia del portal armada con los 15 pantallazos de la guía.
  Todo con datos inventados, en 36 pruebas del robot. Se probó:
  - el piloto y el masivo;
  - seguir después de un corte;
  - una factura que el portal rechaza;
  - un lote que no cuadra;
  - una pregunta que el robot no conoce;
  - el mantenimiento.
- **Lo que NO está comprobado es el portal de verdad.** La copia se armó con
  pantallazos, así que el piloto dirá lo de adentro: cómo se llaman los botones por
  dentro, cuánto tarda y si cada «Guardar» arma un lote por envío. En el piloto el
  robot guarda el pantallazo de cada paso.
- Yesid dejó el envío del piloto en `D:\USUARIO CARTERA\Documents\ENV-241710`. Son
  facturas reales, sin radicar, y pesa más de 40 MB, así que no se subió al chat: el
  robot lo revisa en el PC.
- En DECISIONES:
  - en la sección 5.20 quedaron NE-16, NE-17, NE-18 y el piloto;
  - P-327, P-328 y P-329 quedaron resueltas;
  - son nuevas P-330 (cómo se reparte ENV-241710 entre el piloto y el masivo) y P-331
    (el certificado en la carpeta del envío).

#### PENDIENTE

- Yesid: correr la opción 1 (revisar) con ENV-241710 en el PC de NUEVA EPS y mandar
  los dos Excel.
- [En qué PC está ENV-241710]. El robot corre en el PC de NUEVA EPS (NE-05): si la
  carpeta solo está en el de cartera, hay que copiarla.
- [Si ENV-241710 trae las carpetas RIPS\ y SOPORTES\]. Lo dice la opción 1.
- [Si el lector de escaneados (Tesseract) se instala en ese PC]. Sin él, los
  escaneados salen en amarillo.
- [Si el portal acepta el RIPS en .txt tal cual] (NE-18). No se prueba: se sube la
  copia en .json.
- Decide Yesid: P-330 y P-331.
- Una corrida VERDE de VERIFICAR, y después fusionar el PR. El piloto va después, con la
  orden de Yesid.

#### LO QUE SIGUE

1. Con el Excel de la opción 1, mirar las RETENIDAS de ENV-241710 y lo que vio el
   robot.
2. El piloto de una factura (opción 2), con Yesid. Con sus pantallazos, el robot se
   ajusta a lo que el portal muestra de verdad.
3. El masivo (opción 3), con el resto de ENV-241710 en un segundo lote.

#### CHANGELOG

- `tools/radicar_nueva_eps.py` (nuevo, versión 16-12-2026): el robot. Usa
  `revision_previa_nueva_eps.py`, `descargar_certificados_nueva_eps.py` y
  `responder_glosas_nueva_eps.py`.
  - Su memoria es `ESTADO_RADICACION_NUEVA_EPS.json`, que se escribe completa cada vez.
  - El Excel lleva las hojas FACTURAS, LOTES y LEEME.
  - Los pantallazos quedan en `_robot\pantallas\`.
- `tools/RADICAR_NUEVA_EPS.cmd` (nuevo, CRLF, sesión normal). Su menú: 1 revisar,
  2 piloto, 3 masivo, 4 reconocer, 5 después de un corte y 6 salir.
- `tools/LEEME_radicar_nueva_eps.txt` (nuevo).
- `tests/test_tools/replica_portal_nueva_eps.py` (nuevo): la copia local del portal.
- `tests/test_tools/test_radicar_nueva_eps.py` (nuevo): 36 pruebas.
  - Las del navegador usan el Chromium del contenedor si falta el de Playwright.
  - Dos de ellas comprueban que el lanzador y la guía nombren los 9 archivos que el
    robot necesita.
- `docs/DECISIONES_DEL_AUDITOR.md`: lo de la sección 5.20 y la sección 7 dicho arriba.
- VERIFICAR salió ROJO, por 2 pruebas de la página del motor: el aviso de versión nueva
  en `dictamen_escritorio`, que a veces no alcanza a salir en 20 segundos con el equipo
  cargado. Pasaron 40.740 pruebas. Esas dos pasan solas: su archivo dio 75 de 75. No
  tocan el robot, que va en un ZIP al PC de NUEVA EPS. Antes de fusionar hace falta una
  corrida VERDE.
