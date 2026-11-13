### Lo que mostró el PC con «Expediente» desplegado y la herramienta nueva (13-11)

**De dónde sale.** Yesid fusionó el PR #1149 (los arreglos de «Expediente») el
13-11-2026 a las 8:26 a. m. A las 8:32 corrió en el PC el comando de solo lectura de
`2026-11-12_1724_arreglos-de-expediente.md` y los pasos 1 y 2 de la herramienta del
número de las glosas, ya con su versión nueva. Pegó todo en el chat. No pidió nada más:
esta nota guarda lo que salió.

**«Expediente» e «Inteligencia», con las glosas de verdad.**

| Qué se midió | Lo que mostró el PC |
|---|---|
| Glosas en la base | 9.295 |
| Renglones del registro de actividad | 5.720 |
| Vencidas, según «Inteligencia» | 4.628 ($ 13.543.048.204) |
| Vencidas, según Inicio | 4.628 ($ 13.543.048.204) |
| Por vencer, según «Inteligencia» | 296 ($ 715.559.042) |
| Por vencer, según Inicio | 296 ($ 715.559.042) |
| Lo que tarda «Inteligencia» | 1,26 s |
| Abrir un expediente (cuatro de los cinco) | de 0,13 a 0,15 s |
| Abrir el primero | 11,51 s |
| Buscar «70» | 0,07 s: 332 facturas, muestra 20; ninguna en la papelera |

- **Las dos cuentas dan lo mismo**, que era lo que había que comprobar con un caso real
  (mandamiento 12). Antes «Inteligencia» contaba por su lado.
- **El primer expediente tardó 11,5 s por el arranque del comando, no por la pantalla.**
  En ese rato salieron dos avisos del motor; el segundo dice que leyó del disco el
  índice de soportes (127.158 facturas, 1.075.660 archivos), y entre uno y otro pasaron
  11 segundos. El motor ya lo tiene cargado. *Muy probable, sin comprobar:* que en la
  pantalla el primero abra igual de rápido que los demás. Falta que Yesid lo mire.
- **El registro de actividad no estorba hoy.** No tiene índice por glosa, pero con
  5.720 renglones cada expediente abre en 0,15 s.

**Lo que no cuadra: 3.084 glosas no tienen ninguna fecha.** Es una de cada tres. No
tienen fecha de recepción ni de radicación de la factura, y todas tienen guardados
«20 días».
- Sin esas fechas, la regla de vencimientos usa los días guardados, y esos no corren:
  esas glosas dicen «20 días» siempre. No salen como vencidas ni como por vencer, por
  viejas que sean.
- **Esto ya lo decidió Yesid (PN-07, 29-10-2026):** «el plazo todas tendrian fechas ya
  que despues de esto voy a empezar a subir el excel de recepcion este excel siempre
  traera fechas». No se inventa una regla para ellas, y no se le vuelve a preguntar.
- Lo que se le avisa es el dato: quince días después de esa decisión hay 3.084 sin
  fecha. No se sabe cuántas había antes. Falta saber cuántas siguen abiertas, de qué
  mes son y si traen alguna otra fecha. Lo dice el comando de abajo.
- *Corrección a la nota de los arreglos:* allá se dijo que una glosa sin fechas nace
  con «0 días». En el PC ninguna tiene 0: las 3.084 tienen 20.

**La herramienta del número de las glosas, con la versión nueva.**

| Paso | Lo que dijo |
|---|---|
| Comprobar la versión | Salió el renglón: «versión que se puede correr con el motor abierto». |
| 1, mirar | 9.295 glosas; la próxima tomaría el 9.296. La base pesa 874 MB y hay 6.361 MB libres. «Se puede convertir.» |
| 2, ensayo | «EL ENSAYO SALIÓ BIEN en 11.0 s: 9.295 glosas, todas iguales.» La base de verdad estaría ocupada unos 7,4 s y crecería unos 94 MB. |

- Los 7,4 s caben de sobra en los 30 s que el motor espera para guardar.
- Hay disco: la copia de seguridad pesa 874 MB y hay 6.361 MB libres.
- **Se puede correr el paso 3.** Lo corre Yesid, en un rato quieto. La herramienta se
  niega sola si hay gente trabajando, saca la copia de seguridad antes y pide escribir
  CONVERTIR.

**La batería sobre las dos fusiones juntas.** El 13-11 se fusionaron el #1148 (de otro
chat) y el #1149. Cada uno tenía su batería en verde, pero juntos no se habían probado.
Se corrió completa sobre la rama principal ya fusionada (`7685e122`): **VERDE**, 28.375
pruebas pasaron y 55 se saltaron, en 14 min 17 s.

**Un mensaje repetido.** A las 8:14 a. m. la sesión se reinició y volvió a entregar el
mensaje del 12-11 («dale, arregle todos y siga con el siguiente botón»), con el mismo
pegado. Se comprobó en el registro de la conversación que era el mismo, letra por
letra, y no se tomó como una orden nueva: «Sugerencias» no se tocó.

**Para ver en el PC: cuántas de las glosas sin fecha siguen abiertas.** Solo lee y
muestra solo cuentas. Se probó aquí sobre la copia. PowerShell, sesión normal, sin ser
administrador:

```
cd C:\motor-glosas\repo
@'
from sqlalchemy import case, func
from app.database import SessionLocal
from app.models.db import GlosaRecord
from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
from app.services import bandeja_glosas
db = SessionLocal()
try:
    G = GlosaRecord
    cuenta = lambda q: q.with_entities(func.count(G.id), func.coalesce(func.sum(G.valor_objetado), 0)).one()
    plata = lambda t: "%s glosas | valor %s" % (t[0], int(t[1] or 0))
    todas = db.query(G).filter(_NO_OCULTA_POR_DUPLICADA)
    sin = todas.filter(G.fecha_recepcion.is_(None), G.fecha_radicacion_factura.is_(None))
    con = todas.filter((G.fecha_recepcion.isnot(None)) | (G.fecha_radicacion_factura.isnot(None)))
    print("1. sin ninguna fecha:", plata(cuenta(sin)), "| con fecha:", plata(cuenta(con)))
    juego = sin.filter(bandeja_glosas.en_juego())
    print("2. sin fecha y todavia en juego (corren contra el reloj):", plata(cuenta(juego)))
    print("3. esas, por los dias que tienen guardados (dias, cuantas):", juego.with_entities(G.dias_restantes, func.count(G.id)).group_by(G.dias_restantes).order_by(func.count(G.id).desc()).limit(6).all())
    print("4. esas, por el mes en que entraron al motor (mes, cuantas):", juego.with_entities(func.strftime("%Y-%m", G.creado_en), func.count(G.id)).group_by(func.strftime("%Y-%m", G.creado_en)).order_by(func.strftime("%Y-%m", G.creado_en)).all())
    print("5. esas, por estado y estado del escrito (estado, escrito, cuantas):", juego.with_entities(G.estado, G.workflow_state, func.count(G.id)).group_by(G.estado, G.workflow_state).order_by(func.count(G.id).desc()).limit(8).all())
    print("6. esas, con escrito ya hecho | sin escrito:", juego.filter(G.dictamen.isnot(None), G.dictamen != "").count(), "|", juego.filter((G.dictamen.is_(None)) | (G.dictamen == "")).count())
    hay = lambda col: func.sum(case((col.isnot(None), 1), else_=0))
    otras = juego.with_entities(hay(G.fecha_vencimiento), hay(G.fecha_objecion_eps), hay(G.fecha_documento_dgh), hay(G.fecha_entrega), hay(G.consecutivo_dgh), hay(G.tecnico_recepcion), hay(G.modelo_ia)).one()
    print("7. esas, cuantas traen: fecha de vencimiento %s | fecha de objecion %s | fecha del documento DGH %s | fecha de entrega %s | consecutivo DGH %s | tecnico que recepciono %s | pasaron por la IA %s" % tuple(int(x or 0) for x in otras))
    print("8. con fecha y en juego, para comparar:", plata(cuenta(con.filter(bandeja_glosas.en_juego()))))
    r = bandeja_glosas.abiertas_y_plazos(todas)
    print("9. la cuenta de Inicio: abiertas %s | vencidas %s | por vencer %s | sin plazo %s" % (r["abiertas"], r["vencidas"], r["por_vencer"], r["sin_plazo"]))
finally:
    db.close()
'@ | .\venv\Scripts\python.exe -
```

**Después (8:50 a. m.): las glosas sin fecha, ya medidas.** Yesid corrió el comando
de arriba y pegó la salida.

| Qué | Lo que mostró el PC |
|---|---|
| Glosas sin ninguna fecha | 3.084 ($ 891.849.866) |
| De esas, todavía en juego | 3.082 ($ 890.241.866) |
| Días que tienen guardados | 20, las 3.082 |
| Mes en que entraron al motor | septiembre 1.394, octubre 1.039, noviembre 649 |
| Estado | «RESPONDIDA» las 3.082 |
| Con el escrito hecho | las 3.082 |
| Pasaron por la IA | las 3.082 |
| Con consecutivo del DGH o técnico de recepción | ninguna |
| Con otra fecha (vencimiento, objeción, documento, entrega) | ninguna |
| Glosas con fecha y en juego, para comparar | 6.179 ($ 18.033.492.203) |
| La cuenta de Inicio | 6.786 abiertas, 4.628 vencidas, 296 por vencer |

Lo que dice ese cuadro:
- **No son glosas olvidadas.** Las 3.082 están contestadas: todas tienen su escrito.
- **Se contestaron con «Analizar glosa», no llegaron por el Excel de recepción.** Todas
  pasaron por la IA, y ninguna trae lo que deja ese Excel (consecutivo del DGH, técnico
  que recepcionó).
- **No tienen fecha porque en «Analizar» las dos fechas son opcionales** y se dejaron
  vacías. *Leído en el código:* «Analizar» guarda la fecha de recepción solo si viene
  en el formulario.
- **El «20» no es un plazo.** *Leído en el código:* cuando no hay fechas, «Analizar»
  guarda 20 menos 0. Es el tope de los 20 días hábiles que tiene la entidad para
  glosar, no lo que le queda al hospital para contestar.
- **Siguen entrando:** 649 en lo que va de noviembre, después de la decisión del 29-10.
- **El efecto:** el motor las tiene como «respondida, sin constancia de radicación», o
  sea, todavía en juego. De las 6.179 que tienen fecha y siguen en juego, 4.628 salen
  vencidas. Estas 3.082 no pueden salir, porque no hay desde cuándo contar. Si alguna
  se contestó y nunca se radicó, ninguna pantalla lo va a avisar.
- **Lo que no se sabe:** cuántas de las 3.082 ya se radicaron de verdad. El motor no
  tiene esa constancia (es lo mismo de P-192).

Se respeta PN-07: no se inventó ninguna regla ni se tocó nada. Lo que falta decidir
quedó en P-207 del registro (nació como P-206; ese número lo tomó otro chat).

**El paso 3 se negó, como debía.** Yesid lo corrió a las 8:50 a. m. y la herramienta
contestó: «NO SE HIZO. Hay gente trabajando en el motor: alguien hizo algo hace 0 s».
No tocó la base.
- *Leído en el código:* el motor cuenta como trabajo lo que pide una persona (abrir
  una pantalla, buscar, guardar). No cuenta lo que la página se pregunta sola: una
  pestaña abierta y quieta no estorba. Hace falta minuto y medio seguido sin que nadie
  toque nada.
- A las 8:50 de un día de trabajo es difícil que pase. Al mediodía o al final de la
  tarde es más fácil.

#### PENDIENTE

- **El paso 3 de la herramienta** (`--aplicar`): volver a correrlo en un rato quieto
  (el almuerzo, el final de la tarde). Después, el paso 1 tiene que decir «YA ESTÁ».
- **P-207:** si «Analizar» debe pedir la fecha de recepción, y qué se hace con las
  3.082 que ya están sin fecha.
- **Abrir un expediente en la pantalla** y decir si el primero tarda.
- Lo que decide Yesid y sigue abierto: P-203 (qué ve el gestor del expediente), P-205
  y P-177.2 («Sugerencias» y el Buzón) y P-201 («Papelera»).

#### LO QUE SIGUE

- Los arreglos de «Sugerencias», cuando Yesid lo ordene.
- La prueba de «Diagnóstico». Después, «Pre-auditoría antes de facturar» y «Salud
  Total».

#### CHANGELOG

- Ninguno: es lo que mostró el PC.
