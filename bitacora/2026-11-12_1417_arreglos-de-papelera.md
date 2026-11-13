### Los arreglos de «Papelera» (12-11, tarde)

**Lo que pidió Yesid el 12-11-2026 (1:24 p. m.):** «dale, arregle todos y siga con el
siguiente botón». Lo dijo con la evaluación de «Papelera» a la vista (nota
`2026-11-12_1203_prueba-y-error-de-papelera.md`, P-201). Aquí están los diez puntos.
La prueba del botón siguiente, «Expediente», va en su propia nota.

**Lo que no se decidió por él (sigue en P-201):**
- si una glosa ya radicada o con decisión se puede eliminar. Hoy **se avisa y se deja**;
- si «Borrar para siempre» es solo de administración. Hoy es también de coordinación;
- si 30 días es el plazo. Sigue en 30.

**Dos correcciones a la nota de la prueba** (se dijeron mal y aquí se enmiendan):
- Decía que desde «Historial» se borraba con una «X». **No es así:** esa función está
  en la página, pero ningún botón la llama. El segundo sitio de verdad es el menú
  «⋯ → Eliminar» de «Mis glosas».
- Decía «se borraron radicadas» mirando el estado «RADICADA». Ese estado es como nace
  la glosa cuando se recibe. Lo que cuenta como «ya se radicó» es la constancia de que
  la **respuesta** se radicó ante la entidad. Con esa también se borraban sin preguntar.

**Cómo se comprobó.**
- Con pruebas automáticas nuevas (157, en tres archivos). Se corrieron contra el motor
  de antes: un archivo ni arranca, porque prueba una pieza que no existía, y de los
  otros dos fallan 89 de 108. Las 19 que pasan son cosas que ya estaban bien.
- En vivo, en la copia con datos **ficticios**, como administración, coordinación,
  gestor y consulta, por las rutas del motor y en el navegador a 1366.
- La batería completa del motor (`bash scripts/verificar.sh`) dio **VERDE**: 28.068
  pruebas pasaron y 55 se saltaron, en 11 min 46 s. El juego dorado, 297 de 297.
  Corrió sobre la rama principal ya con los PR #1143 y #1144 de otros chats, que
  entraron mientras tanto. Son las 27.751 de antes, las 157 nuevas de este arreglo,
  las 150 del #1143 y las 10 del #1144.
- **La primera corrida dio ROJO**, por 4 pruebas viejas de la lista de la papelera
  que la llaman por dentro, sin pasar por la ruta: el cambio les pedía un dato de
  más. Se corrigió el cambio, no las pruebas, y se corrió todo otra vez.
- **Mientras corría esa batería entró otro PR, el #1145** (otro chat: el motor de los
  dictámenes). No toca nada de la papelera. Se juntaron los dos en una fusión de
  ensayo, aparte: encajan sin chocar, el registro unido no repite números, y ahí
  pasaron el formato y 798 pruebas (las del #1145, las de la papelera y el juego
  dorado). Lo que se subió es lo que la batería probó.
- **La batería completa sobre la unión con el #1145 también dio VERDE:** 28.137
  pruebas pasaron y 55 se saltaron, en 11 min 37 s; el juego dorado, 297 de 297. Las
  69 de más son las del #1145.
- **Yesid fusionó el PR #1146 a las 3:22 p. m.**, dos minutos después de abierto. Lo
  que quedó en la rama principal es, archivo por archivo, lo mismo que probó esa
  segunda batería (se comprobó). El CI de GitHub murió sin correr, en los dos
  intentos; quedó dicho en el comentario del PR.
- **Falta probarlo en el PC**, con los datos de verdad (mandamiento 12).

#### Los diez puntos

| Punto de la prueba | Cómo quedó |
|---|---|
| 1. Restaurar podía dejar dos glosas de la misma factura | El motor mira antes y avisa. Se restaura solo si se confirma, y queda anotado. |
| 2. Cualquier glosa se eliminaba sin freno | Una sola pregunta en los dos sitios: dice cuál es, avisa lo que hay que saber y pide la razón, que es obligatoria. Avisa; no impide. |
| 3. «Purgar» estaba a un clic y no decía cuál | Se llama «Borrar para siempre», y la pregunta dice la factura y el valor. |
| 4. El número de una glosa borrada lo podía tomar otra | Las bases nuevas ya no. La del PC se convierte con una herramienta que corre Yesid (abajo). |
| 5. Consulta veía el botón y adentro no podía ver nada | Ya no lo ve. El gestor sí. |
| 6. La lista no decía por qué se borró, ni dejaba buscar | Dice por qué, quién y a qué hora; tiene buscador y cuenta cuántas hay. |
| 7. El nombre del paciente viajaba sin mostrarse | Ya no viaja. |
| 8. «Restaurar» no decía cuál glosa | Dice la factura, la entidad y el valor. |
| 9. No decía claro lo de los 30 días | Lo dice arriba, y que queda anotado en «Auditoría». |
| 10. Menores | «EPS» es «Entidad». La búsqueda por quien borró ya no exige el correo completo. Las tres rutas sin botón siguen ahí (abajo). |

**La pregunta de eliminar (punto 2).** Había dos distintas y ahora es una.
- En «Mis glosas» era una ventanita del navegador: nombraba el número interno y la
  razón era «recomendada». En la bandeja nueva tampoco la exigía.
- Ahora el motor le dice a la pantalla cuál glosa es (factura, entidad, código y
  valor) y qué hay que saber antes. Avisa cuatro cosas: que la respuesta ya se radicó,
  que la entidad ya decidió, que está en conciliación o que tiene nota crédito.
- **La razón es obligatoria** (al menos 3 letras), por cualquier camino: las dos
  pantallas y también el borrado en lote. Queda en la papelera y en «Auditoría».
- El aviso de «Glosa eliminada» trae «Ir a la papelera», que la abre con esa factura
  ya buscada.

**Restaurar (puntos 1 y 8).**
- Si la factura se volvió a cargar y ya hay en la bandeja una glosa con el mismo
  código y de la misma entidad, el renglón dice «Ya hay otra en la bandeja».
- Al restaurarla, la pregunta avisa que quedarían dos. Si aun así se restaura, queda
  anotado en «Auditoría» que se hizo sabiendo.
- Se vio en vivo: el motor contestó «Ya hay una glosa de la factura … Si restaura
  esta, quedan 2», y no la restauró hasta que se insistió.

**La lista (puntos 6, 7 y 9).**
- Columnas: Entidad, Factura (con el código y el estado que tenía), Valor, Quién y
  cuándo (el nombre, y la hora de Bogotá), Por qué, Le quedan y Acciones.
- El buscador encuentra por una parte de la factura, de la entidad, del código, de
  la razón o de quien la eliminó, sin importar tildes ni mayúsculas. No busca dentro
  del escrito de la glosa.
- Con 299 glosas en la papelera la lista llegó en 0,05 s, y cada búsqueda, en 0,04 s
  o menos.
- A 1366 cabe sin deslizar de lado.

**El número de las glosas (punto 4), que era el delicado.**
- **Qué pasaba:** la base le da a la glosa nueva «el número más alto que haya, más
  uno». Si se borra la última que entró, la siguiente toma su número. Y por el número
  la nombran, sin nada que las ate, las notas privadas, los hilos de comentarios, las
  tareas, las sugerencias y el registro: todo eso quedaría apuntando a la glosa nueva.
- **Las bases nuevas** ya nacen sin reusar números (lo declara el modelo).
- **La del PC ya existe, y no se toca sola.** Hay que rehacer la tabla de las glosas,
  y eso no lo hace el motor al arrancar: se hace a mano, con una herramienta
  (`tools/glosas_sin_reusar_numeros.py`) que tiene tres pasos. **Se corren de a uno,
  leyendo lo que dice cada uno antes de seguir. No se pegan los tres juntos.**

Paso 1, mirar. Solo lee: dice cómo está la tabla y si se puede convertir.

```
cd C:\motor-glosas\repo
.\venv\Scripts\python.exe tools\glosas_sin_reusar_numeros.py
```

Paso 2, ensayo. Hace todo sobre una **copia** y la revisa. La base no se toca.

```
cd C:\motor-glosas\repo
.\venv\Scripts\python.exe tools\glosas_sin_reusar_numeros.py --ensayo
```

Paso 3, de verdad. Solo si el ensayo dijo «EL ENSAYO SALIÓ BIEN». Deja una copia de
seguridad y convierte la base. No hace falta cerrar el motor: la herramienta le
pregunta si hay gente trabajando, y antes de empezar pide escribir CONVERTIR.

```
cd C:\motor-glosas\repo
.\venv\Scripts\python.exe tools\glosas_sin_reusar_numeros.py --aplicar
```

- **Esta parte se rehízo ese mismo día por la tarde**, ya fusionado el PR #1146. La
  primera versión se había probado solo con el motor apagado, y pedía «motor
  cerrado»; con el motor escribiendo, el ensayo no terminaba. Está contado en la nota
  `2026-11-12_1600_la-herramienta-del-numero-de-las-glosas-con-el-motor-abierto.md`.
  Los pasos de arriba son los de ahora.
- En la primera versión de esta nota los tres pasos iban en un solo bloque, con
  renglones «::», que PowerShell no entiende. Pegarlo entero habría corrido también
  el paso 3. Por eso ahora van separados.
- Se corre en PowerShell, con la sesión normal del auditor. **No** como administrador.
- El ensayo y la de verdad necesitan libre en el disco lo que pesa la base (unos
  870 MB). Si no cabe, la herramienta lo dice y no empieza; se le puede dar otra
  carpeta con `--carpeta`.
- Todo va de una sola vez: si algo no cuadra, se deshace y la base queda igual. Antes
  de dar el cambio por bueno comprueba que las glosas son las mismas (cuántas y su
  contenido entero), que las columnas y los 17 índices quedaron iguales, que no se
  rompió ninguna llave y que la base entera está sana.
- Si la tabla tuviera algo que la herramienta no sabe copiar, se niega y dice qué es.
- **Se probó aquí** sobre una copia de la base ficticia (7.613 glosas): el ensayo dejó
  el archivo idéntico, «aplicar» tardó medio segundo, y después la glosa nueva tomó el
  7.917 y no el 7.916 de la que se acababa de borrar. El motor arrancó y trabajó
  normal sobre la base convertida.
- **No se ha probado con la base de verdad:** eso es el paso 2 en el PC.

**Lo que no se hizo.**
- El motor tiene borrado en lote (hasta 200), una cuenta de la papelera y una búsqueda
  por número interno que ningún botón usa. Siguen ahí. El borrado en lote ya pide la
  razón.
- La función de la «X» de «Historial», que ningún botón llama, se dejó con la misma
  pregunta de todos los sitios, por si vuelve a usarse.

#### PENDIENTE

- **Probarlo en el PC** (mandamiento 12): eliminar una glosa de poco peso desde la
  bandeja, mirar la papelera, buscarla y restaurarla.
- **Correr la herramienta del número de las glosas**, en ese orden: mirar, ensayo y
  aplicar. Mientras no se corra, el PC sigue como estaba: no se daña nada. **Con la
  versión de la tarde**, no con la del PR #1146 (ver la nota de las 16:00).
- **P-201**, lo que decide Yesid: si las glosas ya radicadas o con decisión no se dejan
  eliminar; si «Borrar para siempre» es solo de administración; y el plazo de 30 días.
- **El Word de la guía de uso** sigue atrás desde el 10-11. La guía en texto está al
  día.
- **Tercera vez en el día que dos chats toman el mismo número del registro.** La
  pregunta de «Expediente» iba a ser P-202, y otro chat fusionó la suya con ese
  número mientras corría la batería. Esta vez se vio antes de subir y pasó a P-203.
  La propuesta para que no vuelva a pasar está en la nota de las 13:06.

#### LO QUE SIGUE

- Lo que Yesid ordene de la prueba de «Expediente» (P-203).
- Después: Sugerencias y Diagnóstico, y los dos de «En prueba».

#### CHANGELOG

- **Servicios:** `app/services/papelera.py` (la pregunta antes de borrar, la razón
  obligatoria, el aviso al restaurar y la lista con buscador) y, nuevo,
  `app/services/glosas_sin_reusar_numeros.py` (la conversión de la tabla).
- **Herramienta nueva:** `tools/glosas_sin_reusar_numeros.py`.
- **Rutas:** `app/api/routers/glosas.py` (`/glosas/{id}/antes-de-eliminar`; el borrado y
  el borrado en lote piden la razón) y `app/api/routers/papelera.py` (la lista con
  `buscar` y las cabeceras `X-Total` y `X-Tope`; restaurar con `aun_asi`).
- **Base:** `app/models/db.py` (las bases nuevas no reusan el número de las glosas).
- **Pantallas:** `static/index.html` (la papelera y la pregunta de eliminar),
  `static/v2/v2-bandeja.js` (la misma pregunta) y `static/v2/v2-base.js` (consulta no
  ve «Papelera»).
- **Guía y registro:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (1.2, 3.2, 4.6 y 4.22) y
  `docs/DECISIONES_DEL_AUDITOR.md` (PN-35, P-201 y P-203).
- **Pruebas nuevas:**
  `tests/test_api/test_la_papelera_pregunta_antes_y_avisa.py` (60),
  `tests/test_services/test_el_numero_de_una_glosa_no_se_reusa.py` (49) y
  `tests/test_frontend/test_papelera_los_arreglos_en_la_pantalla.py` (48). Ajustadas:
  las de la papelera de la mañana y la del borrado en lote (ahora mandan la razón), y
  la del menú por rol.
