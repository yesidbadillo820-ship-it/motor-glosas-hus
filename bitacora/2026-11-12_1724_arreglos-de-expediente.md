### Arreglos de «Expediente» (12-11)

**Lo que pidió Yesid el 12-11-2026 (4:39 p. m.):** «dale, arregle todos y siga con el
siguiente botón», con la evaluación de «Expediente» a la vista (5 de 10, diez puntos:
`2026-11-12_1417_prueba-y-error-de-expediente.md`). Aquí van los diez arreglos. La
prueba del botón que sigue, «Sugerencias», va en su propia nota.

**Qué cambió, punto por punto.**

| # | Cómo estaba | Cómo quedó |
|---|---|---|
| 1 | «Inteligencia» no cargaba desde el 19-08: se quedaba en «Barriendo la operación…». | Carga. Y cuenta lo vencido con la misma regla de Inicio, la Bandeja y «Vencimientos»: en la copia, 3.417 vencidas y 186 por vencer en las cuatro. Antes decía 4.728. |
| 2 | El gestor y el de consulta veían desde qué equipo se hizo cada cosa y lo que costó cada llamada a la IA. | Ven el expediente **recortado**: sin equipos, sin costos y sin quién miró los documentos. Coordinación y administración ven todo. |
| 3 | «Ver toda la factura» se pintaba y se borraba sola. | Se queda arriba, con los totales y un botón por glosa. Al tocar una, su expediente se abre debajo. |
| 4 | La caja decía «ID de glosa o factura». Con «700» abría la glosa 700 y escondía 19 facturas. Traía 10 sin avisar. Sin botón. | Busca por **factura**. Lista las facturas con su entidad, cuántas glosas tienen y cuánto suman. Muestra 20 y dice cuántas hay. El número interno va aparte. Tiene botón «Buscar». |
| 5 | Una glosa eliminada salía como «no existe». | Dice que está en la papelera, quién la eliminó, cuándo, por qué y cuántos días quedan. Trae «Ir a la papelera». |
| 6 | «GLOSA #7913», «PAGADOR», «AUDITOR» con un correo, «AI CALL», «detalle técnico» en crudo. | «Factura», «Entidad», «Responsable» por su nombre, «N.º interno» al final. La línea de tiempo usa las palabras de «Auditoría» («Borró la glosa»…) y «Más datos» sale en renglones. |
| 7 | Sin constancia afirmaba «Contrato … vigente al…» con la fecha de radicación, la de recepción o la de hoy, sin decir cuál. | Dice: «Según la malla, el contrato … regía el 15/09/2025, que es la fecha de radicación de la factura y no la del servicio». Sin el verde del veredicto. |
| 8 | De «Mi día», «Mi desempeño» e «Inteligencia» no había cómo volver. «Abrir en Analizar» dejaba el menú en «Expediente». | Las tres traen arriba «← Volver al expediente», y lo que estaba abierto sigue ahí. El menú marca dónde se está. |
| 9 | Viajaba el nombre del paciente, y con cada expediente el motor buscaba hasta 25 soportes para una lista que nadie veía. | Ya no viaja ninguna de las dos cosas. |
| 10 | «Error 500» sin explicar; un texto de «vos»; «toda la factura» sumaba varias con un pedazo del número; un «%» traía cualquier cosa. | Los errores dicen qué pasó. Todo de «usted». El número de la factura se compara entero. El «%» se busca como letra. |

De paso, el botón **«📜 Timeline»** de la ventana de una glosa ahora se llama
**«📜 Línea de tiempo»**.

**Lo que se hizo sin que Yesid lo escogiera** (lo propuso Claude; queda en PN-36 y
P-203 del registro):
- **«Inteligencia» se revivió.** La nota proponía revivirla con la regla única o quitar
  el botón. No se quitó nada (PN-04).
- **El gestor ve el expediente recortado.** Había tres caminos: completo, recortado o
  ninguno. Se dejó el de en medio porque no le quita el botón a nadie. Si Yesid
  prefiere otro, es un cambio pequeño.

**Una cifra mía estaba mal.** La nota de la prueba decía que la Bandeja contaba 2.347
vencidas. Se había medido la pestaña «Abiertas» con el filtro de vencidas. La pestaña
«Vencidas» de la Bandeja dice 3.417 ($ 2.319.747.945), lo mismo que Inicio. Ya está
corregido en esa nota y en su comando para el PC. La conclusión no cambia.

**Cómo se comprobó, y su límite.**
- **86 pruebas nuevas.** Corridas contra el código de antes, fallan 78: prueban los
  defectos. Las otras 8 vigilan lo que ya estaba bien. Se ajustaron 3 pruebas viejas
  que describían la pantalla anterior.
- **En vivo**, en la copia con glosas ficticias, a 1366 de ancho, con coordinación,
  gestor y consulta:
  - «700» lista 19 facturas y, aparte, la glosa de número interno 700;
  - «70» dice «Hay 248 facturas… Aquí van las 20 más recientes»;
  - una factura con dos glosas muestra las dos, y al tocar la segunda el resumen sigue;
  - una factura eliminada muestra el aviso, e «Ir a la papelera» la deja buscada allá;
  - «Inteligencia» dice 3.417 y 186, y sus cinco botones llevan a pantallas que existen;
  - el gestor no ve ningún equipo ni costo; a consulta no le sale «Abrir en Analizar»;
  - nada se desliza de lado y la página no dio errores.
- **Lo que no se pudo probar aquí:** con glosas de verdad. Tampoco el renglón del
  contrato sin constancia con una entidad real: en la copia las entidades son
  ficticias y ninguna está en la malla. Ese texto se probó corriendo la pantalla con
  datos armados a propósito.
- **La batería completa del motor** (`bash scripts/verificar.sh`) dio **VERDE**: 28.277
  pruebas pasaron y 55 se saltaron, en 11 min 52 s. Son las 28.191 de la rama
  principal y las 86 nuevas.

**Lo que se vio y no se tocó.**
- **El asistente del chat** recibe el expediente completo, con el nombre del paciente.
  Hoy está apagado. Si se enciende, hay que recortarlo igual.
- **Abrir un expediente recorre todo el registro de actividad**, porque no tiene un
  índice por glosa. En la copia (461 renglones) tarda 0,01 s. El comando de abajo
  mide cuánto tarda en el PC.
- **Una glosa que entre sin ninguna fecha nace con «0 días»,** y todas las cuentas la
  leen como «vence hoy». En la copia no hay ninguna así (hay 10 sin fecha: 7 con 20
  días y 3 sin días). El comando dice cuántas hay en el PC.

**Para ver en el PC, después de fusionar.** En pantalla: abrir «Expediente», buscar una
parte de una factura, abrir una con varias glosas y entrar a «Inteligencia». Y este
comando, que **solo lee** y muestra solo cuentas. PowerShell, sesión normal, sin ser
administrador:

```
cd C:\motor-glosas\repo
@'
import sqlite3, time
from app.core.config import get_settings
url = get_settings().database_url
if not url.startswith("sqlite"):
    raise SystemExit("La base no es SQLite: este comando no sirve. Mande este renglon al chat.")
c = sqlite3.connect("file:" + url.replace("sqlite:///", "", 1).replace("\\", "/") + "?mode=ro", uri=True)
print("1. glosas | renglones del registro de actividad:", c.execute("select count(*) from historial").fetchone()[0], "|", c.execute("select count(*) from audit_log").fetchone()[0])
print("2. glosas sin ninguna fecha, por dias guardados (dias, cuantas):", c.execute("select dias_restantes, count(*) from historial where fecha_recepcion is null and fecha_radicacion_factura is null group by 1 order by 2 desc limit 5").fetchall())
ids = [r[0] for r in c.execute("select id from historial order by random() limit 5")]
c.close()
from app.database import SessionLocal
from app.models.db import UsuarioRecord
from app.services import bandeja_glosas, centro_inteligencia, expediente
db = SessionLocal()
try:
    t = time.time()
    dx = centro_inteligencia.diagnostico(db)
    print("3. Inteligencia tarda %.2f s | fuentes que no pudo leer: %d" % (time.time() - t, len(dx.get("fuentes_caidas") or [])))
    for a in dx["acciones"]:
        if a["pantalla"] == "vencimientos":
            print("   - %s: %s | valor %s" % ("VENCIDAS" if a["prioridad"] == 1 else "por vencer", a["cantidad"], int(a["valor_en_juego"] or 0)))
    u = db.query(UsuarioRecord).filter(UsuarioRecord.rol == "SUPER_ADMIN").first()
    r = bandeja_glosas.resumen(db, u, alcance="todas")["por_vencer"]
    print("4. Inicio cuenta | vencidas: %s (valor %s) | por vencer: %s (valor %s)" % (r["vencidas"], int(r["valor_vencidas"] or 0), r["glosas"], int(r["valor"] or 0)))
    from app.api.routers.glosas import construir_expediente
    for i, gid in enumerate(ids, 1):
        t = time.time()
        d = expediente.para_la_pantalla(db, u, construir_expediente(gid, db, con_soportes=False))
        print("5.%d abrir un expediente: %.2f s | renglones %d | documentos %d" % (i, time.time() - t, d["total_eventos"], d["documentos"].get("total_documentos", 0)))
    t = time.time()
    b = expediente.buscar(db, "70")
    print("6. buscar <70>: %.2f s | facturas %d (se muestran %d) | en la papelera %d" % (time.time() - t, b["total_facturas"], len(b["facturas"]), b["total_en_la_papelera"]))
finally:
    db.close()
'@ | .\venv\Scripts\python.exe -
```

Lo que se espera: que el renglón 3 y el 4 digan los mismos números. Se probó aquí
sobre la copia (3.417 y 186 en los dos; cada expediente, menos de 0,1 s).

#### PENDIENTE

- **P-203:** si el gestor ve el expediente recortado (como quedó), completo o ninguno.
- **P-201** («Papelera») sigue abierta.
- El comando de arriba ya se corrió en el PC el 13-11. Lo que mostró está en
  `2026-11-13_0842_lo-que-mostro-el-pc-con-expediente-desplegado-y-la-herramien.md`.

#### LO QUE SIGUE

- La prueba de «Sugerencias» va en `2026-11-12_1727_prueba-y-error-de-sugerencias.md`.
- Después: «Diagnóstico», «Pre-auditoría antes de facturar» y «Salud Total».

#### CHANGELOG

- `app/services/expediente.py` (nuevo): cómo se busca (`buscar`, por factura; el
  número interno aparte; topes con su total), `de_la_factura` (número entero),
  `aviso_de_la_papelera`, y qué se le entrega a cada rol (`eventos_para`,
  `para_la_pantalla`).
- `app/services/papelera.py`: `donde_esta` (una glosa o una factura en la papelera).
- `app/services/bandeja_glosas.py`: `abiertas_y_plazos(con_ids=…)` también dice cuáles.
- `app/services/centro_inteligencia.py`: `_vencimientos` pide esa cuenta.
- `app/api/routers/glosas.py`: las tres rutas del expediente y la de la línea de
  tiempo pasan por el servicio; `construir_expediente(con_soportes=False)` para la
  pantalla; el contrato dice de qué fecha es (`fecha_es`).
- `static/index.html`: la pantalla; `INTEL` e `intelColor` de vuelta; «Volver al
  expediente»; «Línea de tiempo». `static/v2/v2-base.js` y `v2-embebidas.js`: el menú
  marca «Expediente» con las tres pantallas que se abren desde ahí.
- Pruebas: `tests/test_api/test_el_expediente_dice_lo_que_hay.py` (45),
  `tests/test_api/test_inteligencia_cuenta_como_inicio.py` (10) y
  `tests/test_frontend/test_expediente_los_arreglos_en_la_pantalla.py` (31).
- Guía de uso (4.10) y `docs/EXPEDIENTE_INTELIGENTE.md`, al día.
