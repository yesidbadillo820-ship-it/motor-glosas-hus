### Lo que dejó la FAMISANAR HUS0000576192: «Corregir a mano» con el fundamento y el PDF sin hojas en blanco (28-11) (Claude Code)

Yesid fusionó el #1310 el 28-11-2026 a las 20:44 y pidió «Sigue». El #1307 quedó
cerrado solo: GitHub lo marcó fusionado porque su contenido ya iba en el #1310. De lo
pendiente, se tomó lo que no espera una decisión de Yesid ni el PC: los arreglos que la
FAMISANAR subsidiado HUS0000576192 dejó «para el próximo cambio del motor» (bitácora del
27-11, 09:08). Va en la rama `opencode/arreglos-del-27-11`.

- **«Corregir a mano» ya no deja el fundamento normativo del análisis.** El 27-11, ocho
  escritos de la IA se corrigieron a mano, y el recuadro «FUNDAMENTO NORMATIVO» siguió
  con las normas que la IA escogió para el escrito de antes. Ese recuadro va al PDF
  radicable: la entidad recibía normas de un escrito que ya no era ese.
  - Ahora la caja de «Corregir a mano» trae también las normas, una por renglón, y se
    guardan como las deje el gestor. El motor no quita ni agrega ninguna.
  - Debajo avisa en ámbar las normas que el escrito no nombra. El gestor decide si las
    quita.
  - Un renglón que no es una norma (una ley, un decreto, una resolución, con su número)
    no se guarda: se dice cuál es. Es la misma regla del análisis del 24-08.
  - Las normas pasan por la revisión de citas como el escrito: una ley que no existe
    deja el escrito NO LISTO.
  - Si se deja el cuadro vacío, el recuadro sale del escrito y del PDF; antes pregunta.
- **«Por qué este veredicto» dice que el escrito cambió.** Después de corregir a mano o
  con «Refinar», esa pestaña seguía mostrando las medallas, el riesgo, la
  recomendación, la confianza y el piloto automático del escrito del análisis, sin
  decirlo. Ahora avisa arriba que el escrito se cambió, pone primero la revisión de
  citas del escrito nuevo y aparta lo demás como «Del análisis, con el escrito de
  antes».
- **Las dos ayudas de «Corregir a mano»:**
  - el 27-11 Yesid pegó el escrito corregido en el cuadro de «Refinar». La IA lo tomó
    como la instrucción, devolvió el mismo texto y la llamada se pagó igual. Ahora, si en
    «Refinar» se pega un texto de 400 letras o más, pregunta si se lleva a «Corregir a
    mano», y lo lleva ya puesto en el cuadro;
  - el aviso rojo de la caja («no cambió», «menos de 20 letras») se borra al escribir.
- **El PDF radicable ya no deja hojas casi en blanco.** Se midió primero, con el mismo
  dictamen y el escrito de 60 largos distintos:
  - con el recuadro de normas al final, 12 terminaban en una hoja sin nada del escrito
    (4 con solo los correos y 8 con la firma y los correos), y en 2 el título
    «FUNDAMENTO NORMATIVO» quedaba solo al pie de la hoja. Ahora: ninguno, con las
    mismas 139 hojas en total;
  - de 225 carátulas (de 1 a 25 conceptos y de 0 a 8 sin responder), 27 terminaban en
    una hoja con solo la nota de los correos o con uno o dos renglones de la tabla.
    Ahora: ninguna;
  - cómo: la firma y los correos van juntos, y con la última sección entera si es corta
    (hasta un tercio de hoja). En la carátula, la nota con los correos va arriba de la
    tabla, el título y la nota no se quedan solos al pie, y el TOTAL nunca pasa solo a
    la otra hoja;
  - **lo que no se pudo del todo:** cuando lo último del escrito es un párrafo largo y
    no hay fundamento ni soportes después, la firma y los correos todavía pueden quedar
    solos en la última hoja (13 de 60 en la medición; antes eran 13 también, 5 de ellas
    con solo los correos). Ahora van siempre juntos. Arrastrar el párrafo dejaría un
    hueco grande atrás. Partirlo tampoco sirve: se probó, y el renglón partido se
    estira y queda un espacio de más en medio del párrafo.
- **Se miró en imagen**: la segunda hoja de un concepto trae el fundamento con sus dos
  normas, la firma y los correos; la carátula de un concepto con seis sin responder
  termina la primera hoja en la tabla de lo que no se responde, y la segunda empieza
  con el título, la nota y la tabla.
- **Pruebas:**
  - 10 del servidor sobre el fundamento en «Corregir a mano» y 1 de «Refinar»;
  - 5 de las funciones del recuadro, y las del art. 168 siguen pasando con el ayudante
    compartido;
  - 27 de la pantalla, corridas con Node;
  - 9 del PDF, que repiten la medición. Contra el generador de antes fallan 6.

#### PENDIENTE
- **Lo confirma Yesid (P-269):** el tope de 400 letras para preguntar en «Refinar»; que
  el motor solo avise de las normas que el escrito no nombra, sin quitarlas; y que la
  nota de la carátula vaya arriba de la tabla, que cambia su aspecto (MG-27).
- **Lo demás que dejó el 27-11 sigue pendiente:**
  - por qué seis renglones de cobertura se fueron a la IA. Hace falta la observación
    completa del concepto, que sale de una consulta de solo lectura en el PC;
  - el singular del texto del correo cuando va una sola factura: lo decide Yesid;
  - los anexos 2 y 3 de la Res. 2765 de 2025 (#54).
- Lo que espera a Yesid de antes sigue igual: P-268, P-267, P-266, P-261 a P-264, G-62
  y los dos estados viejos de éxito.

#### LO QUE SIGUE
- Yesid revisa y fusiona el PR de `opencode/arreglos-del-27-11`. El PC se pone al día
  solo, o enseguida con `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo).
- La próxima vez que se corrija un escrito a mano: mirar el cuadro del fundamento y el
  aviso ámbar, y bajar el PDF para ver la última hoja.

#### CHANGELOG
- `app/services/escrito_del_dictamen.py`: `normas_del_fundamento` y
  `cambiar_el_fundamento`.
- `app/services/glosa_service.py`: `_fundamento_con_renglones`, que comparten «Corregir
  a mano» y la red del art. 168 (`_sin_el_art_168_en_el_fundamento`, sin cambiar lo que
  hace).
- `app/api/routers/glosas.py`:
  - `EscritoAManoIn.normas`;
  - `GET /glosas/{id}/escrito-a-mano` devuelve `normas`;
  - `POST` guarda las normas (`_normas_del_gestor`: 422 si un renglón no es norma; 409
    si ni el escrito ni las normas cambiaron);
  - `veredicto_origen` en las respuestas de «Corregir a mano» y de «Refinar».
- `static/index.html`:
  - `abrirCorregirAMano(glosaId, clave, textoPrevio)` con el cuadro del fundamento;
  - `_amanoNormasQueNoNombra`, `_claveDeLaNorma`, `_elEscritoNombraLaNorma`,
    `_amanoAlEscribir`, `_amanoConElTextoDeRefinar`;
  - `guardarCorregirAMano` manda `normas`;
  - `_refinarOCorregirAMano` en las cuatro entradas de «Refinar»;
  - `aplicarVeredictoAlResultado` anota `escrito_cambiado`;
  - `pintarPorQueDelEscritoCambiado`, y el CSS `.amano-normas*` y `.porque-*`.
- `app/services/dictamen_pdf.py`:
  - `_con_su_cierre` en la hoja de cada concepto;
  - en `_portada_del_consolidado`: la nota arriba de la tabla, `CondPageBreak` para el
    título y `NOSPLIT` en los tres últimos renglones.
- Pruebas:
  - `tests/test_api/test_corregir_a_mano_y_refinar_con_frenos.py` (+11);
  - `tests/test_services/test_refinar_recibe_solo_el_escrito.py` (+5);
  - `tests/test_frontend/test_corregir_a_mano_en_pantalla.py` (+27);
  - `tests/test_services/test_el_pdf_sin_hojas_casi_en_blanco.py` (nuevo, 9).
- `docs/DECISIONES_DEL_AUDITOR.md`: P-269. `PROYECTO.md`: al día.
