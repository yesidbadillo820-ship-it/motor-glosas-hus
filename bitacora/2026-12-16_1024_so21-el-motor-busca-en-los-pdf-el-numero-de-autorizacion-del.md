### SO21: el motor busca en los PDF el número de autorización del RIPS (16-12) (Claude Code)

Yesid, el 16-12-2026, sobre la HUS0000585496 (SANITAS): «la idea es que esos de soportes
lea realmente los soportes que se tienen identifique que efectivamente este eso que estan
reclamando que no esta cuando no se encuentre por ningun lado o archivo diga esta peticion de
soporte no se encuentra por ningun archivo».

**Qué pasaba.** Esa factura tenía tres glosas SO2103: «el número de la autorización incluido
en el RIPS no corresponde al servicio». El motor buscó para ellas lo mismo que para cualquier
SO, el resultado, la descripción quirúrgica, la hoja de gasto y la hoja de administración. El
escrito nombró esas páginas, que nada dicen de la autorización. Y la IA escribió que el
número «HA SIDO VALIDADO POR EL SISTEMA DE INTEROPERABILIDAD», sin que nadie lo hubiera
mirado.

**Lo que se hizo:**
- **Las SO21 (SO2101 a SO2104) ya no piden la historia clínica.** Piden el RIPS y la
  autorización, que en el HUS va en el PDE (evidencia del envío del trámite) o en el OPF
  (orden o prescripción facultativa). El motor ya no cita para ellas el soporte genérico de
  las SO.
- **El motor lee del RIPS el número de autorización de cada servicio objetado** y lo busca
  en el texto de los PDF radicados de la factura. Usa los mismos PDF que ya leía para la
  glosa, sin abrir nada más.
  - **Si está en el PDE o en el OPF**, el escrito lo nombra: «LA AUTORIZACIÓN NÚMERO … OBRA
    EN EL ARCHIVO PDE_…, PÁGINA n, DE LOS SOPORTES RADICADOS CON LA FACTURA». Si esa página
    no nombra el código del servicio, «Revise» pide confirmar que es la de ese servicio.
  - **Si no está en ninguno**, el escrito la ofrece («EL HOSPITAL PONE A DISPOSICIÓN DE LA
    ENTIDAD LA AUTORIZACIÓN NÚMERO …», como manda MG-02), y «Revise» dice que no se halló y
    en cuántos PDF se buscó. Si el número sale en otro archivo, por ejemplo en la factura,
    también lo dice.
  - **Si el RIPS no trae número para ese servicio**, o el servicio no está en el RIPS, va a
    «Revise».
  - **La IA recibe esos datos** y la orden de no escribir que un número fue «validado» ni
    que corresponde al servicio, si el motor no lo halló.
- **La nota de cualquier soporte que no se halló dice ahora en cuántos PDF se buscó.** Por
  ejemplo: «Se buscó en los 9 PDF radicados de la factura.» Vale para todas las glosas de
  soportes, no solo las SO21. Es lo que pidió Yesid: que el motor diga cuándo lo pedido no
  está en ningún archivo.

Lo propuso y lo hizo Claude (G-75). No se tomó ninguna decisión nueva de Yesid: no va al
registro.

#### PENDIENTE

- **Probarlo con la HUS0000585496 en el PC.** Después de fusionar las tres ramas (abajo),
  volver a analizar sus SO2103 y mirar si «Revise» dice dónde está la autorización.
- Los PDF escaneados sin texto no se leen: si la autorización está en uno así, el motor
  dirá que no la halló, y cuántos escaneados hubo.
- La plantilla SO-G03 y la CO-G02 todavía citan el art. 2.5.3.2.6 del Decreto 780 para
  «la urgencia no requiere autorización», y la biblioteca del motor lo marca SIN SUSTENTO
  (P-285). Salió en el escrito de la SO2103 de la HUS0000585496, y el revisor de citas no
  lo frenó. Queda para revisarlo aparte.

#### LO QUE SIGUE

- Fusionar en orden: primero `opencode/sanitas-la-validacion-es-la-objecion`, después
  `opencode/sanitas-respuesta-sin-contrato` y por último esta,
  `opencode/so21-la-autorizacion-del-rips`. Cada una va encima de la anterior.
- Después, el E1 del lote: pegar la lista de facturas en la Bandeja.

#### CHANGELOG

- `app/services/autorizacion_del_rips.py` (nuevo): `ubicar_la_autorizacion` busca el número
  del RIPS en las páginas leídas. Con 9 cifras o más, compara las últimas 9, como
  `tools/auditar_devoluciones_eps.py`. Tolera cifras partidas por espacio o guion, y el
  número tiene que terminar donde termina un pedazo. Arma la ubicación con la forma de
  `ubicacion_soportes`, así que la oración, el freno «Frenar, no corregir» y las notas son
  los de siempre. Además, `dato_para_la_ia`.
- `rips_fechas_atencion.FechasAtencion.autorizaciones`: (código, número) de consultas,
  procedimientos, medicamentos y otros servicios, leído del JSON tal cual.
- `catalogo_glosas`: la SO21 pide ("rips", "pde", "otros_procedimientos"). El nombre del PDE
  se agregó a `analizar._NOMBRE_DEL_SOPORTE` y a `anexos_soportes._COMO_SE_LLAMA`.
- `ubicacion_soportes`:
  - `ubicacion_con` sale de `ubicar_para_la_pantalla`, para no repetirla;
  - `_nombres_del_documento` compara el nombre como la frase, porque el número trae guion;
  - `_por_que_no_se_hallo` dice en cuántos PDF se buscó.
- `glosa_service._el_servicio_el_hecho_y_los_soportes`: recibe `_rips_servicio` y
  `_correcciones_previas`. Cuando la glosa no pide otro documento, llama a
  `ubicar_la_autorizacion` antes de armar la instrucción de las citas.
- Pruebas: `tests/test_services/test_la_so21_busca_la_autorizacion_del_rips.py`, con 57
  casos, 3 de ellos con el análisis completo. Las 58 pruebas vecinas (2.735) pasan.
