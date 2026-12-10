### Lo que está por vencer, sacado del motor, y el informe de pendientes (04-12)

**04-12-2026.** Yesid preguntó «digame como estamos de facturas a proximas a vencer y como
esta en el motor para radicarlas desde alla», y después «PERO SOLO LAS MIAS LAS DE YESID»
(G-70). Desde la nube no se ve el motor del PC, y solo se le pudo contestar con el libro de
Cartera. Mandó además la captura de la ventana de «Marcar radicada» de la HUS0000568991:
«me salio asi pero no me sale para adjuntarle los archivos». Y pidió: «hazme un informe de
lo que tenemos pendiente y que hace falta».

**1. La ventana de «Marcar radicada» abre sola el renglón donde se adjunta.**

- Qué pasaba: el robot del SIMED encontró la factura ya contestada y dijo «radíquela a
  mano y deje aquí el número». El aviso rojo decía «Adjunte lo que se radicó». Y los dos
  campos estaban dentro del renglón «¿La radicó usted a mano en el portal?», que venía
  siempre cerrado.
- Ahora:
  - el renglón viene abierto cuando el robot ya dejó la factura para una persona, y se
    abre solo cuando el robot termina sin radicarla;
  - si falta el número o la evidencia, el renglón se abre y el cursor queda en el campo
    que falta;
  - al volver a abrir la ventana, dice por qué el robot no la radicó y dónde se deja lo
    radicado a mano.

**2. El comando `tools\POR_VENCER.cmd`.** Solo lee. Guía: `docs/POR_VENCER.md`.

- Lista lo ya vencido y lo que vence en los próximos días. De cada factura dice:
  - los días hábiles que le quedan;
  - cómo va su escrito: sin escrito, sin calificar, LISTO, NO LISTO o cambió después de
    calificarlo, y cuántos renglones tienen ya su respuesta;
  - por dónde se radica desde «Marcar radicada»: correo del motor, robot, archivo de
    Salud Total, o a mano en el portal.
- **Cuáles salen:** las que siguen contra el reloj, con la regla de Vencimientos y de
  Inicio. La respondida que falta radicar sale: es la que está lista para irse.
- **Solo las mías:** con `--gestor YESID` salen las de esa persona. Lo escrito se busca en
  el GESTOR del libro de Cartera, en el nombre del usuario del motor y en su correo. El
  informe dice a quiénes incluyó («Entran las de: …») y avisa si un pedazo de nombre
  coincide con dos personas.
- **Los días:** la cuenta del motor (15 días hábiles desde la recepción) y el VENCE del
  libro de Cartera cuando la glosa lo trae. Manda el que venza primero, y el renglón trae
  las dos fechas cuando son distintas.
- Lo vencido hace mucho no tapa lo que está por vencer: de lo vencido se listan 15, y el
  informe dice cuántas más hay.
- No saca el nombre del paciente ni su documento.

**3. El informe de pendientes.** Se entregó en Word con el membrete de SINAC
(`INFORME_PENDIENTES_04122026.docx`). No se subió al repositorio: es un documento de
trabajo, y lo que dice sale del tablero, de la bitácora y del registro. Trae:

- las 13 facturas de Yesid del libro del 30-11, con su fecha y por dónde sale cada una;
- lo que no tiene constancia de radicación: cinco del libro del 17-11 ($ 102.717.358) y
  las dos de FAMISANAR del 02-12;
- lo que falta probar en el PC: los robots de SIMED y de FOMAG, la primera subida completa
  a Salud Total, COOSALUD y las mediciones;
- lo que espera una decisión suya, lo que está haciendo Claude, los otros frentes y lo que
  espera a Jurídica, a Sistemas y a NUEVA EPS.

**Cuatro errores míos, corregidos antes de entregar:**

1. El gestor se buscaba también en el campo «responsable». En el motor ese campo guarda
   quién movió el estado, no de quién es la factura: habría traído facturas de otros.
2. El gestor se buscaba por parecido, y el informe no decía a quiénes había incluido. La
   regla del motor es estricta (P-237), justo para que a nadie le lleguen las de otro.
   Ahora el informe lo dice siempre.
3. La lista partía de la vista «abiertas» de la Bandeja, que deja por fuera la respondida
   que falta radicar. Lo destapó una prueba. Ahora parte de la regla de Vencimientos.
4. La primera versión del informe de pendientes decía «corte: 3:00 p. m.», y eran las
   10:30 a. m. Se corrigió y se volvió a enviar.

**Cómo se probó:**

- 81 pruebas nuevas del comando y de su cuenta, y 7 de la ventana en el navegador de
  pruebas (con las que había, 26).
- Se comparó con la cuenta de Inicio y de Vencimientos: lo vencido y lo crítico dan lo
  mismo, en número y en plata.
- Se deshizo cada regla, de 38 maneras en el comando y de 6 en la ventana, y las pruebas lo
  notaron todas.
- La guardia de los errores callados encontró un renglón del comando (el que lee la
  fecha). Se reescribió: ya no adivina un año de dos cifras.
- La batería completa, al cierre.
- **Sin comprobar:** en el PC, con la base de verdad. Es el caso real que falta.

#### PENDIENTE
- **En el PC, después de fusionar** (PowerShell normal, sin administrador):
  - `cd C:\motor-glosas\repo`
  - `.\tools\autodeploy_motor_local.cmd YA`
  - `.\tools\POR_VENCER.cmd --gestor YESID`
  - pegar en el chat lo que salga. Mirar que «Entran las de:» traiga solo su nombre.
- Abrir «Marcar radicada» de la HUS0000568991: el renglón «¿La radicó usted a mano en el
  portal?» debe venir abierto. Ahí va el GI-33-5808-2026, el pantallazo del 01-12 y la
  fecha 01/12/2026.
- **Lo propuso Claude y falta que Yesid lo confirme (P-310):** cuáles facturas salen, que
  mande la fecha que venza primero, cómo se busca el gestor, los 10 días y las 15
  vencidas, y el letrero «Si el portal no dio número, puede escribir el mismo GI».
- Del informe, lo que espera a Yesid: decir cuáles facturas ya radicó, los pilotos de los
  robots de SIMED y de FOMAG, y las decisiones P-309, P-304, P-300 y P-295.

#### LO QUE SIGUE
- Con la salida del comando, ir factura por factura: las LISTO se radican; las «sin
  escrito» se analizan primero. La HUS0000578311 de FAMISANAR, con 882 renglones, es la
  más larga.
- Con el bloque C de la medición, el arreglo de velocidad de «⚡ Analizar todos» (P-309).

#### CHANGELOG
- `static/v2/v2-bandeja.js`: `textoParaUnaPersona`, `quedoParaUnaPersona` y
  `mostrarElCampo`; el renglón «¿La radicó usted a mano en el portal?» se abre solo.
- `app/services/por_vencer.py` (nuevo): `lo_que_esta_por_vencer`, `contra_el_reloj`,
  `duenos_de_lo_que_corre`, `los_que_coinciden`, `como_sale`, `dias_habiles_hasta` y
  `ultimo_dia_a`.
- `app/services/bandeja_glosas.py`: `canal_para_la_ventana(..., con_como_va=)` y
  `con_plazo_hasta(dias, hoy=)`. Sin el dato nuevo, hacen lo de siempre.
- `tools/por_vencer.py`, `tools/POR_VENCER.cmd` y `docs/POR_VENCER.md` (nuevos).
- Pruebas: `tests/test_services/test_por_vencer.py`, `tests/test_tools/test_por_vencer.py`
  y más en `tests/test_frontend/test_marcar_radicada_por_su_canal.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-310. `PROYECTO.md`.
