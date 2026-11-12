### Prueba y error de «Configuración», el primer botón de «Administración» (11-11)

**Lo que pidió Yesid el 11-11-2026:** «bueno arregla y corrige lo pendiente y sigue con
el siguiente boton y sigue con el boton de analizar glosa». Lo pendiente fue en el PR
#1136 (nota `2026-11-11_1636_pendientes-de-informes.md`). Esto es lo segundo: el botón
que sigue en el menú después de «7 · Informes», que es «Configuración». **Es solo la
evaluación: no se cambió nada del motor.**

**Cómo se probó, y su límite.**
- En la copia de prueba, con datos **ficticios**: 7.910 glosas inventadas y cuentas
  inventadas. Como administración, coordinación, gestor y usuario de solo consulta.
  Por las rutas del motor (unas 150 llamadas) y en el navegador, botón por botón.
- **Las cuentas del equipo de verdad no se nombran aquí.** El motor las crea solo al
  arrancar; en la copia se les cambió el nombre y el correo por unos inventados antes
  de mirar o capturar nada.
- **«Borrar todo» se pulsó en una segunda copia aparte**, con otro motor de prueba. Ahí
  mismo se reinició el motor para ver qué pasa con una cuenta borrada.
- **El correo de alertas se armó pero no se envió.** La copia no tiene correo
  configurado y no salió ningún mensaje.
- **Sin IA.** La copia no tiene claves: no se gastó nada.
- **Lo que no se pudo probar aquí:**
  - con las cuentas y las glosas de verdad. Al final va un comando que solo lee, para
    ver en el PC cuánto de esto está pasando allá;
  - el envío real de un correo de alertas, y entrar con la doble clave desde un
    celular;
  - por el túnel.

**Qué es.** La pantalla tiene nueve partes, una debajo de la otra. La ven
coordinación y administración; un gestor y el usuario de solo consulta no la tienen
en el menú.

| Parte | Quién la ve | Para qué es |
|---|---|---|
| Tema festivo y sonidos | Los dos | Escoger o apagar el tema de temporada y los sonidos, en ese navegador. |
| Atajos de texto («Snippets») | Los dos | Guardar frases que se escriben solas con un atajo. |
| Vacaciones / licencia | Los dos | Decir de qué fecha a qué fecha no está y a quién le pasan sus glosas. |
| Mi seguridad («2FA») | Los dos | Activar la doble clave con el celular. |
| Crear usuario | Los dos (solo le sirve a administración) | Crear una cuenta. |
| Usuarios registrados | Los dos | La lista de cuentas, con «Editar», «Rol», «Pass» y «X». |
| Token de integración | Administración | Una llave de larga duración para el programa que sincroniza soportes. |
| «Por qué la confianza no sube» | Administración | Un diagnóstico de la base. Solo lee. |
| Zona peligrosa | Administración | «Ver conteos», «Enviar alertas vencimiento», «Rellenar datos antiguos» y «Borrar todo». |

**Nota (la pone Claude): 4 de 10.** Lo de todos los días funciona: crear una cuenta,
ponerle una clave nueva y cambiarle el rol. La pantalla abre en menos de un segundo
(0,6 a 0,75 s con 106 cuentas) y no dio errores, salvo el del punto 11. Pero tiene
cuatro cosas que pueden hacer daño de verdad (puntos 1 a 4), dos botones que ya no
tienen razón de estar a un clic (5 y 6) y varias cosas que no le sirven a quien las
necesita (8 y 9).

**Lo que sí está bien, para que conste.**
- Quien no es de administración no puede crear, borrar ni cambiar cuentas, aunque
  llame al motor directamente: se probó con los cuatro roles.
- Una clave que pone administración obliga a la persona a cambiarla al entrar; mientras
  no la cambie, el motor no le deja hacer nada más.
- No se puede borrar la cuenta propia ni dejar el motor sin ningún administrador.
- Un nombre escrito con signos `< >` se muestra como texto: no se ejecuta.
- «Borrar todo» no borra el registro de actividad: en la prueba quedó completo.

**Lo que no cuadra, y el arreglo que propone Claude.**

1. **Una cuenta del equipo que se borra vuelve sola, activa y con una clave fácil de
   adivinar.** Es lo más serio.
   - **Qué pasa.** El motor trae escrita una lista de las cuentas del equipo. Cada vez
     que arranca, crea las que no encuentre. Las crea activas, con el rol de esa lista
     y con una clave inicial que se deduce del correo.
   - **Cómo se vio.** En la segunda copia se quitaron las cuentas del equipo y se
     reinició el motor: volvió a crear 24 (22 de gestor y 2 de administración). Con una
     de gestor y una de administración se entró con la clave inicial. El motor pidió
     cambiarla, se cambió, y quedaron adentro con su rol. La de administración veía la
     lista de usuarios.
   - **Por qué importa.**
     - Borrar con la «X» la cuenta de alguien que ya no trabaja aquí no sirve: en el PC
       el motor se reinicia con cada actualización, y la cuenta vuelve.
     - Si con «Editar» se le cambia el correo a una cuenta del equipo, al reiniciar
       aparece otra vez la del correo viejo. Quedan dos.
     - Una cuenta del equipo que nunca se ha usado sigue con esa clave inicial. Quien
       sepa cómo son los correos puede entrar por ella.
   - **Arreglo que se propone.**
     - Que la «X» deje la cuenta **inactiva** en vez de borrarla, y que el motor no
       vuelva a crear lo que alguien quitó a propósito.
     - Que la clave inicial no se pueda deducir: una al azar, que administración ve
       una sola vez.
     - Para las cuentas que hoy siguen con la clave inicial: decidir cuáles se usan.
       Las demás, inactivas. Cuántas son lo dice el comando del final (renglón 2).

2. **«Borrar todo» borra todas las glosas en un instante, sin respaldo, y deja la base
   revuelta.**
   - **Cómo se vio.** En la segunda copia borró las 7.910 glosas en 0,15 segundos.
     Pide dos confirmaciones (una ventana y escribir una frase). No saca copia antes.
   - **No borra todo lo que dice, y deja cosas colgando.** El letrero dice que borra
     «Tablero, Historial, Alertas y Conciliaciones». Después del borrado:
     - seguía la mesa de conciliación que había (1);
     - el Buzón seguía con sus 5 casos (2 abiertos), de glosas que ya no existían;
     - y seguían cosas que el letrero no nombra: las glosas del ADRES (9), los
       procesos de «Subir Excel» (6) y la lista de correos enviados (15).
   - **La numeración vuelve a empezar.** Las glosas que se suben después arrancan otra
     vez en la número 1. Se comprobó: a la glosa 2 de antes se le escribió un
     comentario y una nota privada; se borró todo y se subió otra recepción. La glosa
     2 nueva, que es otra factura, mostraba ese comentario y esa nota como suyos.
     Cualquier Excel, correo o apunte viejo que diga «GL-2» pasa a señalar otra glosa.
   - **Hoy en el PC esa base es el trabajo de verdad** (8.019 glosas, según la consulta
     del 11-11). El botón viene de cuando se limpiaban datos de prueba.
   - **Arreglo que se propone.** Sacarlo de la pantalla. Si alguna vez hace falta, que
     sea una herramienta del PC que primero saque el respaldo y lo diga. Lo decide
     Yesid (PN-04: no se quita un botón sin su orden).

3. **Borrar una cuenta, o cambiarle el correo, deja sus glosas sin dueño. Y no hay
   botón para desactivar.**
   - **Cómo se vio.**
     - Se le cambió el correo a un gestor ficticio que tenía 953 glosas: las 953
       siguieron a nombre del correo viejo, que ya no es de nadie.
     - Se borró otro que tenía 949 (486 sin contestar). El motor lo dejó sin avisar;
       la pantalla solo pregunta «¿Eliminar usuario …?». Esas glosas quedaron a nombre
       de una cuenta que no existe. En el Mando siguen saliendo a nombre de esa
       persona, no como «sin gestor», y nadie las recibe.
   - Así pudieron quedar en el PC las 4 glosas «en un correo que hoy no tiene cuenta»
     que mostró la consulta del clic de «Auto-balancear» (P-193). Es una deducción: no
     se comprobó allá.
   - **Desactivar existe en el motor, pero la pantalla no tiene el botón.** La columna
     «Activo» solo muestra un ✓.
   - **Arreglo que se propone.**
     - Un botón «Desactivar / Activar».
     - Antes de borrar o desactivar, decir cuántas glosas tiene esa persona y cuántas
       sin contestar, y pedir a quién se le pasan.
     - Al cambiar el correo, que sus glosas pasen al correo nuevo.

4. **«Enviar alertas vencimiento» avisa mal y cuenta con una regla vieja.**
   - **Dice que no hay nada cuando lo que pasa es que no hay correo configurado.** En
     la copia, sin correo, contestó en verde: «Sin glosas críticas. No hay glosas en
     ROJO ni vencidas actualmente». La misma copia tenía 3.590 vencidas en
     Vencimientos.
   - **No usa el reloj de Vencimientos.** Escoge por un color («prioridad») que el
     motor guarda el día que carga la glosa y que nadie vuelve a tocar. Una glosa que
     entró con tiempo y se venció después no sale; una que entró en rojo sale siempre,
     aunque ya esté radicada. En la copia el correo nombraba 149 glosas (81 «rojas» y
     68 «vencidas»), y 16 de esas 149 ya estaban radicadas. Vencimientos, en esa misma
     copia y ese mismo día, decía 3.590 vencidas y 152 críticas.
     Ojo: los colores de la copia son inventados. La comparación muestra que la regla
     es otra, no cuántas serían en el PC.
   - **Dice «menos de 5 días».** La regla vigente es 3 días hábiles (PN-24).
   - **El enlace «Abrir Motor Glosas HUS» del correo no abre:** lleva escrito un pedazo
     de programa en vez de la dirección. Se vio en el correo armado.
   - **Trata de «tú»:** «revísalas y responde», «las glosas asignadas a ti».
   - **Va un solo correo, igual para toda la lista**, con las glosas de todos los
     gestores (nombre del gestor, entidad, factura y valor). Muestra 40 por grupo y de
     las demás dice «…y N glosas más».
   - **Arreglo que se propone.** Que cuente con el mismo reloj de Vencimientos, que
     diga la verdad cuando no hay correo configurado, arreglar el enlace y el trato. Si
     el botón no se usa (renglón 7 del comando), sacarlo.

5. **«Rellenar datos antiguos» escribe códigos sacados del texto en todas las glosas,
   de un clic.**
   - **Qué hace.** A las glosas que tienen vacío el concepto, el CUPS, el servicio o el
     código de respuesta, se los completa: el concepto, por el código de la glosa; el
     CUPS y el servicio, buscándolos en el texto de la glosa o en el escrito; el código
     de respuesta, con el primer «RE» y cuatro números que encuentre en el escrito.
   - **Cómo se vio.** En la copia dijo «7.704 actualizadas de 7.903». A 5 les puso un
     código de respuesta. No tocó escritos ni valores, como promete.
   - **Lo que no cuadra.** Es un arreglo de una sola vez, de cuando se agregaron esos
     campos («glosas creadas antes del último deploy»), y sigue a un clic. Lo que
     escribe lo deduce de un texto, no lo confirma nadie, y en el registro de actividad
     queda un solo renglón para todas: no se sabe a cuáles les cambió qué.
     Ese CUPS no llega al archivo de OBJECIONES para DGH: ese sale del cruce con el
     DGH (se revisó).
   - **Arreglo que se propone.** Sacarlo de la pantalla. Si en el PC ya se usó, lo dice
     el renglón 7 del comando.

6. **La llave de larga duración («Token de integración») no deja rastro y no se puede
   anular desde la pantalla.**
   - **Qué es.** Administración genera una llave que vale hasta dos años y que entra
     al motor como la cuenta que se escoja, sin clave.
   - **Cómo se vio.**
     - Se generó una para un gestor y otra para **otro administrador**, de 730 días.
     - En el registro de actividad no quedó nada (0 renglones).
     - Se pidieron 5.000 días y dio 730 sin avisar; con 0 dio 365.
     - Para el usuario de solo consulta y para un correo que no existe, se negó.
   - **No hay cómo anularla.** Solo deja de servir si la cuenta se desactiva, y la
     pantalla no tiene ese botón (punto 3).
   - **El letrero habla en técnico:** «Jump-box», `MOTOR_TOKEN`,
     `tools/jumpbox_sync.py`, «24/7», «Cópialo ahora».
   - **Arreglo que se propone.** Anotar en el registro de actividad quién la generó,
     para qué cuenta y por cuánto. No dejar generarla para una cuenta de
     administración. Decir en claro para qué es. Si ese programa ya no se usa, sacar
     la tarjeta: lo dice Yesid.

7. **Coordinación ve botones que el motor le niega, y un administrador se puede quitar
   su propio rol.**
   - A coordinación le salen «Crear Usuario», «Rol», «Pass» y «X». Los cuatro
     contestan «Error: Se requiere rol SUPER_ADMIN».
   - Un administrador puede cambiarse a sí mismo a otro rol con una sola ventana. El
     motor lo deja si queda otro administrador, y él queda por fuera de la pantalla.
   - **Arreglo que se propone.** No mostrarle a coordinación lo que no puede usar. Para
     cambiarse el propio rol, una confirmación que diga lo que va a pasar.

8. **Lo personal está en una pantalla que los gestores no ven.**
   - El tema, los sonidos, los atajos, las vacaciones y la doble clave son de cada
     persona. Están aquí, y esta pantalla no les aparece en el menú ni al gestor ni al
     de solo consulta.
   - Las vacaciones son el caso más claro: solo las puede anotar uno mismo, y quien
     más las necesita, que es el gestor, no tiene dónde.
   - **Arreglo que se propone.** Partirla en dos: «Mi cuenta» (para todos) y
     «Usuarios» (coordinación y administración). Lo de administración, a «Diagnóstico».

9. **Vacaciones: acepta lo que no debe y habla de «vos».**
   - Aceptó delegar las glosas en el usuario de **solo consulta**, que no puede
     contestar ninguna.
   - Aceptó un rango que ya pasó (del 5 al 9 de enero).
   - El letrero dice «TUS asignaciones» y «Cuando vuelvas, limpiá el periodo y la cosa
     vuelve a la normalidad». Los avisos: «No te podes delegar a vos mismo» y «Fechas
     invalidas».
   - **Arreglo que se propone.** Delegar solo en un gestor activo, no aceptar fechas
     pasadas, y los textos en «usted» y con tildes.

10. **Crear usuario y las claves: reglas flojas, y distintas según por dónde se
    entre.**
    - Aceptó como correo «a@b» y uno con un espacio en la mitad (y con ese se pudo
      entrar). Aceptó un nombre de 600 letras.
    - La clave que pone administración puede ser «123456»: solo pide 6 letras. Cuando
      la persona la cambia ella misma, el motor le pide 8, con letra y número. Son dos
      reglas.
    - «Pass» contesta «Contraseña actualizada» y no dice que la persona tendrá que
      cambiarla al entrar.
    - Siempre crea un gestor; el rol se cambia después con «Rol».
    - **Arreglo que se propone.** Una sola regla de clave, revisar que el correo tenga
      forma de correo, un tope al nombre y escoger el rol al crear.

11. **La lista de usuarios: sin buscador, y con ventanas de escribir.**
    - En la copia eran 106 renglones seguidos, sin buscar, filtrar ni ordenar.
    - «Rol» abre una ventana para **escribir** el rol en inglés y en mayúsculas
      («SUPER_ADMIN/COORDINADOR/AUDITOR/VIEWER»). Se escribió «gestor» y contestó «Rol
      inválido».
    - «Editar» no abre si el nombre tiene comillas dobles: el botón queda partido. Se
      comprobó con un nombre de prueba; es raro que pase con un nombre de verdad.
    - **Arreglo que se propone.** Un buscador, escoger el rol de una lista con los
      nombres que usa el menú (gestor, coordinación, administración, consulta) y
      arreglar el botón «Editar».

12. **Textos en técnico y en inglés.** Algunos de los que se leen hoy:
    - «Tema festivo UI», «Tip: para una demo rápida puede usar la URL con
      `?festivo=madre`»;
    - «Snippets», «en cualquier textarea»;
    - «Mi seguridad 2FA», «SUPER_ADMIN sin 2FA», «Escanea con Google Authenticator,
      Authy o 1Password»;
    - «Solo SUPER_ADMIN», «Audit log: 111», «Historial (glosas)»;
    - «Backfill completado… con campos nulos», «antes del último deploy».
    - **Arreglo que se propone.** Pasarlos a español claro y a «usted», como en las
      demás pantallas.

13. **Menores.**
    - **La doble clave dice que es obligatoria para administración y no obliga.** En
      la copia ninguna cuenta la tenía activa. El resumen de usuarios contaba una
      «con doble clave» que solo había empezado a configurarla: cuenta a quien tiene
      el código guardado, no a quien la activó.
    - **Escritorio remoto (RustDesk).** El número se guarda desde otro lado (la paleta
      de comandos), no desde aquí. Escrito con espacios, como lo muestra ese programa
      («123 456 789»), lo rechaza con un mensaje en técnico. En la copia nadie lo
      tenía. Si no se usa, sobra.
    - **«Por qué la confianza no sube»** funciona y solo lee. Va mejor en
      «Diagnóstico».
    - **«Ver conteos»** dice «Audit log» por «registro de actividad».

**¿Se queda o se va?** *(Lo propone Claude; decide Yesid, P-195.)*
- **La pantalla se queda**, partida en dos (punto 8) y con los arreglos de arriba.
- **Se propone sacar de la pantalla:** «Borrar todo» y «Rellenar datos antiguos». Y,
  si no se usan: «Enviar alertas vencimiento», el token de integración y el escritorio
  remoto.
- Ninguna de esas se quita sin que Yesid lo diga (PN-04).

**Para ver en el PC (solo lee).** En PowerShell, con la sesión normal, sin ser
administrador. No cambia nada del motor ni de la base. Muestra solo cuentas: ni
nombres, ni correos, ni claves. Tarda unos segundos. Se probó aquí contra la copia.

```
cd C:\motor-glosas\repo
@'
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
q("1. cuentas por rol: activas | inactivas:", "select rol, sum(activo=1), sum(activo is not 1) from usuarios group by 1")
q("2. activas que todavia deben cambiar la clave que se les puso, por rol:", "select rol, count(*) from usuarios where activo=1 and must_change_password=1 group by 1")
q("3. activas: con doble clave | sin doble clave:", "select sum(totp_activo=1), sum(totp_activo is not 1) from usuarios where activo=1")
q("4. glosas a nombre de un correo sin cuenta | de una cuenta inactiva:", "select sum(u.id is null), sum(u.id is not null and u.activo is not 1) from historial h left join usuarios u on lower(trim(u.email)) = lower(trim(h.auditor_email)) where trim(coalesce(h.auditor_email,'')) <> ''")
q("5. de esas, por estado:", "select h.estado, count(*) from historial h left join usuarios u on lower(trim(u.email)) = lower(trim(h.auditor_email)) where trim(coalesce(h.auditor_email,'')) <> '' and (u.id is null or u.activo is not 1) group by 1 order by 2 desc")
q("6. cuentas creadas, cambiadas y borradas desde la pantalla (y la ultima vez):", "select accion, count(*), max(timestamp) from audit_log where tabla='usuarios' and accion in ('CREAR','ACTUALIZAR','ELIMINAR') group by 1")
q("7. veces que se uso cada boton de la zona peligrosa (y la ultima):", "select accion, count(*), max(timestamp) from audit_log where accion in ('RESET_DATOS','BACKFILL_HISTORIAL','ENVIAR_ALERTAS') group by 1")
q("8. glosas por prioridad guardada:", "select prioridad, count(*) from historial group by 1 order by 2 desc")
q("9. de las ROJO y NEGRO guardadas, por estado:", "select prioridad, estado, count(*) from historial where prioridad in ('ROJO','NEGRO') group by 1,2 order by 1,3 desc")
q("10. personas con vacaciones anotadas | con escritorio remoto anotado:", "select sum(vacaciones_desde is not null), sum(coalesce(rustdesk_id,'')<>'') from usuarios")
print("11. correo de alertas configurado:", bool(cfg.alertas_email))
'@ | .\venv\Scripts\python.exe -
```

- **Qué dice cada renglón.**
  - El 2: cuántas cuentas activas siguen con una clave puesta por otro (la inicial, o
    una que les puso administración). Es el tamaño del punto 1.
  - El 4 y el 5: las glosas sin dueño del punto 3.
  - El 6 y el 7: si esos botones se han usado, y cuándo fue la última vez.
  - El 8 y el 9: a cuántas glosas nombraría hoy el correo de alertas (punto 4).
  - El 11: si hay correo de alertas configurado («True» o «False»).

#### PENDIENTE

- **Los trece puntos.** No se tocó nada: es la evaluación. Yesid dice cuáles se
  arreglan.
- **P-195** (registro de decisiones): qué se hace con las cuentas que vuelven solas y
  con las que siguen con la clave inicial; si «Borrar todo» y «Rellenar datos
  antiguos» salen de la pantalla; si se usan el correo de alertas, el token de
  integración y el escritorio remoto; si la pantalla se parte en «Mi cuenta» y
  «Usuarios».
- **Probar en el PC con las cuentas de verdad** (mandamiento 12): el comando de
  arriba. Con su salida se sabe cuánto de los puntos 1, 3, 4 y 5 está pasando allá.
- **El PR #1136** (lo pendiente de Informes) sigue en borrador, con la batería local en
  VERDE. Falta que Yesid lo fusione y corra en el PC la herramienta del clic (P-193).

#### LO QUE SIGUE

- «Analizar glosa», más a fondo que la vez pasada y sin gastar IA (pedido de Yesid del
  mismo día).
- Con el visto bueno de Yesid, los arreglos de «Configuración». Orden propuesto:
  primero lo que puede hacer daño (1 a 4), después lo que sobra (5 y 6) y al final lo
  demás.
- Del grupo «Administración» quedan sin probar: Auditoría, Papelera, Expediente,
  Sugerencias y Diagnóstico. Y del grupo «En prueba»: Pre-auditoría antes de facturar y
  Salud Total.

#### CHANGELOG

- Sin cambios de código. Solo esta nota y la pregunta P-195 en
  `docs/DECISIONES_DEL_AUDITOR.md`.
- La prueba se hizo con archivos sueltos fuera del repositorio (dos copias de la base,
  dos motores de prueba y los guiones de las llamadas y de los clics). No se versionan.
