### P-262: las PENDIENTES de Horus cruzadas con el motor (09-12)

Yesid lo decidió el 09-12-2026 al contestar el informe de decisiones pendientes (G-73):
«P-262: a). Liste las 117 con el robot (solo lee) y crúcelas con el motor.» Rama
`opencode/p262-pendientes-de-horus-cruzadas-con-el-motor`, PR en borrador contra
`motor-glosas`.

El 27-11 la pestaña PENDIENTES de FOMAG en Horus tenía 117 facturas. Las de la primera
hoja llevaban más de 100 días en rojo, y nadie sabía cuáles estaban en el motor. Ahora
son dos pasos, y los dos solo leen:

1. El robot de FOMAG, que ya existía, pasa la pestaña a un CSV
   (`--tab PENDIENTES --listar`).
2. `tools\CRUZAR_PENDIENTES_HORUS.cmd` cruza ese CSV con la base del motor (abierta en
   solo lectura) y deja un Excel al lado del CSV.

Cada factura de Horus cae en uno de cinco casos:
- no está en el motor;
- falta analizar;
- tiene un escrito NO LISTO;
- está lista para radicar con «🤖 Radicar en Horus»;
- el motor la dio por radicada pero Horus la sigue mostrando.

El Excel dice también el valor de Horus frente al del motor y avisa si la factura está
en el motor con otra entidad. Guía: `docs/CRUZAR_PENDIENTES_HORUS.md`.

Lo que salió al probarlo: la primera versión tomaba el estado «RADICADA» como «ya se
radicó la respuesta». Ese es el estado con que nace toda glosa. La prueba lo atrapó, y
ahora la herramienta usa la regla del motor (`RADICADA_EN_EPS` o la fecha de «Marcar
radicada»).

Pruebas: 13, con glosas de juguete. Cubren:
- los cinco casos, y la misma factura con o sin ceros;
- que las copias ocultas no cuentan, y la otra entidad;
- el Excel, la base igual después de correr y el paciente que nunca sale;
- un CSV que no es el del robot, uno vacío, sin la base, y el `.cmd` con CRLF.

#### PENDIENTE
- **Correrlo en el PC** (los dos pasos de abajo) y traer el resumen de la pantalla. Así
  se ve cuántas de las 117 (o las que haya hoy) no están en el motor y cuántas faltan
  por contestar. El paso 1 pide resolver el captcha de Horus a mano.

#### LO QUE SIGUE
- En el PC, PowerShell normal, sin administrador:
  ```
  cd C:\motor-glosas\repo
  venv\Scripts\python.exe tools\responder_glosas_fomag.py --tab PENDIENTES --listar --con-cabeza --reporte "D:\USUARIO CARTERA\Documents\FOMAG\PENDIENTES_HORUS.csv"
  .\tools\CRUZAR_PENDIENTES_HORUS.cmd "D:\USUARIO CARTERA\Documents\FOMAG\PENDIENTES_HORUS.csv"
  ```
- Con el resumen: cargar las que no estén, analizar las que falten y radicar las listas
  con «🤖 Radicar en Horus», cada lote con su piloto.

#### CHANGELOG
- `tools/cruzar_pendientes_horus.py` (nuevo): `leer_csv`, `glosas_del_motor` (solo
  lectura, sin `DUPLICADA_OCULTA`), `cruzar`, `Cruce.caso` / `que_sigue`, `resumen`,
  `en_pantalla` y `escribir_excel` (RESUMEN, CRUCE y NO ESTAN EN EL MOTOR).
- `tools/CRUZAR_PENDIENTES_HORUS.cmd` (nuevo, CRLF): el mismo Python y la misma base del
  motor; sesión normal.
- `tests/test_tools/test_cruzar_pendientes_horus.py` (nuevo).
- `docs/CRUZAR_PENDIENTES_HORUS.md` (nuevo) y una nota en
  `tools/README_responder_glosas_fomag.md`.
