### Prueba y arreglos de «Pre-auditoría antes de facturar» (13-11)

**Lo que pidió Yesid el 13-11-2026 (9:10 a. m.):** «arregla todo lo de sugerencias y
todo lo que salga en los botones que hacen falta». Este es el segundo de los tres que
faltaban: el primero de «En prueba». Aquí va la prueba y lo que se arregló.

**Qué es.** Un tablero que solo se lee. Muestra lo que el sistema de facturación del
hospital le consulta al motor **antes** de expedir cada factura, y lo que el motor le
contestó: aprobada, con advertencia o bloqueada, con sus reparos. Lleva la etiqueta
«Experimental». No es la «Pre-auditoría» de «5 · Facturas nuevas», que es otra página.

**Cómo se probó, y su límite.**
- En la copia de prueba, con datos **ficticios**, a 1366 de ancho, con las cuatro
  cuentas, por las rutas y en el navegador.
- La copia solo tenía 3 evaluaciones, todas hechas a mano. Se crearon 7 más por la
  puerta del sistema del hospital: una limpia, cuatro bloqueadas, una con advertencia y
  una bloqueada que después se corrigió.
- No se llamó a ninguna IA: la copia no tiene claves, y las reglas que se probaron son
  las fijas del motor.
- **Lo que no se pudo ver aquí:** si en el PC hay evaluaciones de verdad. La guía dice
  que la pantalla no está conectada con el sistema del hospital. Lo dice el comando del
  final.

**Nota (la pone Claude): 6 de 10, como estaba.**

| Parte | Nota | Por qué |
|---|---|---|
| Lo que muestra | 7 | Las cuatro cifras se entienden y separan lo revisado a mano. El detalle de cada reparo es claro. |
| Cómo se usa | 5 | La hora corrida, la búsqueda que pedía el número exacto, y a una de las tres cuentas que la ven no le cargaba. |

**Lo que sí estaba bien, para que conste.**
- Abre en menos de un segundo y no se desliza de lado.
- «Dinero salvado» cuenta solo lo bloqueado que volvió a pasar. Lo bloqueado que no
  volvió va aparte, como «Riesgo sin resolver».
- Las cifras no cuentan lo que una persona revisa a mano en «Validadores» (11-11).
- Cada reparo dice qué regla lo encontró y cuánto está en riesgo.

**Lo que no cuadraba, y cómo quedó.**

| # | Cómo estaba | Cómo quedó |
|---|---|---|
| 1 | **La hora salía 5 horas corrida:** una evaluación de las 10:26 a. m. decía «03:26 p. m.». | Sale la de Bogotá. |
| 2 | **A «consulta» le salía en el menú, pero el motor le decía que no.** Veía dos veces «el servidor respondió con error 403 sin explicación». | La puede leer, como coordinación y administración. Anotar una evaluación sigue pidiendo gestor o más. |
| 3 | **Buscar pedía el número exacto.** Con «559077» o con «hus559077» no encontraba la HUS559077. Y al no encontrar decía «Todavía no hay evaluaciones». | Busca por un pedazo del número, sin importar mayúsculas. Si no hay, dice «No hay evaluaciones con esos filtros». |
| 4 | El título decía **«Pre-Auditoría Concurrente»**. El menú la llama «Pre-auditoría antes de facturar» desde el 09-11. | El mismo nombre del menú. «Dictamen» pasó a «Resultado» y «Regla determinista» a «Regla fija del motor». |
| 5 | Lo revisado **a mano** salía en la tabla mezclado, sin decirlo: las cifras decían 7 y la tabla mostraba 10. | Cada fila revisada a mano lleva la marca «a mano». |
| 6 | **El nombre del modelo de IA** le llegaba a cualquiera, y también el correo de quien revisó a mano. | El modelo solo le llega a administración (regla del 06-10); a los demás, «con IA». El correo ya no viaja. |
| 7 | Menores: el detalle no se cerraba con Esc; traía 300 filas y callaba si había más; sin red decía «Failed to fetch». | Se cierra con Esc; dice «Aquí van las 300 más recientes»; «no hay conexión con el motor». |

**Lo que se vio y no se tocó.**
- **El gestor no la tiene en el menú**, aunque el motor sí le contesta. Ya era así
  antes del menú por etapas, y ese menú dejó a cada rol con las mismas pantallas
  (PN-26). No se cambió.
- Las reglas del motor (qué bloquea y qué advierte) no se revisaron: esta prueba fue de
  la pantalla.
- En el detalle, una factura con el mismo servicio dos veces muestra el mismo reparo
  de tarifa dos veces, uno por renglón. Es correcto, pero se lee repetido.

**Cómo se comprobó.**
- **45 pruebas nuevas:** 28 del motor y 17 de la pantalla. Contra el código de antes,
  16 de las del motor fallan y las de la pantalla ni arrancan (les falta lo nuevo).
  Las otras 12 vigilan lo que ya estaba bien. Se ajustaron 3 pruebas viejas, que
  entraban con el permiso que ya no se pide para leer.
- **En vivo**, antes y después: la hora (03:26 p. m. → 10:26 a. m.); «900103» y
  «ce900103» encuentran las dos evaluaciones de esa factura; «NOEXISTE» dice que no hay
  con esos filtros; a consulta le carga igual que a coordinación; el detalle se cierra
  con Esc; no salió ninguna ventanita ni error de la página.
- **La batería completa** se corre al cerrar la tanda. El resultado va en la nota de
  cierre.

**Para ver en el PC.** Un comando que **solo lee** y muestra solo cuentas: cuántas
evaluaciones hay, de quién, de cuándo, y cuántas veces se abrieron esta pantalla,
«Salud Total» y «Diagnóstico». Se probó aquí sobre la copia. PowerShell, sesión normal,
sin ser administrador:

```
cd C:\motor-glosas\repo
@'
import sqlite3
from app.core.config import get_settings
url = get_settings().database_url
if not url.startswith("sqlite"):
    raise SystemExit("La base no es SQLite: este comando no sirve. Mande este renglon al chat.")
c = sqlite3.connect("file:" + url.replace("sqlite:///", "", 1).replace("\\", "/") + "?mode=ro", uri=True)
q = lambda s: c.execute(s).fetchall()
print("1. evaluaciones en total | del sistema del hospital | a mano:", q("select count(*), sum(case when coalesce(actor,'') not like '%@%' then 1 else 0 end), sum(case when actor like '%@%' then 1 else 0 end) from pre_auditoria_eventos")[0])
print("2. por resultado (resultado, cuantas):", q("select estado, count(*) from pre_auditoria_eventos group by 1 order by 2 desc"))
print("3. la primera y la ultima fecha:", q("select min(creado_en), max(creado_en) from pre_auditoria_eventos")[0])
print("4. con cruce clinico de IA | sin el:", q("select sum(case when coalesce(modelo_utilizado,'') <> '' then 1 else 0 end), sum(case when coalesce(modelo_utilizado,'') = '' then 1 else 0 end) from pre_auditoria_eventos")[0])
print("5. veces que se abrio cada pantalla, por rol:", q("select pantalla, rol, sum(veces) from uso_pantallas where pantalla in ('pre-auditoria','salud-total','diagnostico') group by 1,2 order by 1,2"))
c.close()
'@ | .\venv\Scripts\python.exe -
```

#### PENDIENTE

- **Correr en el PC el comando de arriba** y pegar la salida. Con eso se sabe si la
  pantalla tiene datos de verdad o sigue vacía.
- **Que Yesid confirme** que consulta la pueda leer (PN-37). Se dejó así porque ya la
  tenía en el menú.
- En la copia de prueba quedaron 7 evaluaciones de prueba. No están en ningún otro
  lado.

#### LO QUE SIGUE

- La prueba y los arreglos de «Salud Total», el último de los tres.
- Después, «Analizar glosa» a fondo.

#### CHANGELOG

- `app/api/routers/pre_auditoria.py`:
  - `GET /pre-auditoria/resumen`, `/eventos` y `/eventos/{id}` los lee cualquier
    sesión; `POST /evaluar` sigue pidiendo gestor o más;
  - `creado_en` con su zona;
  - la búsqueda por factura es por un pedazo, sin importar mayúsculas, y con el «%»
    como letra;
  - `modelo_utilizado` solo para administración; nuevos `con_ia` y `a_mano`; `actor`
    dice «his» o «persona», sin el correo.
- `static/index.html`:
  - el panel: título, filtros y buscador en claro;
  - `preAudFila()` (marca «a mano», columna del cruce, teclado), `preAudPintarTabla()`
    (sin resultados con filtros, tope dicho), `preAudPedir()` (motivo en claro),
    `preAudModal()` (Esc).
- Pruebas nuevas, las dos con el nombre `test_preauditoria_antes_de_facturar_…`: una en
  `tests/test_api/` (28) y otra en `tests/test_frontend/` (17). Ajustadas
  `test_pre_auditoria_evaluar.py`, `test_pre_auditoria_rips_y_tablero.py` y
  `test_preauditoria_limites_y_metrica.py`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: 4.17 entera.
