### Lo que mostró el PC del registro de «Auditoría» (12-11)

**Lo que mandó Yesid el 12-11-2026:** lo que contestó el PC al comando de solo lectura
de la nota de «Auditoría»
(`2026-11-12_0959_prueba-y-error-de-auditoria.md`). Aquí queda qué dice, qué confirma
de la evaluación, qué le corrige y cómo cambia el orden de los arreglos. **No se cambió
nada del motor.** Ese mismo día Yesid fusionó el PR #1139, con los arreglos de
«Configuración» y de «Analizar glosa».

**El registro de verdad.**
- **5.553 renglones**, del 04-08 al 12-11. Por mes: 512 en agosto, 2.831 en
  septiembre, 1.395 en octubre y 815 en noviembre, hasta el 12.
- 49 acciones distintas. Quién las hizo: gestores, 4.167; administración, 1.345; el
  agente de los robots, 40; el propio motor, 1.
- La base pesa 870 MB y tiene 66 tablas.

**Lo que confirma de la evaluación.**

1. **Los filtros casi no encuentran nada** (punto 3).
   - Con la lista de acciones de la pantalla se pueden encontrar **62 de los 5.553
     renglones**, el 1 %: 59 «ACTUALIZAR», 2 «CREAR» y 1 «ELIMINAR». «DECISION EPS» y
     «ASIGNAR» no tienen ni un renglón.
   - Con la lista de tablas, «glosas» muestra 837 renglones y deja por fuera 3.915 que
     están guardados como «historial».
2. **La hora** (punto 2). Los 5.553 renglones salen con cinco horas de más. Con la
   fecha del día siguiente salen solo 3.
3. **«💾 Backup» no es la copia de seguridad** (punto 7), y la de verdad sí se está
   haciendo:
   - en la carpeta donde el motor las deja: 3 copias;
   - en la carpeta de destino de la tarea de las 9:00: 39 copias;
   - la más nueva, en las dos, es de hoy a las 3:00 de la mañana y pesa 868 MB;
   - la carpeta de antes, junto a la base, ya está vacía.
   El archivo del botón dejaría por fuera los 166.467 renglones de conceptos.

**Lo nuevo, que no se veía en la copia de prueba.**

4. **Siete de cada diez renglones son una sola cosa.** 3.850 de los 5.553 son
   «VERIFICACION_CONTRACTUAL»: la constancia que el motor deja cada vez que se analiza
   una glosa, con el contrato que regía ese día. Sirve, y otras pantallas la leen. Pero
   en esta lista tapa lo que hicieron las personas.
   - Otros 714 son «UNIFICAR_EPS», de una herramienta que corrió una vez
     (`tools/sanear_veredictos.py`).
   - Y 83 son de los robots: encolado, error, reintento y terminado.
   - *Se propone,* y se suma al punto 3: que la pantalla abra con lo que hicieron las
     personas, y que las constancias del motor y lo de los robots se vean con un clic.
5. **772 renglones están a nombre de 4 correos que no son cuentas.** Lo más probable
   es que sean la cuenta borrada el 28-09 y los nombres con que firman las
   herramientas y los robots. No se comprobó.
6. **Descargas anotadas: 4 en total.** Dos informes ejecutivos, un Excel y un Formato
   DGH.
7. **La base crece rápido.** No es de «Auditoría», pero salió en la misma consulta.
   - El 06-11 la copia de seguridad pesaba 764 MB (nota de ese día). Hoy pesa 868 MB:
     unos 17 MB más por día.
   - En la carpeta de destino hay 39 copias y la tarea guarda hasta 60. Si todas
     pesaran como la de hoy serían 52 GB; las viejas pesan menos.
   - No se sabe qué es lo que crece ni cuánto espacio le queda a ese disco: no se miró.

**Lo que le corrige a la nota de la evaluación.**
- **Punto 1.** Decía que «ELIMINAR» siempre contesta «Sin registros». En el PC muestra
  1 renglón: el de la cuenta borrada el 28-09, que la pantalla de antes anotaba con esa
  palabra. Lo demás del punto sigue igual: borrar una glosa no queda anotado.
- **Punto 1, y es peor de lo que decía.** La nota decía que quién borró y cuándo
  quedan en la Papelera «mientras la glosa siga ahí». Faltó decir hasta cuándo: la
  rutina de las 3:00 de la mañana, la misma que saca la copia de seguridad, **vacía de
  la Papelera lo que pasa de 30 días y no lo anota** (`app/services/mantenimiento.py`).
  Pasados 30 días no queda nada de una glosa borrada: ni la glosa, ni quién la borró.
- **Punto 5** (el archivo se corta en 50.000 renglones). Con 5.553 renglones, y unos
  1.700 por mes, faltan años para llegar. Baja al final de la lista.
- **Punto 8** (el de consulta ve el botón; coordinación ve «Backup»). En el PC no hay
  cuentas de consulta ni de coordinación: son 24 de gestor y 3 de administración. Hoy
  no le pasa a nadie. Baja.
- **La nota.** Con los datos de verdad, la pantalla baja de 4 a 3. La general queda en
  **4 de 10**.

**La Papelera, con datos de verdad.**
- **Está vacía**, y en el registro no hay ni una purga ni una restauración hechas a
  mano. Quiere decir que en los últimos 30 días nadie borró una glosa con el botón. De
  antes no se puede saber: lo que pasa de 30 días lo vacía el motor cada noche sin
  anotarlo, y el borrado tampoco se anota.
- Como nunca se restauró nada, el error de «Restaurar» no le alcanzó a pasar a nadie.
- **Lo que está en juego el día que alguien borre una:** 6.133 glosas tienen renglones
  de conceptos (166.467 renglones) y 3.258 tienen versiones del escrito. Esa mañana
  había 9.066 glosas: son dos de cada tres. Hoy, si una de esas se borra, pierde eso
  aunque se restaure.
- Ninguna glosa tiene comentarios guardados.

**Cómo queda el orden de los arreglos de «Auditoría»** (lo propone Claude; decide
Yesid, P-198):

| Orden | Qué | Punto de la nota |
|---|---|---|
| 1 | Filtros que sirvan: listas con lo que de verdad hay, usuario por una parte del nombre, fecha y factura. Y que abra con lo que hicieron las personas. | 3 y lo nuevo |
| 2 | La hora de Bogotá. | 2 |
| 3 | Palabras claras, la factura al lado del número y que quepa a 1366. | 9 y 10 |
| 4 | Anotar el borrado de una glosa y lo que el motor vacía de la Papelera cada noche. Va con el arreglo de la Papelera. | 1 |
| 5 | La descarga con los mismos filtros de la pantalla, en Excel. | 4 y 6 |
| 6 | «💾 Backup»: si alguien lo usa. | 7 |
| 7 | Lo demás. | 5, 8, 11 y 12 |

**Para saber si alguien abre estas pantallas (solo lee).** El motor cuenta desde el
09-11 cuántas veces se abre cada pantalla, por rol y sin decir quién. En PowerShell,
sesión normal, sin administrador. Se probó aquí contra la copia.

```
cd C:\motor-glosas\repo
@'
import sqlite3
from app.core.config import get_settings
url = get_settings().database_url
if not url.startswith("sqlite"):
    raise SystemExit("La base no es SQLite: este comando no sirve. Mande este renglon al chat.")
c = sqlite3.connect("file:" + url.replace("sqlite:///", "", 1).replace("\\", "/") + "?mode=ro", uri=True)
ADMIN = "('audit','papelera','expediente','admin-sugerencias','diagnostico','usuarios','mi-cuenta')"
print("1. desde cuando cuenta | hasta:", c.execute("select min(fecha), max(fecha) from uso_pantallas").fetchall())
print("2. veces que se abrio cada pantalla de Administracion, por rol:", c.execute("select pantalla, rol, sum(veces) from uso_pantallas where pantalla in " + ADMIN + " group by 1,2 order by 1,2").fetchall())
print("3. las 15 pantallas que mas se abren:", c.execute("select pantalla, sum(veces) from uso_pantallas group by 1 order by 2 desc limit 15").fetchall())
'@ | .\venv\Scripts\python.exe -
```

#### PENDIENTE

- **P-198**, lo que decide Yesid: si se arreglan los puntos de «Auditoría» (en el orden
  de arriba), si alguien usa «💾 Backup», el nombre del botón y si se anota quién entra.
- **La Papelera pierde lo que cuelga de la glosa** (conceptos y versiones del escrito):
  sigue sin arreglar. Es lo primero de su ronda.
- **A quién pertenecen los 4 correos sin cuenta** del registro: no se comprobó.
- **Qué hace crecer la base** (unos 17 MB por día) y cuánto espacio le queda al disco
  de las copias de seguridad. Se puede ver con un comando que solo lee.
- **El otro comando del 12-11** (las 2.931 respondidas sin gestor y las 1.919
  extemporáneas) se corre cuando el motor del PC se haya actualizado. Está en la nota
  de los arreglos.

#### LO QUE SIGUE

- Los arreglos de «Auditoría», cuando Yesid lo ordene.
- La prueba de «Papelera», el botón que sigue.

#### CHANGELOG

- Ninguno: es solo lo que mostró el PC.
