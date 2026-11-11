### Prueba y error de «7 · Informes»: Gestión, Mando ejecutivo y Tablero (11-11)

**Lo que pidió Yesid el 11-11-2026:** «dale, arregle los diez y siga con Informes». Los
diez de Consultar fueron en el PR #1134, que Yesid fusionó ese mismo día (nota
`2026-11-11_1234_arreglos-de-consultar.md`). Esto es lo segundo: el grupo «7 ·
Informes» del menú, que tiene tres pantallas. **Es solo la evaluación: no se cambió
nada del motor.**

**Cómo se probó, y su límite.**
- En la copia de prueba, como gestor, coordinación, administración y usuario de solo
  consulta. Por las rutas del motor (más de cien llamadas) y en el navegador.
- Con datos **ficticios**: las 7.910 glosas inventadas de la copia. Para que los
  informes tuvieran qué contar se les pusieron desenlaces también inventados:
  - repartidas en once meses, con ocho gestores ficticios;
  - 2.149 levantadas con su valor recuperado, 602 aceptadas, 535 ratificadas, 600
    respondidas sin decisión y 120 anuladas;
  - el estado de las que no se han contestado y la fecha de vencimiento guardada se
    dejaron como las deja el motor al importar. Solo en un grupo aparte de 548 glosas
    se pusieron los tres estados y la fecha que mira el Mando, para ver llenas sus
    tarjetas.
- **Cada cifra de las pantallas se comparó con una cuenta hecha aparte**, directo sobre
  la tabla de la misma base.
- **Los casos difíciles:** una factura en cero, una glosa sin fecha de llegada, una
  contestada antes de llegar, una con más recuperado que glosado, una sin código, una
  cargada el último día del mes a las 8 de la noche, una duplicada oculta con mucha
  plata, una entidad con el nombre escrito con signos `< >`, las fechas al revés, el
  mes escrito en letras y números absurdos.
- **Con volumen:** una copia con 100.000 glosas.
- **El botón que cambia datos** («Auto-balancear») se pulsó en una copia aparte.
- **Sin IA.** La copia no tiene claves: no se gastó nada.
- **Lo que no se pudo probar aquí:**
  - con las glosas de verdad. Varios puntos de abajo dependen de cómo están guardadas
    en el PC (en qué estado y con qué fechas). Al final van dos comandos, que solo
    leen, para verlo;
  - por el túnel.
- **Dos cosas de la prueba, para que consten:**
  - la primera copia quedó mal armada (le faltaba lo que la base tenía todavía en su
    archivo de diario). Se rehízo y se repitió todo; las cifras de las glosas dieron
    iguales;
  - al gestor de prueba el informe le mostraba casi todo «como suyo». Era por cómo se
    llaman las cuentas inventadas, no por el motor: con otro gestor ficticio dio
    exactamente las suyas (903 glosas, igual a la cuenta aparte).
- Al terminar, la base de la copia quedó como estaba: todo se hizo en copias aparte.

**Qué hace cada una.**
- **Gestión** (la ven todos). Es de la página nueva, del 29-10. Lo glosado, lo
  contestado, lo aceptado y lo recuperado de un período, con filtros (período, entidad,
  gestor, causal y estado). Lo reparte por entidad, por causal, por semana o mes y,
  para coordinación, por gestor. Se baja en Excel. Debajo trae seis informes más para
  bajar y el «Informe ejecutivo del mes».
- **Mando ejecutivo** (coordinación y administración). Es de la página de siempre. Las
  cifras del mes, avisos, en qué estado están las glosas abiertas, la carga de cada
  gestor, quién recuperó más, qué entidades ratifican más, cuánto cuesta la IA por
  gestor y un «detector» de gestores inactivos y de glosas quietas. Se refresca solo
  cada 30 segundos. Tiene un botón que reparte glosas: «Auto-balancear».
- **Tablero** (coordinación, administración y consulta). También de la página de
  siempre. Siete bloques, uno debajo del otro: las glosas contra el reloj, seis cifras
  del mes, cuatro gráficas, la plata recuperada, el uso de la IA, la efectividad por
  entidad y código y una «analítica predictiva». Tiene dos botones: «Informe ejecutivo»
  y «Export ERP».

**Nota (la pone Claude): 4 de 10. Gestión se queda como está. El Mando y el Tablero, como
están hoy, dicen cifras que no son.**

| Pantalla | Nota | Por qué |
|---|---|---|
| Gestión | 8 | Sus cifras dieron iguales, al peso, a la cuenta hecha aparte. Dice de dónde sale cada una, respeta quién ve qué y aguanta los casos difíciles. Le falta lo del punto 9. |
| Mando ejecutivo | 3 | Se ve bien, pero casi todo lo que dice está mal contado o vacío, y su botón reparte glosas que ya tienen gestor. |
| Tablero | 3 | «Valor recuperado» y «Tasa de éxito» dicen 100 % sin que la plata se haya recuperado, y «Export ERP» arma asientos contables con esa misma cuenta. |

- **Todo contesta rápido.** Con 7.910 glosas, ninguna consulta pasa de 0,35 s. Gestión
  no dio un solo error de la página.
- **Con 100.000 glosas no se cae.** Lo más lento: Gestión de todo el año, 2,8 s; la
  plata recuperada del Tablero, 3,5 s; «Glosas contra el reloj», 4,8 s.

**El mismo mes, en las tres pantallas.** Noviembre, con los mismos datos ficticios:

| Dónde | Glosas | Glosado | Recuperado | El porcentaje que muestra |
|---|---|---|---|---|
| Cuenta hecha aparte | 786 | $ 1.606.715.238 | $ 950.000.000 | — |
| Gestión, «Este mes» | 786 | $ 1.606.715.238 | $ 950.000.000 | «Efectividad 100 %» |
| Mando ejecutivo | 1.032 | $ 2.256.489.135 | $ 950.000.000 | «Tasa recuperación 42.1%» |
| Tablero, las cifras de arriba | 1.007 | $ 2.168.401.034 | $ 2.168.401.034 | «Tasa de éxito 100%» |
| Tablero, «Plata recuperada» | 1.031 | $ 1.923.489.135 | $ 950.000.000 | — |
| Informe ejecutivo | 1.032 | $ 2.256.489.135 | $ 2.256.489.135 | «Tasa de éxito 100.0%» |

- Cinco lugares y cuatro «glosados» distintos. Lo recuperado de verdad son $ 950
  millones: una sola glosa levantada.
- **Tres porcentajes con tres cuentas.** Gestión divide lo recuperado entre lo ya
  decidido (recuperado más aceptado), y lo explica en la pantalla. El Mando, entre todo
  lo glosado. El Tablero y el informe ejecutivo dividen «lo no aceptado» entre lo
  glosado.
- Lo mismo pasa con las pendientes: el Mando dice 560, el Tablero 3.211 y Gestión
  («Sin contestar») 3.903. La cuenta aparte da 3.903.
- Y con las vencidas: la tarjeta del Mando dice 188; la tabla «Carga por auditor» del
  mismo Mando suma 4.913; «Glosas contra el reloj», que es la cuenta de Vencimientos,
  dice 3.590.

**Lo que no cuadra, y el arreglo que propone Claude.**

1. **«Export ERP», del Tablero, arma asientos contables con plata que no se ha
   recuperado.**
   - Baja un archivo de asientos con dos renglones por glosa: uno a la cuenta 138505
     (el motor la llama «cartera EPS») y otro a la 419500 («recuperación»).
   - Pone como recuperado **todo lo glosado que no se ha aceptado**: también lo
     pendiente, lo que no se ha contestado, lo ratificado, lo anulado y lo duplicado.
   - **En la prueba,** del 1 al 11 de noviembre: 1.954 renglones y $ 2.158.237.151
     llevados a «recuperación», cuando lo recuperado son $ 950.000.000. Entraron 825
     glosas pendientes ($ 483.732.451) y la duplicada oculta ($ 333.000.000).
   - Deja por fuera lo cargado el último día que se le pide (55 glosas en la prueba).
   - Con las fechas al revés baja un archivo vacío y dice «CSV listo».
   - Lo puede bajar cualquier rol, también el gestor y el de solo consulta, con las
     facturas de todas las entidades.
   - **Lo que no sé:** de dónde salieron esas dos cuentas y el centro de costo
     «CARTERA-GLOSAS». No hay registro de que Contabilidad las haya dado. El botón dice
     «CSV contable SIIGO/Hélisa»; en todo lo que hay en este proyecto, el sistema del
     hospital es Dinámica Gerencial.
   - *Arreglo (decide Yesid, P-190):* apagar el botón y la ruta. Si Contabilidad lo
     quiere, que diga para qué sistema, con qué cuentas y con qué regla, y se hace bien.

2. **«Auto-balancear», del Mando, reparte glosas que ya tienen gestor.**
   - La tarjeta de al lado dice «369 glosa(s) sin asignar — use «Auto-balancear»
     arriba». El botón pregunta dos veces y contesta «Encontradas 100 glosas sin
     asignar».
   - **En la prueba, en una copia aparte:** movió 100 glosas. **94 ya tenían gestor** y
     las 100 tenían el nombre del gestor que venía del Excel. Quedaron repartidas entre
     67 personas: 88 a gestores, **10 a cuentas de administración y 2 a coordinación**.
     A todas les cambió el nombre del gestor por un correo. De las 369 sin asignar solo
     tocó 6.
   - **Por qué pasa.** Toma las primeras 100 glosas en estado «RADICADA» y mira si
     tienen gestor en un dato que esa lista no trae: para el botón, ninguna tiene. Y
     reparte entre todas las cuentas activas, no solo entre gestores.
   - Cada cambio queda anotado en el registro de actividad, con el gestor de antes. Si
     alguna vez se usó en el PC, se puede saber y deshacer (comando al final).
   - *Arreglo (decide Yesid, P-190):* apagarlo ya. Si lo quiere, se rehace: que tome
     solo las que de verdad no tienen gestor, de cualquier estado abierto; que reparta
     solo entre gestores; que no cambie el nombre; y que muestre la lista antes de
     mover.

3. **El Tablero y el informe ejecutivo llaman «recuperado» a todo lo que no se ha
   aceptado.**
   - Su cuenta es glosado menos aceptado. Una glosa que llegó ayer y nadie ha
     contestado cuenta como recuperada.
   - **En la prueba:**
     - el Tablero pone $ 2.168.401.034 en «Valor recuperado · en favor de la IPS» y
       100 % en «Tasa de éxito · glosas defendidas»;
     - el informe ejecutivo pone $ 2.256.489.135 en «Valor recuperado · defendido con
       éxito», 100 % en «Tasa de éxito» y recomienda: «Tasa global excelente (100.0%).
       Documentar mejores prácticas del mes»;
     - lo recuperado eran $ 950 millones.
   - En el código, ese informe está descrito como «para Gerencia y Junta Directiva».
   - En el mismo Tablero, más abajo, «Plata recuperada» sí usa lo que la entidad
     levantó. Por eso en una sola pantalla lo recuperado del mes ($ 2.168 millones)
     sale mayor que lo recuperado de toda la historia ($ 2.005 millones).
   - La gráfica de tendencia y la «analítica predictiva» usan la misma cuenta. De ahí
     salen avisos como «Tipo OTROS: excelente tasa (99.3%). Mantener flujo actual».
   - Gestión lo avisa con letra pequeña: «El informe ejecutivo cuenta lo recuperado
     como glosado menos aceptado; por eso sus cifras no son las mismas de arriba».
   - *Arreglo (decide Yesid, P-190):* una sola cuenta en todas partes, la de Gestión:
     recuperado es lo que la entidad levantó. El informe ejecutivo se rehace sobre las
     cifras de Gestión y dice cuántas glosas siguen sin decisión.

4. **El Mando cuenta pendientes, críticas y vencidas con estados y fechas que el motor
   casi no usa.**
   - «Pendientes», «Crit. 48h» y «Vencidas» miran solo tres estados (RADICADA,
     EN_REVISION y BORRADOR). Una glosa recién importada queda en PENDIENTE: no entra.
   - Las vencidas y las críticas las saca de una fecha de vencimiento guardada. En la
     copia, tal como la dejó la importación del motor, esa fecha está vacía en 7.708 de
     7.910 glosas.
   - «Crítica» es aquí la que vence en 48 horas seguidas. Yesid dijo el 04-11: «Todo a
     3 días para tener un mejor margen de maniobra» (PN-24: crítica es la que está a 3
     días hábiles o menos, en todas las pantallas).
   - La tabla «Carga por auditor» usa otra cuenta más, la de los días guardados al
     importar: da casi todo por vencido (598 de 611 a un gestor), también lo que se
     contestó a tiempo.
   - **Lo que no sé:** cuántas glosas del PC están en cada estado y cuántas tienen esa
     fecha. Lo dice el comando del final.
   - *Arreglo (sin preguntar: PN-22, PN-23 y PN-24 ya piden una sola regla):* que el
     Mando tome las vencidas y las críticas de la cuenta de Vencimientos, y las
     pendientes de «Sin contestar» de Gestión.

5. **El «detector» del Mando se cae o dice «todo bien» sin serlo.**
   - **Se cae** cuando un gestor que tiene glosas en esos tres estados ha usado alguna
     vez el motor. Las cuatro tarjetas de abajo se quedan con una raya «—» y la pantalla
     no avisa nada. El motor lo anota como error cada vez.
   - **Lo que no sé:** si en el PC se está cayendo. Es muy probable, porque allá los
     gestores usan el motor a diario, pero no lo he visto. Lo dice el segundo comando
     del final.
   - **Cuando no se cae,** «Glosas estancadas» y «Alto valor en riesgo» dicen siempre
     «✅ Sin estancadas» y «✅ Sin alto valor en riesgo». En la prueba la cuenta aparte
     daba 462 y 111.
   - **Por qué pasa.** Compara dos fechas escritas de manera distinta (una con zona
     horaria y otra sin ella). Es lo que entrega el tipo de base de datos del PC. En un
     lado eso tumba la consulta; en el otro, el error se traga y la lista sale vacía.
   - Además, dos tarjetas tienen el mismo nombre por dentro. «Carga concentrada» nunca
     se llena, y lo suyo cae encima de «Carga por auditor» y le borra el aviso de las
     sin asignar.
   - *Arreglo:* corregir las fechas, que es la causa; darle a cada tarjeta su nombre;
     que la pantalla diga «no se pudo cargar» cuando no carga; y una prueba con el
     mismo tipo de base del PC.

6. **Cada pantalla arma «el mes» a su manera.**
   - Gestión cuenta por la fecha de llegada de la glosa. Las otras, por el día en que
     se cargó al motor.
   - El Mando y el informe ejecutivo cortan el mes a las 7 de la noche del último día.
     La glosa cargada el 31 de octubre a las 8 p. m. les cuenta para noviembre.
   - El Mando, el Tablero y el informe ejecutivo suman las duplicadas ocultas. La de la
     prueba, de $ 333.000.000, sale además en «Dónde se atasca el trabajo» como
     trabajo abierto.
   - Todas suman las anuladas a lo glosado, también Gestión: en la prueba son 120
     glosas y $ 51.869.485.
   - *Arreglo:* el mismo período (el mes de Colombia) y las mismas glosas en las tres:
     sin duplicadas ocultas. *(Decide Yesid, P-190: si las anuladas cuentan como
     glosado o van aparte, con su número.)*

7. **Un nombre de entidad escrito con signos `< >` se ejecuta como código.**
   - Pasa en dos tablas del Tablero («Win-rate por EPS + código» y «Top EPS por valor
     recuperado») y en el informe ejecutivo.
   - **En la prueba,** con una entidad llamada con una etiqueta de imagen, el navegador
     corrió la orden que traía. En el informe ejecutivo corre con la sesión de quien lo
     abrió.
   - **Lo que no probé:** si un nombre así logra entrar por la importación de un Excel
     o por «Analizar glosa». En la prueba se puso directo en la base. Para que pase,
     alguien tendría que escribirlo así a propósito.
   - Gestión y las otras tablas sí lo escriben como texto.
   - *Arreglo:* escribirlo como texto en los tres lugares, con una prueba.

8. **Las cifras grandes del Tablero salen cortadas.**
   - Con la pantalla a 1.440 puntos de ancho, «$ 2.168.401.034» se ve «$ 2.168.401»:
     se lee mil veces menos. A 1.920 se le corta el último número. A 1.366 no pasa.
   - *Arreglo:* que la tarjeta crezca o que la cifra se achique hasta caber, como en
     Gestión.

9. **Gestión: lo que le falta.**
   - **El Excel no trae todas las entidades.** La pantalla dice «Se ven las 8 con más
     glosado de 27. El Excel las trae todas». El Excel trae las mismas 8.
   - **El filtro «Gestor» solo ofrece los gestores que tienen correo.** Los que solo
     están por el nombre que vino del Excel no se pueden escoger: 12 de los 20
     renglones de la prueba.
   - **Una misma persona sale dos veces en «Por gestor»:** una por su correo y otra por
     su nombre. En la prueba, «Gestor de prueba» con 881 glosas y otra vez con 50.
   - Con las fechas al revés las voltea y cuenta bien, pero las casillas se quedan como
     se escribieron.
   - Al pie dice «Fuente: GET /informes/gestion», y en el Excel las fechas van como
     «2026-01-01».
   - **Al imprimir no salen los filtros.** El papel trae el período, pero no dice de
     qué entidad, gestor, causal o estado es. Y salen impresas las tarjetas de «Otros
     informes para bajar», con sus botones.
   - **«Otros informes para bajar»** (las seis tarjetas):
     - al de solo consulta, «Informe de la pre-auditoría» y «Lo radicado en Y:» le
       contestan «Se requiere rol AUDITOR o superior». Las otras cuatro sí le bajan;
     - «Excel radicable de las glosas» y «Formato DGH» le bajan a cualquier rol las
       glosas de todo el hospital, también al gestor;
     - **«Formato DGH (26 columnas)» trae 25.** El motor mismo dice «26» y enumera 25.
       **Lo que no sé:** si sobra el «26» o falta una columna. Se sabe comparándolo
       con un archivo de DGH;
     - sin informe armado, «Lo radicado en Y:» contesta «Use «Generar informe»», un
       botón que no está en esta pantalla.
   - *Arreglo:* el Excel con todas las entidades; el filtro con todos los gestores; un
     solo renglón por persona; las fechas volteadas a la vista; el pie y las fechas en
     claro; los filtros en lo impreso, sin las tarjetas de abajo; y a cada rol solo las
     tarjetas que puede bajar.

10. **Quién ve qué no es igual en las tres.**
    - En Gestión el gestor ve solo lo suyo. Pero el botón «Abrir el informe ejecutivo»,
      de la misma pantalla, le da el de todo el hospital. Al de solo consulta también.
    - El Tablero no está en el menú del gestor, pero sus consultas y el «Export ERP»
      le contestan con todo.
    - Al de solo consulta el Tablero le saca un aviso rojo al entrar: «No tiene permiso
      para esto… (/alertas/vencimientos)». Y le deja los botones «Informe ejecutivo» y
      «Export ERP».
    - Si el gestor escribe a mano la dirección del Mando o del Tablero, la página se lo
      dice bien: «Esta pantalla no está en su menú».
    - *Arreglo:* que el Tablero no le pida al de consulta lo que no puede ver.
      *(Decide Yesid, P-190: quién puede sacar el informe ejecutivo.)*

11. **El Mando y el Tablero hablan en técnico, de «vos» y dan consejos que nadie
    escribió.**
    - **En técnico:** «Single-pane-of-glass», «auto-refresh», «Endpoint:
      /dashboard-ejecutivo/vivo · Solo COORDINADOR / SUPER_ADMIN», «80 CALLS · 2119.1K
      TOKENS», «~28227ms», «CACHE HIT», «LATENCIA P50», «tabla ai_calls», «Win-rate»,
      «N total». Los estados salen como están guardados: «REQUIERE_SOPORTES»,
      «DUPLICADA_OCULTA».
    - **Los costos de la IA van en dólares** y no lo dicen. «Métricas de IA» nombra al
      proveedor.
    - **De «vos» y de «tú»:** «Priorizá estas glosas», «Considerá distribuir la carga»,
      «Revisa y escalalas ya», «Amplía el rango o importa más glosas», «Escribí el
      NÚMERO o el email exacto».
    - **Consejos fijos:** «Priorizar gestor senior», «Considera pasar a tono FIRME y
      reforzar jurisprudencia», «por debajo del objetivo 60%». Ese 60 % no lo fijó
      nadie. (Los dos últimos están en el motor y salen cuando se da el caso; en la
      prueba no salieron.)
    - **Preguntan con ventanitas del navegador:** «Mes (1-12):», «Fecha desde
      (YYYY-MM-DD):». Con el mes en letras contesta «No se pudo generar», sin decir por
      qué.
    - **Los números:** «42.1%» con punto, «3211» y «3590» sin punto de miles, «1,032» y
      «$950,000,000» con comas.
    - **«Analítica predictiva» no predice nada:** son cuentas de lo que ya pasó.
    - *Arreglo:* todo en claro y de usted, con el formato único de plata y fechas, y
      sin los consejos fijos. *(Decide Yesid, P-190: si el uso de la IA se queda aquí o
      pasa a Diagnóstico, que es de administración.)*

12. **Menores.**
    - **La familia de la glosa tiene cuatro nombres.** Las «CL» son «Calidad /
      pertinencia» en Gestión, «CLÍNICO» en una tabla del Tablero, «PERTINENCIA» en el
      informe ejecutivo y **«OTROS» en la gráfica «Tipo de glosa»**, donde por eso la
      barra más larga es «OTROS». Esas cuentas nombran además tres familias (PE, IN y
      ME) que no están entre las siete de Gestión (TA, SO, AU, FA, CO, CL y SA).
    - **«Top gestores del mes»** pone «% éxito» sobre todas las glosas del mes, también
      las que nadie ha contestado: «107 glosas · 0.9% éxito».
    - **«EPS con más ratificación»** solo cuenta decisiones sobre glosas cargadas este
      mes. Casi siempre dirá «Sin decisiones de EPS este mes».
    - **«Dónde se atasca el trabajo»** muestra como atascadas las respondidas y las
      ratificadas.
    - **La gráfica «Distribución por estado»** tiene once estados y cinco colores:
      levantada y aceptada salen del mismo verde.
    - **El informe ejecutivo:** cuenta las conciliaciones en una tabla vieja y no en la
      agenda ni en las mesas de hoy (dice 0 con dos mesas en la agenda de prueba); trae
      la hora en hora universal, el correo de quien lo sacó y un «Página» sin número.
    - **En oscuro,** el bloque «Plata recuperada» del Tablero no se puede leer: letra
      clara sobre fondo blanco.
    - **«Imprimir», del Mando,** saca solo lo que cabe en la primera pantalla: lo de
      abajo sale cortado. Al pie dice «Generado el —», sin la fecha.
    - **Para coordinación, cada pantalla de siempre** que abre (Historial, Analizar…)
      le pide al motor ocho consultas del Mando que no tienen que ver.
    - **«Glosas contra el reloj»** baja la lista completa de glosas (1,4 megas con
      7.910) para pintar cuatro números.
    - *Arreglo:* un solo nombre por familia, el del catálogo; lo demás, uno por uno.

**¿Se quedan o se van?** *(Lo propone Claude; decide Yesid, P-190.)*
- **Gestión se queda.** Es el informe que cuenta bien.
- **El Mando se queda, corregido** (puntos 4, 5, 6 y 11), con «Auto-balancear» apagado.
  Lo que tiene de propio —dónde está cada cosa, la carga de cada gestor, las
  vacaciones— no está en otra pantalla.
- **El Tablero:** casi todo lo que tiene bueno ya está en Gestión, en Inicio y en
  Vencimientos. Lo propio son la efectividad por entidad y código y la plata por mes.
  Dos salidas:
  - dejarlo, con las cifras corregidas y sin «Export ERP» ni «analítica predictiva»;
  - o sacarlo del menú y pasar esas dos tablas a Gestión.
- Ninguna de las dos borra nada sin que Yesid lo diga (PN-04).

**Para ver en el PC (los dos solo leen).** En PowerShell, con la sesión normal, sin ser
administrador. No cambian nada del motor ni de la base.

- **Cómo están guardadas las glosas y si esos botones se han usado.** Muestra solo
  cuentas: ni pacientes, ni facturas, ni nombres. Tarda unos segundos. Se probó aquí
  contra la copia.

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
q("1. glosas por estado:", "select estado, count(*) from historial group by 1 order by 2 desc")
q("2. total | con fecha de vencimiento guardada | con correo de gestor | con nombre de gestor:", "select count(*), sum(fecha_vencimiento is not null), sum(auditor_email is not null and auditor_email<>''), sum(gestor_nombre is not null and trim(gestor_nombre)<>'') from historial")
q("3. con valor recuperado | con valor aceptado | con decision de la entidad | con fecha de radicado:", "select sum(valor_recuperado>0), sum(valor_aceptado>0), sum(decision_eps is not null), sum(radicado_en is not null) from historial")
q("4. este mes: glosas | objetado | recuperado anotado | aceptado:", "select count(*), round(sum(valor_objetado)), round(sum(valor_recuperado)), round(sum(valor_aceptado)) from historial where creado_en >= date('now','start of month')")
q("5. veces que se uso cada boton (y la ultima):", "select accion, count(*), max(timestamp) from audit_log where accion in ('AUTO_ASIGNAR','EXPORT_ERP','INFORME_EJECUTIVO','INFORME_GESTION_EXCEL') group by 1")
q("6. personas activas por rol:", "select rol, count(*) from usuarios where activo=1 group by 1")
'@ | .\venv\Scripts\python.exe -
```

- **Si el detector del Mando se está cayendo.** Cuenta las veces que el motor anotó ese
  error y muestra la última. Si el archivo es grande puede tardar un minuto.

```
cd C:\motor-glosas\repo
$e = @(Select-String -Path .\data\servidor.log -Pattern '\[500\] GET /dashboard-ejecutivo/detector-actividad')
"veces: " + $e.Count
if ($e.Count) { $u = $e[-1].Line; $u.Substring(0, [Math]::Min(220, $u.Length)) }
```

#### PENDIENTE

- **Los doce puntos.** No se tocó nada: es la evaluación. Yesid dice cuáles se arreglan.
- **P-190** (registro de decisiones): «Export ERP», «Auto-balancear», qué es
  «recuperado», el informe ejecutivo, las anuladas, el Tablero, dónde va el uso de la
  IA y si el «Formato DGH» lleva 25 o 26 columnas.
- **Probar en el PC con glosas de verdad** (mandamiento 12): los dos comandos de arriba.
  Con su salida se sabe cuánto de los puntos 2, 4 y 5 está pasando allá.
- **Los diez de Consultar** (PR #1134) ya están fusionados. Faltan las tres pruebas en
  el PC que dice su nota: subir un ZIP de soportes y ver dónde queda, buscar una
  factura real en «Soportes» y abrir la malla.
  - Ese mismo día entraron a `motor-glosas` otros dos PR (#1132 y #1133). Después de
    la fusión se corrió la batería local sobre las tres cosas juntas: **VERDE**, 26.966
    pruebas pasaron, 55 se saltaron y ninguna falló.

#### LO QUE SIGUE

- Con el visto bueno de Yesid, los arreglos de Informes. Orden propuesto: primero lo
  que puede hacer daño (1 y 2), después lo que dice cifras que no son (3, 4, 5 y 6), y
  al final lo demás.
- Con «7 · Informes» se acaban las siete etapas numeradas del menú. Quedan sin probar
  los dos grupos de abajo, si Yesid los quiere también: «Administración»
  (Configuración, Auditoría, Papelera, Expediente, Sugerencias y Diagnóstico) y «En
  prueba» (Pre-auditoría antes de facturar y Salud Total).

#### CHANGELOG

- Sin cambios de código. Solo esta nota y la pregunta P-190 en
  `docs/DECISIONES_DEL_AUDITOR.md`.
- La prueba se hizo con archivos sueltos fuera del repositorio (la copia de la base, los
  desenlaces inventados, las llamadas a las rutas y el paso por el navegador). No se
  guardaron.
