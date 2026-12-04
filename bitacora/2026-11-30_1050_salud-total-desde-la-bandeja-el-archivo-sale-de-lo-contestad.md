### Salud Total desde la Bandeja: el archivo sale de lo contestado (30-11) (Claude Code)

Yesid, el 30-11-2026: «vamos con las de salud total porque con salud total tenemos algo
se reponde por la plataforma de filezilla y se sube el archivo que sale despues de
analizarlo con el boton salud total del motor pero la idea es que todo quede y que lo
puedan hacer desde la bandeja como ya hemos echo tdo». Escogió tres cosas (PN-90):
- la casilla «Observación IPS» (500 letras) lleva una **versión corta aparte** del
  escrito del grupo, con lo esencial: no acepta, por qué y la norma;
- a Salud Total se le sube **solo el TXT**;
- lo sube un **robot desde la ventana**, con piloto y con su orden.

Va en la rama `opencode/salud-total-bandeja`, encima de la de la malla del 18-11 (usa
el arreglo del registro partido del TXT).

**Lo que se hizo:**
- **La ventana de «Marcar radicada» de SALUD TOTAL arma el archivo.** Trae «El archivo
  para Salud Total»: se sube la notificación de Salud Total (el «…Detalle.txt»),
  «🔎 Revisar qué va» dice factura por factura qué va y qué falta, y «⬇ Descargar el
  archivo» baja el `RTAGLOSA_900006037_<fecha>_1.txt`. Se sube con FileZilla a
  `RESPUESTA_GLOSA`, y en la misma ventana se deja el GI y el archivo como evidencia.
  La guía está en `docs/SALUD_TOTAL_DESDE_LA_BANDEJA.md`.
- **Cada registro toma la respuesta de su grupo de la Bandeja.** El grupo es el que
  contesta «Analizar todos»: el mismo código de glosa y la misma observación de la
  entidad. La notificación trae el código de 4 letras (SO36) y la observación limpia;
  el libro, el de 6 letras (SO3601) y la observación con el valor pegado al final. Si
  la notificación no trae observación (las de tarifa), se compara el texto del motivo.
- **La versión corta** copia oraciones del escrito: la posición, la razón, la norma y
  la petición, en 500 letras. No lleva la plata del grupo (cada registro trae la suya
  en su columna) ni los correos. Si la oración de la norma no cabe, van sus citas:
  «NORMA: CIRCULAR EXTERNA 047 DE 2025; DECRETO 780 DE 2016.». Con el texto fijo de
  tarifas de Salud Total quedan 470 letras, con las cuatro partes.
- **Lo que no se adivina deja la factura fuera del archivo**, con el motivo: el
  registro sin respuesta en la Bandeja, el que tiene renglones con respuestas distintas
  sin forma de saber cuál es la suya, la aceptación parcial, la factura que no está en
  la Bandeja y la de otro gestor (PN-65).
- **Los registros en $ 0** (154 en la HUS0000566818 del 30-11, todos de tarifas, que
  Cartera no carga al libro) van con la respuesta de siempre de la pantalla de Salud
  Total (lo propuso Claude).
- No escribe nada en la base, no llama a la IA y no toca la pantalla «Salud Total», que
  sigue igual.

#### PENDIENTE
- **Lo decide Yesid:**
  - P-273, qué significa el número del final del archivo (`_1`): dos archivos del mismo
    día se llaman igual;
  - lo que propuso Claude en PN-90 (un archivo por notificación, los registros en $ 0,
    la factura que no va entera).
- **Probarlo con una notificación real** y su factura contestada en la Bandeja. Con la
  de hoy no se pudo aquí, porque el libro de Cartera está en el PC.

#### LO QUE SIGUE
- **El robot de Salud Total desde la ventana** (la tercera decisión): sube el archivo
  por la conexión segura con la clave guardada en el PC (que aquí no se lee), comprueba
  que quedó en la carpeta y arma la evidencia y la carpeta del GI. Va con piloto y con
  la orden de Yesid.

#### CHANGELOG
- `app/services/salud_total_desde_la_bandeja.py` (nuevo): `version_corta`, el cruce de
  cada registro con su grupo (`renglones_de_la_bandeja`, `responder`), `armar`,
  `el_archivo` y `nombre_del_archivo`.
- `app/services/salud_total_service.py`: `leer_notificacion_dict` devuelve también la
  observación de la entidad.
- `app/api/routers/glosas.py`: `POST /glosas/{id}/salud-total/archivo` (revisa o, con
  `?descargar=1`, baja el archivo).
- `app/models/schemas.py`: `ArchivoDeSaludTotalOut` y sus partes; `CanalDeLaVentanaOut`
  con `salud_total`.
- `app/services/bandeja_glosas.py`: el canal de la ventana dice `salud_total` y cómo se
  contesta.
- `static/v2/v2-bandeja.js`: la sección del archivo en «Marcar radicada»
  (`pasosDelArchivo`, `prenderElArchivo`, `lineaDeLaFactura`, `resumenDelArchivo`). El
  mismo día quedó compartida con SANITAS: ver
  `bitacora/2026-11-30_1122_sanitas-desde-la-bandeja-el-excel-se-llena-con-lo-contestado.md`.
- Pruebas nuevas: `tests/test_services/test_salud_total_desde_la_bandeja.py` (20) y
  `tests/test_frontend/test_salud_total_en_marcar_radicada.py`.
- `docs/SALUD_TOTAL_DESDE_LA_BANDEJA.md` (nuevo); `docs/DECISIONES_DEL_AUDITOR.md`:
  PN-90 y P-273.
