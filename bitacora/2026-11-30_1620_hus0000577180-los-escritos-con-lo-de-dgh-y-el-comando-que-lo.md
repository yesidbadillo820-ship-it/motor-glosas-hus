### HUS0000577180: los escritos con lo de DGH, y el comando que los pone en el motor (30-11)

**Qué pidió Yesid.** Tres mensajes seguidos, con la glosa #9451 de SALUD MIA:
- «corrige el dictamen de la HUS0000577180», con la pantalla de la bandeja;
- con el trámite de objeción de DGH y los 11 soportes: «NECESITO COLOCAR EN EL MOTOR ESA
  RESPUESTA QUE LA MEDICO DIO EN DGH BUSCAR ESOS SOPORTES QUE MENCIANAN Y ENVIAR EL CORREO
  CON YA TODO LISTO»;
- «EN LUGAR DE YO COLOCARLE ESE ESCRITO A MANO LO PUEDES COLOCAR DIRECTAMENTE EN EL MOTOR
  CON UN CODIGO DE UNA VEZ».

**Lo que había.**
- El dictamen del 17-11 (varios códigos) y los 5 de «Analizar todos» del 30-11 traían
  defectos:
  - normas atribuidas a cosas que no dicen: Res. 2284 anexo técnico 3, Decreto 4747
    art. 22 y Ley 1438 art. 105;
  - el SO0801 decía que el PDX trae las 7 glucometrías, y no las trae;
  - el CL0701 lo escribió la IA, cuando en las CL va la respuesta de la médica (MG-26);
  - el SO5801 quedó NO LISTO por una página que el motor no halló en Y:.
- «Corregir a mano» solo cambia el primer escrito de un dictamen de varios códigos. Para
  corregirlos todos hay que analizar cada concepto («Analizar todos») y corregir cada uno.
- **El trámite de DGH N.º 197736** (objeción 198350), confirmado el 19-11 por LPDC, ya
  tenía la respuesta de cada concepto:
  - FA0101, SO5801, FA0802 y las cinco SO0801: RE9901, $ 0 aceptado;
  - CL0701, la médica: RE9801, acepta $ 12.940 («orden médica del 10 de octubre: 1 ampolla
    cada día; se administra día 10 y 11, total 2 ampollas»).

**Los folios, comprobados en los PDF radicados:**
- **FA0101:**
  - la epicrisis 128845 (EPI, pág. 1): ingreso el 8/10/2026 a las 8:50 a. m., egreso el
    11/10/2026 a las 2:16 p. m.;
  - la hoja de urgencias (HAU, pág. 3): el plan del 8/10 es hospitalización en urgencias
    ginecoobstétricas.
  - Son los días 8, 9 y 10, como dice el trámite (Decreto 2423/96, art. 47, parágrafo 2).
  - El PDE, pág. 12: SALUD MIA autorizó solo los días 8 y 9.
  - El PDE, págs. 49 y 50: el 13/10 el HUS pidió la estancia del 8 al 11 y los
    procedimientos, y lo mandó por correo ese día.
- **SO5801:**
  - la descripción quirúrgica (DQX, págs. 2 y 3): histerectomía total y salpingectomía
    izquierda y derecha. Registra como ejecutados el 684003 y el 662201.
  - En la homologación del motor, la salpingectomía es del grupo quirúrgico 7 (CUPS 665001,
    SOAT 11201) y lo facturado del grupo 6 (662201, SOAT 11242). Es el mismo argumento del
    trámite.
- **FA0802:**
  - la factura (FEV, pág. 2): el 898201 dos veces y el 898241 una;
  - la DQX, pág. 3: «se envía útero y anexos para estudio de patología»;
  - la historia clínica (HEV, págs. 63 y 64): las dos solicitudes de patología.
  - El trámite dice que el 898241 es del útero y los dos 898201 son de las trompas.
- **SO0801:**
  - la FEV, pág. 3: 7 glucometrías facturadas;
  - la HEV, pág. 27: la orden («en ayunas y 1 hora después de cada comida»);
  - la HAM, pág. 8: 3 tiras usadas el 10/10.
- **CL0701:**
  - la FEV, pág. 1: 3 ampollas a $ 12.940;
  - la HAM: dos aplicadas;
  - cuadra con lo que aceptó la médica.

**Qué se hizo:**
- **Los 5 escritos**, uno por concepto, en un archivo para el comando
  (`escritos_HUS0000577180.json`, se le entregó a Yesid; no va al repositorio).
  - Llevan la posición del trámite de DGH y los folios.
  - No repiten el diagnóstico de la paciente: es un dato sensible y no hace falta para
    defender.
  - Pasaron por la misma revisión de «Corregir a mano»: los 5 salen LISTO. El CL0701
    sale LISTO solo con la aceptación parcial hecha.
- **El comando**, mandado suelto para correr desde Descargas: `poner_escritos_a_mano.py`,
  con `_dinero.py`.
  - Entra por la página con el usuario del motor y pone cada escrito por la misma ruta
    del botón «Corregir a mano».
  - Antes comprueba que cada glosa sea de esa factura y de ese código. El texto de la
    médica espera a que esté hecho «Aceptar parcial» por $ 12.940.
  - El 30-11 a las 16:49 quedaron LISTO el FA0101, el SO5801, el FA0802 y el SO0801 (este,
    también en sus otros 4 renglones). El CL0701 quedó esperando el «Aceptar parcial».
  - **No quedó en el repositorio.** Ese mismo día otro chat hizo el mismo comando con la
    HUS0000566818: `tools/pegar_escritos_en_el_motor.py`, PR #1330, ya fusionado. Trabaja
    directo en la base del PC y no pide clave. Se dejó ese, para no tener dos.
  - Ese comando no toca la glosa que aceptó plata. El CL0701 se termina con la copia
    suelta o con «Corregir a mano».
- **El aviso de la ubicación que se quedaba pegado** al corregir a mano (el del SO5801).
  - Este chat lo arregló, pero mientras tanto otro chat hizo el mismo arreglo con la
    HUS0000566818 de SALUD TOTAL (PR #1328, ya fusionado).
  - Se dejó el de #1328 para no duplicar código, y aquí solo quedó el caso del SO5801
    como prueba.
- **MG-31 en el registro:** los escritos se ponen con un comando, no a mano.

**Lo que no cuadra (se le avisó a Yesid):**
- **El plazo:** la bandeja dice «vence 30/11/2026», y el renglón, «2 días». Por la Ley 1438,
  art. 57 (15 días hábiles desde el 10-11, con los festivos del 2 y el 16), da el
  2-12-2026.
- **Las 7 glucometrías:** en los PDF radicados no están los resultados.
  - La tabla de enfermería dice «NO».
  - Hay órdenes, las 3 tiras del 10/10 y un solo valor (90, HEV pág. 93).
  - El trámite dice «se anexa registro de las 7»: ese registro hay que adjuntarlo al
    correo.
- **El PDX no es el informe de patología:** trae una ecografía obstétrica del 8/10. El
  informe de patología no está radicado. Si la entidad lo pide, hay que sacarlo de
  Patología.
- **El contrato:** los dos de SALUD MIA vencieron el 31-05-2026. Los escritos no afirman
  ninguno. El SOAT se cita como supletorio (MG-06).

#### PENDIENTE

- En «Analizar glosa»: «◐ Aceptar parcial» por $ 12.940 en el CL0701, y analizar ese
  concepto. Después, volver a correr la copia suelta desde Descargas
  (`py "$d\poner_escritos_a_mano.py"`): los cuatro que ya están no cambian, y pone el de
  la médica.
  - La primera prueba no entró: el motor contestó «Email o contraseña incorrectos». El
    comando entra igual que la página (iaglosassinac.help llega al mismo motor del PC,
    puerto 8080). En la segunda vuelta sí entró.
- ~~Que `tools/pegar_escritos_en_el_motor.py` ponga también la respuesta de la médica que
  acepta (MG-26)~~: se hizo en este mismo chat
  (`bitacora/2026-11-30_1704_el-comando-de-escritos-pone-lo-que-acepta-la-medica.md`).
- «Marcar radicada» → «La plataforma no deja: enviarla por correo», con el PDF y el
  registro de las 7 glucometrías.
- Grabar el papel en el juego dorado con `--salida` (regla del 26-10).

#### LO QUE SIGUE

- Enviar la respuesta a SALUD MIA ya: según la bandeja vence hoy.

#### CHANGELOG

- `poner_escritos_a_mano.py` (suelto, no está en el repositorio): entra al motor
  (`/token`), comprueba cada glosa (`GET /glosas/{id}`) y pone el escrito
  (`POST /glosas/{id}/escrito-a-mano`). Tuvo 23 pruebas con un motor falso y pasó la
  batería completa antes de mandarlo. Se retiró del PR al fusionarse el #1330.
- `tests/test_services/test_la_ubicacion_no_hallada_se_vuelve_a_mirar.py`: el SO5801 de la
  HUS0000577180 contra el arreglo de #1328 (4 pruebas).
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-31.
