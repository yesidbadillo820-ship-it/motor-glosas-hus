### Los arreglos de «Auditoría» y de la Papelera (12-11)

**Lo que pidió Yesid el 12-11-2026:** «dale, arregle todos y siga con el siguiente
botón». Lo dijo después de ver la evaluación de «Auditoría» y lo que mostró el PC
(notas `2026-11-12_0959_…` y `2026-11-12_1116_…`). Aquí están los doce puntos de
«Auditoría», en el orden propuesto, y el defecto de la Papelera que seguía abierto.
La prueba del botón siguiente, «Papelera», va en su propia nota.

**Lo que no se tocó, porque lo decide Yesid (P-198):** el nombre del botón, que sigue
siendo «Auditoría»; si la descarga de datos en JSON se queda o se va; y si se anota
quién entra al motor.

**Cómo se comprobó.**
- Con pruebas automáticas nuevas (206, en cuatro archivos). Se corrieron contra el
  motor de antes: dos archivos ni arrancan, porque prueban piezas que no existían, y
  de los otros dos fallan 80 de 95. Las 15 que pasan son permisos que ya estaban bien.
- En vivo, en la copia con datos **ficticios**, como administración, coordinación,
  gestor y consulta, por las rutas del motor y en el navegador a 1366.
- La batería completa del motor (`bash scripts/verificar.sh`) dio **VERDE**: 27.730
  pruebas pasaron y 55 se saltaron, en 11 min 57 s. El juego dorado, 297 de 297. Son
  206 pruebas más que en la batería anterior (27.524): las nuevas de este arreglo.
- **Falta probarlo en el PC**, con los datos de verdad (mandamiento 12).

#### «Auditoría», punto por punto

| Punto de la prueba | Cómo quedó |
|---|---|
| 1. Borrar una glosa no quedaba anotado | Queda anotado, una o varias, con la factura. La purga también (abajo, en la Papelera). |
| 2. La hora salía cinco horas adelantada | Sale la de Bogotá, en la pantalla y en el Excel. |
| 3. Los filtros casi no encontraban nada | Listas con lo que de verdad hay, «Quién» por una parte del nombre, «Factura», «Desde» y «Hasta». |
| 4. El archivo no traía lo mismo que la pantalla | Una sola regla para los dos. |
| 5. El archivo se cortaba sin avisar | El archivo y el aviso dicen «van N de M». |
| 6. El archivo, en Excel | Baja un Excel de verdad, que se explica solo. |
| 7. «💾 Backup» | Se llama «Descargar datos (JSON)», dice qué es, es solo de administración y queda anotada. |
| 8. Consulta veía el botón y adentro había errores | Ya no lo ve. Y cuando el motor dice que no, la pantalla dice por qué. |
| 9. Estaba escrita en clave | Roles, acciones y tablas en palabras; la factura al lado. |
| 10. A 1366 no cabía | Cabe: cinco columnas, y lo demás al hacer clic. |
| 11. Menores | Arreglados, menos uno (abajo). |
| 12. El nombre del botón | No se cambió: lo decide Yesid. |

**Los filtros (punto 3), que era lo principal.**
- **«Qué mostrar»**, y es lo nuevo que salió del PC: «Cambios y acciones», «Quién miró
  documentos», «Constancias de contrato», «Robots» o «Todo». La pantalla abre en
  «Cambios y acciones». Así las 3.850 constancias que el motor deja en cada análisis
  ya no tapan lo que hicieron las personas; siguen ahí, a un clic.
- **«Qué hizo» y «Sobre qué»** traen lo que de verdad está anotado, con cuántos
  renglones tiene cada cosa. Antes eran cinco acciones y tres tablas escritas a mano.
- **Lo de las glosas es una sola cosa.** El motor lo anota con dos nombres («glosas» e
  «historial»); la pantalla los junta en «Glosa».
- **«Quién»** busca por una parte del nombre o del correo, sin importar mayúsculas.
- **«Factura»** trae lo que se le hizo a esa factura. Sirve también con una glosa que
  ya se borró.
- **«Desde» y «Hasta»** son días de Bogotá. Si se ponen al revés, la pantalla lo dice.
- Si con un filtro no sale nada en «Cambios y acciones», dice cuántos renglones hay en
  «Todo» y ofrece ir a verlos.

**En palabras (punto 9).**
- Los roles salen como en el menú: Gestor, Coordinación, Administración y Consulta. El
  agente de los robots sale «Robot del PC», y lo que el motor hace solo, «El motor».
- 86 acciones tienen su nombre en claro: «Borró la glosa», «Anotó la decisión de la
  entidad», «Vio la lista de soportes de una factura»… Las 25 que más salen en el PC
  están todas. La que no tenga nombre sale con su código en minúsculas, sin rayas.
- Al lado de «Glosa» van la factura y la entidad, no el número interno.
- La pantalla tiene título, «Registro de actividad», y una línea que dice qué es y
  cuántos renglones hay.
- El botón de la descarga ya no nombra la Ley 1581 de 2012: dice qué hace. Lo propuso
  Claude; si Yesid la quiere de vuelta, se pone.

**La descarga (puntos 4, 5 y 6).**
- **«Descargar en Excel»** baja lo que está filtrado en pantalla. Se probó con trece
  filtros: el archivo trae los mismos renglones que la lista, en el mismo orden.
- El archivo empieza diciendo qué es, quién lo bajó y cuándo, con qué filtros y
  cuántos renglones lleva. Si son más de 50.000 lleva los más nuevos y lo dice arriba;
  la pantalla también avisa.
- Cada texto va como texto: una celda que empiece por «=» ya no se lee como fórmula.
- **Cada descarga queda anotada** en el propio registro: quién, cuántos renglones y con
  qué filtros.

**«Descargar datos (JSON)» (punto 7).** Era «💾 Backup».
- Solo lo ve administración. Coordinación ya no ve un botón que no podía usar.
- Antes de bajar dice qué lleva, que **no es la copia de seguridad** y que no se puede
  volver a cargar en el motor.
- Queda anotada, con cuántas glosas y cuánto pesó. El archivo ya no se llama «backup».
- **Si se queda o se va lo decide Yesid.** Mientras no lo diga, se queda (PN-04).

**Menores (punto 11).**
- El paginador viejo ya no se queda cuando el filtro no encuentra nada.
- «Actualizar» se apaga mientras carga, y una respuesta que llega tarde no pisa a la
  nueva.
- El equipo desde el que se hizo cada cosa sale al abrir el renglón.
- El nombre del archivo lleva la fecha de Bogotá.
- La historia de una glosa por detrás (`/audit/glosa/…`) miraba solo «glosas»; ahora
  mira los dos nombres.
- Si el motor no puede anotar un renglón, ya no se calla: lo deja dicho en su propio
  registro.
- **No se hizo:** las cinco rutas del registro que ninguna pantalla usa siguen ahí. La
  nota de la prueba decía que una de ellas resolvía los filtros; se hizo una nueva,
  porque la vieja no trae cuántos renglones hay ni las clases.

#### La Papelera

| Lo que pasaba | Cómo quedó |
|---|---|
| Al borrar una glosa se perdía lo que colgaba de ella | La Papelera lo guarda y «Restaurar» lo devuelve. |
| La glosa restaurada volvía con otro número | Vuelve con el suyo, si nadie lo tomó. |
| Borrar no quedaba anotado | Queda anotado, con la factura, el valor, el motivo y lo que se fue con ella. |
| Si la copia no se podía guardar, la glosa se borraba igual | No se borra, y lo dice. |
| A los 30 días el motor la sacaba sin anotarlo | Deja un renglón por glosa, con la factura y con quién la había borrado. |
| La purga a mano anotaba un número interno | Anota la factura y quién la había borrado. |

- **Qué es «lo que colgaba»:** los renglones de conceptos, las versiones del escrito,
  los comentarios y la conciliación con sus adjuntos. La lista no está escrita a mano:
  se lee del propio motor, para que no se quede atrás cuando aparezca otra tabla.
- **Se vio en vivo:** una glosa con 22 conceptos se borró, la base quedó sin ninguno, y
  al restaurarla volvieron los 22, con su mismo número.
- **El aviso al restaurar** dice si volvió con su número y con cuántos renglones.
- **Las glosas borradas antes de este arreglo** vuelven sin lo que colgaba: de ellas no
  se guardó. En el PC la Papelera está vacía, así que no le pasa a ninguna.
- **El motor del PC gana una columna** en la tabla de la Papelera. La agrega solo al
  arrancar; se vio hacerlo sobre la copia de prueba, que ya tenía datos.

#### Lo que dijo el contador de pantallas del PC

Yesid mandó ese mismo día el conteo. El motor cuenta desde el 09-11.
- **«Auditoría» se abrió 1 vez en cuatro días.** Papelera, Expediente y Sugerencias,
  1 vez cada una; Diagnóstico, 2; Usuarios, 6. Siempre administración.
- Las que más se abren: Glosas ADRES (74), Inicio (61), Analizar (50), Conciliación
  (38), Pre-auditoría (32), Validador (23), Objeciones DGH (16) y Bandeja (16).
- Por eso «Auditoría» quedó sencilla: sin gráficas ni tableros.

#### PENDIENTE

- **Probarlo en el PC** (mandamiento 12): abrir «Auditoría» con una cuenta de
  administración, filtrar por una factura y bajar el Excel.
- **P-198**, lo que decide Yesid: el nombre del botón, si «Descargar datos (JSON)» se
  queda y si se anota quién entra al motor.
- **Lo que quedó de la Papelera** está en su nota de prueba y en P-201 (nació como
  P-200; el número chocó con el de otro chat y se cambió ese mismo día).
- **Otras partes del motor todavía miran solo «glosas»** al leer el registro: son
  cuentas viejas que ninguna pantalla usa. No se tocaron.
- **El Word de la guía de uso** sigue atrás desde el 10-11. La guía en texto está al
  día.

#### LO QUE SIGUE

- Lo que Yesid ordene de la prueba de «Papelera» (P-201).
- Después: Expediente, Sugerencias y Diagnóstico, y los dos de «En prueba».

#### CHANGELOG

- **Servicios nuevos:** `app/services/registro_actividad.py` (la regla única del
  registro: filtros, clases, nombres en claro y el Excel) y `app/services/papelera.py`
  (borrar, restaurar y purgar, con lo que cuelga de la glosa).
- **Rutas:** `app/api/routers/audit.py` (lista con los filtros nuevos, `/audit/filtros`,
  `/audit/export.xlsx`; el CSV usa la misma regla), `app/api/routers/papelera.py`,
  `app/api/routers/glosas.py` (los dos borrados), `app/api/routers/admin.py` (la
  descarga de datos queda anotada y cambia de nombre).
- **Base:** columna `colgaba_json` en `glosas_eliminadas` (`app/models/db.py`; el
  arranque la agrega, `app/main.py`).
- **Mantenimiento:** `app/services/mantenimiento.py` (la purga de la noche deja
  rastro). `app/repositories/audit_repository.py` (avisa si no pudo anotar).
- **Pantallas:** `static/index.html` (el panel de «Auditoría» y el aviso de
  «Restaurar») y `static/v2/v2-base.js` (quién ve «Auditoría»).
- **Guía y registro:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (1.2, 4.16 y 4.22) y
  `docs/DECISIONES_DEL_AUDITOR.md` (PN-34, P-198 y P-201).
- **Pruebas nuevas:**
  `tests/test_services/test_el_registro_de_actividad_una_sola_regla.py` (85),
  `tests/test_api/test_auditoria_la_lista_y_la_descarga_dicen_lo_mismo.py` (57),
  `tests/test_api/test_la_papelera_guarda_lo_que_cuelga_de_la_glosa.py` (26) y
  `tests/test_frontend/test_auditoria_los_arreglos_en_la_pantalla.py` (38). Ajustadas:
  la del menú por rol y la de la Papelera de la mañana.
