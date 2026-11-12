### La herramienta del número de las glosas, con el motor abierto (12-11, tarde)

**De dónde sale.** Es la segunda parte del punto 4 de «Papelera» (PN-35: «dale,
arregle todos y siga con el siguiente botón»). El PR #1146 ya estaba fusionado cuando
Claude, al releer los pasos para dárselos a Yesid, vio dos cosas:

- la herramienta se había probado **solo con el motor apagado**, y pedía «motor
  cerrado». En el PC el motor casi nunca está cerrado: su vigilante lo revive;
- el paso 3 no preguntaba nada: apenas se corría, convertía.

**No dañó nada.** Nadie había corrido la herramienta en el PC, y el ensayo solo lee.
Yesid quedó avisado en el chat de no correr los pasos 2 y 3 hasta este arreglo.

**Lo que mostró la prueba con el motor escribiendo** (en la copia ficticia):

| Qué se probó | Con la versión del PR #1146 | Con esta |
|---|---|---|
| El ensayo, con otro programa guardando en la base sin parar | No terminó: 60 s dando vueltas en el 27 %, callado | Terminó en 1,3 s |
| El paso 3 con el motor abierto y un cliente eliminando y restaurando una glosa sin parar | No se había probado | Convirtió. La base estuvo ocupada 0,5 s. De 108 vueltas del cliente, ninguna falló |
| El paso 3 con alguien que acaba de trabajar | Convertía sin preguntar | Se niega: «Hay gente trabajando en el motor» |
| El paso 3 con el motor abierto y quieto | Convertía sin preguntar | Pide escribir CONVERTIR, convierte, y el motor sigue sin reiniciarse |

**Qué cambió.**

- **La copia es de un solo paso.** Por pasos, la base vuelve a empezar la copia cada
  vez que el motor guarda algo, y así no terminaba nunca. De un solo paso sale de una
  foto fija, y el motor sigue guardando mientras tanto. Así saca el motor su respaldo
  de cada noche. Mientras copia, y mientras revisa la base entera, dice cada 10
  segundos cuánto lleva: en el PC cada una puede tardar minutos.
- **El paso 3 ya no pide cerrar el motor.** Le pregunta al motor si hay gente
  trabajando —la misma pregunta que hace el autodespliegue antes de reiniciarlo— y,
  si la hay o hay un análisis corriendo, no hace nada. Lo vuelve a preguntar con la
  copia de seguridad ya lista, por si alguien entró mientras tanto. La pregunta no
  sale por el proxy de la red: con proxy no llegaría, y un motor abierto parecería
  cerrado.
- **Pide escribir CONVERTIR.** Con cualquier otra cosa no hace nada. Si alguien
  pegara los tres pasos juntos, lo que leería como respuesta es el renglón de detrás,
  y no convierte.
- **La base queda ocupada poco tiempo.** La revisión de la base entera se hace antes
  de tomarla, no adentro. El motor espera hasta 30 segundos para guardar; el ensayo
  dice cuántos segundos la tendría ocupada la de verdad.
- **Lo que se sabe de la tabla se lee con la base ya tomada.** Antes se leía un
  instante antes. Si en ese instante el motor le agregaba una columna (lo hace al
  arrancar con una versión nueva), la tabla rehecha salía sin ella y ninguna
  comprobación lo notaba. Era muy improbable, pero se habría perdido un dato sin
  aviso.
- **No deja copias tiradas.** Si la base no llegó a convertirse, la copia de seguridad
  se borra sola: son cientos de MB en un disco que anda justo. Y un ensayo que se
  cortó no estorba al siguiente.
- **Cuida el disco, que anda justo.** La tabla se escribe entera de nuevo. El ensayo
  dice cuántos MB crecería la base; el espacio de la tabla vieja queda libre adentro y
  se vuelve a usar. Al terminar deja en cero el archivo temporal de la base (el que
  termina en `-wal`). Si no puede, porque alguien estaba leyendo, lo dice: ese
  archivo se borra solo cuando el motor se reinicia.
- **Si la base falla** —el disco lleno, por ejemplo— lo dice en claro y manda a mirar
  cómo quedó, en vez de soltar un error en inglés.
- **Dice qué versión es.** Debajo del título, el paso 1 dice «versión que se puede
  correr con el motor abierto». Si no lo dice, el PC todavía tiene la del PR #1146.

**Los pasos, como quedan.** PowerShell, con la sesión normal del auditor, **no** como
administrador. De a uno, leyendo lo que dice cada uno antes de seguir.

Paso 1, mirar. Solo lee. Tiene que decir, debajo del título, «versión que se puede
correr con el motor abierto».

```
cd C:\motor-glosas\repo
.\venv\Scripts\python.exe tools\glosas_sin_reusar_numeros.py
```

Paso 2, ensayo. Hace todo sobre una **copia** y la revisa. La base no se toca, y se
puede correr con gente trabajando. Necesita libre en el disco lo que pesa la base.

```
cd C:\motor-glosas\repo
.\venv\Scripts\python.exe tools\glosas_sin_reusar_numeros.py --ensayo
```

Paso 3, de verdad. Solo si el ensayo dijo «EL ENSAYO SALIÓ BIEN». En un rato quieto.

```
cd C:\motor-glosas\repo
.\venv\Scripts\python.exe tools\glosas_sin_reusar_numeros.py --aplicar
```

**Cómo se comprobó.**

- Con 54 pruebas nuevas: el archivo pasa de 49 a 103. Contra el código del PR #1146
  fallan 45. Las otras 9 describen cosas que ya se cumplían.
- En vivo, con dos motores abiertos sobre dos copias de la base ficticia (7.613
  glosas, llevada a 210 MB para que la copia vieja fuera de varios pasos): lo de la
  tabla de arriba.
- Después de convertir, el mismo motor, **sin reiniciarse**: eliminó la última glosa,
  la glosa nueva tomó el número siguiente y no el de la eliminada, y la eliminada
  volvió de la papelera con su número. Ningún error en el registro de los motores.
- Se repitió con la herramienta ya terminada: el ensayo con el motor abierto y el
  cliente trabajando; el paso 3 con un proxy falso puesto (le preguntó bien al motor
  y se negó, porque había gente); y el paso 3 a la fuerza, con el cliente eliminando
  y restaurando: 101 vueltas, ninguna falló, y la más lenta tardó 0,55 s.
- En esa copia la base **no creció** al convertir: ya tenía 5 MB libres adentro, y la
  tabla de las glosas ocupa 3,4 MB. En el PC lo dirá el paso 2.
- La batería completa del motor (`bash scripts/verificar.sh`) dio **VERDE**: 28.191
  pruebas pasaron y 55 se saltaron, en 11 min 34 s. El juego dorado, 297 de 297. Son
  las 28.137 de la rama principal y las 54 nuevas.
- **Falta el PC** (mandamiento 12). La base de verdad pesa unos 870 MB y aquí fue de
  210: cuánto tarda allá, y cuánto tendría ocupada la base, lo dice el paso 2.

**Lo que no cuadra y no se tocó.** El número del *renglón de la papelera* sí se reusa:
en la prueba fue el mismo 304 las 108 veces. Nadie más lo nombra —el registro anota
el número de la glosa—, así que no hace daño. Queda dicho.

#### PENDIENTE

- **Que el PC tenga esta versión** antes de correr nada: se pone al día solo cuando
  el cambio se fusione. Si se quiere ya, se corre el autodespliegue con `YA`
  (`tools\autodeploy_motor_local.cmd YA`, sesión normal, sin bots corriendo).
- **Correr en el PC los pasos 1 y 2** y pegar la salida. El 2 dice cuánto tardaría el
  3 y cuánto tendría ocupada la base.
- **Correr el paso 3**, si el ensayo salió bien, en un rato quieto.
- Lo demás de «Papelera» (P-201) sigue en `2026-11-12_1417_arreglos-de-papelera.md`.

#### LO QUE SIGUE

- Lo que Yesid ordene de la prueba de «Expediente» (P-203).

#### CHANGELOG

- `app/services/glosas_sin_reusar_numeros.py`: la copia de un solo paso y con aviso
  (`_copiar`); `convertir` revisa la base entera antes de tomarla, lee la forma de la
  tabla con la base tomada y dice cuánto la tuvo ocupada (`segundos_ocupada`);
  `aplicar` acepta `antes_de_convertir` y `espera`, y borra la copia si no convirtió;
  al terminar vacía el diario y dice cuánto creció la base (`crece_mb`, `diario_mb`).
- `tools/glosas_sin_reusar_numeros.py`: le pregunta al motor (`/sistema/ocupacion`,
  en el puerto 8080 o el de `--puerto`, sin proxy), pide la palabra, dice qué versión
  es, y su guía trae los pasos separados.
- `tests/test_services/test_el_numero_de_una_glosa_no_se_reusa.py`: 54 pruebas nuevas.
- `docs/DECISIONES_DEL_AUDITOR.md`: PN-35, cómo se corre la herramienta.
