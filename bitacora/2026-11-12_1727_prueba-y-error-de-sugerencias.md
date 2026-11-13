### Prueba y error de «Sugerencias» (12-11)

**Lo que pidió Yesid el 12-11-2026 (4:39 p. m.):** «dale, arregle todos y siga con el
siguiente botón». Los arreglos de «Expediente» van en su nota
(`2026-11-12_1724_arreglos-de-expediente.md`). Esta es la prueba del botón que sigue en
«Administración»: «Sugerencias». **Es solo la evaluación: no se cambió nada.**

**Qué es.** Son dos cosas con un solo nombre:
- **El bombillo** («Reportar un fallo o sugerir una mejora»), arriba en las pantallas de
  siempre. Lo tiene cualquiera que entre al motor. Abre una ventana con el tipo (fallo,
  mejora, idea u otro), un título y la descripción.
- **La pantalla «Sugerencias»**, solo para administración: la lista de lo que llegó,
  con tres botones por cada reporte («En revisión», «Resuelta» y «Descartar»).

**Cómo se probó, y su límite.**
- En la copia de prueba, con datos **ficticios**. Como administración, coordinación,
  gestor y consulta, por las rutas del motor y en el navegador a 1366.
- En la copia no había ningún reporte de personas: solo 5 avisos de los bots. Se
  crearon 9 de prueba para ver la pantalla con algo.
- **Lo que no se pudo ver aquí:** cuántos reportes de verdad hay en el PC, ni si
  alguien usa la pantalla. Lo dice el comando del final.

**Nota (la pone Claude): 5 de 10.**

| Parte | Nota | Por qué |
|---|---|---|
| Reportar (el bombillo) | 6 | Funciona para los cuatro roles y guarda quién, desde qué pantalla y cuándo. Pero no está en las pantallas nuevas, y quien reporta no vuelve a saber nada. |
| Ver y cerrar (la pantalla) | 4 | «Cancelar» no cancela, la hora sale corrida 5 horas, mezcla lo de los bots y deja cerrar sin nota lo que el Buzón no deja. |

**Lo que sí está bien, para que conste.**
- **Reportar funciona** con los cuatro roles, en menos de un segundo, y no deja mandar
  un título de menos de 4 letras ni una descripción de menos de 10.
- **La lista solo la ve administración.** Con las otras tres cuentas el motor contesta
  que no, y con la dirección directa la página dice que no está en su menú.
- **El seguimiento ya no se borra** (se arregló el 10-11): cada cambio se suma, con
  quién y a qué hora de Bogotá.
- Abre rápido, cabe a 1366 y la página no dio errores.

**Lo que no cuadra, de lo más grave a lo menos.**

1. **«Cancelar» no cancela.** Al tocar «✓ Resuelta» o «× Descartar» sale una ventanita
   del navegador que pide una nota. Si ahí se toca «Cancelar», el reporte queda
   resuelto o descartado igual. Se probó en vivo: se tocó «Cancelar» y quedó
   «RESUELTA».
   *Se propone:* que «Cancelar» no haga nada.

2. **Es una segunda pantalla sobre las mismas filas del Buzón, y con menos cuidados.**
   Esto ya se había visto el 10-11 y está preguntado (P-177.2). La prueba de hoy le
   pone datos:
   - **Deja cerrar sin nota lo que el Buzón no deja.** El Buzón exige escribir qué se
     hizo o por qué («Para resolver, descartar o verificar, escriba en la nota…»).
     Desde «Sugerencias» se descartó sin nota un aviso de un bot, y quedó descartado.
   - **Mezcla los avisos de los bots** con lo que reporta la gente, bajo el título
     «Sugerencias y reportes del equipo». El filtro de tipo no los separa: no tiene esa
     opción. Tampoco tiene «Verificadas», que es un estado que el Buzón sí usa.
   - **Las tarjetas de arriba cuentan mal por eso.** «Abiertas» suma las de los bots. Y
     «Top reportador» dijo «admin · 6 reportes»: era 1 reporte suyo y 5 avisos de bots
     que el motor anota a nombre de quien corrió el proceso.
   - **El Buzón ya muestra lo mismo, mejor.** Con el filtro «Solo del equipo» salen los
     mismos reportes, con el nombre de quien reportó, la hora bien y la nota
     obligatoria. Y lo ve también coordinación.
   *Lo que decide Yesid (P-177.2):* si «Sugerencias» se junta con el Buzón. Si se
   junta, los puntos 1, 2, 3, 6 y 8 desaparecen de una vez. *Lo propuso Claude:* que
   el botón «Sugerencias» abra el Buzón en «Solo del equipo». No se quita ningún botón.

3. **La hora sale 5 horas corrida.** Un reporte hecho a las 5:41 p. m. salió como
   «12 de nov, 10:41 p. m.». Es el mismo defecto que se arregló en el Buzón el 10-11.
   *Se propone:* arreglarlo igual.

4. **Quien reporta no vuelve a saber nada.** El aviso dice «¡Gracias! Su reporte llegó
   al equipo», y ahí termina. Ninguna pantalla le muestra sus reportes ni qué pasó con
   ellos. El motor sí sabe contestarlo; ninguna pantalla lo pregunta.
   *Se propone:* una lista «Mis reportes», con el estado y la nota de cada uno.

5. **Desde las pantallas nuevas no se puede reportar.** En Inicio, la Bandeja nueva,
   «Subir Excel» y el Buzón no hay bombillo, y la tecla «B» no hace nada. Solo sale en
   las pantallas de siempre. Ya estaba preguntado (P-177.3).
   *Se propone:* ponerlo arriba, en todas.

6. **Está escrita en clave, y con el correo.**
   - «Feedback in-app de los gestores · solo SUPER_ADMIN», «Bugs pendientes», «Top
     reportador», «Nota admin».
   - Al cambiar el estado avisa «Estado: RESUELTA» o «Estado: EN_REVISION».
   - A quien no puede verla, el motor le contesta «Se requiere rol SUPER_ADMIN».
   - De quien reportó muestra el correo. El nombre está guardado y no lo usa.
   *Se propone:* en claro y con el nombre, como en el Buzón.

7. **Deja guardar reportes vacíos o enormes.**
   - Un título de solo espacios pasa, y el reporte queda sin título.
   - Una descripción de 300.000 letras pasa, y la pantalla la pinta entera. Si no trae
     espacios, se sale de su recuadro y se monta sobre los botones.
   *Se propone:* quitar los espacios antes de medir, y un tope de largo.

8. **La lista trae máximo 200 y no dice si hay más.** El «total» que manda el motor es
   lo que mandó, no lo que hay.

9. **Menores.**
   - Un reporte resuelto no se puede volver a abrir desde la pantalla.
   - El enlace «glosa #…» nunca sale: la ventana de reportar no manda la glosa.
   - A 1366 los dos filtros y «Actualizar» quedan uno debajo del otro y empujan el
     título hacia abajo.
   - Con la dirección directa, a coordinación le dice «Pídale a coordinación el
     permiso». La pantalla es solo de administración.
   - Para las tarjetas de arriba el motor carga todas las filas con el detalle de los
     bots, solo para contar. En la copia son 42 KB; en el PC lo dice el comando.

**Para ver en el PC.** Un comando que **solo lee** y muestra solo cuentas: cuántos
reportes hay de personas y de bots, de qué rol, de cuándo, cuántos llevan más de 30
días abiertos y cuántas veces se abrió cada pantalla. Sirve para decidir P-177.2 con
datos. Se probó aquí sobre la copia. PowerShell, sesión normal, sin ser administrador:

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
print("1. filas en total | de personas | de bots:", q("select count(*), sum(case when coalesce(origen,'') <> 'BOT' then 1 else 0 end), sum(case when origen = 'BOT' then 1 else 0 end) from sugerencias")[0])
print("2. por tipo y estado (tipo, estado, cuantas):", q("select tipo, estado, count(*) from sugerencias group by 1,2 order by 3 desc"))
print("3. de personas, por rol de quien reporto (rol, cuantas):", q("select coalesce(autor_rol,'(sin rol)'), count(*) from sugerencias where coalesce(origen,'') <> 'BOT' group by 1 order by 2 desc"))
print("4. de personas, la primera y la ultima fecha:", q("select min(creado_en), max(creado_en) from sugerencias where coalesce(origen,'') <> 'BOT'")[0])
print("5. de personas, abiertas hace mas de 30 dias:", q("select count(*) from sugerencias where coalesce(origen,'') <> 'BOT' and estado in ('ABIERTA','EN_REVISION') and creado_en < datetime('now','-30 days')")[0][0])
print("6. cerradas (resueltas o descartadas): con la nota vacia | en total:", q("select sum(case when trim(coalesce(nota_admin,'')) = '' then 1 else 0 end), count(*) from sugerencias where estado in ('RESUELTA','DESCARTADA')")[0])
print("7. con el titulo vacio | la descripcion mas larga (letras):", q("select sum(case when trim(coalesce(titulo,'')) = '' then 1 else 0 end), max(length(coalesce(descripcion,''))) from sugerencias")[0])
print("8. lo que pesa el detalle de los bots (bytes): total | el mayor:", q("select sum(length(coalesce(detalle_json,''))), max(length(coalesce(detalle_json,''))) from sugerencias")[0])
print("9. veces que se abrio cada pantalla, por rol:", q("select pantalla, rol, sum(veces) from uso_pantallas where pantalla in ('admin-sugerencias','buzon') group by 1,2 order by 1,2"))
c.close()
'@ | .\venv\Scripts\python.exe -
```

#### PENDIENTE

- **Lo que decide Yesid** (P-205 del registro, que remite a P-177.2 y P-177.3):
  - si «Sugerencias» se junta con el Buzón (ya estaba preguntado);
  - si el bombillo se pone en las pantallas nuevas (ya estaba preguntado);
  - si se arreglan los demás puntos.
- **Correr en el PC el comando de arriba** y pegar la salida.
- En la copia de prueba quedaron 9 reportes de prueba. No están en ningún otro lado.

#### LO QUE SIGUE

- Los arreglos de «Sugerencias», cuando Yesid lo ordene.
- La prueba de «Diagnóstico», el botón que sigue. Después quedan los dos de «En
  prueba»: «Pre-auditoría antes de facturar» y «Salud Total».

#### CHANGELOG

- Ninguno: es la evaluación. Los cambios del día están en la nota de los arreglos.
