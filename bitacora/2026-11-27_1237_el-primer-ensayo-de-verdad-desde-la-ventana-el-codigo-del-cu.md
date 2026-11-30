### El primer ensayo de verdad desde la ventana: el código del cuadro y la «respondida» (27-11) (Claude Code)

Yesid, a las 12:28, con el PR #1302 ya fusionado: abrió la HUS0000580849 (FOMAG) en la
Bandeja, «Marcar radicada», escribió el GI-33-5766-2026 y oprimió «🧪 Ensayo sin
guardar». Mandó el pantallazo de la ventana y la consola del agente de bots.

**Lo que sí funcionó (por primera vez con datos de verdad):**
- la ventana pidió la corrida y el agente del PC la tomó (trabajo #47);
- el robot pidió los datos al motor, bajó el PDF de la glosa 9457 y abrió Horus;
- el captcha se resolvió a mano, el login entró, y el robot filtró HUS580849 en PENDIENTES;
- la ventana mostró en su línea lo que pasó.

**Por qué paró, antes de llenar nada:**
1. **«El renglón TA0201 890282 $117.300: el motor no tiene su código de respuesta».**
   - El escrito que iba a escribir traía en su cuadro «CÓDIGO RESPUESTA: RE9901». La
     Bandeja lo mostraba «leído del escrito» y el PDF también lo dice.
   - La copia que contesta el concepto no tenía el código guardado. Las respuestas que
     no decide una persona no lo guardan, a propósito: para la importación, un código
     guardado quiere decir «esto ya lo decidió alguien» (12-11-2026).
   - El robot solo leía el guardado o los dos textos fijos (extemporánea y ratificada).
   - **Arreglo:** el robot toma el guardado; si no hay, el del texto fijo; si tampoco,
     el de la celda del cuadro del escrito, y solo si es un código del manual. Nunca de
     las frases del argumento. Es la misma regla con la que la Bandeja lo muestra desde
     el 30-10.
2. **La glosa está en BORRADOR**, y el libro solo radica lo que está respondida (escudo
   de la V2). El robot lo dijo en la consola; la ventana no lo decía antes del clic.
   - **Arreglo:** la ventana lo dice antes de «Radicar en Horus», deja ese botón apagado
     y trae «✔ Marcar respondida», la misma de la ficha. El ensayo sigue sin necesitarla.
   - Si es un borrador del piloto automático, dice que se libere con «Liberar».

**Cómo se probó:**
- `tests/test_services/test_el_codigo_del_cuadro_para_el_portal.py` (10). Usa el escrito
  que arma el motor para la HUS0000580849 (motor completo, sin IA) en un concepto cuya
  copia no tiene el código, como en el PC: sale con RE9901 y el robot ya no se frena.
  Sin el arreglo, la misma prueba da `'' == 'RE9901'`: es el error del PC.
  - El argumento que nombra otro código no cuenta.
  - Un código que no es del manual no vale.
  - Sin código en ningún lado, el robot sigue sin adivinar.
- `tests/test_services/test_el_robot_desde_la_ventana.py` (40). Lo que falta según el
  estado. En BORRADOR el pedido se frena con el motivo; marcada respondida, pasa.
- `tests/test_frontend/test_marcar_radicada_por_su_canal.py` (14), en el navegador. Una
  glosa de FOMAG en BORRADOR muestra el aviso y «Radicar» apagado. Con «✔ Marcar
  respondida» el aviso se va y «Radicar» se prende.

#### PENDIENTE
- El ensayo otra vez, con el arreglo ya en el PC, para ver el formulario lleno y el
  pantallazo. Después, «✔ Marcar respondida» y «🤖 Radicar en Horus».
- Lo demás sigue como en
  `bitacora/2026-11-27_1154_marcar-radicada-envia-la-respuesta-por-el-canal-de-cada-enti.md`
  (P-263, P-264, la recalificación con `--aplicar`).

#### LO QUE SIGUE
- Fusionar el PR. El PC se pone al día solo; si se necesita ya, en sesión normal:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.
- El agente de bots abierto (`tools\AGENTE_BOTS.cmd`, sesión normal). En la Bandeja:
  HUS0000580849 → «Marcar radicada» → el GI → «🧪 Ensayo sin guardar». Revisar el
  pantallazo y `ENSAYO_FOMAG_HUS580849_lo_que_va.txt` en
  `C:\motor-glosas\repo\data\evidencias_radicacion\`.
- Si el ensayo sale bien: «✔ Marcar respondida» y «🤖 Radicar en Horus».

#### CHANGELOG
- `app/services/codigo_de_respuesta.py`: `del_cuadro_del_escrito` y `para_el_portal`.
- `app/services/respuesta_del_concepto.py`: `renglones_para_el_portal` usa
  `para_el_portal`, en los conceptos y en la glosa sin conceptos.
- `app/services/robot_desde_la_ventana.py`: `lo_que_falta_para_radicar` (`estado`,
  `falta`, `puede_marcar_respondida` en `robot_de_la_glosa`). Modelo en
  `app/models/schemas.py`.
- `static/v2/v2-bandeja.js`: el aviso y «✔ Marcar respondida» en la ventana del robot,
  y «Radicar» apagado mientras falte.
- Pruebas: la nueva del código del cuadro; casos nuevos en las del robot y la pantalla
  (y la glosa en BORRADOR en `tests/test_frontend/navegador/motor_de_la_bandeja.py`).
- Docs: G-63 en `docs/DECISIONES_DEL_AUDITOR.md`, §13 de
  `docs/ARQUITECTURA_V3_PILAR1_RPA.md`, `tools/README_radicar_glosas_fomag.md`.
