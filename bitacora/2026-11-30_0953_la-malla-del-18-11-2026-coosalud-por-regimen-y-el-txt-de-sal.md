### La malla del 18-11-2026, COOSALUD por régimen y el TXT de Salud Total con un renglón partido (30-11) (Claude Code)

Yesid mandó el 30-11-2026 tres documentos: la malla de contratación del 18-11-2026,
el contrato con CLÍNICA REVIVIR S.A. y la carta de inicio del contrato 068-5-200226-26
de la Policía. Dijo «tener presente esta informacion». El motor tenía la malla del
28-07-2026. Va en la rama `opencode/malla-18-11-2026`.

**Lo que dicen los documentos** (lo que se sube a un chat se pierde; aquí queda):
- **Contrato con CLÍNICA REVIVIR S.A.** (NIT 800.153.463-5), por evento, firmado el
  04-11-2026 por doce meses. Revivir remite a sus usuarios al HUS.
  - Tarifas (cláusula octava): SOAT UVB −3 % y las tarifas institucionales del HUS;
    en la Unidad de Quemados, SOAT UVB +15 %; los medicamentos y dispositivos, por
    las resoluciones del HUS; los que no estén en ellas, a costo/(1 − 20 %), sin pasar
    el SISMED.
  - Glosas: «máximo 20 días hábiles» desde la radicación. Agotadas la respuesta y la
    ratificación, una sola conciliación. Las inconsistencias del RIPS no son causal
    de devolución.
  - Revivir suministra los medicamentos de oncología y hematooncología. La radiología
    intervencionista y la angiografía ambulatorias, solo con pago anticipado.
  - **No cuadra:** para las autorizaciones toma como base de cobertura la Res. 5269 de
    2017, que ya no rige.
- **Carta de inicio de la Policía** (Regional de Aseguramiento en Salud No. 5, del
  13-11-2026): contrato interadministrativo 068-5-200226-26, de mediana y alta
  complejidad, desde el 13-11-2026 hasta el 31-03-2027 o hasta agotar
  $ 6.281.000.000 ($ 1.981 millones de 2026 y $ 4.300 millones de 2027).
- **La malla del 18-11-2026** no trae la columna de tarifas.

**Lo que cambió en el motor:**
- **La malla del motor es la del 18-11-2026.** El motor tenía vencidos contratos que
  siguen. Para un servicio posterior a la fecha de cierre vieja, el escrito decía «…
  NO OBRABA ADICIÓN VIGENTE … NO EXISTE TARIFA PACTADA APLICABLE AL PERÍODO Y RIGE
  SUPLETORIAMENTE EL MANUAL TARIFARIO», y eso era falso:
  - prorrogados hasta 2027: COOSALUD subsidiado (30-04-2027), COMPENSAR (03-04-2027),
    NUEVA EPS (31-03-2027), SALUD MÍA, los dos (31-05-2027), y el otrosí 26 del PPL
    (31-07-2027). El contrato del PPL va hasta el 30-11-2026;
  - nuevos: Policía 068-5-200226-26 (desde el 13-11-2026) y 068-5-200171-26
    (oncología, del 09-09 al 15-11-2026), COLMENA CW2366389 (desde el 31-08-2026),
    EVOLUZION de hemoderivados (13-08-2025 al 31-12-2026) y CLÍNICA REVIVIR de
    referencia y contrarreferencia (03-11-2026 al 04-11-2027, con la tarifa de su
    contrato);
  - los contratos de antes se quedan: cubren las fechas en que regían;
  - los nuevos sin tarifa conocida entraron como «TARIFAS PACTADAS», sin factor:
    no se supone ninguna (P-274).
- **La Policía general ya no cae en el contrato de oncología.** Entre el 16-08 y el
  12-11-2026 la Policía general no tiene contrato en la malla, y la de oncología sí.
  Una glosa de la Policía general de septiembre salía con el contrato de oncología.
  Ahora el contrato se busca solo entre los del pagador que más se parece al nombre,
  como ya hacía el párrafo del contrato desde el 13-10.
- **COOSALUD por régimen.** Con la malla nueva, los dos contratos de COOSALUD rigen
  todo 2026. Con la vieja, toda glosa después del 30-04-2026 salía con el
  contributivo, también la de un paciente del subsidiado. Ahora:
  - si el nombre de la entidad dice el régimen («EPS-S», «SUBSIDIADO»,
    «CONTRIBUTIVO»), sale el de ese régimen;
  - si no lo dice, el subsidiado, como antes del 30-04-2026, y la cuenta de tarifa no
    se hace con una fila del otro régimen;
  - de paso, SALUD MÍA contributivo ya no sale con el número del subsidiado.
- **Salud Total: el registro partido del TXT.** La notificación
  `NotificacionGLS_Crt02October2026_1486` trae las dos facturas de SALUD TOTAL que
  vencían hoy: la HUS566818 (411 registros) y la HUS568783 (39), por $ 182.498.641.
  - Un registro venía partido en dos renglones, con un salto de línea dentro del
    nombre del servicio. La pantalla de Salud Total dejaba sin respuesta ese registro
    (625684466, SO3601, $ 710.900) y metía en el archivo un renglón dañado, con
    «710900.00» en el radicado y en la factura.
  - Ahora el motor une el registro. Con el TXT real salen 450 respuestas, todas con
    su código, y ningún renglón dañado.
  - Para hoy, antes de que se fusione: unir esos dos renglones en el Bloc de notas
    (se le dijo a Yesid en el chat).
- **Las pruebas que usaban la malla vieja** se pasaron a la nueva sin cambiar lo que
  prueban:
  - como contrato vencido, SUMIMEDICAL (31-07-2026) en lugar de NUEVA EPS, COMPENSAR
    o COOSALUD subsidiado;
  - la cuenta de COOSALUD con «COOSALUD CONTRIBUTIVO»;
  - el caso M300 (COMPENSAR): ya no es de un contrato vencido. Rige, y la cuenta, que
    favorece a la entidad en $ 572.100, la decide el auditor.
- **La batería completa dio ROJO la primera vez (30-11):** 61 pruebas fallaron y 64
  dieron error, en 27 archivos. Todas usaban como contrato terminado a NUEVA EPS,
  COMPENSAR, COOSALUD subsidiado, SALUD MÍA o el PPL, que con la malla nueva siguen
  vigentes. Se pasaron una por una, sin cambiar lo que prueban:
  - el contrato terminado: SUMIMEDICAL (31-07-2026), la Policía general (el
    068-5-200004-26 terminó el 15-08-2026 y el siguiente empezó el 13-11) o AURORA
    (31-08-2026);
  - las cuentas con el anexo del contributivo de COOSALUD van a «COOSALUD
    CONTRIBUTIVO»;
  - NUEVA EPS ya da su SOAT −20 % claro el 15-09-2026, y el PPL deja de darlo: su
    contrato y su otrosí se cruzan en 2026, como los dos de COOSALUD;
  - la batería «al límite» de la IA (`tools/bateria_ia_casos_5.json`) se volvió a
    generar. Sus casos de borde de contrato usaban NUEVA EPS, COMPENSAR y SALUD MÍA,
    que ahora terminan en 2027: habrían salido servicios de 2027. Ahora el borde es
    el último que ya pasó, y solo cuentan los contratos del mismo pagador (la
    Policía de oncología no es la Policía general).
  - la segunda batería dio 5 en rojo. Una era de tiempos y pasa sola. Las otras 4
    venían de esa batería «al límite»: al volver a generarla cambiaron 35 de sus casos,
    y había pruebas con las respuestas de la IA grabadas para los casos de antes. Esas
    pruebas leen ahora una copia fija de la batería como era cuando se grabaron
    (`tests/test_services/bateria_ia_casos_5_grabada.json`). La de `tools/` queda con la
    malla nueva, para las próximas corridas.

**Salud Total, lo que se le dijo a Yesid para hoy y lo que sigue:**
- Para hoy, con lo que ya existe: la pantalla de Salud Total, «Extemporánea, o de
  fondo si está en términos», con la fecha en que Salud Total recibió cada factura
  (las glosas son del 15-10-2026), y el archivo por FileZilla a `RESPUESTA_GLOSA`.
  Después, «Marcar radicada» de las dos en la Bandeja, con el archivo de evidencia.
- **Lo que no cuadra en los textos de la pantalla:**
  - la SO3601 ($ 170.365.749) dice que el soporte se envía de nuevo, y eso solo
    vale si la factura tope SOAT de verdad le llega a Salud Total;
  - la FA5701 ($ 5.432.900), la FA0601 y la CO06 no contestan lo que dice Salud
    Total, que es que ya está incluido en la estancia o en los derechos de sala;
  - la CO06 cita la Res. 5269 de 2017.
- La medición del libro sin IA que corrió Yesid (`MEDICION_DEL_LIBRO_20261130_0932`)
  le da a SALUD TOTAL 29 grupos: 19 los contesta el motor solo y 10 necesitan la IA,
  entre ellos 5 de la SO3601 ($ 170,9 millones).

#### PENDIENTE
- **Lo decide Yesid (P-274, antes P-272):** la tarifa de los contratos nuevos de la Policía, de
  COLMENA y de EVOLUZION; si se confirman las fechas de REVIVIR y del PPL; y la regla
  de COOSALUD sin régimen (lo propuso Claude).
- **Salud Total, para Yesid:**
  - contestar las dos facturas hoy (arriba);
  - decir cómo le llega a Salud Total el soporte de la SO3601, porque el texto dice
    que se envía de nuevo.
- **Salud Total desde la Bandeja (lo pidió Yesid el 30-11-2026: «la idea es que todo
  quede y que lo puedan hacer desde la bandeja»):**
  - el archivo de respuesta se arma con lo contestado en la Bandeja, en 500 letras
    por renglón y con el código RE de cada respuesta;
  - «Marcar radicada» lo sube a `RESPUESTA_GLOSA` con un robot, con piloto y la
    orden de Yesid;
  - la clave va en el archivo local del PC (aquí las claves no se leen).
- Los anexos 2 y 3 de la Res. 2765 (#54) siguen en la rama
  `opencode/anexos-2-y-3-res2765`, con el lector a medias. Encontró una nota que no
  cuadra: la categoría 49.2.1. (ANOSCOPIA) no se leía porque su renglón empieza con
  «__», y su nota dice «Categoría (45.6.5.)», aunque excluye la 49.2.1.02. Falta
  mirar la imagen de la página 94.

#### LO QUE SIGUE
- Yesid revisa y fusiona el PR de `opencode/malla-18-11-2026`. El PC se pone al día
  solo, o enseguida con `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo). Conviene antes de analizar SALUD MÍA,
  COOSALUD, COMPENSAR o NUEVA EPS.
- Después: Salud Total desde la Bandeja.

#### CHANGELOG
- `app/services/malla_contractual.py`:
  - `FECHA_MALLA` = 18-11-2026 y los contratos de la malla del 18-11;
  - `vigente`: el pagador es el más parecido al nombre, no el más parecido de los
    vigentes ese día; y el régimen, si el nombre lo dice (`_regimen`,
    `_regimen_del_contrato`).
- `app/services/salud_total_service.py`: `registros_del_txt` une los registros
  partidos. Lo usan `procesar_glosas_salud_total` y `leer_notificacion_dict`.
- `static/index.html`: el comentario de la fecha de la malla.
- Pruebas:
  - nuevas: `tests/test_services/test_salud_total_renglon_partido.py` (5), y en
    `test_malla_contractual.py`, la Policía sin contrato general (1) y COOSALUD por
    régimen;
  - a la malla nueva: `test_malla_contractual.py`,
    `test_api/test_consultar_malla_material_y_tarifas.py`,
    `test_api/test_expediente_verificacion.py`,
    `test_la_cuenta_de_tarifa_la_pone_el_motor.py`,
    `test_la_cuenta_soat_con_la_tabla_oficial.py`,
    `test_lo_que_destaparon_las_pruebas_de_estres.py`,
    `test_la_vigencia_del_contrato_sale_de_la_malla.py`,
    `test_lo_que_mostro_la_tanda_3.py`, `test_los_datos_que_faltan_no_son_no_listo.py`,
    `test_bateria_9c39ebc3_revision_textos.py`, `test_bateria_9c39ebc3_avisos.py`,
    `test_sin_fecha_no_se_afirma_el_contrato.py`, `test_verificacion_contractual.py` y
    `test_ronda28_auditoria.py`;
  - después de la primera batería, otros 27: los dos de «sin fecha»
    (`…_revision.py` y `…_la_ia_no_recibe_contrato_ni_tarifa.py`), los cuatro de la
    batería 9c39ebc3 (`contrato`, `bloque1`, `prompt_datos`, `bancota`),
    `test_api/test_revision_g_cifra.py`, `test_api/test_revision_j_soat_pct.py`,
    `test_api/test_malla.py`, `test_api/test_la_aceptacion_ta_no_cita_un_contrato_que_no_rige.py`,
    `test_lo_que_mostro_la_repeticion_del_07_10.py`, `test_lo_que_mostro_la_tanda_2_completa.py`,
    `test_la_tarifa_por_debajo_la_escribe_el_motor.py`,
    `test_coincide_exactamente_solo_con_valor_fijo.py`, `test_la_revision_del_no_listo.py`,
    `test_ficha_vencida_manda_sobre_la_ia.py`, `test_lo_que_mostraron_las_pruebas_a_mano.py`,
    `test_la_plantilla_que_el_freno_bloquearia.py`, `test_la_marca_sin_fecha_no_llega_al_dgh.py`,
    `test_la_fecha_del_servicio_sale_del_rips.py`, `test_el_escrito_no_niega_el_contrato.py`,
    `test_el_anexo_de_coosalud.py`, `test_contrato_confirmado_en_el_dictamen.py`,
    `test_asistente_malla_tool.py` y `test_tools/test_bateria_ia_limite.py`.
- `tools/generar_bateria_ia_limite.py`: el borde «fin» es el último que ya pasó a la
  fecha de la malla, y solo con los contratos del mismo pagador; FILOS y
  RADICADA_DESPUES sin NUEVA EPS, COMPENSAR ni SALUD MÍA. `tools/bateria_ia_casos_5.json`
  vuelto a generar.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-13 (entró la malla del 18-11) y P-274 (se anotó como P-272; el chat del oro tomó
  ese número primero en la rama principal).
