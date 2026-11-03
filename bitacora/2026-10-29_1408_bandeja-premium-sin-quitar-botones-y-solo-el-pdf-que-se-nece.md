### Página nueva: la bandeja sin quitar botones y con solo el PDF que se necesita (29-10)

**Qué pidió Yesid.** Ya con la etapa 1 fusionada (PR #1038), miró la bandeja de
`/v2` en `iaglosassinac.help` y la comparó con un ejemplo que armó en AI Studio:

- **«no queremos quitar botones o cosas que son importantes y que hoy por hoy
  se usan en gran manera»**: la idea es un programa «mas dinamico mas
  premiun»;
- **«aca me saco todos pero todos los soportes […] solo saca el pdf que se
  necesita»**. En su pantallazo, la factura HUS0000542049 sacaba cada archivo
  dos veces (FEV, HEV, RIPS, CRC, XML, CUV, EPI, HAM, HAU, OPF);
- **«la maqueta […] es un pie de apoyo»**: usar la guía de diseño
  `frontend-design`;
- **«el plazo todas tendrian fechas»**, porque va a subir el Excel de
  recepción.

Quedó como PN-04 a PN-07 en `docs/DECISIONES_DEL_AUDITOR.md` (sección 5.10).
Desde G-38, todo se hizo sin agentes.

**Lo que se hizo.** La bandeja se rehízo entera (es la etapa 3 del plan;
empezó antes que el calendario porque fue lo que él señaló).

- **Arriba, pestañas con su cifra:**
  - Abiertas;
  - Vencen en ≤ 3 días;
  - Listas para radicar;
  - No listas;
  - Sin calificar;
  - Cerradas;
  - Todas.

  Debajo hay filtros por causal (FA, TA, SO, AU, CO, CL, SA), por entidad y
  un buscador. «Bajar la lista» entrega el CSV para Excel, sin el nombre del
  paciente.
- **La lista es de tres renglones por glosa:**
  - factura, entidad y valor;
  - código, servicio y plazo;
  - radicado, paciente y cómo quedó el escrito.

  Ya no se estira con los nombres largos («DIRECCION DE SANIDAD EJERCITO…»
  ocupa un renglón) y un «N/A» sale como «Paciente sin dato».
- **La ficha empieza por lo que dice el motor del escrito**, en una banda de
  color: Listo, No listo con sus motivos, Sin calificar o El escrito cambió,
  con lo que falta antes de radicar.
- **Debajo de la banda, todas las acciones de «Mis glosas»** de la página de
  siempre:
  - Responder o Abrir en Analizar: abre esa glosa en la página de siempre,
    con `/?responder=<id>`;
  - PDF radicable;
  - Marcar respondida: avisa si el motor la dejó «No listo»;
  - Marcar radicada, con el número de la entidad;
  - en «Más»:
    - copiar el escrito;
    - enviar a revisión, aprobar o devolver;
    - la nota crédito;
    - la mesa de conciliación;
    - reasignar y eliminar (estos dos, solo coordinación, como hoy).

  Una prueba nueva vigila que no se caiga ninguna
  (`test_la_bandeja_nueva_no_quita_botones.py`).
- **Los soportes que necesita esta glosa:**
  - primero, el que cita el escrito, con el botón «Ver la página 3», que abre
    el PDF grande en esa página;
  - después, los del tipo que pide la causal: a la SO0101, la epicrisis y la
    hoja de urgencias;
  - si el escrito pide un documento que no se halló, sale en ámbar, con la
    pista de dónde puede estar;
  - los demás PDF de la factura quedan plegados en «Los demás soportes de la
    factura (6)»;
  - un archivo repetido en el índice sale una sola vez y la ficha dice cuántos
    había.
- **En disputa:** una glosa ya levantada, aceptada o conciliada dice $ 0. La
  ratificada sigue en disputa porque va a conciliación. Venía de la revisión
  automática detenida.
- **El menú** vuelve a tener «Radicación y plazos» y el «Validador RIPS».
- Fotos con un motor de prueba que trae PDF inventados para una factura, en
  claro, oscuro, Halloween y celular, y como gestor. Las pantallas nuevas no
  dieron errores.
- «Abrir en Analizar» abre la glosa en la página de siempre («Glosa #2
  cargada»).

**Lo que no cuadra (visto de paso).**
- Al abrir la página de siempre con las glosas de prueba,
  `/dashboard-ejecutivo/detector-actividad` dio 500: «can't compare
  offset-naive and offset-aware datetimes». Lo provocó la fecha sin zona
  horaria de las glosas inventadas. No se comprobó si pasa con datos reales.
- El visor de PDF sale gris en el navegador de pruebas porque no dibuja PDF.
  En Chrome normal sí se ve.

#### PENDIENTE
- **Que Yesid mire las fotos de la bandeja y diga si sigue** (PN-03).
- El caso real en el PC (mandamiento 12):
  1. después del autodespliegue, abrir `/v2#/bandeja`;
  2. buscar la factura HUS0000542049 de su pantallazo;
  3. ver que salen primero los PDF que pide su causal, sin repetidos, y que
     «Ver la página n» abre donde cita el escrito;
  4. probar «Marcar radicada» con una glosa de verdad.
- Los demás hallazgos de la bandeja que dejó la revisión automática detenida
  (bitácora `2026-10-29_1242_…`) siguen **sin verificar**:
  - quién puede ver los PDF de Y: o el PDF del escrito cuando no ve al
    paciente. Las rutas que los sirven (`/soportes-auto/archivo` y
    `/glosas/{id}/dictamen.pdf`) son las de la página de siempre y no se
    tocaron;
  - el enlace armado;
  - la búsqueda en el historial del navegador.

  Es un tema de datos de pacientes: se le lleva a Yesid con lo hallado antes
  de cambiar la regla.
- Las etapas que faltan con su maqueta: el calendario de conciliaciones, la
  pre-auditoría, los informes y el ingreso.

#### LO QUE SIGUE
- Con el visto bueno de Yesid: la etapa 2 (el calendario de conciliaciones)
  con la maqueta `conciliaciones_motor_de_glosas_ia` y las mismas reglas: no
  quitar nada y fotos al final.

#### CHANGELOG
- `app/services/bandeja_glosas.py`:
  - `soportes_de` marca cada archivo como `citado` (con su página) o
    `exigido` (`catalogo_glosas.soportes_que_pide`), con `por_que`; los ordena
    y quita los repetidos (`repetidos`); trae también `exige`;
  - `soportes_de_la_glosa` le pasa el código y las citas del escrito
    vigente;
  - `lista` filtra por `causal` (familia) y `vence` (`_por_vencer`, con la
    misma cuenta de días hábiles del resumen);
  - la ficha trae `workflow_state`, `auditor_email` y
    `numero_nota_credito`, y «en disputa» vale 0 en las glosas ya decididas.
- `app/api/routers/bandeja_glosas.py`: los parámetros y los campos nuevos.
- `static/v2/v2-bandeja.js` (reescrito) y `static/v2/v2.css`: las pestañas,
  la lista de tres renglones, la ficha con la banda del veredicto, las
  acciones, el menú «Más», los formularios, los soportes y el visor grande.
- `static/v2.html` y `static/v2/v2-base.js`: «Radicación y plazos» y el
  «Validador RIPS» vuelven al menú, con dibujos nuevos.
- `static/index.html`: `/?responder=<id>` abre esa glosa en «Analizar», con
  la misma función del botón «Responder» de Mis glosas. Es el único cambio a
  la página de siempre.
- Pruebas:
  - 4 nuevas en `tests/test_api/test_bandeja_de_glosas.py`: soportes
    necesarios y sin repetidos, citas viejas, causal y vencen, en disputa;
  - `tests/test_frontend/test_la_bandeja_nueva_no_quita_botones.py`.
