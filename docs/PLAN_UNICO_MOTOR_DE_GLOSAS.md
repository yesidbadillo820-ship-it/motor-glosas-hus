# El plan único de trabajo del Motor de Glosas (01-12-2026)

**Qué es.** El plan que Yesid le dio a Claude el 01-12-2026, copiado tal como lo
escribió. Manda el orden de trabajo del motor desde ese día: un frente por rama,
uno a la vez. Va aquí porque Claude no guarda memoria de un chat a otro (protocolo
de bitácora de `CLAUDE.md`). El tablero con el estado de cada frente está
en `PROYECTO.md`. Las reglas y las decisiones que salen del plan están en
`docs/DECISIONES_DEL_AUDITOR.md`, sección 5.18. Las cinco preguntas que solo decide
Yesid y los siete indicadores los contestó el mismo día (PU-07 a PU-16); su respuesta
va al final de este archivo.

**Lo que no es.** No reemplaza a `CLAUDE.md` ni al registro de decisiones: si algo
de aquí choca con ellos, se avisa en una línea y manda lo que Yesid diga.

---

Claude, arrancamos con el plan único de trabajo del motor de glosas. Léelo completo
antes de tocar nada y no lo mezcles con lo que ya traes en la mano: lo de hoy (P-276,
el Formato DGH, las 4 reglas de «Cómo va cada entidad», P-273, el GI de la PPL y las
4 glosas sin Oid) sigue su curso aparte, tal como lo dejaste. Lo único que cierras de
eso antes de empezar es lo que ya está en vuelo: la nota en el PR #1361 y la batería
sobre la versión exacta del PR. Nada más.

## 1. DÓNDE ESTAMOS (cierre del 01-12-2026)

Ya fusionado y en mi PC: #1332, #1339, #1345, #1349, #1350, #1355, #1356, #1358, #1359
(«¿Olvidó su clave?»), #1360 (la 3, marcar radicadas con un GI).
En vuelo: #1361, el arreglo del Formato DGH (cada concepto con su código y lo
aceptado; aviso de filas sin Oid). Batería local VERDE: 35.148 pasan, 59 saltadas, 0
fallas, 347 del juego dorado.
GitHub no corre las pruebas por el pago de la cuenta: la batería local es la única que
cuenta. No esperes checks de GitHub para fusionar y no los uses como excusa.

## 2. LAS REGLAS QUE NO SE ROMPEN

- Se trabaja en D:\motor-glosas\opencode. NUNCA en C:\motor-glosas\repo.
- Una rama por frente: opencode/<tema>, sacada de origin/motor-glosas. Nunca push
  --force. Nada directo a motor-glosas.
- Un PR por frente, en borrador y grande: que se vea en pantalla al fusionar (G-42).
- Cierre de rama: tools\VERIFICAR.cmd en VERDE (unos 20 minutos de consola). Para el
  día a día, tools\PRUEBA_RAPIDA.cmd. Si el gate sale ROJO y no se pudo arreglar: se
  sube la rama, el mensaje dice «EN ROJO — no fusionar» y la bitácora explica qué
  falla.
- Bitácora con python tools/juntar_bitacora.py --nueva "<tema>". Nunca a mano en
  BITACORA.md ni CHANGELOG.md.
- Lo que yo decida va a docs/DECISIONES_DEL_AUDITOR.md con mi frase textual y la
  fecha. Lo que propongas tú va marcado «lo propuso Claude».
- Nada de datos de paciente, claves ni rutas Y:/Z: en el repositorio. La línea base
  es solo agregados (COUNT, SUM, AVG).
- No crees un módulo nuevo si ya hay un servicio que hace eso. La auditoría encontró
  cinco servicios de pagador: la ficha los usa, no crea el sexto.
- No prometas porcentajes antes de comparar contra la línea base.
- Los bots de portal no los corres tú y el despliegue lo hago yo con
  autodeploy_motor_local.cmd YA.

## 3. LAS CINCO COSAS QUE SOLO DECIDO YO

Pregúntamelas juntas, en un solo mensaje, y mientras esperas trabaja en F0, F3 y F5,
que no dependen de ninguna:
a) La meta del indicador 1 (respondidas en plazo): se fija cuando exista la cifra de
   partida, ¿de acuerdo?
b) Los temas animados: ¿van en la semana 4, como propone el plan, o los adelantas a la
   semana 1?
c) El cifrado (F7): ¿en mi PC con respaldo y yo mirando, o esperamos acompañamiento
   de Sistemas?
d) El quality gate (F6): ¿lo enciendes una semana solo en el PC antes de decidir?
e) Los 480 pendientes de la bitácora: ¿este plan los ignora y cada frente cierra lo
   suyo, o hacemos una pasada de limpieza primero?
No decidas tú ninguna de las cinco por tu cuenta.

## 4. EL ORDEN DE TRABAJO (un frente por rama; no abras dos a la vez)

Tanda 0, hoy, antes de tocar código:
F0 · opencode/linea-base-glosas — tools/linea_base_glosas.py que lee la base del .env
en solo lectura y deja CSV, JSON y .sha256 en data/linea_base/. Parámetros --desde
2026-01-01 --hasta (hoy). Tres reglas: solo agregados sin nombres ni cédulas ni
facturas; abre la base en lectura; el JSON lleva fecha de corte, rango, total y hash.
Se comprueba contra SELECT COUNT(*) y contra CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 365;
si no cuadran, se resuelve ANTES de congelar. Se congela una vez y no se vuelve a
correr.
Tanda 1:
F1 · reloj-cinco-hitos — extender motor_vencimientos.py (hoy solo vigila la respuesta,
10/5/3) a los cinco plazos: radicar soportes 22 días hábiles (Res. 948/2026 art. 15,
causal DE56), formular 20, responder 15, decidir el pagador 10, pagar 5 (Ley 1438/2011
art. 57). Reutiliza festivos_colombia.py. Una línea de tiempo por factura y UN estado
tomando el hito más urgente. Bandera RELOJ_CINCO_HITOS. No cambies los umbrales de los
correos.
F3 · ficha-pagador — un endpoint de lectura y una tarjeta con qué exige esa entidad:
formato, soportes, canal, plazo y cláusula, con el archivo de donde salió cada dato.
Entidad sin perfil dice «sin ficha», no tarjeta vacía ni error.
F2 · evidencia-por-item — cada concepto del dictamen con su sello: verificado con
soporte, no verificado o refutado, guardado por ítem. Antes y después con las 10
glosas grabadas y el costo en ai_calls dicho con número.
F5 · limites-por-funcion — una tabla de configuración con cada acción automática
(adjuntar, dictar, radicar, responder, enviar, cambiar código) en «se hace sola»,
«pregunta antes» o «nunca». Un test falla si una acción nueva entra sin límite
declarado.
F4 · causa-raiz-glosas — informe mensual con las tres causas que más plata cuestan y
el área que debe corregirlas. La suma de las filas tiene que dar exacto el total del
CSV congelado.
F6 · gate-encendido — encender QUALITY_GATE_ENABLED con red: primero en el PC, una
semana, con el costo medido. Ningún dictamen puede quedar peor; si el refinamiento
falla, sale NO LISTO con el motivo.
F7 · datos-cifrados — CAMPOS_CIFRADOS sigue en () y el módulo no tiene un solo
importador: el sistema dice «cifrado: true» y el nombre del paciente viaja en claro.
Un campo a la vez, con respaldo probado antes de empezar, migración con --piloto y
--deshacer documentado. Si no hay respaldo probado, no empiezas.
F8 · mapa-de-uso — las 839 rutas ordenadas por uso real: cuántas veces se llamó en 30
días y cuáles nunca. Nada se borra en este frente: se marca «se queda» o «se apaga».
F9 · gate-rapido — medir primero, sin cambiar nada; después paralelizar y corregir la
cifra vieja en CLAUDE.md y en verificar.sh. Dos corridas, mismo commit, mismo VERDE,
menos tiempo.
F10 · aging-por-pagador — tramos 0-30, 31-60, 61-90 y +90 por pagador, con el valor y
el promedio de días hasta el pago. Cuando no hay fecha de pago se marca «sin fecha», no
se estima.
F11, F12 y F13 · los temas animados, en fila y sin saltos (van abajo, en el punto 6).
Ya están desbloqueados: el #1359 se fusionó.
F14 · medicion-de-cierre — la hoja de una página con el antes (el CSV de F0) y el
después, los siete indicadores y su diferencia. Si uno empeoró, se dice y se explica.

## 5. CÓMO SE CIERRA UN FRENTE (lista corta)

1) La pantalla se ve y hace lo que dice la ficha. 2) La prueba nueva falla con el
código de antes y pasa con el arreglo. 3) tools\VERIFICAR.cmd en VERDE. 4) Bitácora
con lo hecho, PENDIENTE, LO QUE SIGUE y CHANGELOG. 5) PR en borrador diciendo qué
probaste y qué no. 6) Ningún dato de paciente, clave ni cifra inventada en el commit.

## 6. LOS 16 TEMAS ANIMADOS (el pedido grande)

Hoy los 17 temas solo cambian 13 variables de color y 9 de la rampa de azules: cero
animaciones. Las únicas 4 que hay son de Navidad y Halloween y se van el 1 de enero. Lo
que hay que hacer NO es un sistema nuevo al lado: es extender el que existe.
Un catálogo (el de tools/temas_de_color.py, que se importa, no se copia), un generador
nuevo (tools/temas_animados.py) que escribe static/temas-animados.css y
static/temas-animados.js, y dos capas por tema: ambiente (el fondo vivo, fijo detrás
del contenido) y firma (el objeto del tema en la cabecera). Más la micro (el botón que
se hunde, la tarjeta que sube 1 px). Cero JavaScript por cuadro: todo CSS. Se enciende
con data-movimiento="quieto|suave|festivo" en <html> y el control queda en «Mi
cuenta», debajo del selector de temas, guardado en hus_movimiento.
Los 16, con lo que se mueve:
1 Azul noche — constelación que titila y una estrella fugaz cada 18 s.
2 Océano — una ola que rompe y burbujas que suben.
3 Turquesa — ondas concéntricas desde el logo.
4 Pino — bruma que cruza y tres hojas que caen.
5 Cielo — nubes lentas y un halo de sol.
6 Cobalto — líneas de circuito que se encienden en secuencia.
7 Índigo — tres bandas de aurora que se deforman.
8 Lavanda — pétalos que flotan y giran.
9 Uva — burbujeo y brillo líquido.
10 Orquídea — una flor que respira.
11 Rosa — pétalos y destellos, con el acento latiendo.
12 Café de Santander — vapor de taza y granos que ruedan.
13 Arena — dunas que se desplazan y arena que sopla.
14 Grafito — una rejilla que se dibuja y un trazo que la recorre.
15 Pizarra — tiza que aparece y polvo.
16 Acero — un barrido de luz diagonal cada 12 s.
Y Alto contraste: quieto a propósito, y lo dice en su tarjeta. Va en el selector, no
se anima.
Las siete reglas que ningún tema rompe: el papel no se disfraza (dentro de #p-analizar
.result-area y #f-factura-conceptos no entra nada del tema); la letra se lee (texto ≥
4,5 a 1 y títulos ≥ 7 a 1, y la animación no puede bajar ese contraste); el color que
avisa no cambia (verde, ámbar, rojo, gris iguales en los 17 y nunca de acento); menos
movimiento lo apaga (prefers-reduced-motion: reduce deja todo quieto y la pantalla
completa); al imprimir no sale nada (@media print esconde las capas); sin internet y
sin peso (solo CSS y SVG en línea, ninguna descarga); nada recibe clics ni lo lee el
lector de pantalla (pointer-events: none, aria-hidden="true"). Y una de método: ningún
tema edita static/index.html a mano; se engancha por JavaScript, como temas-color.js.
Presupuesto: ≤ 24 elementos animados por pantalla, 0 JS por cuadro, ≤ 3 tipos de
animación por tema, ciclo ≥ 4 s, ≤ 3 destellos por segundo, ≤ 30 KB entre los dos
archivos, nada de parallax al hacer scroll. Solo se anima transform, opacity y, como
mucho, background-position.
Cada tema deja su ficha llena en la bitácora: se reconoce por / ambiente / firma /
micro / qué NO se mueve / contraste medido / cómo se ve en quieto / costo / pruebas.
Casilla vacía = tema sin terminar. Si en una captura de la cabecera no se reconoce el
tema, no está hecho.
Cinco pruebas: tests/test_frontend/test_temas_animados.py (17 temas con firma; cada
@keyframes solo usa transform, opacity, filter o background-position; el CSS y el JS
generados son idénticos a lo commiteado; el JS compila), test_el_papel_no_se_mueve.py,
la de menos movimiento (extiende la de Navidad), la de impresión, y capturas de
Bandeja, Analizar y la Entrada con el tema puesto.
Reparto: F11 · opencode/temas-animados-1 = el motor, el control Quieto/Suave/Festivo y
los 4 primeros (Azul noche, Océano, Índigo, Grafito). F12 · temas-animados-2 =
Turquesa, Pino, Cielo, Cobalto, Lavanda y Uva (y una captura con las diez cabeceras
seguidas: si dos se confunden, uno se rehace). F13 · temas-animados-3 = Orquídea,
Rosa, Café de Santander, Arena, Pizarra y Acero, más el botón «Pausar el movimiento»
en la cabecera, la pausa cuando la pestaña está escondida, y una página de prueba
static/temas-animados.html solo para el equipo.
Los disfraces de temporada siguen mandando: Navidad y Halloween se ponen encima del
tema animado, igual que hoy. Un tema animado no reemplaza el disfraz.

## 7. LO QUE NO HACES

No reestructurar static/index.html (41.437 líneas): cada frente agrega.
No cambiar reglas de negocio ni criterios legales sin decisión escrita.
No tocar los colores que avisan ni el papel.
No encender el gate ni el cifrado en producción de un día para otro.
No fusionar, no desplegar, no correr robots de portal.
No abrir frentes nuevos: 480 pendientes ya son demasiados.

## 8. CÓMO ME REPORTAS

Un mensaje por frente, corto y en mi idioma: qué se ve en pantalla, qué probaste y con
qué (VERDE o ROJO, con la cifra), el PR, y qué queda pendiente de mí o del PC. Sin
promesas de porcentaje y sin decir que algo está listo si no lo viste.

Empieza por el punto 1: deja la nota en el #1361 y ciérralo. Después hazme las cinco
preguntas del punto 3 en un solo mensaje y arranca F0 (la línea base) sin esperar mi
respuesta. Cuando F0 esté congelado, dime el rango, la fecha de corte y las siete
cifras, y seguimos con F3.

---

## Lo que contestó Yesid el mismo día (01-12-2026)

Copiado tal como lo escribió. Más tarde corrigió dos cosas de este mensaje (las consultas
son cinco y los tres cuadres eran otros) y mandó la Parte V literal: va en la sección
siguiente.

### 1) Los siete indicadores de la línea base

«No hay que buscarlos: están escritos en el plan, Parte V, sección 17»

| # | Indicador | Fórmula | De dónde sale | Meta |
|---|---|---|---|---|
| 1 | Respondidas en plazo | en_plazo / (en_plazo + tarde + vencidas_sin_dictamen) | Consulta C | se fija cuando exista la cifra de partida; lo que no puede crecer es vencidas_sin_dictamen |
| 2 | Glosas vencidas sin dictamen | conteo absoluto | Consulta C | cero al cierre de cada mes |
| 3 | Ítems con evidencia citada | verificados / ítems del dictamen | F2 | ≥ 90 %, el resto en «no verificado» |
| 4 | Tasa de ratificación | decision_eps ratificada / respondidas | Consulta B | bajar; se compara, no se promete |
| 5 | Valor recuperado | recuperado / objetado | Consulta A | subir; se compara |
| 6 | Peso de las devoluciones | devoluciones / total | Consulta D | bajar |
| 7 | Causas raíz identificadas | top 3 con área responsable | F4 | tres, con nombre y área |

Cómo se usan: los indicadores 1 a 6 salen de la base con las cinco consultas (A a D más
la de casos). El 7 no sale de la base: sale del informe, y si el informe no nombra las
tres causas con su área, el indicador no cuenta y se reporta como «sin cifra todavía».
En el ensayo de F0 deben verse los seis de la base con su número; el 7 va rotulado como
pendiente del informe, no en cero.

Los tres cuadres del ensayo siguen siendo los del plan: total por pagador igual al
informe de Gestión; suma de ítems igual al total de glosas; y el estado de cada glosa
cerrando con su fecha.

F0 se corre UNA vez, con --desde 2026-01-01, y se congelan CSV, JSON y .sha256 (el JSON
con fecha de corte, rango, total de registros y hash). No se vuelve a correr hasta la
fecha de comparación; si hay que medir antes, se guarda con otro nombre y se dice que
es medición intermedia.

### 2) Las cinco decisiones

a) Meta del indicador 1: se fija cuando exista la cifra de partida. No se inventa antes.
Aprobado.
b) Temas animados: van en la semana 4, en el orden del plan (F11, F12, F13). No se
adelantan a la semana 1: primero el reloj y la ficha, que es donde está el dinero.
c) Cifrado (F7): no se enciende ahora. CAMPOS_CIFRADOS se queda como está hasta que haya
acompañamiento de Sistemas y respaldo verificado, porque toca datos de pacientes en la
base viva. F7 en este plan cierra como frente preparado y documentado, no ejecutado; el
día que Sistemas acompañe, se abre su rama y se hace con Yesid mirando.
d) Quality gate (F6): se enciende primero una semana solo en el PC, con la bandera y su
reversa a mano, y se miran los números antes de dejarlo fijo. Si algo se pone rojo sin
motivo, se apaga y se anota.
e) Los 480 pendientes: este plan no los toca en bloque. Cada frente cierra lo suyo y
deja anotado lo que encontró. No hay pasada de limpieza antes de empezar: una limpieza
masiva sin pruebas que la cubran es justo lo que no queremos.

Si aparece una sexta pregunta que no esté en estas cinco, mándemela antes de decidirla
usted solo.

### 3) La falla de test_la_clave_inicial_no_sirve_para_todo.py

Es previa, no la causó F0. Va en la bitácora del PR como «falla previa, reproducida sola,
no relacionada», con el mensaje exacto («no such table: usuarios»). No la salten, no la
escondan y no la arreglen dentro de esta rama: si se arregla, va en su propio frente con
su propia prueba.

### 4) Después del PR de F0

Cuando el PR quede en borrador con la batería VERDE, no abra el siguiente frente hasta
que Yesid despliegue con autodeploy_motor_local.cmd YA y confirme que el motor arranca.
El orden sigue siendo el del plan: F1 (reloj de cinco hitos) y F3 (ficha del pagador)
primero, y para F3 use los cinco servicios de pagador que ya existen, sin crear un
sexto.

En el reporte de F0 quiero ver: los seis indicadores con su número, el séptimo rotulado,
los tres cuadres, la huella del .sha256 comprobada, las 21 pruebas y la ruta exacta del
CSV y del JSON.

---

## La Parte V del plan, literal, y lo que el plan no definía (01-12-2026)

Yesid la mandó el mismo día: «Le mando la Parte V del plan, literal, y las definiciones
que el plan no trae. No congele nada hasta terminar de leer el punto 5, porque hay dos
correcciones a mi mensaje de ayer.» Copiado tal cual.

### 1) La Parte V, literal: las cinco consultas (son cinco: A, B, C, D y E)

A. Causal × pagador — el corazón de la línea base.

```sql
SELECT COALESCE(NULLIF(TRIM(eps),''),'SIN ENTIDAD') AS pagador,
       COALESCE(NULLIF(UPPER(TRIM(codigo_glosa)),''),'SIN CODIGO') AS causal,
       COUNT(*) AS glosas,
       SUM(COALESCE(valor_objetado,0))  AS valor_objetado,
       SUM(COALESCE(valor_aceptado,0))  AS valor_aceptado,
       SUM(COALESCE(valor_recuperado,0)) AS valor_recuperado
FROM historial
WHERE date(COALESCE(fecha_recepcion, creado_en)) >= date('now','-12 months')
GROUP BY 1,2
ORDER BY valor_objetado DESC;
```

B. Estado y decisión del pagador — de aquí sale la tasa de ratificación.

```sql
SELECT COALESCE(eps,'SIN ENTIDAD') AS pagador,
       COALESCE(estado,'SIN ESTADO') AS estado,
       COALESCE(decision_eps,'SIN DECISION') AS decision,
       COUNT(*) AS glosas,
       SUM(COALESCE(valor_objetado,0)) AS valor_objetado
FROM historial
WHERE date(COALESCE(fecha_recepcion, creado_en)) >= date('now','-12 months')
GROUP BY 1,2,3;
```

C. Cumplimiento del plazo — el indicador que la tanda 1 debe mover.

```sql
SELECT COALESCE(eps,'SIN ENTIDAD') AS pagador,
  SUM(dictamen_generado_en IS NOT NULL AND fecha_vencimiento IS NOT NULL
      AND date(dictamen_generado_en) <= date(fecha_vencimiento))        AS en_plazo,
  SUM(dictamen_generado_en IS NOT NULL AND fecha_vencimiento IS NOT NULL
      AND date(dictamen_generado_en) >  date(fecha_vencimiento))        AS tarde,
  SUM(dictamen_generado_en IS NULL AND fecha_vencimiento IS NOT NULL
      AND date('now') > date(fecha_vencimiento))                        AS vencidas_sin_dictamen,
  COUNT(*) AS total
FROM historial
WHERE date(COALESCE(fecha_recepcion, creado_en)) >= date('now','-12 months')
GROUP BY 1;
```

D. Devoluciones — se miden aparte porque el plazo es de 5 días, no de 15.

```sql
SELECT COALESCE(es_devolucion,0) AS es_devolucion,
       COUNT(*) AS glosas,
       SUM(COALESCE(valor_objetado,0)) AS valor_objetado
FROM historial
WHERE date(COALESCE(fecha_recepcion, creado_en)) >= date('now','-12 months')
GROUP BY 1;
```

E. Evidencia citada — hoy debe dar cero, porque el gate está apagado. Ese cero ES la
línea base de F2 y F6.

```sql
SELECT COUNT(*) AS corridas,
       ROUND(AVG(score_final),1) AS score_promedio,
       SUM(CASE WHEN estado='rechazado' THEN 1 ELSE 0 END) AS rechazados
FROM quality_gate_runs;
```

El rango de las cuatro primeras se cambia por --desde y --hasta; no toque nada más de la
consulta. El rango usado va escrito en el JSON.

### 2) Lo que el plan no define, y así queda

- Glosa: una fila de `historial`. Es la unidad de los indicadores 1, 2, 4, 5 y 6.
- Ítem: una fila de `conceptos_glosa` (la tabla que cuelga de `historial.id`): un
  concepto/CUPS que la EPS glosó dentro de esa glosa. Una glosa agrupa N ítems. El
  indicador 3 se mide sobre ítems, no sobre glosas.
- Pagador: la columna `eps`, en mayúsculas y sin espacios; si viene vacía, «SIN
  ENTIDAD». No invente una tabla de pagadores.
- Causal: `codigo_glosa` en mayúsculas y sin espacios; si viene vacía, «SIN CODIGO».
- Devolución: `es_devolucion` marcada con '1', 'S' o 'Y'. No solo '1'.
- En plazo: `date(dictamen_generado_en) <= date(fecha_vencimiento)`, por fecha, no por
  hora. Es la misma comparación de Vencimientos.
- Fuera de todo: las glosas con estado ANULADA. Se cuentan aparte y se dicen; no entran
  en los indicadores.

### 3) Corrección 1: las consultas son cinco, no cuatro más una de casos

En mi mensaje de ayer dije «cinco consultas (A a D más la de casos)». Está mal: son A,
B, C, D y E, y la E es la del gate (`quality_gate_runs`), que es la base del indicador 3
junto con los ítems. No hay una sexta consulta de casos.

### 4) Corrección 2: los tres cuadres

Los «tres cuadres» de mi mensaje los redacté yo; en el plan no están escritos. Y el
segundo, como lo puse («suma de ítems igual al total de glosas»), no sirve: una glosa
agrupa varios ítems y nunca van a cuadrar así. Los tres que sí se comprueban son estos:

Cuadre 1 — contra el informe de Gestión: el total de glosas del rango y su valor
objetado tienen que coincidir con el informe de «Gestión» a la misma fecha de corte y el
mismo rango. Si no coinciden, se muestran las dos cifras y la diferencia, y no se sigue.

Cuadre 2 — dentro de la base, por glosa: la suma del valor objetado de los ítems de cada
glosa (`conceptos_glosa`) tiene que dar el valor objetado de la glosa (`historial`). Se
reportan tres cosas: cuántas glosas cuadran, cuántas no (con su número de glosa y la
diferencia en pesos) y cuántas no tienen ningún ítem. No se corrige nada: se informa. Ese
listado es la primera tarea real de F2.

Cuadre 3 — los plazos cierran: en cada glosa del rango, los ítems de la consulta C (en
plazo + tarde + vencidas sin dictamen) más las que no tienen `fecha_vencimiento` tienen
que sumar el total. Las que no tienen fecha de vencimiento se reportan aparte, con su
número, porque son justo las que el reloj de F1 no puede vigilar.

### 5) Dos arreglos antes de congelar

a) La consulta D, tal como está en el plan, se pierde devoluciones. `es_devolucion` no
siempre es '1': el motor también usa 'S' y 'Y' (ver app/api/routers/glosas_stats.py,
donde se compara con ('1','S','Y')). Donde el plan dice COALESCE(es_devolucion,0), use:
CASE WHEN UPPER(TRIM(COALESCE(es_devolucion,''))) IN ('1','S','Y') THEN 'SI' ELSE 'NO'
END y déjelo anotado en la bitácora como diferencia con el plan, con la línea del código
que lo respalda.

b) Confirme contra el motor de hoy los nombres de tabla y columna antes de congelar. Lo
que le mando sale de una copia del repositorio que está 759 commits atrás; la estructura
coincide con lo que usted ya leyó, pero si el motor de hoy cambió algo (por ejemplo
`conceptos_glosa`), manda el código de hoy y se anota la diferencia.

### 6) Cómo queda F0

- Se corre una sola vez con --desde 2026-01-01, y el rango queda escrito en el JSON.
- El ensayo muestra las seis cifras de la base y el 7 rotulado «pendiente del informe
  de causa raíz (F4)», no en cero.
- Los tres cuadres salen en pantalla y en el JSON, con sus tres conteos cada uno.
- La medición intermedia está bien como la hizo: otro nombre de archivo y el JSON
  diciendo «intermedia». La línea base es la primera y no se repite.
- No congele hasta que estos dos arreglos estén hechos y el ensayo muestre los tres
  cuadres.
- La prueba que falló (_miles) la resolvió bien usando a_texto() de tools/_dinero.py, y
  la guardia de pesos no se debilita: se saca el redondeo a su propia función. Así se
  hace.

### 7) P-283

No me ha llegado el texto de la sexta pregunta. Mándemelo tal cual y se lo respondo antes
de que decida nada por su cuenta.

---

## Las respuestas a P-283 y a las cuatro preguntas de la revisión (01-12-2026)

Yesid, el mismo día: «Confirmado, y gracias por el aviso: la Consulta E estaba mal escrita
en el plan. Las cuatro preguntas quedan contestadas abajo, y con eso puede reescribir,
probar y congelar.» Lo que decidió está en el registro, de PU-23 a PU-29. Aquí van las
consultas que escribió, tal cual.

Mientras esperaban, las cuatro preguntas se llamaron P-284 a P-287. P-284 y P-285 son hoy
pendientes del plan de normativa (nota de numeración en PU-23).

**La consulta E corregida.**

```sql
SELECT COUNT(*) AS corridas,
       ROUND(AVG(score_final),1) AS score_promedio,
       SUM(CASE WHEN UPPER(TRIM(estado)) LIKE 'RECHAZADO%' THEN 1 ELSE 0 END) AS rechazados,
       SUM(CASE WHEN UPPER(TRIM(estado)) = 'APROBADO' THEN 1 ELSE 0 END) AS aprobados,
       SUM(CASE WHEN UPPER(TRIM(estado)) = 'ESCALAR_HUMANO' THEN 1 ELSE 0 END) AS escalados
FROM quality_gate_runs;
```

«Si alguna corrida apunta a una glosa que hoy es copia oculta o está anulada, va aparte y
se dice cuántas: esas corridas no se suman a los rechazados de la línea base.»

**La consulta D: la «S» no vuelve devolución una glosa.**

```sql
SELECT CASE WHEN TRIM(COALESCE(es_devolucion,'')) = '1' THEN 'DEVOLUCION (hoja DEVOLUCIONES)'
            WHEN UPPER(TRIM(COALESCE(es_devolucion,''))) IN ('S','Y') THEN 'MARCADA S/Y (es glosa, P-227)'
            ELSE 'NO' END AS clase,
       COUNT(*) AS glosas,
       SUM(COALESCE(valor_objetado,0)) AS valor_objetado
FROM historial
WHERE <día de llegada> >= :desde
  AND UPPER(TRIM(COALESCE(estado,''))) NOT IN ('ANULADA','DUPLICADA_OCULTA')
GROUP BY 1;
```

«El número de devoluciones del indicador 6 es la fila «DEVOLUCION (hoja DEVOLUCIONES)». Si
por causal DE sale mucha más plata que por la hoja, eso es un hallazgo para F4 y lo quiero
en el reporte.»

**La condición de las copias ocultas y las anuladas**, en todas las consultas y cuadres:

```sql
UPPER(TRIM(COALESCE(estado,''))) NOT IN ('ANULADA','DUPLICADA_OCULTA')
```

«Si el motor de hoy ya tiene esas dos funciones, úselas en vez de escribir la condición a
mano» (`informe_gestion.cuentan()` y `glosa_repository._NO_OCULTA_POR_DUPLICADA`).

**El día de llegada**, como Gestión:

```sql
CASE WHEN fecha_recepcion IS NOT NULL THEN date(fecha_recepcion)
     ELSE date(creado_en, '-5 hours') END
```

«y para «hoy» se usa date('now','-5 hours'), no date('now')».

**La consulta C con sus cinco montones.**

```sql
SUM(dictamen_generado_en IS NOT NULL AND fecha_vencimiento IS NOT NULL
    AND date(dictamen_generado_en,'-5 hours') <= date(fecha_vencimiento))          AS en_plazo,
SUM(dictamen_generado_en IS NOT NULL AND fecha_vencimiento IS NOT NULL
    AND date(dictamen_generado_en,'-5 hours') >  date(fecha_vencimiento))          AS tarde,
SUM(dictamen_generado_en IS NULL AND fecha_vencimiento IS NOT NULL
    AND date('now','-5 hours') > date(fecha_vencimiento))                          AS vencidas_sin_dictamen,
SUM(dictamen_generado_en IS NULL AND fecha_vencimiento IS NOT NULL
    AND date('now','-5 hours') <= date(fecha_vencimiento))                         AS en_plazo_sin_dictamen,
SUM(fecha_vencimiento IS NULL)                                                     AS sin_vencimiento,
COUNT(*)                                                                           AS total
```

**«Respondida»**, la regla completa del motor:

```sql
(UPPER(TRIM(COALESCE(estado,''))) IN (esos seis)
 OR UPPER(TRIM(COALESCE(workflow_state,''))) IN (esos seis)
 OR radicado_en IS NOT NULL)
```

«El numerador de la tasa de ratificación son las que tienen `decision_eps` RATIFICADA,
dentro de ese mismo conjunto.»

**El reporte:** «las siete cifras con número, los tres cuadres con sus conteos, cuántas
copias ocultas y anuladas quedaron por fuera, cuántas marcadas S/Y y cuántas de causal DE
(aparte), y las dos listas del cuadre 2 (glosas descuadradas y glosas sin ítems)».

---

## La regla de los temas (02-12-2026)

Copiado tal como llegó. Es la regla de aceptación de F11, F12 y F13 (registro, PU-31, y en
la sección 1, G-67). En cinco puntos no dice lo mismo que el punto 6 de este plan: está en
P-292, para decidirlo antes de la semana 4.

```text
BLOQUE PARA CLAUDE CODE — 02-12-2026 · la regla de los temas (F11, F12, F13)

CONTEXTO
Yesid respondió a lo de los temas, pero no para adelantarlos: para exigir cómo
quieren que queden. Su frase, textual, es la decisión de hoy. PU-08 no cambia
(los temas van en la semana 4, en el orden F11 → F12 → F13). Lo siguiente sigue
siendo F3, la ficha del pagador. Lo de este bloque es dejar la regla escrita y
comprobable ANTES de programar un solo tema, para que en la semana 4 no haya
discusión sobre qué es «bien hecho».

1) LO QUE DECIDIÓ YESID — a docs/DECISIONES_DEL_AUDITOR.md
Con la fecha 02-12-2026 y su frase exacta, en la sección 1 («Lo que ha pedido»)
y otra vez en la sección del frente de los temas, con el siguiente número PU
libre de la serie (mira cuál es el más alto en el archivo y sigue; no reuses uno):

  «esos temas los quiero bien programados como de página hecha con mucha
  programación y dedicación, no que suene a pura página web hecha con IA»

Debajo, en claro y sin tecnicismos, qué significa eso para el equipo: cada tema
se dibuja y se programa a mano, con su propia idea, y ninguno se saca copiando
el anterior y cambiándole el color. Anotar también, en la misma entrada, que
esto NO adelanta los temas: siguen en la semana 4 (PU-08) y F3 va primero.

2) QUÉ SIGNIFICA «BIEN PROGRAMADO» AQUÍ — criterios de aceptación
Cada punto se puede medir; el que no se pueda medir, no entra.

a) Un tema se define en UN solo lugar: una entrada en el catálogo
   (static/temas-festivos.js) con su `skin`, y su hoja static/tema-<skin>.css.
   Nada de estilos del tema sueltos por index.html, v2.html o glosas-a-tiempo.html.

b) Tres piezas dibujadas a mano por tema, ni una más:
   · el fondo que se mueve (UNA sola capa);
   · el adorno de la cabecera, con paths de SVG escritos a mano y con nombre;
   · un micro-movimiento (el botón que se hunde, el foco que respira).
   Un tema que necesita una cuarta pieza está mal pensado.

c) Un solo reloj. Una animación de CSS por capa, o un requestAnimationFrame
   compartido si hace falta física. Prohibido un setInterval por elemento.

d) Todo lo que se mueve va en `transform` y `opacity`. Nada de animar `top`,
   `left`, `width`, `height`, `box-shadow` ni `filter` en bucle.

e) `prefers-reduced-motion` respetado de verdad, y el botón «Pausar el
   movimiento» que funcione: al pausar se DETIENE el reloj (no queda CPU
   girando), y el estado se recuerda en el navegador.

f) Con la pestaña oculta (visibilitychange) se para; al volver, sigue.

g) La letra nunca queda encima del fondo que se mueve: el adorno vive en la
   franja de la cabecera. Si algo se mueve detrás de texto, no va.

h) Contraste medido y escrito en el cuerpo del PR: texto normal ≥ 4,5:1 y
   títulos grandes ≥ 3:1, sobre el tono más claro Y el más oscuro del
   movimiento. Se dice el par de colores y el número, no «se ve bien».

i) Cero internet: ni @import, ni fuentes de Google, ni CDN, ni imágenes
   bajadas. Se comprueba con `grep -nE "https?://|@import"` sobre la hoja y
   sobre lo que el tema sume al JS → 0 resultados.

j) Sin fotos y sin archivos nuevos de imagen. Si Yesid las quisiera, es otra
   decisión y se anota aparte; no las metas por tu cuenta.

k) Presupuesto: ≤ 30 KB entre los dos archivos del tema (su hoja más lo que
   sume su entrada en el catálogo), medido con `wc -c`, y el número va en el
   cuerpo del PR. Referencia de lo que hay hoy: tema-halloween.css pesa unos
   47 KB y tema-navidad.css unos 97 KB. Un tema nuevo que necesite ese tamaño
   no está bien hecho: lo pesado va una sola vez en la hoja común.

l) Cada tema lleva su brief de UNA línea escrito ANTES de programar, en el
   comentario de cabecera de su hoja: material + movimiento + geometría. El
   nivel que se pide, con tres ejemplos:
   · Azul noche: cielo profundo con tres capas de estrellas fijas y una aurora
     lenta que nunca cruza la letra; adorno: constelación de 7 puntos unidos a
     mano; micro: el botón baja 1 px y su sombra se cierra.
   · Océano: cinco líneas de marea de grosor decreciente que suben y bajan con
     desfase; adorno: espuma en curvas de bézier; micro: el foco crece 0,5 px.
   · Café de Santander: granos en espina de pescado con giro lento de 3°;
     adorno: rama de cafeto con 9 hojas; micro: la fila se asienta 1 px al pasar.
   Un tema que no se pueda describir así en una línea no está listo para
   programar: vuelve al cuaderno.

m) Claro y oscuro. El motor tiene modo oscuro (body.dark): cada tema trae sus
   dos juegos de colores. Un tema que solo se ve bien en claro está a medias.

n) El control «Quieto / Suave / Festivo» de F11 tiene que notarse de verdad:
   Quieto = cero capas en movimiento (el tema se ve, pero no se mueve), Suave =
   una capa y a media velocidad, Festivo = todas. Y «Quieto» no es lo mismo que
   el botón de pausa: se dice en la ayuda de la pantalla.

ñ) Los 16 nombres y su reparto son los del plan, y se copian de ahí, no de
   memoria: F11 Azul noche, Océano, Índigo, Grafito; F12 Turquesa, Pino, Cielo,
   Cobalto, Lavanda, Uva; F13 Orquídea, Rosa, Café de Santander, Arena,
   Pizarra, Acero. Son 16 en total. «Alto contraste» no se toca.
   Claves del catálogo sin tildes ni espacios: azul_noche, oceano, indigo,
   grafito, turquesa, pino, cielo, cobalto, lavanda, uva, orquidea, rosa,
   cafe_santander, arena, pizarra, acero.

3) LO QUE HACE QUE SUENE A «PÁGINA HECHA CON IA» — prohibido
· el mismo degradado de tres colores en los 16;
· tarjetas redondeadas idénticas, sombras grandes y difusas, vidrio esmerilado;
· emojis como adorno (los emojis se quedan solo en la lluvia del aviso, como hoy);
· las animaciones de siempre copiadas en cada tema: float, pulse, spin, fadeIn;
· manchas y olas de banco de imágenes;
· texto de relleno, en inglés o lorem;
· CSS hecho por concatenación, con nombres como .tema-1-capa-2.

4) CÓMO SE CONSTRUYE SOBRE LO QUE YA HAY (no se inventa una página nueva)
· El catálogo es static/temas-festivos.js: TEMAS_FESTIVOS, la clave `skin` pone
  data-skin en <html>, _ADORNOS_DISFRAZ dibuja la cabecera y
  _ponerAdornosDelDisfraz los reparte por página.
· Lo que valga para los 16 va UNA vez en static/tema-disfraz-comun.css, no
  copiado 16 veces.
· Cada tema: static/tema-<skin>.css, cargada como las de hoy, con todo dentro
  de @media screen.
· Sin página nueva, sin framework, sin bundler, sin dependencia nueva.
· Tiene que seguir verde lo que ya existe: tests/test_frontend/
  test_el_tema_de_halloween_se_nota.py, test_el_tema_de_navidad_se_nota.py,
  test_temas_festivos_se_leen.py, test_la_preauditoria_se_disfraza.py y
  test_el_menu_v2_no_repite_iconos_y_lleva_nieve.py. Y la regla del papel que
  no se disfraza (el resultado de Analizar sale limpio): no se toca.

5) PRUEBAS NUEVAS — en tests/test_frontend/, una por regla, sin navegador
· los 16 nombres del plan están en el catálogo, cada uno con `skin`, y no hay
  ninguno de más;
· ninguna hoja de tema pasa de 30 KB, y ninguna trae http, @import ni url() a
  un archivo de fuera;
· cada hoja abre con su brief (material, movimiento, geometría);
· ninguna hoja anima top, left, width, height, box-shadow ni filter;
· cada hoja respeta prefers-reduced-motion;
· el botón de pausa tiene aria-pressed y su estado se guarda;
· el control Quieto/Suave/Festivo cambia las capas en movimiento, y se comprueba
  contando, no mirando.

6) ORDEN EN LA SEMANA 4
1. Un solo tema piloto completo: Azul noche (hoja, adorno, micro-movimiento,
   pruebas y medidas).
2. Yesid lo mira en el PC a tamaño real, en claro y en oscuro, con
   `?festivo=azul_noche`. Capturas FUERA del repositorio.
3. Solo si lo aprueba, los otros 15, de dos en dos como máximo por PR y con el
   mismo molde.
4. F13 cierra con «Pausar el movimiento» y un repaso de los 16 juntos.
Ese «solo si lo aprueba» es en serio: un piloto rechazado no se corrige 16
veces, se corrige una.

7) HOY NO SE PROGRAMA NADA DE ESTO
F3 manda. Este bloque solo deja la regla escrita en decisiones. Dejar además,
en el `#### LO QUE SIGUE` de la bitácora de F3, una línea: «semana 4: temas con
la regla de aceptación del 02-12 (PU nuevo); piloto Azul noche primero y con el
visto bueno de Yesid».

8) PENDIENTE QUE NO ES TUYO
La fecha real de recepción de HUS0000569913 (17 o 19 de noviembre) sigue
esperando la respuesta de Yesid. No cambies el reloj ni la consulta por eso; y
si su respuesta llega, va textual bajo la pregunta, con fecha.

CIERRE
Bitácora propia con `python tools/juntar_bitacora.py --nueva "regla de los temas"`
(o `py -3`), `tools\VERIFICAR.cmd` en VERDE, y si hay código, PR en borrador con
las medidas. Si es solo la nota de decisiones, se sube la rama sin PR propio.
```
