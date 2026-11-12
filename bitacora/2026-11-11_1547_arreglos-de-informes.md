### Los arreglos de «7 · Informes»: una sola cuenta en Gestión, el Mando y el Tablero (11-11)

**Lo que pidió Yesid el 11-11-2026,** después de leer la evaluación de «7 · Informes»
(`2026-11-11_1309_prueba-y-error-de-informes.md`): «y sigue con las correciones y mejoras
y si algo me recomeindas hazlo de la mejor manera».

Se arreglaron los doce puntos de la evaluación. En lo que había que decidir (P-190) se
hizo lo que Claude había recomendado, y quedó anotado como propuesta de Claude, no como
decisión de Yesid (PN-31): falta que él lo confirme.

**Lo que cambió, punto por punto.**

1. **«Export ERP» (Tablero) está apagado.** El botón ya no está. Si alguien pide la
   dirección a mano, el motor contesta que está apagado y por qué. En el PC nunca se
   usó: el registro de actividad no tenía ni una bajada.
2. **«Auto-balancear» (Mando) está apagado,** igual. Para mover glosas queda «Pasar a
   otro», fila por fila:
   - pasa a otra persona solo lo que a alguien le falta por contestar;
   - solo a una cuenta activa; si el correo no existe, no mueve nada y lo dice;
   - hasta 100 por vez, las más viejas primero, y dice cuántas quedan;
   - queda anotado en el registro de actividad, con quién las tenía antes.
3. **«Recuperado» es lo que la entidad levantó, en todas partes.** Gestión ya contaba
   así. Ahora también el Mando, el Tablero, el encabezado de la página de siempre y el
   informe ejecutivo. Antes era «lo glosado menos lo aceptado», y por eso decían «Tasa
   de éxito 100 %» con glosas que nadie había contestado.
   - La «tasa de éxito» pasó a llamarse **efectividad**: lo recuperado sobre lo
     recuperado más lo aceptado, en pesos.
   - Sin nada decidido sale una raya, no 0 % ni 100 %.
   - Las anuladas van aparte, con su número y su valor. Las duplicadas ocultas no
     cuentan.
4. **El Mando cuenta lo abierto, lo crítico y lo vencido como Inicio y Vencimientos.**
   Antes usaba otra cuenta («Crít. 48h», en horas y con tres estados): decía 560
   pendientes y 188 vencidas cuando Inicio decía 3.903 y 3.590.
5. **El «detector» del Mando ya no se cae.** En el PC se había caído 28 veces
   (comparaba una fecha con zona horaria con otra sin ella), y la pantalla no avisaba:
   las tarjetas se quedaban con una raya. Ahora:
   - el Mando pide una sola foto, en vez de tres consultas;
   - si no carga, sale un letrero arriba que dice de qué hora es lo que se ve;
   - el aviso sale una vez, no cada 30 segundos.
6. **«El mes» es el mismo en todas:** las glosas que llegaron del 1 a hoy, por la
   fecha de recepción (si no la tiene, el día en que se cargó), con la fecha de
   Colombia.
7. **Un nombre de entidad o de gestor escrito con signos `< >` ya sale como texto.**
   Antes se ejecutaba como código en el navegador, en tres tablas del Tablero y en el
   informe ejecutivo.
8. **Las cifras grandes del Tablero ya caben.** Las seis tarjetas van en tres
   columnas y la letra se ajusta.
9. **Gestión: lo que le faltaba.**
   - el Excel trae todas las entidades, y su hoja «Resumen» dice los filtros;
   - el filtro «Gestor» ofrece a todas las personas de la tabla (antes, solo las que
     tienen correo: 8 de 20 en la prueba);
   - una persona sale en un solo renglón, no una vez por su correo y otra por su
     nombre;
   - con las fechas al revés, las casillas se voltean y sale un aviso;
   - al imprimir va un renglón con los filtros, y ya no salen los botones de abajo;
   - al de solo consulta no le salen las dos tarjetas que el motor no le deja bajar;
   - «Formato DGH» dice 25 columnas, que es lo que trae el archivo (P-190.8);
   - «Lo radicado en Y:» dice dónde se arma;
   - cada cifra dice de dónde sale en palabras, no «GET /informes/gestion».
10. **Quién ve qué.**
    - El informe ejecutivo ve lo mismo que Gestión: el gestor, solo sus glosas.
    - Al de solo consulta ya no le sale el aviso rojo de «No tiene permiso» al entrar
      al Tablero: no se le pide lo que no puede ver.
    - El uso de la IA, en el Tablero, lo ven solo coordinación y administración.
11. **El Mando y el Tablero hablan en claro y de usted.**
    - sin «Single-pane-of-glass», «CALLS», «CACHE HIT» ni «LATENCIA P50»;
    - los costos de la IA dicen que van en dólares;
    - los estados salen con su nombre («Requiere soportes», no «REQUIERE_SOPORTES»);
    - el informe ejecutivo del Tablero ya no pregunta con ventanitas («Mes (1-12):»):
      el mes y el año se escogen en la pantalla;
    - «Analítica predictiva» pasó a «Las glosas que llegaron en los últimos días». Se
      quitaron las «recomendaciones automáticas» («Priorizar gestor senior»): nadie
      las había escrito.
12. **Menores.**
    - la causal de la glosa tiene un solo nombre, el del catálogo, en todas las
      pantallas («OTROS» ya no es la barra más larga);
    - «Quién recuperó más» y «Entidades que más ratificaron» van por la fecha en que
      la entidad decidió;
    - la gráfica por estado es de barras con el nombre de cada una (eran once estados
      con cinco colores);
    - el informe ejecutivo cuenta las mesas de la agenda, trae la hora de Colombia y
      ya no da consejos;
    - en oscuro, «Plata recuperada» se puede leer;
    - «Imprimir», del Mando, saca la pantalla completa, con la hora de la foto;
    - la página de siempre ya no pide el Mando al abrir cualquier otra pantalla;
    - «Glosas contra el reloj» pide solo las cuatro cifras (antes bajaba la lista
      entera de glosas);
    - en las listas del Mando la factura va primero, para que no salga cortada.

**Cómo se probó.**

- **Con datos armados:** 153 pruebas nuevas.
  - del motor: 34 del Mando, 20 del Tablero, 14 del informe ejecutivo, 9 de los dos
    botones apagados y 12 más de Gestión;
  - de las pantallas: 52 del Mando y el Tablero y 12 de Gestión. Corren las funciones
    de la página tal cual, con una pantalla de mentiras.
- **Cada arreglo tiene una prueba que lo vigila.** Se quitaron a propósito 37
  arreglos, uno por uno, y las 37 veces alguna prueba se puso en rojo. Después se dejó
  todo como estaba.
- **En el navegador, con la copia de prueba** (7.910 glosas ficticias), con los cuatro
  roles, en claro y en oscuro. Noviembre dio lo mismo en las tres pantallas:

  | | Glosas | Glosado | Recuperado | Aceptado | Efectividad |
  |---|---|---|---|---|---|
  | Gestión, «Este mes» | 786 | $ 1.606.715.238 | $ 950.000.000 | $ 0 | 100 % |
  | Mando ejecutivo | 786 | $ 1.606.715.238 | $ 950.000.000 | $ 0 | 100 % |
  | Tablero | 786 | $ 1.606.715.238 | $ 950.000.000 | $ 0 | 100 % |

  Y lo de hoy, igual en el Mando, en Inicio y en Vencimientos: 3.903 abiertas, 152
  críticas y 3.590 vencidas.
- **«Pasar a otro»** se pulsó en la copia: pasó 100, dijo que quedaban 371, no movió
  nada con un correo que no existe y al gestor no lo dejó.
- **Tiempos**, con 7.910 glosas: el Mando, 0,2 a 0,35 s; la tarjeta del reloj, 0,1 a
  0,26 s y 1 KB (bajaba 1,4 megas); lo demás, menos de 0,1 s. Con 100.000 glosas: el
  Mando, 3 s; la tarjeta del reloj, 2,2 s (eran 4,8 s y 17 megas); la plata
  recuperada, 1,3 s (eran 3,5 s).
- **Batería completa del proyecto: VERDE** (27.130 pruebas pasaron, 55 se saltaron y
  ninguna falló; 12 minutos y medio).
- **Lo que no se pudo probar aquí** (mandamiento 12): con las glosas de verdad del PC,
  ni por el túnel. Al fusionar, la prueba real es abrir las tres pantallas y comparar
  noviembre.

**Lo que no cuadra, dicho de una vez.**

- **En el PC ninguna glosa tiene fecha de radicado** (0 de 8.019, en la consulta que
  Yesid corrió el 11-11). Por eso Gestión no puede decir allá cuántas se contestaron a
  tiempo: la tarjeta dice «Ninguna tiene fecha de radicado». Esa fecha solo la pone el
  botón «Marcar radicada»; ningún robot la pone (P-192).
- **En una fila del Mando puede haber más vencidas que abiertas.** No es un error: son
  dos cuentas. Para el reloj siguen corriendo las respondidas sin radicar y las
  ratificadas, que la bandeja ya no cuenta como abiertas. La tabla lo dice al pie.
- **«Excel radicable» y «Formato DGH» le bajan a cualquier rol las glosas de todo el
  hospital,** también al gestor. No se tocó: son los archivos de trabajo de siempre.
- **Otras pantallas todavía cuentan «recuperado» o «tasa de éxito» a su manera:**
  «Mi desempeño», el resumen del mes y varias consultas de estadísticas. No son de «7 ·
  Informes» y no se revisaron.
- **La página de siempre tiene dos veces la función que convierte un texto para
  mostrarlo,** y la que queda valiendo escribe «null» cuando el dato falta. Lo nuevo
  no depende de eso. Queda para una limpieza aparte.
- **Con 100.000 glosas el Mando tarda 3 segundos.** Recorre las glosas dos veces: una
  para las cifras de Inicio y otra para los repartos. Con las 8.019 del PC son
  décimas de segundo.

**Para ver en el PC: qué movió el clic de «Auto-balancear» del 28-09** (P-193). Solo
lee, y muestra solo cuentas: ni nombres, ni correos, ni facturas. En PowerShell, con la
sesión normal, sin ser administrador. Tarda unos segundos. Se probó aquí contra una
copia con un clic ficticio.

```
cd C:\motor-glosas\repo
@'
import sqlite3
from app.core.config import get_settings
url = get_settings().database_url
if not url.startswith("sqlite"):
    raise SystemExit("La base no es SQLite: este comando no sirve. Mande este renglon al chat.")
ruta = url.replace("sqlite:///", "", 1).replace("\\", "/")
c = sqlite3.connect("file:" + ruta + "?mode=ro", uri=True)
def q(titulo, sql):
    try:
        print(titulo, c.execute(sql).fetchall())
    except Exception as e:
        print(titulo, "NO SE PUDO:", e)
M = "(select * from audit_log where accion='AUTO_ASIGNAR')"
q("1. movimientos | glosas distintas | el primero | el ultimo:", f"select count(*), count(distinct registro_id), min(timestamp), max(timestamp) from {M}")
q("2. rol de quien pulso el boton:", f"select usuario_rol, count(*) from {M} group by 1")
q("3. tenian gestor antes | no tenian | el de antes era un correo | era solo un nombre:", f"select sum(trim(coalesce(valor_anterior,''))<>''), sum(trim(coalesce(valor_anterior,''))=''), sum(coalesce(valor_anterior,'') like '%@%'), sum(trim(coalesce(valor_anterior,''))<>'' and valor_anterior not like '%@%') from {M}")
q("4. quedaron en la misma persona que ya las tenia:", f"select count(*) from {M} where lower(trim(coalesce(valor_anterior,'')))=lower(trim(coalesce(valor_nuevo,'')))")
q("5. a que rol fueron | glosas | personas:", f"select coalesce(u.rol,'(sin cuenta)'), count(*), count(distinct lower(trim(m.valor_nuevo))) from {M} m left join usuarios u on lower(trim(u.email))=lower(trim(m.valor_nuevo)) group by 1")
q("6. hoy: siguen con quien las dejo el boton | las tiene otra persona | la glosa ya no esta:", f"select sum(lower(trim(coalesce(h.auditor_email,'')))=lower(trim(m.valor_nuevo))), sum(h.id is not null and lower(trim(coalesce(h.auditor_email,'')))<>lower(trim(m.valor_nuevo))), sum(h.id is null) from {M} m left join historial h on h.id=m.registro_id")
q("7. hoy: el nombre del gestor de esas glosas es un correo:", f"select count(*) from {M} m join historial h on h.id=m.registro_id where h.gestor_nombre like '%@%'")
q("8. hoy: en que estado estan esas glosas:", f"select h.estado, count(*) from {M} m join historial h on h.id=m.registro_id group by 1 order by 2 desc")
'@ | .\venv\Scripts\python.exe -
```

**Lo que mostró el PC.** Yesid fusionó el PR #1135 y corrió ese comando el mismo
11-11. Esto salió, con las glosas de verdad:
- fue **un solo clic**, de una cuenta de administración, el 28-09-2026 a las 8:30
  a. m. de Colombia;
- movió **100 glosas, y las 100 ya tenían gestor**. A todas les cambió el gestor;
- **88 quedaron en 23 gestores, 8 en 2 cuentas de administración y 4 en un correo
  que hoy no tiene cuenta;**
- hoy las 100 siguen como las dejó el clic, **las 100 están respondidas**, y en las
  100 el nombre del gestor es un correo.

Es lo que había dado la prueba con datos ficticios (94 de 100 ya tenían gestor),
ahora con datos de verdad. No hay trabajo perdido: están respondidas. Lo que quedó
mal es a nombre de quién figuran: en «Por gestor» le cuentan a quien las recibió por
el clic, y 12 están en cuentas que no son de gestores.

**La segunda consulta** (también solo lee, y tampoco muestra nombres ni correos).
Dice si esas 100 se contestaron antes o después del clic y quién las trabajó, que es
lo que falta para decidir si se devuelven (P-193). En PowerShell, con la sesión
normal. Se probó aquí contra una copia con un clic ficticio.

```
cd C:\motor-glosas\repo
@'
import sqlite3
from app.core.config import get_settings
url = get_settings().database_url
if not url.startswith("sqlite"):
    raise SystemExit("La base no es SQLite: este comando no sirve. Mande este renglon al chat.")
ruta = url.replace("sqlite:///", "", 1).replace("\\", "/")
c = sqlite3.connect("file:" + ruta + "?mode=ro", uri=True)
def q(titulo, sql):
    try:
        print(titulo, c.execute(sql).fetchall())
    except Exception as e:
        print(titulo, "NO SE PUDO:", e)
CLIC = "2026-09-28 13:30:48"
M = "(select registro_id gid, lower(trim(coalesce(valor_anterior,''))) antes, lower(trim(coalesce(valor_nuevo,''))) nuevo from audit_log where accion='AUTO_ASIGNAR')"
A = f"audit_log a join {M} m on m.gid=a.registro_id where a.tabla in ('glosas','historial') and a.accion<>'AUTO_ASIGNAR'"
QUIEN = "sum(lower(trim(coalesce(a.usuario_email,'')))=m.antes), sum(lower(trim(coalesce(a.usuario_email,'')))=m.nuevo), sum(lower(trim(coalesce(a.usuario_email,''))) not in (m.antes, m.nuevo))"
q("1. cargadas al motor: la primera | la ultima:", f"select min(h.creado_en), max(h.creado_en) from {M} m join historial h on h.id=m.gid")
q("2. ultima vez que se genero el escrito: antes del clic | despues | sin fecha:", f"select sum(h.dictamen_generado_en < '{CLIC}'), sum(h.dictamen_generado_en >= '{CLIC}'), sum(h.dictamen_generado_en is null) from {M} m join historial h on h.id=m.gid")
q("3. ANTES del clic, movimientos por accion | glosas:", f"select a.accion, count(*), count(distinct a.registro_id) from {A} and a.timestamp < '{CLIC}' group by 1 order by 2 desc")
q("4. ANTES del clic los hizo: quien las tenia | quien las recibio despues | otra persona:", f"select {QUIEN} from {A} and a.timestamp < '{CLIC}'")
q("5. DESPUES del clic, movimientos por accion | glosas:", f"select a.accion, count(*), count(distinct a.registro_id) from {A} and a.timestamp > '{CLIC}' group by 1 order by 2 desc")
q("6. DESPUES del clic los hizo: quien las tenia antes | quien las recibio | otra persona:", f"select {QUIEN} from {A} and a.timestamp > '{CLIC}'")
q("7. quienes las tenian antes: personas | con cuenta activa hoy | sin cuenta hoy:", f"select count(distinct m.antes), count(distinct case when u.activo=1 then m.antes end), count(distinct case when u.id is null then m.antes end) from {M} m left join usuarios u on lower(trim(u.email))=m.antes")
q("8. rol de quien las tenia antes | glosas | personas:", f"select coalesce(u.rol,'(sin cuenta)'), count(*), count(distinct m.antes) from {M} m left join usuarios u on lower(trim(u.email))=m.antes group by 1")
q("9. de esas 100: entidades distintas:", f"select count(distinct h.eps) from {M} m join historial h on h.id=m.gid")
'@ | .\venv\Scripts\python.exe -
```

**Lo que mostró la segunda consulta** (Yesid la corrió el mismo 11-11):
- las 100 glosas son **de una sola entidad** y se habían cargado juntas, de una sola
  vez, el 17-09-2026 a las 10:19 a. m.;
- antes del clic **las 100 estaban a nombre de una sola cuenta, de administración**;
- **nadie las ha trabajado a mano**, ni antes ni después del clic: no tienen ningún
  movimiento de personas, y el motor no guarda la fecha del escrito de ninguna.

**No era lo que se temía.** El clic no le quitó glosas a gestores que las estuvieran
trabajando: repartió un lote que estaba entero en una cuenta de administración.
Devolverlas sería volver a ponerlas en esa cuenta. Con la primera consulta Claude
había propuesto devolverlas; la segunda lo corrigió: **no se devuelve ninguna.**

Lo que sí quedó mal de ese clic:
- **12 glosas no quedaron en gestores:** 8 en dos cuentas de administración y 4 en un
  correo que hoy no tiene cuenta. En «Por gestor» le cuentan a esas cuentas;
- en las 100, donde va el nombre del gestor quedó un correo.

Lo que no se sabe: si las contestó el motor solo al cargarlas o si ya venían
contestadas en el archivo. Para esta decisión no cambia nada.

**De paso salió otro defecto** (P-194): cuando el motor contesta una glosa solo, no
anota la fecha en que generó el escrito ni deja un movimiento por glosa. Por eso esas
100 no tienen fecha. No se tocó: arreglarlo cambia lo que muestran Inicio y los
avisos de «escrito desactualizado», y toca la parte que decide, al volver a importar
una hoja, si una glosa ya se trabajó.

#### PENDIENTE

- **Que Yesid confirme lo que se hizo por recomendación de Claude** (PN-31) y decida lo
  que queda de P-190: si Contabilidad quiere el export al ERP, si «Auto-balancear» se
  rehace, quién saca el informe ejecutivo y con qué membrete, si el Tablero sale del
  menú, si el uso de la IA pasa a Diagnóstico y si el Formato DGH lleva 25 o 26
  columnas.
- **P-192:** de dónde debe salir la fecha de radicado de una respuesta.
- **P-193:** las dos consultas ya se corrieron (arriba está lo que mostraron). No se
  devuelve ninguna glosa. Falta que Yesid diga a qué gestor van las 12 que no
  quedaron en gestores y si se corrige el nombre en las 100. No se toca ninguna sin
  su orden.
- **P-194:** si el contestado automático debe anotar la fecha del escrito.
- **La prueba real en el PC:** el PR #1135 ya está fusionado. Falta actualizar el
  motor, abrir Gestión, el Mando y el Tablero, y comparar las cifras de noviembre.
- **P-191** (importar recepción sin correo) sigue esperando sus tres respuestas.

#### LO QUE SIGUE

- Con «7 · Informes» termina la prueba y error del menú por etapas. Lo que sigue lo
  dice Yesid.
- Si confirma P-192, que los robots pongan la fecha de radicado cuando suben la
  respuesta al portal.

#### CHANGELOG

- **Servicios nuevos:** `app/services/mando_ejecutivo.py` (`foto`, `pasar_de_gestor`),
  `app/services/tablero.py` (`cifras_del_mes`, `reparto`, `por_mes`, `ultimos_dias`,
  `plata_recuperada`) y `app/services/informe_ejecutivo.py`.
- **`app/services/informe_gestion.py`:** la cuenta única. `cuentan()`, `del_periodo()`,
  `mes_de_colombia()`, `sin_contestar()` y `esta_sin_contestar()`, las personas
  (`_Personas`), las anuladas aparte, las fechas volteadas y el Excel con todas las
  entidades y los filtros.
- **`app/api/routers/dashboard_ejecutivo.py`:** queda `GET /dashboard-ejecutivo/vivo`
  (una sola foto, con modelos de respuesta) y `/plata-recuperada`. Se quitaron
  `/operacion` y `/detector-actividad`.
- **`app/api/routers/export_erp.py`** y `POST /glosas/bulk/auto-asignar`: contestan 409
  con el motivo.
- **`app/api/routers/glosas.py`:** `/bulk/reasignar-de-gestor` y
  `/dashboard-plata-recuperada` llaman a los servicios.
- **`app/api/routers/alertas.py`** y `app/services/motor_vencimientos.py`:
  `/alertas/vencimientos?solo_cifras=1` y `valor_por_urgencia`.
- **`app/repositories/glosa_repository.py`:** `analytics`, `metrics`,
  `tendencias_mensuales` y `analitica_predictiva` llaman a `tablero`.
  `app/models/schemas.py`: `valor_aceptado_mes` y `efectividad_pct`.
- **`app/models/db.py`** y `app/main.py`: índice `ix_historial_fecha_recepcion`.
- **`static/index.html`:** el Mando y el Tablero rehechos (HTML, estilos y funciones);
  sin `autoBalancearCarga`, `exportarERP`, `loadOperacion` ni `loadMandoDetector`.
- **`static/v2/v2-pantallas.js`** y `static/v2/v2.css`: Gestión (filtro de gestor,
  impresión, tarjetas por rol, textos).
- **Pruebas nuevas:** `tests/test_api/test_mando_ejecutivo.py`,
  `test_tablero_cuenta_como_gestion.py`, `test_informe_ejecutivo_del_mes.py`,
  `test_informes_botones_apagados.py` y
  `tests/test_frontend/test_mando_y_tablero_de_informes.py`. Se ampliaron
  `test_informe_de_gestion.py` y `test_informes_como_la_maqueta.py`, y se adaptaron
  ocho que probaban las cuentas viejas.
- **Documentos:** la guía (capítulos 3.12 y 4.15, con las capturas `23-informes.png` y
  `26-mando.png` vueltas a tomar con datos ficticios), la exposición integral (cuatro
  renglones) y el registro de decisiones (PN-31, P-190, P-192 y P-193).
- La guía en Word no se rehízo: los cambios están en el `.md`.
