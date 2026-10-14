### Importar recepción: lo que la revisión en contra encontró en la página nueva (14-10)

Rama `wip/recep-pagina-arreglos`, encima de `wip/recep-pagina`. La revisión
en contra de la página nueva de recepción encontró cinco cosas. Las cinco se
comprobaron primero y después se arreglaron:

- **El botón «Retomar la IA» no desaparecía nunca.** Ofrecía también las
  glosas que el motor ya había dejado en «requiere soportes» o «pendiente
  manual». Al relanzarlas, el filtro gratuito las devolvía igual sin llamar a
  la IA: toda glosa de $2.000.000 o más pasa siempre al gestor. El aviso
  prometía créditos y minutos que no se gastaban.
  - Ahora esas glosas no se mandan a la IA. Salen aparte en la línea:
    «41 sin respuesta (11 esperan soportes o al gestor)».
  - El gestor las relanza una por una con «Re-analizar con IA» cuando sube
    los soportes.
  - Comprobado con el Excel real de la #12: 41 glosas con el letrero, 11 de
    ellas de $2M o más. Con la IA simulada, la primera vez que se retoma van
    31 a la IA y 11 al gestor. Después el botón ya no sale.
- **Un Excel sin glosas se quedaba en LISTO para siempre.** Un Excel dañado o
  con la hoja equivocada no trae glosas. La página decía «el correo no salió»
  y culpaba a un reinicio del motor que no hubo.
  - Ahora queda en el estado nuevo `SIN_GLOSAS` y la pantalla dice «✗ sin
    glosas: revise el archivo», con el error que dejó la lectura.
  - Las importaciones viejas que siguen en LISTO con 0 glosas salen igual.
- **Al retomar una importación ya enviada, nada decía que la IA trabajaba.**
  Ahora, junto a «✓ correo enviado», sale «IA trabajando…».
- **Dos importaciones con las mismas glosas podían lanzar dos lotes.** Pasa
  cuando el mismo Excel se sube dos veces.
  - Ahora el registro sabe qué glosas lleva cada lote, y «Retomar la IA» no
    repite las que ya trabaja otro.
  - Si todas están en el otro lote, la página contesta «Esas glosas ya las
    está trabajando la IA en la importación #12».
- **Las cuentas no cuadraban con glosas borradas (papelera).** Ahora la línea
  dice «· N borradas (papelera)», y con respuesta + sin respuesta + borradas
  da el total.

De paso se vio otra cosa, que no es de este frente y no se tocó. Al volver a
leer el Excel-respuesta de la #12, el importador saca 41 errores «fechas
VENCE/RECEPCION inválidas», uno por cada renglón de DEVOLUCIONES.

#### PENDIENTE

Preguntas para Yesid. Hasta que conteste, se aplica lo que dice cada una.

- **Retomar al arrancar.** Cuando el motor arranca, ¿retoma solo la IA de las
  importaciones que quedaron a medias, o sólo con el botón? Retomar solo
  gasta créditos sin que nadie lo pida. Mientras tanto, sólo con el botón.
- **Tope de 3 horas.** ¿Le sirve el tope de 3 horas que espera el
  autodespliegue antes de cortar un lote?
- **«YA» corta el lote.** `autodeploy_motor_local.cmd YA` (el camino de
  rutina, G-09) espera como máximo 3 minutos y corta el lote de recepción sin
  avisar en pantalla. `ACTUALIZAR_PAGINA.cmd` lo corta sin preguntar. ¿Se
  avisa en la consola y se deja escrito en G-09? No se tocó ningún `.cmd`.
- **Las que esperan soportes.** ¿El botón debe relanzar también las que ya
  tienen soportes en el servidor (menores de $2M)? Hoy se hace una por una
  con «Re-analizar con IA».
- **Las cerradas con el letrero.** ¿Está bien que el botón deje por fuera las
  glosas cerradas que todavía tienen el letrero?

#### LO QUE SIGUE

- Probar en el PC con la importación #12:
  - debe decir «41 sin respuesta»;
  - «Retomar la IA» debe mandar unas 30 a la IA;
  - las 11 de $2M o más deben quedar «esperando soportes o al gestor»;
  - después, el botón ya no debe salir.

#### CHANGELOG

- `app/services/lotes_recepcion.py`:
  - `ESTADOS_QUE_SE_RETOMAN` queda en RADICADA, EN_REVISION y BORRADOR, y se
    agrega `ESTADOS_QUE_ESPERAN_AL_GESTOR`.
  - El registro guarda los ids de cada lote, y se agrega `glosas_ocupadas()`.
  - El historial devuelve tres campos nuevos: `esperan_gestor`,
    `ya_no_existen` y `motivo_sin_glosas`.
  - `retomar_ia()` salta las glosas de otro lote, y da 409 nombrando la otra
    importación si son todas.
- `app/api/routers/glosas.py`:
  - Un Excel sin glosas queda en `SIN_GLOSAS`.
  - El lote anota sus ids.
  - El 409 de `retomar-ia` dice cuál es la otra importación.
- `app/services/auto_responder_service.py`: `procesar_lote_y_enviar_excel`
  anota los ids del lote.
- `static/importar-recepcion.html`:
  - nueva insignia «sin glosas»;
  - «la IA se detuvo» sólo si le quedan glosas a la IA;
  - «IA trabajando…» con cualquier estado;
  - la línea con «esperan soportes o al gestor» y «borradas».
- Pruebas nuevas: `tests/test_api/test_recepcion_la_pagina_no_promete_lo_que_no_hace.py`.
  - Son 14, y las 14 fallaban antes del arreglo.
  - Las de la pantalla corren el JavaScript de verdad con Node.
