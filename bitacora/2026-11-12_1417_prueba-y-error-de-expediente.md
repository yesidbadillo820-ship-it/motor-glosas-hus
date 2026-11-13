### Prueba y error de «Expediente» (12-11)

**Lo que pidió Yesid el 12-11-2026 (1:24 p. m.):** «dale, arregle todos y siga con el
siguiente botón». Los arreglos de «Papelera» van en su nota
(`2026-11-12_1417_arreglos-de-papelera.md`). Esta es la prueba del botón que sigue en
«Administración»: «Expediente». **Es solo la evaluación: no se cambió nada.**

**Qué es.** Una pantalla para ver todo lo que ha pasado con una glosa: quién es, con
qué contrato se defiende, qué documentos tiene y su línea de tiempo. Se busca por el
número de la glosa o por la factura. Desde el 29-10 también abre «Mi día», «Mi
desempeño» e «Inteligencia», que para coordinación salieron del menú.

**Cómo se probó, y su límite.**
- En la copia de prueba, con glosas **ficticias**. Como administración, coordinación,
  gestor y consulta, por las rutas del motor y en el navegador a 1366.
- **Lo que no se pudo probar aquí:** con glosas de verdad, ni con el servidor de
  soportes del hospital. En la copia las entidades son ficticias y ninguna está en la
  malla de contratos, así que el renglón del contrato casi siempre dijo lo mismo.
- En el PC «Expediente» se abrió 1 vez en cuatro días (conteo del 12-11).

**Qué tiene la pantalla.**

| Parte | Qué hace |
|---|---|
| La caja de buscar | Por número de glosa o por factura. Se busca con Enter: no hay botón. |
| La ficha | Glosa, factura, entidad, estado, objetado, aceptado, responsable y versiones del escrito. |
| «Abrir en Analizar» | Lleva esa glosa a «Analizar glosa». |
| «Ver toda la factura» | Debería juntar todas las glosas de la factura. |
| El contrato | Lo que dijo la última verificación del contrato. |
| Conciliaciones | Si la glosa pasó por una mesa, con sus cifras. |
| Centro documental | El PDF radicable, el escrito en texto y el paquete de evidencia, con «Abrir». |
| Línea de tiempo | Todo lo anotado de esa glosa, con filtros: IA, Auditoría, Dictamen, Comentarios y Estado. |
| «También desde aquí» | «Mi día», «Mi desempeño» e «Inteligencia». |

**Nota (la pone Claude): 5 de 10.**

| Parte | Nota | Por qué |
|---|---|---|
| Encontrar el expediente | 5 | Con el número exacto abre de una. Pero mezcla el número interno con la factura, trae máximo 10 sin avisar y a una glosa eliminada la da por inexistente. |
| Lo que muestra | 6 | Está todo en una pantalla, rápido y con la hora bien. Pero está escrito en clave, y «Ver toda la factura» no muestra nada. |
| Lo que se abre desde aquí | 3 | «Inteligencia» no carga desde agosto. De las otras dos no hay cómo volver. |

**Lo que sí está bien, para que conste.**
- **Abre en 0,8 s**, y cada expediente llegó en 0,01 s (en la copia, sin servidor de
  soportes).
- **La hora es la de Bogotá.** Un borrado de las 16:38 en hora universal salió como
  «12/11/2026, 11:38 a. m.».
- **Junta en una pantalla** la ficha, el contrato, los documentos y la historia. Lo
  de «Auditoría» y lo de la Papelera de hoy ya sale en la línea de tiempo.
- **Los documentos se abren** desde ahí mismo.
- Cabe a 1366, y la pantalla principal no dio errores.

**Lo que no cuadra, de lo más grave a lo menos.**

1. **«Inteligencia» no carga desde el 19-08-2026.** Se queda en «Barriendo la
   operación…» para siempre. La página da el error «INTEL is not defined» y ni
   siquiera le pregunta al motor.
   - *La causa:* el cambio del 19-08 que quitó el «Constructor de Agentes» (commit
     `7f86c128`) se llevó por accidente dos piezas del comienzo de «Inteligencia». En
     la versión anterior estaban; en esa ya no.
   - El motor sí contesta por detrás, en 0,2 s.
   - **Ojo antes de revivirla.** Se devolvieron las dos piezas en la copia, solo para
     verla, y carga. Pero cuenta las vencidas con la regla vieja (los días guardados),
     no con la regla única de vencimientos (PN-22 y PN-24):

     | En la misma copia, el mismo día | «Inteligencia» | Bandeja e Inicio |
     |---|---|---|
     | Vencidas sin cerrar | 4.728 ($ 3.420.196.436) | 3.417 ($ 2.319.747.945) |
     | Por vencer | 96 (en 5 días) | 186 |

     Dice más vencidas (4.728) que glosas abiertas hay en la Bandeja (3.787).
   - **Corregido el 12-11 por la tarde.** Aquí decía que la Bandeja contaba 2.347
     ($ 1.804.480.466). Estaba mal medido: eso es la pestaña «Abiertas» con el
     filtro de vencidas. La pestaña «Vencidas» de la Bandeja dice 3.417, lo mismo
     que Inicio. La conclusión no cambia: «Inteligencia» contaba por su lado.
   - Por eso **no se dejó revivida:** habría vuelto una segunda cuenta de vencidas.
   *Se propone:* devolverle las dos piezas **y** ponerla a contar con la regla única.
   *Lo que decide Yesid:* si se revive así o si se quita el botón; en tres meses nadie
   la vio caída.

2. **El gestor y el de consulta leen el expediente de cualquier glosa.** El botón del
   menú es solo de coordinación y de administración, y la directiva de Yesid dice que
   el gestor no ve «Expediente». Pero:
   - en la ventana de una glosa está «📜 Timeline», sin restricción, y abre el
     expediente completo. Se probó como gestor y como consulta: abrió;
   - las rutas del motor contestan a cualquiera que tenga sesión.
   Ahí ven **quién hizo qué, desde qué equipo y lo que costó cada llamada a la IA**:
   lo mismo que «Auditoría» solo muestra a coordinación y administración.
   *Lo que decide Yesid:* si el gestor ve el expediente completo, uno recortado (sin
   equipos ni costos) o ninguno.

3. **«Ver toda la factura» no muestra nada.** La pantalla pinta el resumen de la
   factura y lo borra ella misma al instante, al abrir la primera glosa. Con una
   factura de dos glosas solo se ve la primera: a la otra no hay cómo llegar desde ahí.
   *Se propone:* arreglarlo.

4. **La caja de buscar mezcla dos cosas.** Dice «ID de glosa o factura».
   - Si los números escritos son el número interno de alguna glosa, abre esa y esconde
     las facturas que los contienen. Con «700» abrió la glosa 700; había 19 facturas
     con «700».
   - Trae máximo 10 y no avisa que hay más. Con «7» había 2.581.
   - Si no encuentra nada, deja en pantalla el expediente anterior debajo del aviso.
   - Se busca con Enter: no hay botón.
   *Se propone:* buscar por factura, y que el número interno sea una opción aparte;
   decir cuántas hay; y limpiar la pantalla cuando no encuentra.

5. **Una glosa eliminada sale como «no existe».** Dice «Nada con «7857». Pruebe con
   el número completo de la factura», y la glosa está en la papelera.
   *Se propone:* decir que está en la papelera, quién la eliminó y cuándo.

6. **Está escrita en clave.**
   - La ficha dice «GLOSA #7913» (el número interno), «PAGADOR» y «AUDITOR», y en
     «AUDITOR» sale un correo.
   - La línea de tiempo dice «ELIMINAR GLOSA», «VERIFICACION CONTRACTUAL» o «AI CALL», y
     quién lo hizo sale por el correo.
   - «detalle técnico» abre un texto crudo: `{"campo": null, "ip": "127.0.0.1"}`.
   - «Auditoría» ya tiene 86 acciones en palabras («Borró la glosa»…), desde hoy.
     «Expediente» no las usa: son dos maneras de nombrar lo mismo.
   *Se propone:* las mismas palabras de «Auditoría», el nombre en vez del correo, y
   «Entidad» y «Responsable».

7. **Sin constancia, afirma «Contrato … vigente al…» con una fecha que no es la del
   servicio.** *Leído en el código; en la copia no se pudo ver en pantalla.* Cuando
   la glosa nunca se analizó, toma la fecha de radicación de la factura; si no la hay,
   la de recepción; y si tampoco, la de hoy. Y no dice cuál usó. Va contra P-45
   (Yesid, 28-10: la radicación no es la fecha del servicio).
   *Se propone:* decir de qué fecha es, o no afirmar la vigencia.

8. **De «Mi día», «Mi desempeño» e «Inteligencia» no hay cómo volver.** Cambian la
   pantalla y la única vuelta es el menú. Y «Abrir en Analizar» muestra «Analizar»
   adentro, pero el menú sigue marcando «Expediente».
   *Se propone:* un «Volver al expediente», y que el menú marque dónde se está.

9. **Viaja y no se muestra.** El nombre del paciente va en cada expediente y la
   pantalla no lo pinta. Y cada vez que se abre uno, el motor busca hasta 25 soportes
   de la factura para una lista que la pantalla tampoco usa.
   *Se propone:* no mandar ninguna de las dos.

10. **Menores.**
    - Los errores dicen «El servidor respondió con error 500», sin explicar.
    - Un texto de «vos»: «analizá la glosa y quedará acá».
    - Por detrás, la ruta de «toda la factura» suma como una sola varias facturas si
      se le da un pedazo del número. La pantalla siempre le da el número completo.
    - Un «%» en la caja trae cualquier cosa.

**Para ver en el PC.** Un comando que **solo lee** y muestra solo cuentas. Dice cuántas
facturas tienen más de una glosa (punto 3), cuánto tarda un expediente con el
servidor de soportes de verdad, y qué diría «Inteligencia» frente a la Bandeja
(punto 1). Se probó aquí sobre la copia. PowerShell, sesión normal, sin ser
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
print("1. glosas | numero mas alto:", c.execute("select count(*), max(id) from historial").fetchone())
print("2. facturas con mas de una glosa | la que mas tiene:", c.execute("select count(*), max(n) from (select count(*) n from historial where coalesce(factura,'') not in ('','N/A') group by upper(trim(factura)) having count(*) > 1)").fetchone())
print("3. glosas sin factura:", c.execute("select count(*) from historial where coalesce(factura,'') in ('','N/A')").fetchone()[0])
print("4. la glosa con mas renglones en el registro tiene:", c.execute("select max(n) from (select count(*) n from audit_log where lower(tabla) in ('glosas','historial') group by registro_id)").fetchone()[0])
print("5. llamadas a la IA atadas a una glosa:", c.execute("select count(*) from ai_calls where glosa_id is not null").fetchone()[0])
print("6. veces que se abrio cada una, por rol:", c.execute("select pantalla, rol, sum(veces) from uso_pantallas where pantalla in ('expediente','inteligencia','mi-dia','mi-desempeno') group by 1,2 order by 1,2").fetchall())
ids = [r[0] for r in c.execute("select id from historial order by random() limit 5")]
c.close()
from app.database import SessionLocal
from app.models.db import UsuarioRecord
db = SessionLocal()
try:
    from app.api.routers.glosas import construir_expediente
    for i, gid in enumerate(ids, 1):
        t = time.time()
        d = construir_expediente(gid, db)
        print("7.%d abrir un expediente: %.2f s | eventos %d | documentos %d | soportes %d" % (i, time.time() - t, d["total_eventos"], d["documentos"].get("total_documentos", 0), len(d["soportes"])))
    from app.services import centro_inteligencia, bandeja_glosas
    t = time.time()
    dx = centro_inteligencia.diagnostico(db)
    print("8. Inteligencia tarda %.2f s | fuentes que no pudo leer: %d" % (time.time() - t, len(dx.get("fuentes_caidas") or [])))
    for a in dx["acciones"]:
        print("   - prioridad %s | cantidad %s | valor %s | boton: %s" % (a["prioridad"], a["cantidad"], int(a["valor_en_juego"] or 0), a["etiqueta_boton"]))
    u = db.query(UsuarioRecord).filter(UsuarioRecord.rol == "SUPER_ADMIN").first()
    v = bandeja_glosas.lista(db, u, alcance="todas", vista="todas", vencidas=True, por_pagina=5)
    p = bandeja_glosas.lista(db, u, alcance="todas", vista="todas", vence=True, por_pagina=5)
    print("9. la Bandeja cuenta | vencidas: %s (valor %s) | por vencer: %s (valor %s)" % (v["total"], int(v.get("valor_total") or 0), p["total"], int(p.get("valor_total") or 0)))
finally:
    db.close()
'@ | .\venv\Scripts\python.exe -
```

#### PENDIENTE

- **Yesid ordenó los arreglos el 12-11 (4:39 p. m.)** y se hicieron los diez: van en
  `2026-11-12_1724_arreglos-de-expediente.md`.
- **P-203** (registro de decisiones), lo único que queda por decidir: si el gestor ve
  el expediente recortado (como quedó), completo o ninguno.
- **Correr en el PC el comando de arriba** y pegar la salida.

#### LO QUE SIGUE

- Los arreglos de «Expediente», cuando Yesid lo ordene.
- La prueba de «Sugerencias», el botón que sigue. Después, «Diagnóstico» y los dos
  de «En prueba».

#### CHANGELOG

- Ninguno: es la evaluación. Los cambios del día están en la nota de los arreglos.
