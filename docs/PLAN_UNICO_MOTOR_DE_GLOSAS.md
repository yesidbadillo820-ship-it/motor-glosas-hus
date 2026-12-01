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

Copiado tal como lo escribió. La Parte V del plan, que nombra aquí, no está en el
repositorio: cómo cuenta cada consulta (A, B, C, D y la de casos) espera a P-283.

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
