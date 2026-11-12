### Prueba y error de «Auditoría» (12-11)

**Lo que pidió Yesid el 12-11-2026:** «dale, arregle todos y siga con el siguiente
botón». Los arreglos van en su nota
(`2026-11-12_0939_arreglos-de-configuracion-y-de-analizar-glosa.md`). Esta es la
prueba del botón que sigue en «Administración»: «Auditoría». **Es solo la evaluación.
De esta pantalla no se cambió nada.** De paso salió un defecto de la Papelera, que sí
se arregló (está al final).

**Qué es.** No es la auditoría de cuentas médicas. Es el **registro de actividad** del
motor: una lista de quién hizo qué y cuándo.

**Cómo se probó, y su límite.**
- En la copia de prueba, con las 7.910 glosas **ficticias** y cuentas inventadas.
  Como administración, coordinación, gestor y usuario de solo consulta. Por las rutas
  del motor y en el navegador, a 1366 y en oscuro.
- El registro de la copia tiene 114 renglones, de las pruebas de estos días. Para
  medir la rapidez se armó otra copia con **300.000 renglones inventados**.
- Se leyó en el programa qué anota el motor y qué no: 91 sitios, en 35 archivos.
- **Lo que no se pudo probar aquí:** el registro de verdad del PC (cuánto pesa y qué
  trae), y cómo abre Excel el archivo que se descarga, porque aquí no hay Excel. Al
  final va el comando para ver lo primero.

**Qué tiene la pantalla.**

| Parte | Qué hace |
|---|---|
| La tabla | 50 renglones por página, del más nuevo al más viejo: fecha, usuario, rol, acción, tabla, «ID», campo, antes, después y detalle. |
| Lista de acciones | Cinco: CREAR, ACTUALIZAR, ELIMINAR, DECISION EPS y ASIGNAR. |
| Lista de tablas | Tres: glosas, usuarios y conciliaciones. |
| «Filtrar por usuario…» | Una casilla para escribir. |
| «Actualizar» | Vuelve a traer la lista. |
| «📥 CSV» | Descarga el registro en un archivo de texto separado por comas. |
| «💾 Backup» | Descarga en un archivo las glosas, los contratos, las cuentas y el registro. |

La ven coordinación y administración. El gestor no tiene el botón.

**Nota (la pone Claude): 5 de 10.**

| Parte | Nota | Por qué |
|---|---|---|
| Lo que el motor anota | 6 | Anota mucho y bien, hasta quién miró los documentos de un paciente. Pero no anota que se borró una glosa, ni quién entró, ni las descargas de esta misma pantalla. |
| La pantalla | 4 | Abre rápido, pero la hora sale cinco horas adelantada, los filtros casi no encuentran nada y está escrita en clave. |
| Las dos descargas | 4 | El archivo no trae lo mismo que la pantalla y se corta sin avisar. El «Backup» no es una copia completa ni se puede volver a cargar. |

**Lo que sí está bien, para que conste.**
- **Abre en 0,7 s.** Con 300.000 renglones la lista contestó en 0,05 s y los filtros
  en menos de 1 s. La rapidez no es el problema.
- **Solo la leen coordinación y administración.** El gestor y el de consulta reciben
  un «no» aunque llamen al motor directo.
- **Anota quién miró los documentos de un paciente,** con la factura: 34 de los 114
  renglones de la copia son de eso.
- **Lo de las cuentas quedó anotado.** Los arreglos de «Configuración» se ven ahí:
  «Usuario desactivado», «Usuario activado» y «Nombre cambiado de… a…», con quién lo
  hizo.
- **Guarda desde qué equipo se hizo** (82 de 114 renglones lo traen).
- **El texto sale como texto.** Un nombre con comillas y con `<b>` se vio tal cual.
- **El «Backup» no lleva claves:** ni la contraseña de cada cuenta ni el secreto de
  la doble clave.
- **Nada borra el registro.** No hay ninguna rutina que lo recorte.
- En oscuro se lee bien.

**Lo que no cuadra, de lo más grave a lo menos.**

1. **Borrar una glosa no queda anotado.** Ni al borrar una, ni al borrar varias de un
   golpe. Se comprobó: se borró una glosa en la copia y el registro siguió en 114
   renglones. Quién y cuándo quedan en la Papelera, mientras la glosa siga ahí. Si
   alguien la «purga», el registro dice «PURGAR_PAPELERA» con un número interno, sin
   la factura. La lista de acciones ofrece «ELIMINAR», y ningún sitio del motor anota
   esa palabra: siempre contesta «Sin registros».
   *Se propone:* anotar cada borrado con la factura, la entidad, el valor y el
   motivo, y que la purga diga qué factura era.

2. **La hora sale cinco horas adelantada.** Muestra la hora universal, no la de
   Bogotá. A las 9:47 de la mañana, lo recién hecho salía con las 14:31. Lo que se
   hace de 7 de la noche a medianoche sale con la fecha del día siguiente. El archivo
   que se descarga trae la misma hora, sin decirlo.
   *Se propone:* la hora de Bogotá, con el formato de fechas del resto del motor. Es
   el mismo arreglo que se le hizo al Buzón el 10-11.

3. **Los filtros casi no encuentran nada.**
   - **Acciones.** La lista ofrece 5. El motor anota 73 distintas con nombre fijo, y
     otras que arma sobre la marcha. En la copia, con la lista solo se podían
     encontrar 3 de los 114 renglones.
   - **Tablas.** Ofrece 3 y el motor usa 21. Lo de las glosas se anota con dos
     nombres: «glosas» en 12 sitios e «historial» en 18. Con «glosas» salió «Sin
     registros», y había 9 renglones de glosas guardados como «historial».
   - **Usuario.** Hay que escribir el correo completo, exacto y en minúsculas. Con
     «gestor», con el nombre de la persona o con el correo en mayúsculas sale «Sin
     registros».
   - **No se puede buscar por fecha ni por factura.** Para ver qué pasó un día hay que
     pasar las páginas de 50 en 50. Con 300.000 renglones son 6.003 páginas.
   *Se propone:* que las listas salgan de lo que de verdad hay anotado y en palabras
   claras; que el usuario se busque por una parte del nombre o del correo; agregar
   «desde» y «hasta», y buscar por factura; y un solo nombre para lo de las glosas.

4. **El archivo no trae lo mismo que la pantalla.** Con «gestor» en la casilla, la
   pantalla dice «Sin registros» y el archivo trae 20 renglones. Con una acción
   elegida, la pantalla trae solo esa y el archivo trae todas las que contienen la
   palabra.
   *Se propone:* una sola regla de filtros para las dos.

5. **El archivo se corta en 50.000 renglones y no avisa.** Con 300.114 trajo 50.000
   (tardó 9 s) y dijo «Descargado». Quien lo abre cree que tiene todo el registro.
   *Se propone:* que la pantalla y el archivo digan «van 50.000 de 300.114» y que se
   pueda bajar por fechas.

6. **El archivo, en Excel.** Viene separado por comas y sin la marca que Excel
   necesita para las tildes. En un Excel en español lo más probable es que salga todo
   en la columna A y con las tildes dañadas. **Esto no se comprobó: aquí no hay
   Excel.** De los 114 renglones, 12 llevan tildes o eñes.
   *Se propone:* que baje un Excel de verdad, como las demás descargas del motor, y
   con cada texto escrito como texto (hoy una celda que empiece por «=» Excel la
   leería como fórmula).

7. **«💾 Backup» no es una copia completa, ni se puede volver a cargar.**
   - El botón dice «backup completo de la BD». Lleva **7 de las 64 tablas**: glosas,
     contratos, tarifas, cuentas, conciliaciones, plantillas Gold y el registro de
     los últimos 90 días.
   - Deja por fuera, entre otras cosas: los renglones de conceptos de cada glosa
     (2.518 en la copia), las mesas de conciliación con sus renglones, la agenda, las
     glosas del ADRES, las marcas de radicación, lo de «Subir Excel», las versiones
     del escrito y la Papelera.
   - **Nada en el motor sabe leer ese archivo.** No hay forma de restaurar con él.
   - Lleva las 7.913 glosas con paciente y escrito, y las 76 cuentas. Bajarlo **no
     queda anotado**. Bajar el archivo del registro, tampoco.
   - En la copia pesó 15 MB y tardó 1 s. Con 300.000 renglones de registro: 73 MB y
     9 s.
   - La copia de seguridad de verdad es otra: la diaria del motor (3 junto a la base)
     y la tarea de las 9:00, que guarda 60 en D: (nota del 06-11). Si se están
     haciendo lo dice el comando de abajo.
   *Se propone:* que no se llame «backup»; que diga qué lleva y que no sirve para
   restaurar; que cada descarga quede anotada. *Lo que decide Yesid:* si alguien lo
   usa. Si no, sale de la pantalla.

8. **El usuario de consulta ve el botón, y adentro solo hay errores.** La tabla sale
   vacía y aparecen dos avisos. Uno dice «Sin conexión — No se pudo cargar la
   auditoría: Cannot read properties of undefined (reading 'length')». Además,
   coordinación y consulta ven «💾 Backup», que solo le sirve a administración: al
   pulsarlo salen la pregunta y luego dos avisos de «no tiene permiso».
   *Se propone:* que el botón del menú sea solo de coordinación y administración,
   «Backup» solo de administración, y un aviso claro cuando el motor diga que no.

9. **Está escrita en clave.**
   - Los roles salen «SUPER_ADMIN», «COORDINADOR», «AUDITOR» y «VIEWER». El resto del
     motor dice Administración, Coordinación, Gestor y Consulta.
   - Las acciones salen «LISTAR_SOPORTES_FACTURA» o «VERIFICACION_CONTRACTUAL»; las
     tablas, «historial» o «soportes_share».
   - «ID 7913» es el número interno de la glosa, no la factura. Para saber qué factura
     es hay que buscarla en otra pantalla.
   - Los botones se llaman «CSV» y «Backup». La pregunta dice «¿Descargar backup
     completo de la BD?… BDs grandes».
   - La pantalla no tiene título ni una línea que diga qué es.
   - El botón del archivo nombra la Ley 1581 de 2012 (Habeas Data). Si esa descarga
     cumple o no con la ley no lo decide un botón.
   *Se propone:* palabras claras, la factura al lado del número, un título con una
   línea de explicación, y que el botón diga qué hace sin nombrar la ley.

10. **A 1366 no cabe.** La tabla mide 1.291 puntos en un espacio de 1.078: «Después» y
    «Detalle», que es lo que más se lee, quedan cortados a la derecha. Un renglón con
    texto largo ocupa hasta 139 puntos de alto.
    *Se propone:* el detalle debajo del renglón, o al hacer clic.

11. **Menores.**
    - Cuando el filtro no encuentra nada, debajo de «Sin registros» se queda el
      paginador de antes («Página 1 de 3»).
    - «Actualizar» no muestra que está cargando.
    - El motor guarda desde qué equipo se hizo cada cosa, y la pantalla no lo muestra.
    - El nombre del archivo lleva la fecha universal: bajado a las 7 de la noche, sale
      con la fecha de mañana.
    - Cinco rutas del registro que nadie usa (resúmenes y cuentas por día). Una de
      ellas, la que arma las listas de los filtros con lo que hay anotado, es la que
      resuelve el punto 3.
    - **Entrar al motor no queda anotado,** ni los intentos fallidos.
    - Si anotar un renglón falla, el motor sigue y no avisa (leído en el programa; no
      se vio pasar).

12. **El nombre.** En un equipo de auditoría de cuentas médicas, un botón que se llama
    «Auditoría» se confunde con el trabajo de todos los días.
    *Se propone:* «Registro de actividad». *Lo decide Yesid.*

**De paso: dos defectos de la Papelera.** Salieron al probar si el borrado quedaba
anotado. La Papelera es el botón que sigue y tendrá su prueba completa.

- **«Restaurar» fallaba en las glosas ya trabajadas. Arreglado.** La Papelera guarda
  las fechas como texto y, para devolverlas, tenía una lista de 7 fechas escrita a
  mano. La glosa ya tiene 12. Si la glosa tenía fecha de escrito, de radicado, de
  veredicto, de nota crédito o de objeción, «Restaurar» daba error. En la copia son
  **3.496 de 7.912 glosas**: las contestadas y las marcadas como radicadas. Además, el
  aviso de error mostraba en pantalla la orden de la base con todos los datos de la
  glosa, paciente incluido.
  - *Lo que se hizo:* la lista de fechas ahora sale de la propia glosa, así que no
    vuelve a quedarse atrás. Y el aviso dice «No se pudo restaurar la glosa. Sigue
    guardada en la papelera: no se perdió», sin datos.
  - *Cómo se comprobó:* 15 pruebas nuevas, y en la copia: la glosa que había quedado
    atascada volvió con su escrito y sus fechas.
  - Las glosas que estén hoy en la Papelera del PC no se perdieron: con el arreglo se
    dejan restaurar. Cuántas son lo dice el comando de abajo (renglón 10b).
- **Al borrar una glosa se va para siempre lo que cuelga de ella. Sin arreglar.** Se
  borran con ella sus renglones de conceptos, las versiones del escrito, los
  comentarios y su conciliación con los adjuntos. La Papelera guarda solo la glosa.
  Al restaurarla vuelve sin nada de eso. Se comprobó: la glosa tenía 2 versiones del
  escrito; después de borrarla y restaurarla, 0. Además el motor le da un número
  nuevo («Nueva ID»). En la prueba le tocó el mismo, porque era la última glosa. Si le
  toca otro, lo que la nombraba por el número viejo (la mesa de conciliación, las
  sugerencias) deja de coincidir.
  - *Se propone,* para la ronda de la Papelera: que la copia de la Papelera lleve
    también lo que cuelga de la glosa, y que la glosa vuelva con su mismo número si
    está libre.
  - **Mientras tanto:** una glosa con varios conceptos que se borre, aunque se
    restaure, pierde sus conceptos.

**Para ver en el PC (solo lee).** En PowerShell, con la sesión normal, sin ser
administrador. No cambia nada y no abre ningún archivo de claves. Muestra solo
cuentas, nombres de acciones y fechas: ni pacientes, ni facturas, ni correos. Tarda
unos segundos. Sirve desde ya, sin esperar a que se fusione nada. Se probó aquí
contra la copia.

```
cd C:\motor-glosas\repo
@'
import os
import sqlite3
from app.core.config import get_settings
cfg = get_settings()
url = cfg.database_url
if not url.startswith("sqlite"):
    raise SystemExit("La base no es SQLite: este comando no sirve. Mande este renglon al chat.")
ruta = url.replace("sqlite:///", "", 1).replace("\\", "/")
c = sqlite3.connect("file:" + ruta + "?mode=ro", uri=True)
def q(titulo, sql):
    try:
        print(titulo, c.execute(sql).fetchall())
    except Exception as e:
        print(titulo, "NO SE PUDO:", e)
EN_LISTA = "('CREAR','ACTUALIZAR','ELIMINAR','DECISION_EPS','ASIGNAR')"
LECTURAS = "('LISTAR_SOPORTES_FACTURA','VER_SOPORTE_FACTURA','BUSCAR_SOPORTES','CONSULTA_SOPORTES','VER_RESPUESTA_GLOSA_ENVIADA')"
q("1. renglones del registro | el primero | el ultimo:", "select count(*), min(timestamp), max(timestamp) from audit_log")
q("2. por mes:", "select substr(timestamp,1,7), count(*) from audit_log group by 1 order by 1")
q("3. acciones distintas | renglones que SI salen con la lista de la pantalla | los que NO:", "select count(distinct accion), sum(accion in " + EN_LISTA + "), sum(accion not in " + EN_LISTA + ") from audit_log")
q("4. las 25 acciones que mas se anotan:", "select accion, count(*) from audit_log group by 1 order by 2 desc limit 25")
q("5. por tabla:", "select tabla, count(*) from audit_log group by 1 order by 2 desc limit 25")
q("6. por rol:", "select coalesce(usuario_rol,'(sin rol)'), count(*) from audit_log group by 1 order by 2 desc")
q("7. renglones de solo mirar documentos | de lo demas:", "select sum(accion in " + LECTURAS + "), sum(accion not in " + LECTURAS + ") from audit_log")
q("8. renglones que la pantalla muestra con la fecha del dia siguiente (hechos de 7 p.m. a medianoche):", "select count(*) from audit_log where cast(substr(timestamp,12,2) as integer) < 5")
q("9. renglones a nombre de un correo que ya no es una cuenta | correos distintos:", "select count(*), count(distinct lower(a.usuario_email)) from audit_log a where coalesce(trim(a.usuario_email),'')<>'' and not exists (select 1 from usuarios u where lower(u.email)=lower(a.usuario_email))")
q("10. papelera: glosas guardadas | con mas de 30 dias (ya no salen en pantalla) | la mas vieja:", "select count(*), sum(julianday('now')-julianday(eliminado_en) > 30), min(eliminado_en) from glosas_eliminadas")
CINCO = " or ".join("snapshot_json like '%\"" + f + "\": \"2%'" for f in ("dictamen_generado_en", "radicado_en", "veredicto_en", "fecha_nota_credito", "fecha_objecion_eps"))
q("10b. de la papelera, las que hoy NO se dejan restaurar (hasta que llegue el arreglo del 12-11):", "select count(*) from glosas_eliminadas where " + CINCO)
q("10c. glosas con renglones de conceptos | renglones | glosas con versiones del escrito | con comentarios:", "select (select count(distinct glosa_id) from conceptos_glosa), (select count(*) from conceptos_glosa), (select count(distinct glosa_id) from dictamen_versiones), (select count(distinct glosa_id) from comentarios_glosa)")
q("11. veces que se vacio un renglon de la papelera | veces que se restauro una glosa:", "select sum(accion='PURGAR_PAPELERA'), sum(accion='RESTAURAR_GLOSA') from audit_log")
q("12. descargas que SI quedan anotadas:", "select accion, count(*) from audit_log where accion in ('EXPORTAR_XLSX','EXPORT_DGH','INFORME_GESTION_EXCEL','INFORME_EJECUTIVO') group by 1")
q("13. tablas de la base:", "select count(*) from sqlite_master where type='table' and name not like 'sqlite_%'")
try:
    print("14. peso de la base (MB):", round(os.path.getsize(ruta) / 1048576))
except Exception as e:
    print("14. NO SE PUDO:", e)
def copias(titulo, carpeta):
    try:
        if not carpeta or not os.path.isdir(carpeta):
            print(titulo, "no existe la carpeta")
            return
        fs = [os.path.join(carpeta, f) for f in os.listdir(carpeta) if f.lower().endswith(".db")]
        if not fs:
            print(titulo, "carpeta sin copias")
            return
        nueva = max(fs, key=os.path.getmtime)
        import datetime
        print(titulo, len(fs), "copias | la mas nueva es del", datetime.datetime.fromtimestamp(os.path.getmtime(nueva)).strftime("%d-%m-%Y %H:%M"), "| pesa", round(os.path.getsize(nueva) / 1048576), "MB")
    except Exception as e:
        print(titulo, "NO SE PUDO:", e)
base = os.path.dirname(os.path.abspath(ruta))
copias("15. copias de seguridad junto a la base:", os.path.join(base, "backups"))
for n, nombre in (("16", "origen_backup.txt"), ("17", "destino_backup.txt")):
    try:
        carpeta = open(os.path.join(base, nombre), encoding="utf-8-sig").read().strip().strip('"')
    except Exception:
        carpeta = ""
    copias(n + ". copias de seguridad en la carpeta de " + nombre + ":", carpeta)
'@ | .\venv\Scripts\python.exe -
```

- **Qué dice cada renglón.**
  - Del 1 al 2: cuánto pesa el registro y cómo ha crecido.
  - El 3: cuántos renglones se pueden encontrar hoy con la lista de acciones de la
    pantalla y cuántos no (punto 3).
  - Del 4 al 7: qué es lo que más se anota. Dice qué palabras hay que poner en claro
    primero.
  - El 8: cuántos renglones salen hoy con la fecha del día siguiente (punto 2).
  - El 9: renglones de cuentas que ya no existen.
  - El 10 y el 10b: cuántas glosas hay en la Papelera y cuántas no se dejan restaurar
    hasta que llegue el arreglo.
  - El 10c: cuántas glosas tienen conceptos, versiones o comentarios, que es lo que
    se pierde al borrarlas.
  - El 11 y el 12: purgas, restauraciones y descargas que sí quedan anotadas.
  - Del 13 al 17: cuántas tablas tiene la base, cuánto pesa, y si las copias de
    seguridad de verdad se están haciendo (cuántas hay y de cuándo es la última).

#### PENDIENTE

- **P-198** (registro de decisiones), lo que decide Yesid:
  - si se arreglan los doce puntos;
  - si alguien usa «💾 Backup» (si no, sale de la pantalla);
  - si el botón pasa a llamarse «Registro de actividad»;
  - si se anota quién entra al motor y los intentos fallidos;
  - si el botón del archivo sigue nombrando la Ley 1581 de 2012.
- **La Papelera pierde lo que cuelga de la glosa** (conceptos, versiones del escrito,
  comentarios y conciliación). Queda para su ronda.
- **Ver el registro de verdad:** el comando de arriba, en el PC.
- **Cómo abre Excel el archivo** que se descarga (punto 6): no se pudo ver aquí.

#### LO QUE SIGUE

- La prueba de «Papelera», el botón que sigue, empezando por lo de arriba.
- Después: Expediente, Sugerencias y Diagnóstico, y los dos de «En prueba».

#### CHANGELOG

- **De «Auditoría» no se cambió nada:** es la evaluación.
- **Papelera:** `app/api/routers/papelera.py`. `_campos_de_fecha()` lee del modelo las
  fechas de la glosa (antes, una lista de siete escrita a mano) y
  `MENSAJE_NO_SE_PUDO_RESTAURAR` reemplaza el error crudo de la base, que ahora va al
  registro del motor sin los datos de la glosa.
- **Pruebas:** `tests/test_api/test_la_papelera_devuelve_la_glosa_con_sus_fechas.py`
  (15).
