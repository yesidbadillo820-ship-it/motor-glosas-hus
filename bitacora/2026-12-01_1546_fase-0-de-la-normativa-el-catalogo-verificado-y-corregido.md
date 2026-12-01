### Fase 0 de la normativa: el catálogo del motor, verificado y corregido (01-12)

**El pedido.** Yesid, sobre el plan de normativa (MG-36): «dale, arranca la fase 0».

**Lo que se hizo.** Se leyó cada norma en la fuente oficial:

- el normograma de la Supersalud;
- el Diario Oficial;
- el normograma de la Cancillería, para los códigos.

Con eso se corrigió el catálogo del motor (`app/services/normativa_completa.py`). Cada
ficha dice contra qué fuente y en qué fecha se verificó.

- **El estado de cada norma, como dato.** Antes solo decía «vigente» sí o no. Ahora dice
  también:
  - **suspendida** hasta una fecha. Es el caso de la Circular 030 de 2013, hasta el
    28-02-2027, y de la Res. 1563 de 2026, hasta el 14-02-2027. Pasada la fecha, vuelve
    a regir sola;
  - **revocada**: la Res. 1732 de 2026, por la 2080;
  - **compilada** en otra: el Decreto 4747 de 2007 y el Decreto 887 de 2001, en el
    Decreto 780 de 2016.
- **El revisor de citas** avisa la norma suspendida. Usa el mismo aviso de la derogada,
  en «media», que no frena el escrito. La revocada se trata como la derogada: si la
  atención es posterior, el escrito queda NO LISTO. Esa es la regla de Yesid del 05-10.
- **La biblioteca de normas** muestra «Suspendida» y «Compilada en otra norma» en ámbar,
  con la explicación.
- **23 normas nuevas, verificadas**, con su encabezado literal:
  - las 17 del nivel A que faltaban;
  - la Res. 695 de 2026, de exclusiones;
  - la Res. 1809 de 2026, del giro directo;
  - las Res. 1732 y 2080 de 2026, y las Res. 1563 y 1852 de 2026;
  - la Circular Conjunta 34 de 2026.

  Van sin artículos: los que se vayan a citar se cargan, literales, en la Fase 1.
- **El catálogo quedó con 177 normas, 132 verificadas.** Antes tenía 154 y 106.

**Lo que la lista de Yesid no decía (verificado en la fuente):**

- La Res. 740 de 2024, de lo no financiado con UPC, quedó derogada desde el 06-11-2026
  por la Res. 1816 de 2026.
- La Res. 641 de 2024, de exclusiones, la derogó la Res. 695 de 2026 desde el 20-04-2026.
- La Res. 227 de 2024 es la metodología del presupuesto máximo de 2023.
- La Res. 220 de 2024 es un reporte de los departamentos y distritos, no una regla de pago.
- La Res. 2493 de 2026 modifica la Res. 1809 de 2026, del giro directo: surte efectos
  desde el 03-05-2027.

**Artículos que la IA recibía como «texto literal» y no lo eran.** Se cotejaron letra por
letra contra la fuente oficial los artículos del catálogo que tienen texto. 29 coincidieron.
Se corrigieron estos:

- **Ley 1751, art. 2:** faltaba «el acceso a». La ley dice «Comprende el acceso a los
  servicios de salud».
- **Ley 1751, art. 15:** faltaban pedazos de los criterios a) y b).
- **Ley 1438, art. 126:** el texto no era el de la ley. El real adiciona los literales e),
  f) y g) al art. 41 de la Ley 1122. El f) es el de los conflictos por devoluciones o
  glosas.
- **Ley 1122, art. 13:** estaba cortado y dejaba por fuera la condición del régimen
  subsidiado: «siempre y cuando haya recibido los recursos del ente territorial».
- **Ley 1164, arts. 26 y 35:** el 26 era el texto viejo, de antes de la Ley 1438; el 35
  saltaba principios sin decirlo.
- **Decreto 4747, art. 11:** decía «negar la atención de urgencias»; el oficial dice
  «posponer la atención inicial de urgencias». El art. 23 estaba cortado a la mitad de
  una oración.
- **Decreto 887, art. 1:** era la transcripción del Acuerdo 003 de 2018 del HUS, con una
  frase que el decreto no tiene: «sólo se utilizarán como tarifas de referencia». Ahora
  va el texto del decreto, y esa transcripción quedó en las notas.
- **Decreto 4725, art. 35:** arrastraba los arts. 31 y 32. Ahora van aparte.
- **Código de Comercio, art. 871:** tenía una coma de más.
- **Res. 1885 de 2024:** el artículo se llamaba «cronograma» y ahora es el art. 1. Además
  llevaba un «[sic]» dentro del texto literal.
- **Familias de glosa IN y ME:** apuntaban a la Res. 5269 de 2017, derogada. Ahora reciben
  el plan de beneficios vigente, la Res. 2765 de 2025.

**Notas de trabajo que salían como «para qué sirve».** En 18 artículos, la explicación era
una nota de una revisión vieja («Intenté refutar el hallazgo y no pude…»), y la biblioteca
se la mostraba al auditor. Se pasaron a un campo aparte (`nota_de_verificacion`), sin
borrarlas.

**Un papel real que cambia.** El papel c14 de la HUS0000549506, del juego dorado, copió el
art. 2 de la Ley 1751 sin «el acceso a». Con el catálogo corregido, el revisor lo marca.
Ese papel ya estaba NO LISTO por otros tres hallazgos.

**Cómo se probó.**

- 98 pruebas nuevas en `tests/test_services/test_la_fase_0_de_la_normativa.py`. Las que
  dependen del día fijan la fecha, para que no se rompan cuando pase el 28-02-2027.
- Se actualizaron 5 pruebas que fijaban los textos viejos.

**El PR, y un choque de números en el registro.**

- Yesid fusionó el #1365 a las 4:02 p. m., apenas se abrió. GitHub no corrió sus
  revisiones: «The job was not started because recent account payments have failed or
  your spending limit needs to be increased». Es el pago de la cuenta, no el código. La
  batería local había salido VERDE.
- Once segundos antes se fusionó el #1364, el del plan único. Ese chat había anotado sus
  preguntas como P-277 a P-282. Yesid las contestó el mismo día: hoy son PU-07 a PU-12 y
  dicen «antes P-277», «antes P-278», y así. Las dos pendientes de la normativa se
  habían anotado con esos mismos números.
- Las de la normativa eran las más nuevas. Pasaron al siguiente número libre, como manda
  la prueba del registro (`tests/test_tools/test_el_registro_no_repite_numeros.py`):
  - P-277 es ahora P-284;
  - P-278 es ahora P-285.

  Cada una dice cómo se llamaba antes.
- Se cambiaron el registro, el plan de normativa y dos comentarios del código. La
  bitácora de las 15:03 queda como está, porque es lo que pasó.
- El plan de normativa entró al tablero (`PROYECTO.md`), aparte de la fila del plan
  único.

#### PENDIENTE

- **Jurídica (P-285, antes P-278):** si el motor pasa a citar el número que rige hoy
  en lugar de:
  - el Decreto 4747, arts. 11, 21, 22 y 23;
  - el Decreto 887;
  - la Ley 1438, art. 126.

  Toca textos fijos, así que va en un cambio aparte.
- **La Res. 124 de 2026 del HUS** no se pudo verificar porque es un acto interno. Que
  Yesid suba el PDF firmado, de la carpeta de resoluciones del HUS, y se coteja.
- **P-49:** la T-313 de 2007 y la sentencia 2018-00154 del Consejo de Estado no aparecen
  en la fuente. Quitarles la frase literal lo deciden Yesid o Jurídica.
- **El revisor no reconoce «Circular Externa» ni «Circular Conjunta» con número**, así que
  esas citas no se revisan. Ampliarlo haría salir avisos de dos circulares que el
  catálogo no tiene y que el motor sí escribe (la 048 y la 004 de 2025). Antes de
  cambiarlo, se mide cuántos avisos saldrían.
- Lo de P-284 (antes P-277), quién valida y en qué orden, sigue esperando.
- **Si el plan de normativa va aparte del plan único o entra en su fila**, y en qué
  puesto, lo decide Yesid. El plan único dice «un frente por rama, uno a la vez».
- **Ver la Fase 0 en pantalla, en el PC**, después del autodespliegue. En la
  biblioteca de normas, la Circular 030 de 2013 sale en ámbar: «Suspendida», con el
  aviso «Suspendida hasta el 28-02-2027». Hasta entonces, su casilla del tablero no
  se marca.

#### LO QUE SIGUE

- La Fase 1: las fichas del nivel A con sus artículos literales, conectadas a lo que recibe
  la IA en cada familia de glosa.

#### CHANGELOG

- `app/services/normativa_completa.py`:
  - nuevo `estado_de_la_norma()`, con `ESTADOS_DE_NORMA`;
  - campos nuevos `estado`, `suspendida_*`, `compilada_en` y `articulos_compilados`;
  - 23 fichas nuevas y los textos literales corregidos;
  - el campo `nota_de_verificacion`;
  - las familias IN y ME, con la Res. 2765 de 2025.
- `app/services/citation_verifier.py`: la norma suspendida sale en NORMA_DEROGADA, MEDIA.
- `app/services/biblioteca_normas.py`: los estados «Suspendida» y «Compilada en otra norma».
- Pruebas:
  - nueva: `tests/test_services/test_la_fase_0_de_la_normativa.py`;
  - actualizadas: `test_bateria_b5dd_citas.py`, `test_la_cita_con_la_referencia_detras.py`,
    `test_las_normas_del_hus_en_la_biblioteca.py`, `test_normas_reales_que_faltaban.py`
    y `test_lo_que_el_motor_escribe_esta_contrastado.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-36 (Fase 0), P-49 (nota del 01-12) y P-278 nueva (hoy P-285).
- `docs/PLAN_NORMATIVA_DEL_MOTOR.md`: el avance de la Fase 0.
- Después del #1365: P-277 y P-278 pasan a P-284 y P-285 en el registro, en
  `docs/PLAN_NORMATIVA_DEL_MOTOR.md`, en el comentario de `ESTADOS_DE_NORMA` y en
  `test_la_fase_0_de_la_normativa.py`. El plan de normativa entra a `PROYECTO.md`.
