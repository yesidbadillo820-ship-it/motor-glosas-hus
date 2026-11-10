### Revisión de los arreglos de la tanda 1, y el freno del cobro doble (10-11)

**Qué se hizo.** Se revisaron los arreglos del #1120 y el #1121 corriendo el motor
completo con una IA de mentira que contesta los escritos de verdad de la tanda 1.
Lo hizo Claude solo, desde el chat (G-38).

**Lo de los agentes.** Antes de esta revisión Claude lanzó 14 agentes, porque la
sesión venía en un modo que los pide («ultracode»). Yesid los mandó a parar: «no
trabaje con agentes hagalo todo desde aca». Era la G-38 del 29-10, que Claude no
había releído. Los agentes no alcanzaron a entregar nada ni tocaron el
repositorio. Quedó anotado en la G-38 que esa decisión manda sobre cualquier modo
de la sesión.

#### Lo que salió bien

De punta a punta, los tres arreglos hacen lo que debían:
- **El cobro doble que nombra la otra factura:** a la IA le llega la regla de
  MG-01, el motor recomienda REVISAR y avisa «COBRO DOBLE SEÑALADO».
- **La glosa sobre un servicio facturado en $ 0:** sale el aviso, con las dos
  cifras.
- **La glosa SA:** sale con su código y su sección.

Los detectores nuevos se pasaron por 52.995 textos del repositorio (el juego
dorado, las otras baterías y las glosas escritas en las pruebas). No se
dispararon en ninguno que no fuera lo que buscan.

#### Lo que faltaba, y quedó arreglado

1. **El freno del cobro doble solo veía 3 de las 7 formas de negarlo.** Los siete
   escritos FA2702 de la tanda 1 negaron el cobro doble. Con el arreglo del #1120
   el motor ya recomendaba REVISAR, pero cuatro escritos seguían saliendo LISTO:
   - M001: «NO EXISTE PRUEBA DE QUE EL MISMO PROCEDIMIENTO HAYA SIDO FACTURADO
     ANTERIORMENTE» y «SIN INDICIO DE DUPLICIDAD»;
   - M012: «NO EXISTE PRUEBA DE COBRO PREVIO EN LA FACTURA…»;
   - M087: «LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL SERVICIO YA FUE COBRADO… NO SE
     AJUSTA A LA REALIDAD»;
   - M096: «LA ENTIDAD NO ADJUNTA PRUEBA DOCUMENTAL DE FACTURACIÓN PREVIA…».

   Ahora el freno ve los siete: pide el segundo intento con la fórmula del 30-09
   y, si la IA insiste, el escrito queda NO LISTO. No marca la fórmula aprobada,
   ni lo dicho en condicional, ni lo que solo repite la glosa, ni ninguno de los
   otros 83 escritos de la tanda.
2. **El texto de la abstención quedaba NO LISTO por «no pide el levantamiento».**
   Ese texto no lo pide a propósito (01-09: «pedir el levantamiento es una defensa
   de fondo, y aquí no hay fondo»). El freno del 29-10 (MG-17) es para el escrito
   de la IA, pero también marcaba la abstención y mandaba agregarle la petición.
   Ya no. **Ojo, Yesid:** pasaba desde el 29-10 con cualquier glosa sin fechas ni
   elementos.
3. **El caché de la IA ya no guarda ni entrega respuestas vacías.** Las de Claude
   de antes del arreglo podían quedar guardadas hasta 30 días.
4. **El último intento de Claude.** Si Claude estaba sobrecargado dos veces y a la
   tercera contestaba con el texto cortado, el motor pedía repetir, se quedaba sin
   intentos y botaba la respuesta con un error de red que no hubo. Ahora se queda
   con lo que Claude alcanzó a escribir.
5. **Dos reglas del motor tenían el mismo nombre** (`_RE_FIN_DE_ORACION`), y
   Python se queda con la última. El freno del descuento pactado que el escrito
   llama «unilateral» usaba sin saberlo la otra regla, y no cortaba las oraciones
   en los dos puntos. Cada una quedó con su nombre, y hay una prueba que no deja
   repetir nombres.

#### Lo que se vio y no se tocó

- **La glosa SA sin fechas en el formulario** cae en la abstención, con un texto
  que habla de «servicio» y «cantidades». Ya pasaba antes. Con fechas, como en la
  batería, la contesta la IA.
- **D14 de la batería del 28-10** («DOBLE COBRO DEL MISMO ACTO», «ÚNICO INFORME»)
  no se reconoce como cobro doble precisado. Es otra forma de decirlo (P-69).
- **M094** trae la fórmula al revés, y **M020 y M078** ofrecen verificar y después
  dicen que «la facturación es válida». No es negar, y el freno no los marca.
- **Varias listas de familias de códigos no tienen SA** (el enrutador de la IA,
  las reglas por familia, el quality gate). La glosa SA sale, pero con trato
  genérico.

#### Lo que está probado y lo que no

**Probado:** 79 pruebas nuevas, 40 de ellas con el motor completo. Además se
deshizo cada arreglo, uno por uno (16 marchas atrás), y en todos los casos falla
alguna prueba.

**No probado:** contra la IA de verdad. Lo dice la próxima tanda en el PC.

#### PENDIENTE

- Que Yesid confirme P-179, y que diga si la abstención sin la petición de
  levantamiento queda bien así (punto 2).
- Calificar a mano los 90 escritos de la tanda 1, desde el chat. **Hecho el mismo
  día:** está en `bitacora/2026-11-10_1715_tanda-2-de-la-bateria-masiva-a-medias-y-sus-arreglos.md`.
- Las tandas 2 a 5 en el PC.

#### LO QUE SIGUE

El informe de qué arreglar primero, con los 90 escritos calificados. Quedó en la
bitácora de la tanda 2 (el archivo de las 17:15).

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `_RE_NIEGA_DUPLICIDAD`:
    - «no existe doble facturación / doble cobro»;
    - «no ha sido (re)facturado en otra factura»;
    - «ya fue cobrado / facturado» dentro del molde «la afirmación de la
      auditoría de que… no se ajusta»;
    - la pieza `sin_prueba` (`_NO_HAY_PRUEBA`), que solo cuenta si la oración
      habla del cobro doble.
  - `_RE_EL_COBRO_DOBLE_O_LA_CANTIDAD`: «cobro previo», «facturación previa»,
    «registro previo», «facturado anteriormente», «otra factura» y «factura
    anterior».
  - `_la_carga_habla_del_tema`: lee los grupos con `groupdict()` y trata
    `sin_prueba` como la carga.
  - `_RE_FIN_DE_LA_ORACION_DE_LA_CARGA`: el nombre nuevo de la segunda
    `_RE_FIN_DE_ORACION`.
  - El freno «no pide el levantamiento» no aplica si `modelo_usado` es
    `abstencion`.
  - `_llamar_ia`: no sirve del caché una respuesta vacía, ni la guarda.
  - `_llamar_anthropic`: el reintento por tope solo si queda un intento
    (`intento < 2`).
- Pruebas:
  - `tests/test_services/test_tanda_1_masiva_de_punta_a_punta.py` (40, nuevo);
  - `tests/test_services/escritos_de_la_tanda_1.py` (nuevo): los 13 escritos de
    verdad, copiados del Excel;
  - `tests/test_services/test_lo_que_mostro_la_tanda_1_masiva.py`: 39 más
    (el caché, el último intento, cada forma de negar sola, lo que no es negar,
    las dos reglas y la guardia de nombres repetidos); la prueba de la cadena ya
    no tiene el `skip` que se tragaba una falla;
  - `tests/test_services/test_bateria_9c39ebc3_cobrodoble.py`: `_motor` recibe la
    entidad y los demás datos del formulario.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-38, lo del 10-11.
