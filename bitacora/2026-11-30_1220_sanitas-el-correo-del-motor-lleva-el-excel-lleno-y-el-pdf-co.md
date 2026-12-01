### SANITAS: el correo del motor lleva el Excel lleno y el PDF con el GI (30-11) (Claude Code)

Yesid, el 30-11-2026, con el pantallazo del correo que salió el 03-11-2026
(GI-33-5664-2026): «asi se envian los correos a sanitas y sus remitentes» (PN-92). Ese
día, con la HUS0000570465 de SANITAS ($ 21.488.164, 40 renglones SO3601, vencía ese
mismo día), salieron también dos cosas que no cuadraban.

**Lo que se hizo:**
- **El correo de SANITAS es el del 03-11, tal cual.** Asunto «SANITAS_NOTIFICACIÓN
  RESPUESTA A GLOSA INICIAL <GI>», las tres direcciones (glosas@colsanitas.com,
  glosascuentasmedicas@colsanitas.com y recepcionfecm@fe.epssanitas.com) y su texto.
  Hasta ese día el motor lo armaba con la ficha de Cartera: dos direcciones (le
  faltaba la de recepcionfecm), el texto general y «por confirmar».
- **El motor pega el Excel lleno.** En «Marcar radicada» se sube primero el Excel que
  mandó SANITAS («El Excel para SANITAS» ahora va arriba del correo). Al oprimir
  «Enviar», el motor lo vuelve a llenar con lo que dice la Bandeja en ese momento y lo
  pega al correo, con el PDF. No sale nada sin el Excel, si es de otra factura, si trae
  facturas de más o si un renglón no tiene una respuesta segura (lo propuso Claude).
- **El PDF va con el GI por nombre** (`GI-….pdf`), como en el correo del 03-11. La
  ventana muestra el nombre con el GI que se escribe.
- **La evidencia:** el Excel que salió queda en SOPORTES de la carpeta del GI, en la
  constancia del envío y con su huella en «Auditoría».
- **El escrito NO LISTO ya no se cuela en un archivo.** Con la HUS0000570465, el Excel
  se dejaba bajar lleno con un escrito que el motor había dejado NO LISTO. Desde ahora,
  ni el Excel de SANITAS ni el archivo de Salud Total se llenan con un escrito que no
  puede salir a la entidad (NO LISTO, borrador del piloto o frenos de hoy), con la misma
  regla del envío por correo y del robot. La ventana dice el motivo. «Revisar qué va»
  sigue sin escribir nada en la base.
- **Comprobado con el Excel real de la HUS570465** y un libro simulado como lo deja
  «Analizar todos»: el correo sale a las tres direcciones, con `GI-….pdf` y
  `900006037.xlsx`, y los 40 renglones llenos (ACEPTA en 0, NO_ACEPTA $ 21.488.164).
- Las pruebas que usaban a SANITAS como ejemplo de «correo de la ficha» ahora usan a
  ASMET SALUD, que sigue saliendo de la ficha.

**Lo que se le dijo a Yesid de la HUS0000570465** (el escrito salió NO LISTO):
- decía «EXISTENCIA TOTAL…» donde la causal dice «AUSENCIA»;
- traía un párrafo de otra glosa (descripción quirúrgica y registro anestésico), y el
  registro anestésico no está entre los 14 soportes. El control del motor no lo marcó;
- afirmaba «pone a disposición el certificado de agotamiento del SOAT», que no está en
  los soportes. Eso fue lo que lo dejó NO LISTO;
- se le dieron dos textos para «Corregir a mano»: el del motor sin lo que sobra, o el
  que ya se le mandó a SANITAS en la HUS557819. Él decide cuál. Ese día el correo se
  manda a mano, porque este cambio no alcanza a estar.

#### PENDIENTE
- **Lo decide Yesid:** lo que propuso Claude en PN-92 (el Excel se llena otra vez al
  enviar, no sale a medias, el paquete de SANITAS no sale por el motor, la prueba
  también pide el Excel, el escrito NO LISTO no va en el archivo).
- **El control del escrito no vio dos cosas de la HUS0000570465:** el párrafo de otra
  causal (descripción quirúrgica y registro anestésico en una SO3601) y la descripción
  de un registro anestésico que no está en los soportes. Hay que grabar ese caso en el
  juego dorado y arreglar el freno.
- **Los vencimientos no cuadran:** en la HUS0000570465 la Bandeja dice «vence
  30/11/2026» y «2 días», y el Asistente IA dice «Vence en 9 días». Contando 15 días
  hábiles desde el 10-11 (con el festivo del 16-11) da el 2-12. Hay que ver de dónde
  sale cada uno.

#### LO QUE SIGUE
- El correo de SANITAS con varias facturas del mismo GI: dónde se sube el Excel en
  «Radicar respuestas por entidad».
- El robot de Salud Total desde la ventana (PN-90), con piloto y con la orden de Yesid.

#### CHANGELOG
- `app/data/correo_de_respuesta_de_glosas.json`: la plantilla de SANITAS (asunto,
  direcciones, texto, `nombre_del_pdf` «{gi}.pdf» y `excel` «900006037.xlsx»).
- `app/services/envio_de_la_respuesta.py`: `_el_excel_de_la_entidad` llena el Excel al
  enviar y lo pega (`Correo.otros`, `TIPO_XLSX`); `nombre_del_adjunto` con el nombre
  de la plantilla; la constancia, «Auditoría» y la carpeta del GI con el Excel;
  `lo_que_frena_el_escrito`, la regla del envío sin guardar nada.
- `app/services/sanitas_desde_la_bandeja.py` y `salud_total_desde_la_bandeja.py`: el
  escrito que no puede salir no va en el archivo (`el_escrito_no_sale`). En SANITAS,
  `armar(frenar=False)` solo para la prueba al buzón.
- `app/api/routers/glosas.py`: `POST /glosas/{id}/enviar-correo` recibe `excel_b64`.
- `app/api/routers/bandeja_glosas.py`: `CorreoDeRespuestaOut` con `nombre_del_pdf` y
  `excel`.
- `static/v2/v2-bandeja.js`: el Excel va arriba del correo y en el pedido de envío;
  `adjuntoDelCorreo(f, cr, gi)`.
- Pruebas: `tests/test_services/test_el_correo_de_sanitas_lleva_el_excel.py` (13,
  nueva); una más en `test_salud_total_desde_la_bandeja.py` y en
  `test_salud_total_en_marcar_radicada.py`; `test_el_correo_de_todas_las_entidades.py`
  y la prueba del navegador `test_marcar_radicada_por_su_canal.py` pasan de SANITAS a
  ASMET SALUD, y la del navegador comprueba la ventana de SANITAS.
- `docs/DECISIONES_DEL_AUDITOR.md`: PN-92; `docs/SALUD_TOTAL_DESDE_LA_BANDEJA.md`.
