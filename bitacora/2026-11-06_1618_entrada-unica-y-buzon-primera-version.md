### La entrada única y el buzón como centro de control: la primera versión (06-11, noche)

**Lo que pidió Yesid el 06-11-2026:** que el motor pase de herramientas sueltas a
una plataforma integrada:
- «EL AUDITOR SUBE EL EXCEL. EL MOTOR HACE EL TRABAJO. EL BUZÓN ME ENTREGA LOS
  PROBLEMAS. YO DECIDO QUÉ REQUIERE AUTORIZACIÓN Y QUÉ MEJORA IMPLEMENTAR»;
- «No quiero que este frente termine en otro documento extenso»: primero
  revisar lo que hay, escoger una entidad y un Excel real, construir el MVP,
  probarlo de punta a punta y mostrar evidencia.

Las reglas que dio quedaron en `docs/DECISIONES_DEL_AUDITOR.md`: G-47, G-48 y G-49,
y P-174 resuelta.

**Lo que se revisó primero (y se reutilizó, sin rehacerlo):**
- **El buzón** ya existía: es la tabla `sugerencias`, con su pestaña de
  administración. Se le agregaron los campos de una incidencia, sin crear otro.
- **El libro GLOSAS_Y_DEVOLUCIONES de Cartera** es la entrada única de verdad. En
  un solo archivo trae la lista de Cartera (INICIAL y RATIFICADA) y el export
  de DGH (hojas I, R y D).
- **«Importar recepción»** ya lee ese libro. Pero al terminar pone a la IA a
  responder (cuesta plata) y manda correos a los gestores, así que no se lanza
  sola: queda como «Importar a la bandeja», con autorización.
- **Otras piezas reutilizadas:**
  - los lectores de encabezados de la recepción;
  - el plazo de 15 días hábiles y su umbral crítico (PN-24);
  - el canal de cada entidad, sin claves (`radicacion_entidades.canal_de`);
  - el catálogo de bots;
  - el registro de auditoría, como historial;
  - `/sistema/ocupacion`, para que el autodespliegue no corte un proceso.

**Lo que enseñaron los dos libros reales (20-10 y 26-10), antes de escribir las
reglas:**
- **`ValorObjecion` no sirve para cuadrar:** viene en 0 en todas las filas de DGH.
  Una regla montada sobre ella habría inventado 158 errores. Se cuadra la lista
  de Cartera contra la suma de los conceptos, y en los dos libros cuadra.
- **Cartera pone el VENCE a 13 días hábiles de la recepción**, en la cuenta del
  motor: 156 de 158 filas y 193 de 193. Hay 2 que se salen, de MUNDIAL SOAT y del
  Dispensario nivel II, con 7 días: se avisan sin decir cuál es la correcta. Las
  ratificadas tienen su propio plazo y no se mezclan.
- **La búsqueda de la ficha de entidades se equivoca en 39 de 189 nombres reales**,
  por empates: NUEVA EPS cae en CAPITAL SALUD, y LA PREVISORA SOAT y MUNDIAL caen
  en AXA COLPATRIA.
  - No se tocó, porque la usan otras pantallas: con el desempate, FAMISANAR
    pasaría de «correo» a «plataforma», contra P-160.
  - La entrada única no adivina: el canal queda «por confirmar» y el caso va al
    buzón como corrección de código (FICHA_AMBIGUA).

**Lo que hace ahora (la pantalla «Subir Excel» de la página nueva):**
1. Se arrastra o se escoge el libro. El motor crea el proceso, con su código
   PRC-AAAAMMDD-xxxxxx, y lo revisa aparte. La pantalla dice cuánto lleva.
2. Reconoce las hojas por sus encabezados y cruza la lista con los conceptos.
3. Corre 17 reglas deterministas, sin IA, cada una con quién la arregla y qué hacer:
   - plazos;
   - valores que no cuadran;
   - glosa total;
   - causal que no concuerda (la FA1305 «no habilitado» de la 513550);
   - códigos, ficha y canal.
4. Deja los casos en el buzón, una incidencia por causa raíz:
   - otra subida del mismo libro actualiza, no duplica;
   - lo resuelto que vuelve se reabre solo, y lo que ya no aparece queda
     verificado.
5. Muestra lo que encontró, por entidad:
   - cuánto hay y qué se vence;
   - el canal y el robot que le toca;
   - lo que espera autorización, el historial y el reporte en Excel (cuatro
     hojas, con cada caso y su fila).
6. **El buzón** (`#/buzon`, para la coordinación):
   - las cifras: abiertas, del archivo, para una persona, para el código y
     verificadas;
   - filtros;
   - cada caso con su evidencia;
   - las acciones: en revisión, resuelta o descartada (con nota) y volverla tarea
     de mejora.

   En el menú, el buzón dice cuántas incidencias hay abiertas.

**La prueba de punta a punta con el libro real del 26-10:**
- **En el navegador**, contra el motor corriendo aquí, sobre una base de prueba:
  - proceso PRC-20261106-43a7d5, terminado en menos de un segundo;
  - 202 facturas, 2.524 conceptos, $414.265.890 y 18 entidades;
  - **313 casos que quedaron en 7 incidencias:**
    - VENCIDA, 107 casos;
    - CAUSAL_NO_CONCUERDA, 50 (la 513550 de MUTUAL);
    - VENCE_HOY, 32;
    - POR_VENCER, 63;
    - GLOSA_TOTAL, 52;
    - FICHA_AMBIGUA, 7;
    - SIN_CANAL, 2;
  - el buzón con «7 abiertas» en el menú. FICHA_AMBIGUA se volvió tarea de mejora
    desde la pantalla;
  - ningún error de la página.
- **El del 20-10, con corte ese día:** 164 facturas y 25 casos en 5 incidencias.
  Entre ellas, los 2 vencimientos fuera de regla y la FA1305 de la 562049.
- **Con el mismo libro otra vez:** «Es el mismo archivo del proceso…», y las 7
  incidencias se actualizaron sin duplicarse.
- **Ojo:** en la base de prueba no hay glosas trabajadas, así que todas salen sin
  trabajar. En el PC, lo ya trabajado en la bandeja no sale como vencido.

**«Enviar sin Nota de Ajuste», factura por factura.**
- Yesid: «debe quedar registrada por factura, con usuario, fecha y hora. No debe
  heredarse automáticamente a otras facturas».
- Hasta hoy la casilla valía para todas las facturas de una corrida.
- **Ahora:**
  - la tarjeta no deja marcarla sin «Una sola factura»;
  - el robot no la acepta sin `--solo`;
  - el registro de la corrida anota la factura, el usuario de Windows y la
    hora;
  - el trabajo de la página guarda quién lo pidió y cuándo.

**La batería salió ROJO, y fue un error de Claude (06-11, más tarde).**
- **Qué pasó:**
  - Yesid fusionó el #1097 cuando la batería iba en el 34 %;
  - la batería terminó con 25.340 pruebas que pasaron y 2 que fallaron, las dos de
    `test_una_sola_pagina.py`;
  - la causa: «Subir Excel» y «Buzón» se habían puesto en el menú de arriba, y ese
    menú lo escogió Yesid (PN-19, G-45): arriba van solo los del día a día.
- **El arreglo (PR siguiente), aplicando el registro sin preguntar:**
  - los dos van primeros en «Más herramientas»: «Subir Excel» para quien trabaja
    glosas, «Buzón» para coordinación;
  - salió el contador del buzón, que no tenía dónde ir;
  - comprobado en el navegador con coordinación y con un gestor.
- **La lección:** antes de tocar el menú de arriba se lee PN-19 y G-45. Si Yesid
  los quiere arriba, lo dice y se suben.

#### PENDIENTE

- **De Yesid:** probar «Subir Excel» en el PC con el libro de Cartera más
  reciente, y decir qué regla sobra o falta.
- **FICHA_AMBIGUA (código):** corregir la búsqueda de la ficha de entidades. Antes
  de cambiarla, decidir con Yesid qué fila de FAMISANAR manda (P-160 dice
  correo).
- **«Sugerencias» en «Más herramientas»** muestra lo mismo que el Buzón nuevo, con
  la pantalla de antes. ¿Se deja o se quita? No se quitó (PN-04).

#### LO QUE SIGUE

- **La segunda entrega, la tarjeta de MUTUAL integrada al proceso:**
  - desde «Subir Excel», lanzar la revisión previa del robot con las facturas de
    MUTUAL del libro;
  - leer su `revision_mutualser.csv` en el buzón (glosas bloqueadas, códigos sin
    texto, DGH contra el portal);
  - los estados de cada factura: preparado, en revisión, pendiente de
    autorización, en ejecución, enviado, enviado parcialmente, bloqueado por el
    portal, error, pendiente de comprobación.
- **Las devoluciones** (hoja DEVOLUCIONES y sus conceptos DE) en la misma entrada.

#### CHANGELOG

- **Nuevos:**
  - `app/services/entrada_unica.py` (la revisión, 17 reglas);
  - `app/services/procesos_entrada.py` (el proceso, su historial en `audit_log`
    y el reporte en Excel);
  - `app/services/buzon.py` (agrupar, registrar con reapertura y verificación,
    tareas);
  - `app/api/routers/entrada_unica.py` y `app/api/routers/buzon.py`;
  - `static/v2/v2-entrada.js` (las pantallas «Subir Excel» y «Buzón»);
  - `docs/ENTRADA_UNICA.md`.
- **Tablas:**
  - `procesos_entrada`, nueva;
  - `sugerencias` gana 15 columnas (origen, categoría, gravedad, entidad,
    factura, proceso, bot, regla, huella, ocurrencias, detalle, recomendación,
    última vez, verificada, es_tarea), que se agregan solas a una base vieja
    (`app/main.py`), con el índice de la huella.
- **Cambios en lo que ya existía:**
  - `/admin/sugerencias` filtra INCIDENCIA y acepta VERIFICADA;
  - `/sistema/ocupacion` cuenta `procesos_entrada_en_curso`;
  - `bots_hus`: la regla `requiere` (si se marca A, se llena B); en
    mutual-responder, «sin nota de ajuste» exige «Una sola factura»;
  - `tools/responder_glosas_mutual_ser.py`: `--sin-nota-de-ajuste` sin `--solo`
    sale con el mensaje, y el registro anota usuario y hora.
- **Pruebas nuevas:**
  - `tests/test_services/test_entrada_unica.py`, 35;
  - `test_buzon.py`, 12;
  - `tests/test_api/test_entrada_unica_api.py`, 13;
  - `tests/test_frontend/test_la_entrada_unica_pantalla.py`, 8;
  - en el robot, 2.
- **Prueba ajustada:** `test_el_bot_puede_preguntar_si_hay_gente.py`, por el dato
  nuevo de la ocupación.
