### Lo pendiente de Informes: la fecha del escrito, la fecha de radicado y la corrección del clic (11-11)

**Lo que pidió Yesid el 11-11-2026,** con las dos consultas del clic ya corridas en el
PC: «bueno arregla y corrige lo pendiente y sigue con el siguiente boton y sigue con el
boton de analizar glosa».

Aquí va lo primero: lo pendiente. Lo que se hizo por recomendación de Claude quedó
anotado así en el registro (PN-32), no como decisión de Yesid.

**1. El motor ya anota la fecha en que escribe una respuesta (P-194).**
- **Cómo estaba.** Cuando el motor contestaba una glosa solo (al importar, o con
  «Rehacer la IA»), dejaba el escrito y el estado, pero no la fecha. En el PC, 100
  glosas respondidas no tenían ninguna.
- **Lo que se hizo.** La anotan los tres caminos que escriben una respuesta: el texto
  fijo, la copia de una glosa gemela y la IA. También el texto fijo cuando lo ponen el
  rescate de las 6 a. m., el lote de texto fijo o el piloto automático.
- **Un letrero no es un escrito.** «Requiere soportes» y «pendiente de análisis
  manual» no llevan fecha. Si al rehacer una glosa pasa de escrito a letrero, se le
  quita la fecha del escrito que ya no está.
- **Lo que cambia a la vista.** En Inicio, «las normas más citadas» y «el caso del
  mes» empiezan a contar lo que contesta el motor solo. La ficha dice cuándo se generó.
- **Lo que no cambia.** Volver a subir la recepción decide igual que antes si una
  glosa ya se trabajó (se comprobó caso por caso).
- **Las que ya estaban contestadas se quedan sin fecha.** No se inventa.

**2. El candado de «escrito desactualizado» ya no frena los textos fijos.**
- Al revisar lo anterior salió algo que no se sabía: esa fecha también la usa un
  candado. Si se cargan tarifas nuevas de una entidad después de escrita una
  respuesta, el motor la marca «desactualizada» y **no la deja radicar** hasta
  re-analizarla.
- Ese candado frenaba también las extemporáneas y las ratificadas, que se contestan
  con un texto fijo que no cita ninguna tarifa. Casi no se notaba, porque las
  respuestas automáticas no tenían fecha.
- **Lo que se hizo.** Un texto fijo de extemporánea o de ratificada ya no se
  desactualiza por tarifas. Si el escrito dice que no hay contrato y sí lo hay, sigue
  avisando.
- **Ojo.** Las demás respuestas automáticas, desde hoy, sí quedan cubiertas por el
  candado, como ya pasaba con las hechas en Analizar. Si se cargan tarifas de una
  entidad, sus respuestas automáticas escritas antes (y sin radicar) van a pedir
  re-análisis antes de radicarse por el motor.

**3. La fecha de radicado la pone el motor cuando el robot confirma (P-192, una parte).**
- **Cómo estaba.** Solo la ponía el botón «Marcar radicada». En el PC, de 8.019 glosas
  ninguna la tenía, y por eso Gestión no puede decir cuántas se contestaron a tiempo.
- **Lo que se hizo.** Cuando el robot de «Radicar respuestas en portales» (COOSALUD,
  SIMED o MUTUAL) trae el número de radicado del portal, la glosa queda con su fecha.
  También cuando una persona verifica en el portal que sí quedó radicada.
- Si alguien ya la había marcado a mano, vale esa fecha: no se pisa.
- **Lo que falta** (sigue en P-192): el envío por factura de MUTUAL avisa por factura,
  no por glosa; lo que se sube por fuera de esa pantalla no le avisa al motor; y las
  glosas que ya están en el PC siguen sin fecha.

**4. La herramienta para corregir lo que dejó el clic de «Auto-balancear» (P-193).**
Corre en el PC. Sin opciones solo lee, y muestra solo cuentas: ni nombres ni correos.
En PowerShell, con la sesión normal, después de que el PC tome este cambio:

```
cd C:\motor-glosas\repo

# 1) Ver qué hay (no cambia nada)
.\venv\Scripts\python.exe tools\corregir_clic_auto_balancear.py

# 2) El nombre del gestor: primero UNA glosa, mirarla, y después las demás
.\venv\Scripts\python.exe tools\corregir_clic_auto_balancear.py --nombres --piloto
.\venv\Scripts\python.exe tools\corregir_clic_auto_balancear.py --nombres --arreglar

# 3) Las 12 que no quedaron en gestores: a qué gestor van lo dice Yesid
.\venv\Scripts\python.exe tools\corregir_clic_auto_balancear.py --pasar-a correo@del.gestor --piloto
.\venv\Scripts\python.exe tools\corregir_clic_auto_balancear.py --pasar-a correo@del.gestor --arreglar
```

- **Los nombres:** pone el nombre de la cuenta donde el botón dejó el correo. Si el
  correo no tiene cuenta, no se sabe cómo se llama esa persona: esa glosa se deja y se
  cuenta aparte (en el PC son las 4 del correo sin cuenta).
- **Las 12:** solo se pasan a una cuenta activa de gestor. Con cualquier otra cosa no
  mueve nada y dice por qué.
- **El piloto** cambia una sola glosa y dice cuál (GL-número), para abrirla y mirarla.
- No toca las glosas que alguien haya movido después del clic, ni el escrito, el
  estado o la plata de ninguna.
- Cada cambio queda en el registro de actividad, con lo que había antes. Si algo falla
  a la mitad, no queda nada a medias.

**Cómo se probó.**
- **Con datos armados:** 42 pruebas nuevas. 10 de la fecha del escrito, 7 del candado,
  5 de la fecha de radicado y 20 de la corrección del clic.
- **Primero se vio fallar.** Las de la fecha y las del candado se corrieron contra el
  código de antes: fallaron por lo que tenían que fallar. Después se hizo el arreglo.
- **La herramienta se corrió de punta a punta** en una copia con un clic ficticio de
  100 glosas: ver, piloto de nombres, los demás nombres, piloto de pasar, pasar las
  demás, y el intento de pasar a una cuenta que no es de gestor. Quedaron 84 nombres
  corregidos y 21 glosas pasadas, cada una con su renglón en el registro de actividad.
- **Batería completa del proyecto: VERDE** (27.172 pruebas pasaron, 55 se saltaron y
  ninguna falló; 12 minutos y medio).
- **Lo que no se pudo probar aquí** (mandamiento 12): la herramienta contra la base del
  PC. Por eso arranca con el piloto de una glosa.

**Lo que no cuadra, dicho de una vez.**
- **El candado de las tarifas mira solo 80.** Revisa las primeras 80 tarifas cargadas
  después del escrito, de cualquier entidad. Con un tarifario grande puede no avisar.
  No se tocó (quedó en P-194).
- **Ese candado frena todas las respuestas de la entidad, no solo las de tarifas.** Una
  respuesta de soportes o de facturación también pide re-análisis si se cargan
  tarifas. Si debe ser así o solo para las de tarifas, lo decide Yesid (P-194).
- **El contestado automático sigue sin dejar un movimiento por glosa** en el registro
  de actividad. Ahora queda la fecha, pero no quién ni qué camino. No se pidió.

#### PENDIENTE

- **P-193:** correr la herramienta en el PC (ver, piloto, arreglar) y que Yesid diga a
  qué gestor van las 12.
- **P-192:** lo que falta de la fecha de radicado (MUTUAL por factura, lo que se sube
  por fuera, las glosas que ya están).
- **P-194:** si el candado de las tarifas frena todas las respuestas de la entidad o
  solo las de tarifas, y el tope de 80.
- **P-190 y P-191** siguen esperando sus respuestas.

#### LO QUE SIGUE

- El siguiente botón del menú después de «7 · Informes», y después «Analizar glosa»
  (pedido de Yesid del mismo día).

#### CHANGELOG

- `app/services/auto_responder_service.py`: `_anotar_la_fecha_del_escrito` en el texto
  fijo, la glosa gemela y la IA; `_quitar_la_fecha_del_escrito` en los dos letreros.
- `app/services/texto_fijo_detector.py`: `aplicar_texto_fijo_si_corresponde` anota
  `dictamen_generado_en` donde escribe el texto.
- `app/services/dictamen_stale.py`: la regla por fecha de `motivo_stale` no aplica a
  los textos canónicos de extemporánea y ratificada.
- `app/services/radicacion_eps.py`: `confirmar_radicada` pone `radicado_en` en la glosa
  si estaba vacío.
- `app/services/correccion_auto_asignar.py` (nuevo): `diagnostico`, `corregir_nombres`
  y `pasar_a_un_gestor`. `tools/corregir_clic_auto_balancear.py` (nuevo): el comando.
- Pruebas nuevas: `tests/test_services/test_el_contestado_automatico_anota_la_fecha.py`
  y `test_correccion_del_clic_auto_balancear.py`. Ampliadas:
  `tests/test_services/test_dictamen_stale.py` y `tests/test_api/test_radicacion_eps.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: PN-32, y lo que se hizo y lo que falta en P-192,
  P-193 y P-194.
