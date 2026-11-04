### Radicar facturas, paso 1 (Revisar), y los plazos de 15 y 3 días (04-11)

Yesid contestó el 04-11-2026 las preguntas del camino de la página y de los
pendientes. Lo que decidió quedó en `docs/DECISIONES_DEL_AUDITOR.md`, con sus
palabras:
- **G-42:** un PR por fase, que se vea en pantalla al fusionarlo;
- **PN-24:** 15 días hábiles para contestar, en todas las entidades, y la
  crítica a 3 días;
- **RF-10:** el camino de la página;
- **RF-11:** las carpetas de la raíz de Y:;
- **P-03:** el aviso por correo sigue apagado.

Este PR trae la fase 1 de lo que pidió y sus decisiones de vencimientos.

**La pantalla nueva «Radicar facturas»** (menú de la izquierda, debajo de
«Radicación y plazos»).
- Arriba van los cuatro pasos que escogió: **1. Revisar → 2. Armar paquete →
  3. Radicar → 4. Seguimiento**. Cada uno dice qué va a hacer; los pasos 2 a 4
  dicen «próximamente».
- **Paso 1, Revisar, funcionando.** Se escoge entidad y mes, y sale cada
  factura **LISTA** o **NO LISTA**, con el porqué y dónde está.
- Las tarjetas dicen cuántas hay por radicar, cuántas listas (con su valor) y
  cuántas no.
- Hay un filtro para ver solo las listas o solo las que no.
- **De dónde sale:** del último «Informe de lo radicado en Y:». Cada vez que se
  pulsa «Actualizar el informe» en «Radicación y plazos», queda al día la lista
  de Revisar.
- **Qué entra:** lo que falta por radicar.
  - Las de la carpeta de Facturación del mes.
  - Las de «Con inconvenientes».
  - Las de las carpetas internas.
  - Las expedidas en net22 que no han llegado a Y:.
- **LISTA** es lo mismo que en el informe: pendiente, completa y dentro de los
  22 días hábiles (DE56). Las NO LISTAS dicen por qué con las mismas palabras
  del Excel.
- El mes es el de la carpeta de Y:. Sin carpeta de mes, es el de la factura.
- La pantalla no recibe rutas del disco (la regla de la bandeja).

**Las carpetas de la raíz de Y: (RF-11).**
- **«Con inconvenientes»** ya no sale como «fuera de las carpetas de mes». Sale
  como **CON INCONVENIENTES: le falta un soporte médico**, y su veredicto
  empieza con «LE FALTA UN SOPORTE MÉDICO».
- **«Radicacion Digital - Carpeta 2», «recepcion», «Ruta_Hacia» y
  «soportes_mesa»** nunca la vuelven radicada. El porqué dice que son de
  manejo interno.
- En «Radicación y plazos», lo pendiente trae aparte cuántas están en «Con
  inconvenientes».

**Los plazos (PN-24).**
- **15 días hábiles para contestar,** desde la recepción, en todas las pantallas
  que cuentan el plazo:
  - Vencimientos, la bandeja, Inicio y el saludo;
  - «Mis glosas», el aviso de 24 horas y «Lo urgente de hoy»;
  - el informe de gestión;
  - la barra de vencimiento, que queda llena con 15.
- **La extemporaneidad de la glosa de la entidad sigue en 20 días.** Son los días
  que tiene la entidad para glosar desde la radicación de la factura, con los
  que se decide RE9502. Lo propuso Claude. La biblioteca de normas del motor dice
  lo mismo: el art. 57 de la Ley 1438 da 20 días a la entidad para glosar y 15
  al hospital para contestar.
- **Críticas a 3 días** en todas las pantallas. «Lo urgente de hoy» ya no tiene
  su propio 3 escrito: usa el mismo valor de Vencimientos.

**Dos cosas que se dijeron mal y se corrigieron** (mandamiento 3).
- **P-152 ya estaba resuelta desde el 29-10 (PN-17)**, y se le volvió a
  preguntar. El programa que armó la lista no la vio resuelta. Contestó «Cuando
  esté completa la radicación». Como la página nueva ya es la principal, no se
  cambió nada y quedó anotado en el registro.
- **El `.env` del PC sí puede mandar sobre la crítica.** Primero se le dijo que
  no. Pero `tools\servidor_motor_local.cmd` carga todo el `.env` como variables
  de Windows. Si trae `VENCIMIENTOS_DIAS_CRITICA=2`, ese 2 manda. Se corrigió la
  nota de `.env.example`.

**El `.env` del PC, revisado el mismo día.** Yesid corrió `Select-String -Path
C:\motor-glosas\repo\.env -Pattern "^VENCIMIENTOS_DIAS"` y no salió nada. Su
`.env` no trae esas líneas, así que al fusionar las críticas quedan a 3 días, el
valor del código.

**El menú (PN-19).** «Radicar facturas» quedó arriba, debajo de «Radicación y
plazos». Lo propuso Claude y quedó anotado en PN-19: el menú de arriba lo
escogió Yesid el 30-10, «las del día a día». Si la prefiere en «Más
herramientas», se baja. La batería lo atrapó: dos pruebas cuidan ese menú.

**La prueba en el navegador.** Una prueba abre la pantalla en un navegador de
verdad, con el motor de prueba y con datos inventados. Mira los cuatro pasos, la
lista de entidades, los LISTA / NO LISTA y su porqué, y el filtro. Se miró la
foto de la pantalla.

#### PENDIENTE

- **Probar en el PC** después de fusionar (sesión normal):
  1. `cd C:\motor-glosas\repo` y luego `tools\autodeploy_motor_local.cmd YA`.
  2. «Radicación y plazos» → «Actualizar el informe», y esperar a que termine.
  3. «Radicar facturas»: escoger una entidad y un mes, y revisar con lo que se
     sabe que las LISTAS y las NO LISTAS cuadran (mandamiento 12).
- **La salida del comando que lista los ZIP de net22** (los de
  `pdf\2026\10\01`), para saber qué trae `ArchivosAdicionales.zip`.
- **Los nombres de las entidades.** Una misma entidad puede salir con dos nombres
  si el DGH, la carpeta y el XML la llaman distinto («NUEVA EMPRESA PROMOTORA DE
  SALUD S.A.» y «NUEVA EPS»). Se ve con los datos reales; si pasa, se unen por
  el NIT de la ficha.
- P-95, la otra parte: la glosa sin fecha de recepción. Sigue contando desde la
  radicación de la factura.

#### LO QUE SIGUE

- **Fase 2, Armar paquete.**
  - Con las LISTAS de una entidad y un mes, una carpeta por factura con los
    nombres del Anexo Técnico 2, en
    `D:\USUARIO CARTERA\Documents\SIIFA\RADICACION\<ENTIDAD>\<fecha>`.
  - Primero, el piloto con la factura falsa en el formato de COOSALUD (RF-04,
    RF-10).
  - Hace falta saber qué trae `ArchivosAdicionales.zip`.

#### CHANGELOG

- `app/services/radicar_facturas.py` (nuevo):
  - `filas_por_radicar`, `guardar`, `leer`, `opciones`, `revisar`, `mes_clave` y
    `mes_texto`;
  - escribe `data/informes_radicacion_y/revisar.json`.
- `app/api/routers/radicar_facturas.py` (nuevo):
  - `GET /radicar-facturas/opciones` y `GET /radicar-facturas/revisar`, con sus
    modelos Pydantic;
  - auditor o superior.
- `app/main.py`: registra el router.
- `app/services/informe_radicacion_y.py`:
  - `ESTADO_CON_INCONVENIENTES`, `esta_con_inconvenientes` y
    `FALTA_SOPORTE_MEDICO`;
  - `estado_de_radicacion` con RF-11;
  - `veredicto_antes_de_radicar(…, con_inconvenientes)`;
  - `con_inconvenientes` en los pendientes de la pantalla;
  - `generar` guarda lo de Revisar.
- `app/services/vencimiento_dinamico.py`: `DIAS_HABILES_PARA_CONTESTAR = 15`.
- `app/services/motor_vencimientos.py`: crítica 3 por defecto.
- `app/api/routers/glosas.py` (aviso de 24 h) y `app/api/routers/usuarios.py`
  («Lo urgente de hoy», con `umbral_critico()`).
- Pantallas:
  - `static/v2/v2-radicar-facturas.js` (nuevo);
  - `static/v2.html`: el menú y el archivo;
  - `static/v2/v2.css`: `rf-…`;
  - `static/healthtech.js`: la barra, sobre 15 días.
- `.env.example`: crítica 3, con la nota de que el `.env` del PC manda.
- Pruebas:
  - nuevas: `tests/test_services/test_radicar_facturas.py`,
    `tests/test_api/test_radicar_facturas_api.py` y
    `tests/test_frontend/test_radicar_facturas_pantalla.py` (con el navegador);
  - ajustadas: las de 15 días y 3 días, y las del informe de Y: por RF-11.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-42, PN-24, RF-10 y RF-11; anotadas P-03,
  P-95 y P-152.
