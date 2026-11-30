# La carpeta `bitacora/` — un archivo por tema

**Qué es:** aquí anota cada chat de Claude Code lo que hizo, lo que quedó
pendiente y lo que sigue. Es la parte más nueva de la bitácora, la que
todavía no se pasó a `BITACORA.md`.

## Por qué existe (05-10-2026)

Yesid: *«corrige esto, que por más que se trabaje en otras ramas no vuelva a
salir conflictos»*. GitHub decía «Esta rama tiene conflictos» casi cada vez
que dos chats trabajaban a la vez, siempre por lo mismo: los dos escribían su
entrada en el **mismo renglón** de `BITACORA.md` (arriba del todo) y de
`CHANGELOG.md`.

El 10-09 se le había dicho a git que en esos dos archivos juntara las dos
entradas solo (`merge=union` en `.gitattributes`). En el PC y en los chats
funciona, pero **GitHub no lo aplica**. Se comprobó el 05-10 con el PR #867:

- GitHub lo marcaba con conflicto;
- el mismo merge, hecho con git, salía limpio;
- con la regla apagada, git chocaba en `BITACORA.md`.

La salida es no escribir dos veces en el mismo sitio. Cada chat crea **su
propio archivo nuevo**, con un nombre que nadie más usa. Dos archivos nuevos
distintos nunca chocan.

## Cómo se anota (el chat, al cerrar cada frente)

```
python tools/juntar_bitacora.py --nueva "tema corto"
```

Eso crea `bitacora/AAAA-MM-DD_HHMM_tema-corto.md` con este esqueleto, que el
chat llena:

```
### Título de lo trabajado (05-10, noche)

Lo que se hizo, en español claro.

#### PENDIENTE
Lo que quedó esperando una decisión o un dato.   (puede quedar vacío)

#### LO QUE SIGUE
Lo que hay que hacer ya mismo.                   (puede quedar vacío)

#### CHANGELOG
El detalle técnico de los cambios.               (puede quedar vacío)
```

- **Un archivo por cada tema que se cierre.** Si se vuelve sobre el mismo
  tema, se agrega en ese mismo archivo. **Nunca se escribe en el archivo de
  otro chat.**
- **No se escribe a mano en `BITACORA.md` ni en `CHANGELOG.md`.** Eso es lo
  que chocaba.

## Cómo se pasa a `BITACORA.md` (de vez en cuando)

```
python tools/juntar_bitacora.py            (muestra qué se juntaría; no escribe)
python tools/juntar_bitacora.py --juntar   (lo pasa y borra los archivos)
```

Cada parte va a su sección: lo hecho, arriba de todo; lo pendiente, a
«3) PENDIENTE»; lo que sigue, a «4) LO QUE SIGUE»; y el detalle técnico, a
`CHANGELOG.md`. El más nuevo queda primero.

Hágalo **en un PR que no lleve nada más**, y uno a la vez. Es el único
momento en que se escribe en `BITACORA.md`. Si dos chats juntaran a la vez,
esos dos sí chocarían.

## Ver todos los pendientes juntos (desde el 27-11-2026)

```
python tools/juntar_pendientes.py
```

Junta la sección «PENDIENTE» de cada archivo de esta carpeta en un solo
archivo, con la fecha y el tema de cada uno, del más nuevo al más viejo. Solo
lee: no cambia la bitácora. Lo deja fuera del repositorio, porque el
autodespliegue borraría lo que quede adentro. En el PC de cartera queda en
`D:\USUARIO CARTERA\Documents\PENDIENTES DEL MOTOR\`, y con `--salida` se
escoge otro archivo.

## Lo que esto NO arregla

Si dos ramas cambian **el mismo pedazo de código** (por ejemplo, la misma
función de `static/index.html`), git no puede adivinar cuál de los dos
cambios va. Ese choque es de verdad y lo tiene que resolver el chat que
llegue segundo, mirando los dos. Lo que se acaba es el choque de todos los
días, el de la bitácora, que no era de verdad.

La prueba `tests/test_tools/test_la_bitacora_no_choca.py` revisa que cada
archivo de esta carpeta tenga la forma correcta. Si uno queda mal escrito,
el gate local se pone en ROJO antes de que llegue a la rama principal.
