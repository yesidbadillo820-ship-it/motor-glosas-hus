### COOSALUD en el motor: el mapa de lo que se hace por fuera y la propuesta por partes (03-12)

Yesid, 03-12-2026: «quiero que revises todo lo relacionado con la entidad coosalud,
lee la bitacora porque quiero que todo eso que hacemos por fuera el motor lo haga
directamente».

**Lo que se leyó:** `docs/CONTEXTO_COOSALUD.md`, `docs/ENTREGA_MODULO_COOSALUD.md`, las
secciones 2 (CO-01 a CO-31), 5.17 (PRI) y 5.18 (PU) y los pendientes de COOSALUD de
`docs/DECISIONES_DEL_AUDITOR.md`, las 13 bitácoras de COOSALUD de `bitacora/` (del 07-10
al 30-11) y lo que el motor ya tiene: `app/services/lotes_service.py`, `bots_hus.py`,
`objeciones_dgh_service.py` y `radicacion_entidades.py`.

**Lo que se encontró.** Un paquete COOSALUD tiene 12 pasos, y el motor no hace ninguno
completo:
- **a medias, 2:**
  - contestar en VCO: la cola de Lotes existe (sube la planilla, piloto y resto, y el
    agente del PC corre el robot), pero los paquetes del 09-10 y del 09-11 se contestaron
    en 4 ventanas de PowerShell con los comandos del LEEME;
  - el MASIVO para el Ing.: la ficha «Trámites masivos en DGH» está en Robots, con las
    casillas de la hoja de Cartera y del tope de 400, pero pide rutas del PC.
- **por fuera, 10:** organizar el ZIP, consolidar, la radicación del hospital, los
  plazos, la planilla de VCO con el Excel de CALIDAD y las listas, la base de DGH, los
  OBJECIONES en VERDE, el reintento cuando DGH devuelve errores, el correo al Ing. y la
  carpeta del GI.
  - La pantalla de OBJECIONES del motor trae «VCO (acta del portal)»
    (`organizar_objeciones_vco.py`): convierte el consolidado del acta, no arma el de
    recepción del paquete con la base de DGH.
  - La ficha «Carpeta del GI o del GR» arma la carpeta con los trámites de DGH, no con
    los pantallazos de cierre de VCO.
- Fuera del ciclo también va a mano: las facturas de radicación por régimen, buscar el
  GI de facturas viejas, el MASIVO de facturas sueltas y el índice de soportes.

**La propuesta**, en una página, como pide PRI-08 para todo lo de /prime:
<https://claude.ai/artifact/W8t1LTuDiVUk2jVmDxV6AL>, con copia en
`docs/ARQUITECTURA_COOSALUD_EN_EL_MOTOR.html`. Seis partes, cada una con su PR, la
batería en VERDE y una prueba de 2 minutos con Yesid:
1. el paquete nuevo (pasos 1 a 5): ZIP y hoja de Cartera → consolidados, plazos,
   planilla de VCO, CALIDAD, listas, piloto y SOPORTES;
2. contestar en VCO desde el paquete, por la cola de Lotes;
3. OBJECIONES para DGH: la base la busca el agente del PC, verificador, REVISAR y el
   reintento completo;
4. el MASIVO y el correo para el Ing.;
5. el GI y la carpeta;
6. lo suelto, como fichas de Robots sin consola.

Con el mismo código de `tools/`, llamado desde el motor, sin reglas nuevas. No gasta IA:
COOSALUD se contesta con los textos fijos del área (CO-07).

**Lo que no cuadra** (se le dijo):
- Unas 500 de las 707 glosas que listó hoy `recomponer_texto_de_conceptos.py` son de
  COOSALUD (contadas a mano en lo que pegó). Están en la bandeja del motor, traídas de
  DGH, y se contestan en VCO con la planilla del paquete. En el motor podrían contar
  como sin respuesta. Sin comprobar en la base del PC.
- El plan único pide un frente a la vez y ninguno nuevo (PU-01, PU-05); en /prime,
  COOSALUD iba después de PROTEGER (PRI-16).
- Supuestos para la Parte 1: que la cuenta del motor escriba en
  `D:\USUARIO CARTERA\Documents`, y que el ZIP pase por Cloudflare (100 MB como máximo en
  los planes Free y Pro, según su documentación; no probado en este túnel).

**La respuesta de Yesid (03-12):** «lo aprueba y que todo esto no sea aparte que se
integre bien con lo que ya tenemos hoy en el motor» (CO-32), y después «de aca en
adelante te apruebo todo solo saqueme el pr cuando ya tengas todo listo» (G-68): las
seis partes van en un solo PR, cuando estén todas y la batería dé VERDE.

**Lo que se construyó (03-12), todo dentro de «Subir Excel», sin pantallas aparte:**

- **Parte 1, el paquete.** La misma casilla del libro de Cartera recibe el ZIP que se
  baja de VCO. El motor lo organiza en lotes de 300, lo consolida, arma la planilla de
  VCO, la revisa glosa por glosa contra el portal y con el lector del robot, y saca los
  plazos (CO-03), las listas, el piloto, la lista de SOPORTES, el Excel de CALIDAD y el
  LEEME.
  - La radicación (CO-04) sale de la hoja que se suba con el ZIP o de los libros de
    Cartera que ya están en el motor; nunca de la de VCO.
  - La factura sin radicación va sin respuesta y se nombra.
  - «Volver a armar» rehace el paquete con otra hoja o con otra fecha, sin subir el ZIP
    otra vez.
- **Parte 2, contestar en VCO.** Desde el paquete, «Mandar el piloto a VCO» lo deja en
  la cola de Lotes de siempre, con la factura piloto del paquete. Cuando se marca «Ya
  revisé en el portal la factura piloto», sale el resto. La página dice cómo va cada
  lote y se pone al día sola mientras el robot del PC trabaja.
- **Parte 3, los OBJECIONES para DGH.**
  - La base de DGH se consigue de dos formas: «Buscar la base en el PC» le pide al robot
    del PC, por la cola de Robots, que la busque en Descargas, el Escritorio y
    Documentos y se la suba al motor; o se sube a mano. Sin base no salen (CO-16).
  - Con la base, el motor arma un OBJECIONES por lote de 300, con los nombres de CO-18 y
    la fecha del cargue (G-01). El verificador de siempre revisa los archivos terminados.
  - El de un lote en ROJO no se descarga (CO-24).
  - Las facturas que no están en la base salen aparte, con cuántas son, cuánto suman,
    qué rango bajar de DGH y su lista (CO-21).
  - «DGH devolvió errores»: se sube el Excel de errores, se escoge el lote y sale otra
    vez el archivo completo (DGH-01). El servicio que DGH dice que la cuenta no tiene se
    completa en otro renglón (CO-24). La factura que DGH dice que ya está objetada sale
    sola. La que DGH «no deja seleccionar» sale solo si el auditor marca la casilla
    (DGH-01, DGH-14).
  - También se puede subir el TXT de facturas ya objetadas (CO-22).
- **Parte 4, el MASIVO para el Ing.** Cuando los OBJECIONES ya entraron a DGH, se sube
  en el paquete el export de SEGUIMIENTO de DGH (con el Oid de cada concepto).
  - El motor arma el MASIVO con el robot de trámites de siempre. La respuesta de cada
    concepto sale de la misma regla de la planilla de VCO y de la misma radicación de
    Cartera (CO-25), que ahora se guarda al armar el paquete.
  - Valor aceptado 0 (CO-28) y de a 400 facturas por archivo (CO-27). La calidad a
    tiempo va dentro del lote sin respuesta médica (CO-29), salvo que el auditor escriba
    el texto (P-10).
  - Cada archivo terminado se vuelve a leer: las 38 columnas, el Oid lleno y sin
    repetir, la fecha, el 0 y los códigos. El de un archivo en ROJO no se baja.
  - El correo para el Ing. sale listo para copiar (CO-30), con el mismo formato del
    MASIVO del Ing. que ya tenía el motor.
  - **P-300 a medias:** el MASIVO dice cuántos de sus conceptos están en la bandeja del
    motor y cómo van, pero no escribe la respuesta en ellas. La bandeja guarda un escrito
    por glosa, y en COOSALUD la respuesta cambia según el tipo de cada concepto (TA, SO,
    CO, CL). Escribirla bien es otro trabajo, concepto por concepto, y no se hizo a
    ciegas.
- **Parte 5, el GI y su carpeta (CO-31).** Cuando terminan las ventanas de VCO, se
  escribe en el paquete el GI que dio Cartera, y se usa tal cual (G-19).
  - El motor arma el Excel de entrada del robot del GI, como el de las 808 facturas del
    09-11: una fila por factura contestada en VCO, con la radicación de Cartera (CO-04),
    la fecha de la última glosa, el valor, el código que fue a VCO y, si ya se subió el
    export de SEGUIMIENTO, el CONSECUTIVO DGH. La factura sin radicación no va: no se
    contestó.
  - «Armar la carpeta del GI en el PC» le pide al robot de siempre
    (`armar_gi_notificacion.py`), por la cola de Robots, que baje ese Excel, ponga el GI
    y arme la carpeta: SOPORTES con los pantallazos de cierre de VCO, y el PDF.
  - Al terminar, el robot le sube al motor el control. La página dice dónde quedó la
    carpeta, cuántas facturas tienen pantallazo y cuáles no. A las que no lo tienen no
    se les inventa la fecha.
  - La copia a Z: (P-12) sigue a mano: el robot no escribe en Z:.
  - La página nombra la carpeta y dónde quedó, sin la ruta completa (PRI-02).
- **Parte 6, lo suelto.** Lo que se corría en la consola ahora tiene su ficha en el
  Centro de robots, con sus casillas:
  - «Facturas de COOSALUD por régimen» (`clasificar_regimen_coosalud.py`);
  - «¿Se subió, y en qué GI?» (`buscar_gi_facturas.py`), que solo busca y muestra;
  - «Índice de soportes COOSALUD: agregar meses» y «… revisar antes del portal»
    (`indice_soportes_coosalud.py`). Desde la ficha, el índice siempre conserva lo que
    ya tenía; rehacerlo desde cero sigue siendo cosa de la consola.
  - El MASIVO de facturas sueltas ya tenía su ficha («Trámites masivos en DGH»).
  - Lo que encuentran los que solo muestran sale en «Ver registros».
- **La copia en el PC (CO-02).** «Guardar en el PC», arriba en el paquete, le pide al
  robot del PC que deje todo junto en Documentos, en «COOSALUD <fecha del cargue>»: el ZIP
  de VCO, lo que se entrega (en la carpeta del paquete, no en una subcarpeta), la base de
  DGH, los OBJECIONES, el MASIVO y el Excel del GI.
  - Se puede pedir otra vez cuando el motor arme algo más. Lo que está igual no se toca;
    si un archivo cambió, el de antes queda con «(anterior …)» en el nombre. No borra
    nada.
  - Si la carpeta de esa fecha es de otro paquete, o se armó a mano, usa
    «COOSALUD <fecha> (2)».
  - Hace falta: el motor guarda solo los últimos 30 paquetes y borra los más viejos.
  - El motor no tiene «Ajustes» para carpetas. La carpeta se cambia en la ficha
    «Paquete COOSALUD a Documentos» del Centro de robots.
- Todo usa el código de los robots de `tools/`, llamado desde el motor: no hay reglas
  copiadas ni nuevas, y no se gasta IA.

**Cómo se probó.** Con un paquete armado a propósito, de 4 facturas en 2 zips: los
servicios del motor, sus rutas y la página, esta última también en un navegador de
verdad (se sube el ZIP, se arma con la hoja, se manda el piloto, se sube la base y se baja
el OBJECIONES, se arma el MASIVO y se pide el GI). Las cuatro fichas de lo suelto se probaron con una
factura cada una, corriendo el robot de verdad como lo corre el agente del PC. El robot
de la base y el del GI se
probaron con un motor de mentiras que les da lo suyo y recibe lo que suben. Además, el
robot del GI de verdad leyó el Excel que arma el motor y el control volvió al motor. Siguen pasando las 367 pruebas del consolidado de COOSALUD.
**Falta el caso real** (mandamiento 12): un ZIP de VCO de verdad, con su hoja de Cartera
y su base de DGH, en el PC.

**Fusionado el 03-12 en el PR #1398**, con la batería en VERDE (36.463 pruebas bien). La
primera vuelta salió en ROJO por un solo número: la P-299, que otro chat ya había tomado
el 02-12; la de esta propuesta pasó a P-302. Los chequeos de GitHub no corrieron, por la
facturación de la cuenta.

#### PENDIENTE

- **La copia de la carpeta del GI a Z: (P-12):** sigue a mano. La ruta del mes no está
  confirmada como regla.
- **P-300, escribir en la bandeja:** que las glosas de COOSALUD de la bandeja queden
  respondidas con la respuesta de VCO, concepto por concepto. Hoy el MASIVO solo las
  cuenta. Falta diseñar cómo guarda la bandeja una respuesta distinta para cada concepto
  de la misma glosa.
- **«Ajustes» para la carpeta del PC (CO-02):** la propuesta decía que la carpeta se
  cambia en Ajustes, y el motor no tiene esa sección. Por ahora se cambia en la ficha del
  Centro de robots; desde el paquete, «Guardar en el PC» usa la de CO-02.
- **Sin comprobar en el PC:**
  - si un ZIP de 800 facturas pasa por Cloudflare (100 MB de tope);
  - si la cuenta del motor puede escribir en `D:`;
  - cuánto tarda el robot de la base la primera vez con las bases grandes (lee cada base
    entera; la ficha le da 90 minutos).

#### LO QUE SIGUE

- El primer paquete real por «Subir Excel», en el PC (mandamiento 12): el próximo ZIP de
  VCO con su hoja de Cartera. Mirar la planilla y su verificación, el piloto, la base de
  DGH y «Guardar en el PC».

#### CHANGELOG

- `docs/ARQUITECTURA_COOSALUD_EN_EL_MOTOR.html`: la propuesta, copia de la página.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-302 (se anotó como P-299, que otro chat ya había
  tomado el 02-12; la batería lo marcó en ROJO), P-300, CO-32 y G-68; y cómo quedaron las
  partes, marcado «lo propuso Claude» (P-300 a medias, el GI, CO-02 y lo suelto).
- `docs/CONTEXTO_COOSALUD.md`: la sección 3.0, el paquete en el motor paso a paso.
- `PROYECTO.md` (11, Bot COOSALUD) y `tools/README_indice_soportes_coosalud.md`: el
  paquete en el motor y las fichas del índice.
- `app/services/paquete_coosalud.py` (nuevo): el paquete (Parte 1), `mandar_a_vco`
  (Parte 2), `armar_objeciones`, `pedir_objeciones`, `pedir_base_al_pc`,
  `recibir_base_del_robot` y `vista_de_objeciones` (Parte 3), y `armar_masivo`,
  `pedir_masivo` y `vista_del_masivo` (Parte 4), y `excel_del_gi`, `pedir_gi`,
  `recibir_gi_del_robot` y `vista_del_gi` (Parte 5), y `zip_para_el_pc`,
  `pedir_copia_al_pc` y `vista_al_pc` (la copia en el PC, CO-02). Los trabajos largos corren por
  detrás con `_por_detras`; la radicación del paquete queda en `RADICACION.json` y lo de
  cada factura en `FACTURAS.json`.
- `tools/respuesta_tramites_dgh.py`: `armar_masivo`, sacada de `procesar` sin cambiar lo
  que hace (`procesar` sigue diciendo lo mismo en la consola).
- `app/api/routers/entrada_unica.py`: las rutas del paquete
  (`/procesos/{id}/paquete…`, con `…/objeciones` y `…/masivo`) y, con la llave del agente,
  `/agente/procesos/{id}/facturas`, `/agente/procesos/{id}/base-dgh`,
  `/agente/procesos/{id}/excel-gi`, `/agente/procesos/{id}/gi` y
  `/agente/procesos/{id}/al-pc`; y la del gestor `/procesos/{id}/paquete/al-pc`.
- `app/services/lotes_service.py`: `crear_lote(..., factura_piloto=)`.
- `app/services/procesos_entrada.py`: `crear(..., tipo_archivo=)`.
- `app/services/bots_hus.py`: las fichas «coosalud-base-dgh» y «coosalud-gi», y las de lo
  suelto: «coosalud-regimen», «buscar-gi», «coosalud-indice-armar» y
  «coosalud-indice-revisar»; y «coosalud-paquete-al-pc» (CO-02).
- `app/services/objeciones_dgh_service.py`: la ficha «VCO (acta del portal)» dice que el
  paquete se sube en «Subir Excel».
- `tools/consolidar_coosalud.py`: `consolidar_lote`, `escribir_consolidados`,
  `escribir_respuestas`, `filas_de_la_hoja_control` y `armar_lote`, sacadas de `main` sin
  cambiar lo que hace.
- `tools/al_motor.py` (nuevo): cómo habla un robot del PC con el motor (la llave del
  agente, presentarse como navegador ante Cloudflare, bajar y subir archivos).
- `tools/filtrar_base_dgh.py`: `--proceso N` (la lista sale del motor y la base vuelve al
  motor).
- `tools/paquete_coosalud_al_pc.py` (nuevo): baja del motor el paquete y lo deja en
  Documentos (CO-02), sin borrar nada.
- `tools/armar_gi_notificacion.py`: `--proceso N` (el Excel sale del motor y el control
  vuelve al motor; lo de siempre, sin `--proceso`, no cambia).
- `static/v2/v2-entrada.js` y `static/v2/v2.css`: la vista del paquete, VCO, OBJECIONES,
  el MASIVO con su correo y el GI con su carpeta.
- Pruebas: `tests/test_services/test_paquete_coosalud.py`,
  `tests/test_api/test_subir_excel_paquete_coosalud_api.py`,
  `tests/test_frontend/test_subir_excel_paquete_coosalud.py`, y las del robot de la base,
  del robot del GI, del catálogo de robots y del lector de pesos.
- `tests/test_api/test_bots_coosalud_sueltos.py` (nuevo): una factura de cada ficha de lo
  suelto, con el robot de verdad.
- `tests/test_frontend/test_subir_excel_quitar_un_proceso.py`: lleva a node la marca del
  paquete (`esPaquete`), que la tabla de procesos usa desde la Parte 1.
