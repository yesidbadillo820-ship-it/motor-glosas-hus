### Carpetas GI y GR: el bot de los pasos 7 y 9 (13-11)

**Lo que pidió Yesid el 13-11-2026.** En el recorrido de la semana que viene van «alistamos
la carpeta GI que contenga y la dejamos en la ruta correspondiente» y «se arma la carpeta
de GR y se deja en su respectiva ruta». Esos dos pasos no tenían botón. Al preguntarle
cuándo se armaba, escogió «Ya, antes del lunes» (PN-40).

**Qué había.** `tools/armar_gi_notificacion.py` pone el GI en el consolidado del mes y
arma la carpeta con los pantallazos, pero solo de Dispensario y COOSALUD, solo GI y sin
dejarla en Z:. Lo del 11-11 (el GI-33-5679 de MUTUAL) se hizo con dos programas del chat
que nunca entraron al repositorio.

**Qué hace el bot nuevo, `tools/carpeta_gi_gr.py`** («Carpeta del GI o del GR, a su ruta
de Z:», en el grupo «Archivos» de los bots). Sigue las reglas de OT-10:
1. **Arma la carpeta en Documentos** (`D:\USUARIO CARTERA\Documents\<consecutivo>`):
   - en SOPORTES, el trámite de objeción del DGH de cada factura, con el nombre corto
     (`HUS554729.pdf`). Los busca en Descargas y en Documentos;
   - si una factura tiene dos PDF distintos, toma el de la carpeta que trae más de las
     facturas pedidas; si no hay cómo saber, no escoge y lo dice;
   - el oficio del GI o del GR, el Word y el PDF que se le den;
   - `ARMADO <consecutivo>.txt`: qué entró, de dónde salió y qué falta.
2. **Con «Dejarla en Z:», la copia a la ruta del 11-11:** `…\RESPUESTA GLOSAS
   (GI-GR-DEV)\<mes>\<entidad>\[subcarpeta]\<consecutivo>`.
   - Solo agrega: lo que ya está en Z: no se reemplaza ni se borra, y lo dice.
   - Al terminar vuelve a leer cada archivo y dice «YA ESTA COMPLETO EN Z:».
   - La carpeta del mes no la crea: si no está, lo dice y no copia nada.
   - Si la entidad no tiene carpeta con ese nombre pero hay una parecida («NUEVA
     EPS» contra «NUEVA EPS S.A.»), se detiene y la muestra: no crea otra casi igual.
3. **Con el control del mes, llena una copia:** el consecutivo en la hoja INICIAL (GI)
   o RATIFICADA (GR), solo en sus filas y solo si la celda está vacía. El control no se
   toca; la copia queda en Documentos.

Con «Ensayo» no escribe nada en ninguna parte: dice lo que haría.

**Sin depender de la letra Z: (13-11, más tarde).** Yesid, al verlo: «bueno la ruta
Z: es mi ruta pero capaz en otro pc sea diferente». Tenía razón, y el bot se había
saltado G-10: en el motor, la Z: se escribe con su nombre de red,
`\\Prime\servidor_cartera_glosas`, para que sirva en todos los PC. Ahora:
- llega a la carpeta de respuestas por ese nombre de red, que es la misma que lee el
  motor; si no responde, por la Z:. En el resultado dice por cuál entró;
- en el PC de cartera arma y busca en `D:\USUARIO CARTERA\...`, como siempre; en otro
  PC, en los Documentos y las Descargas de quien lo corre;
- si nada de eso sirve, lo dice y no copia nada. El formulario trae dos datos
  opcionales: «Dónde dejar la carpeta armada» y «Carpeta de respuestas en este PC».

El otro bot que tenía la Z: fija como carpeta de siempre era
`tools/organizar_correos_glosas.py` (el de los correos de glosas, carpeta «03-GLOSAS
ESCANEADAS 2.0»). Su propia guía ya avisaba que una tarea programada a veces no ve la
Z:. Se arregló igual: primero por el nombre de red y, si no responde, por la Z:. Con
`--base` o `GLOSAS_BASE` se le sigue dando otra carpeta.

**Cómo se usa en el PC.** Desde la página: Bots, grupo «Archivos». O por consola
(PowerShell, sesión normal, sin administrador), primero con `--ensayo`:

```
cd C:\motor-glosas\repo
py tools\carpeta_gi_gr.py --consecutivo GI-33-5679-2026 --entidad "MUTUAL SER" --facturas HUS0000554729 HUS0000555612 --oficio "D:\USUARIO CARTERA\Downloads\GI-33-5679-2026.docx" --ensayo
```

Cuando lo que dice esté bien, lo mismo sin `--ensayo` y con `--copiar`.

**Comprobado:** 22 pruebas, con Descargas, Documentos y la ruta de Z: armadas a
propósito. Cubren:
- el trámite que no se halla;
- dos PDF iguales o distintos para la misma factura;
- el ensayo, que no escribe nada;
- la subcarpeta: se usa si la entidad ya la usa (este mes u otro) y, si no, no;
- lo que ya está en Z:, que no se reemplaza;
- la carpeta parecida de la entidad, que no se duplica;
- la carpeta del mes que falta;
- el control, con el original intacto;
- el GR en la hoja RATIFICADA;
- el consecutivo mal escrito;
- la ruta por el nombre de red, la Z: de respaldo y ninguna de las dos;
- otro PC, con sus Documentos y Descargas; y el PC de cartera, igual que antes.

**Sin comprobar con un caso real.** Va el día que el recorrido llegue al paso 7, con
«Ensayo» primero.

#### PENDIENTE

- El primer uso real, con «Ensayo» y piloto, el día del paso 7.
- Que Yesid confirme dos reglas de OT-10 que el bot aplica y que propuso Claude: la
  subcarpeta solo si la entidad ya la usa, y crear la carpeta de la entidad con el nombre
  que trae en otro mes.
- La primera corrida real de los dos bots dice por dónde entró a la carpeta: mirar
  que diga «por el nombre de red».

#### LO QUE SIGUE

- El recorrido de la semana, paso a paso (nota `2026-11-13_1501_…`).

#### CHANGELOG

- `tools/carpeta_gi_gr.py` (nuevo). Usa `normal`, `numero`, `vacia`, `numeros_exactos` y
  `SALTAR` de `tools/armar_gi_notificacion.py`.
- `app/services/bots_hus.py`: el bot «carpeta-gi-gr» en el catálogo (grupo «Archivos»,
  corre en el PC por la cola).
- Prueba nueva: `tests/test_tools/test_carpeta_gi_gr.py` (22).
- Registro: PN-40.
- Más tarde, sin la letra Z: fija: `RAICES_Z` (nombre de red y luego Z:),
  `raiz_de_respuestas()` y `carpetas_de_este_pc()`. En el catálogo, los campos
  `carpeta_local` y `raiz_z`. Una prueba compara la ruta de red con
  `BASE_POR_DEFECTO` de `app/services/respuestas_glosa_enviadas.py`.
- `tools/organizar_correos_glosas.py`: `BASE_RED` y `base_por_defecto()` (red, luego
  Z:), y el log dice «Carpeta donde se archiva: …»; su guía,
  `tools/README_organizar_correos_glosas.md`. 3 pruebas nuevas en
  `tests/test_tools/test_organizar_correos_glosas.py`.
