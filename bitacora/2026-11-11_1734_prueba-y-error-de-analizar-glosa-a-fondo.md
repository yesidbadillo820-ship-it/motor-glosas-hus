### Prueba y error de «Analizar glosa», a fondo y botón por botón (11-11)

**Lo que pidió Yesid el 11-11-2026:** «bueno arregla y corrige lo pendiente y sigue con
el siguiente boton y sigue con el boton de analizar glosa». Esto es lo tercero. La
primera prueba de «Analizar glosa» fue el 10-11 (nota
`2026-11-10_1150_prueba-y-error-de-analizar-glosa.md`, 7 de 10) y fue corta. Esta
recorre todos los botones de la pantalla. **Es solo la evaluación: no se cambió nada
del motor.**

**Cómo se probó, y su límite.**
- En una copia de prueba nueva, con las 7.910 glosas **ficticias** y cuentas
  inventadas. Como gestor, coordinación, administración y usuario de solo consulta.
  Por las rutas del motor (más de 150 llamadas) y en el navegador, botón por botón, a
  1440, a 1366 y en oscuro.
- **Sin IA.** La copia no tiene claves: no se gastó nada. Por eso mismo, **lo que
  escribe la IA no se pudo ver**. Al final va la lista de lo que solo se prueba con
  IA y cómo saber cuánto cuesta.
- **Casos difíciles:** texto vacío, de 280.000 letras, sin código, con dos códigos,
  con signos; fechas al revés, mal escritas y en el futuro; el día 20 y el día 21
  hábil con dos festivos en la mitad; valor aceptado negativo, en letras y mayor que
  lo glosado; un Word con nombre de PDF, un PDF vacío, 11 PDF y uno de 16 MB; dos
  envíos a la vez; la misma glosa dos veces.
- **«⚡ Preparar el día» se pulsó de verdad**, en la copia, con nueve glosas ficticias
  armadas a propósito para ver qué le hace a cada una.
- **Lo que no se pudo probar aquí:** lo que escribe la IA; dictar con la voz; la foto
  de una glosa; con glosas y soportes de verdad; por el túnel.

**Qué tiene la pantalla.** Una caja para pegar la glosa y, alrededor:

| Parte | Qué hace | ¿Gasta IA? |
|---|---|---|
| La caja y sus pastillas | Reconoce la entidad, el código, el valor y el servicio mientras se escribe. | No |
| La flecha (analizar) | Pregunta lo que falta, uno por uno, y escribe la respuesta. | Solo si la glosa no es de texto fijo |
| «+» → Subir soportes en PDF | Hasta 10, de 15 MB. | Solo si el PDF es escaneado |
| «+» → Preguntarle a los PDF | Busca dónde dice algo. | Sí |
| «+» → Foto de la glosa | Pasa una foto a texto. | Sí |
| «+» → Pegar el correo de la entidad | Saca la factura y el radicado. | No |
| «+» → Buscar un CUPS, preguntar dato por dato, ver todos los campos, empezar de nuevo | Ayudas. | No |
| «Quién redacta» | Automático o «Pensar a fondo». | Sí |
| Accesos de abajo | Mis glosas, «⚡ Preparar el día», Borradores del piloto automático, En espera de EPS, Importar Excel masivo. | No |
| El resultado | Imprimir / PDF radicable, Copiar texto, Marcar respondida, Nueva glosa. | No |
| «Herramientas» del resultado | Auditar, Validar, Refinar con IA, Versiones, Guardar como Gold. | Auditar y Refinar, sí |

La columna de la IA sale de leer el programa y de lo que contestó el motor sin IA. Con
IA no se probó nada.

**Nota (la pone Claude): 6 de 10.**

| Parte | Nota | Por qué |
|---|---|---|
| Analizar una glosa | 8 | Cuenta bien los días con festivos, valida las fechas y los valores, no duplica y avisa claro cuando no hay IA. |
| Lo que hay alrededor | 4 | «Preparar el día» contesta con otra regla, «Copiar texto» se lleva los avisos internos, lo analizado a mano queda sin gestor y «Refinar» dice que refinó sin haberlo hecho. |

**Lo que sí está bien, para que conste.**
- **Abre en 0,6 s.** Lo que la caja reconoce sale en menos de 0,1 s; con un texto de
  280.000 letras, en 0,4 s. Sin IA, un texto fijo sale en 0,2 a 0,5 s.
- **Los días de la extemporánea, con festivos.** Radicada el viernes 09-10:
  - recibida el 09-11 o el 10-11 (días 19 y 20): a tiempo;
  - recibida el 11-11 (día 21): extemporánea, con RE9502, y el escrito muestra las
    dos fechas. Quitó bien los festivos del 12-10 y del 02-11.
- **Rechaza con un mensaje claro** las fechas al revés, una fecha que no existe, el
  texto vacío y un valor aceptado mayor que lo glosado.
- **No duplica.** La misma glosa dos veces, o dos envíos a la vez, dejan una sola
  glosa; cada vuelta queda como una versión del escrito.
- **Sin IA lo dice y no guarda nada:** «La IA no está configurada en este servidor… El
  análisis NO se guardó: avise a administración».
- **El usuario de solo consulta no puede analizar** aunque llame al motor directo.
- «Marcar respondida» pregunta primero por lo que falta, y «Empezar de nuevo» pide
  confirmar.
- A 1366 se ve completa. No dio errores de la página.

**Lo que no cuadra, y el arreglo que propone Claude.**

1. **«⚡ Preparar el día» contesta glosas en bloque con una regla distinta a la de
   «Analizar».** Es un clic de coordinación que pone el texto fijo a las ratificadas y
   a las extemporáneas y las deja respondidas. En la copia cambió 333 glosas en 0,25
   segundos. Lo que hizo con las nueve armadas a propósito:
   - **A una glosa que llegó a tiempo la contestó como extemporánea.** Radicada el
     09-10 y recibida el 09-11: son 19 días hábiles. «Analizar» dijo «a tiempo». El
     lote escribió «GLOSA EXTEMPORÁNEA — 21 DÍAS HÁBILES»: cuando la glosa no trae
     los días ya contados de la hoja de Cartera, cuenta de lunes a viernes **sin
     quitar los festivos**.
   - **Les puso RE9501 y no RE9502.** La decisión de Yesid es RE9502 (CO-04), y es el
     que pone «Analizar». En el catálogo del mismo motor, RE9501 es de devolución
     extemporánea, no de glosa.
   - **El escrito no muestra las dos fechas.** Dice «han transcurrido 30 días
     hábiles» y nada más. El de «Analizar» sí las muestra.
   - **Contestó glosas que ya estaban cerradas.** A una levantada, a una anulada y a
     una duplicada oculta les escribió la respuesta de extemporánea, les puso código
     y las pasó a «respondida».
   - **Anotó como «fecha de decisión de la entidad» la fecha del clic.** La entidad
     no decidió nada ese día.
   - **A una que ya tenía texto de extemporánea y que la entidad ratificó** le cambió
     el texto por el de ratificada, pero le dejó el código RE9502.
   - **No dejó rastro.** 333 glosas cambiadas y ni un renglón en el registro de
     actividad: no se sabe quién, ni cuáles.
   - **Lo que sí hizo bien:** no pisó un escrito hecho a mano, respetó la que decía
     «NO APLICAR EXTEMPORANEIDAD», no mandó correos y, al repetir el clic, no cambió
     nada más.
   - **El gestor y el de solo consulta ven el botón.** El motor se lo niega, con dos
     avisos de error seguidos.
   - **Ojo:** esa misma pieza la usan el rescate de las 6 a. m., el lote de texto
     fijo y el piloto automático. Eso se sabe por lectura del programa; no se probó
     cada uno.
   - **Arreglo que se propone.** Que el lote use la misma cuenta de días, el mismo
     código y el mismo texto que «Analizar». Que solo toque glosas sin contestar. Que
     deje un renglón por glosa en el registro de actividad. Que primero muestre a
     cuáles se lo va a hacer. Y que el botón solo lo vea coordinación.

2. **«Copiar texto» se lleva los avisos internos junto con el escrito.**
   - **Cómo se vio.** Se copió el resultado y se leyó lo que quedó en el
     portapapeles: 3.443 letras. Después del escrito venían:
     - «Nota: Texto fijo del área, sin IA. Verificar antes de radicar ante la EPS.»;
     - «⛔ NO RADICAR TODAVÍA… Este documento argumenta, pero no prueba…»;
     - «⚠ ANTES DE RADICAR, LÉALO COMO EL AUDITOR DE LA ENTIDAD… Estos son los
       flancos por los que la entidad lo tumbaría…», con los cuatro flancos.
   - **Por qué importa.** Ese botón es para pegar la respuesta en el portal de la
     entidad. Quien pegue sin mirar le manda a la entidad las advertencias del
     hospital.
   - **Los otros caminos:**
     - «Imprimir / PDF radicable» corta el texto antes de la nota (por lectura del
       programa; no se imprimió);
     - el escrito bajado en texto y en `.md` trae los mismos avisos;
     - el PDF que se baja de la bandeja no trae los dos avisos, pero sí la nota
       «Verificar antes de radicar ante la EPS» y un pie que dice «Generado por IA
       GLOSAS SINAC SC — verificar antes de radicar», también cuando no hubo IA.
   - **Arreglo que se propone.** Que «Copiar texto» y las descargas lleven solo el
     escrito, con la misma limpieza del PDF radicable. Si el PDF de la bandeja se le
     manda a la entidad, quitarle también esa nota: lo dice Yesid.

3. **Lo que un gestor analiza a mano queda guardado sin gestor.**
   - **Cómo se vio.** Un gestor ficticio que no tenía glosas analizó una. Quedó
     guardada con su correo en «responsable», pero sin gestor. En su «Mis glosas»
     siguió con 0 y en su bandeja con 0. En el Mando, «sin gestor» subió de 12 a 13.
   - **Por qué importa.** Esa glosa no le aparece a quien la trabajó ni le cuenta en
     «por gestor» de Gestión.
   - **Arreglo que se propone.** Si la glosa no tiene gestor, que quede a nombre de
     quien la analizó.

4. **Con la IA caída, «Refinar con IA» dice que refinó y no cambió nada.**
   - **Cómo se vio.** Se pidió «hágalo más corto y agregue el número del contrato».
     El motor contestó bien, guardó una versión nueva, anotó «REFINAR_IA» en el
     registro de actividad con esa instrucción… y el texto era el mismo.
   - «Analizar», en cambio, avisa que no hay IA y no guarda.
   - **Arreglo que se propone.** Si la IA no contestó, decirlo y no guardar nada.

5. **Una glosa con dos códigos queda «respondida» con uno solo contestado** (sin IA).
   - **Cómo se vio.** Un texto con TA0201 por $ 10.000 y FA0701 por $ 20.000. Se
     guardó una sola glosa, con TA0201 y $ 10.000, en estado RESPONDIDA. El escrito
     avisa: «Los códigos FA0701 no pudieron procesarse automáticamente — responder
     manualmente». Los $ 20.000 no quedaron guardados.
   - Con IA no se pudo probar.
   - **Arreglo que se propone.** Si un código queda sin contestar, que la glosa no
     pase a respondida, y que se guarde el valor de los dos.

6. **El «valor aceptado» se lee con manga ancha.** Es plata que el hospital acepta.
   Sobre una glosa de $ 25.000:

   | Se escribió | Quedó aceptado |
   |---|---|
   | «5.000», «5,000», «$ 5.000», «5.000,00», «5 000» | $ 5.000 (bien) |
   | «cinco mil» | $ 5.000 (lo entiende) |
   | «5mil» | **$ 5** |
   | «1e4» | **$ 14** |
   | «0,5» | **50 centavos**, y la glosa quedó «parcialmente aceptada» |
   | «-5000» | **menos $ 5.000**, guardado así |
   | «25.000,01» | aceptación total, por un centavo más de lo glosado |
   | «cero», «no», «N/A», vacío | $ 0 (se defiende) |

   - **Arreglo que se propone.** Que acepte solo un número claro, de cero para
     arriba, y que pregunte cuando lo escrito no lo sea.

7. **Las fechas en el futuro pasan.** Radicada el 10-01-2027 y recibida el
   20-03-2027: la contestó como extemporánea. Un año mal digitado produce una
   «extemporánea».
   - **Arreglo que se propone.** No aceptar fechas después de hoy.

8. **Los PDF que no sirven se ignoran sin avisar.**
   - **Cómo se vio.** Un Word con nombre de PDF, un PDF vacío, un `.exe`, el PDF
     número 11 y uno de 16 MB. El análisis corrió y no dijo nada de ninguno. El motor
     lo anota solo en su registro interno.
   - Al escoger los PDF, la lectura previa sí dice «no es PDF», archivo por archivo.
   - Un PDF escaneado se lee con IA: cuesta (por lectura del programa).
   - **Arreglo que se propone.** Que el resultado diga qué archivos no se leyeron y
     por qué.

9. **«Pegar el correo de la entidad» deja peor el texto que pegarlo en la caja.**
   - **Cómo se vio.** El mismo correo ficticio, de las dos formas:
     - pegado en la caja: código TA0201 y $ 25.000;
     - por la opción: la caja quedó con un renglón en minúsculas, **sin el valor**, y
       al radicado «GLS-2026-00123» le quitó el «GLS-».
   - La ventana dice «La IA va a extraer…», y no usa IA.
   - **Arreglo que se propone.** Quitar la opción (la caja ya recibe el correo) o que
     deje el correo completo.

10. **Quién ve qué.**
    - **Al usuario de solo consulta el menú le muestra «Analizar glosa».** La
      pantalla abre completa, sale un aviso rojo de permiso al entrar, lo que pega
      no se reconoce y el motor le niega el análisis.
    - **Al gestor le sale «⚡ Preparar el día»**, que no puede usar (punto 1).
    - **Arreglo que se propone.** No mostrar lo que el rol no puede usar.

11. **«Guardar como Gold» lo puede usar cualquier gestor, sin filtro.** Las
    plantillas Gold son los ejemplos que la IA imita para ese código y esa entidad.
    - **Cómo se vio.** Un gestor guardó como Gold un texto fijo que la misma pantalla
      marcaba «NO RADICAR TODAVÍA». Quedó activa y con «$ 25.000 recuperados» que
      nadie ha recuperado. Se guardó otra vez y quedó repetida.
    - **Arreglo que se propone.** Que la apruebe coordinación, que no anote plata
      recuperada que no existe y que no deje repetir.

12. **Al entrar, el aviso de «lo que pasó desde su última visita» se cae.** No es
    solo de esta pantalla: pasa al abrir la página.
    - **Cómo se vio.** El motor contestó con error cada vez que entró el gestor de
      prueba. Falla justo cuando la persona tiene algo que vence en las próximas 24
      horas, que es cuando el aviso hace falta. La pantalla no dice nada: el aviso
      simplemente no sale.
    - Además cuenta con una regla propia, no con el reloj de Vencimientos, y dice
      «tuyas VENCIDAS».
    - **Arreglo que se propone.** Corregir la resta de fechas que lo tumba, usar el
      mismo reloj y tratar de «usted».

13. **Avisos que distraen y plata con otro formato.**
    - Mientras se trabaja salen avisos de «¡Un logro! 🎉 ¡Levantada la glosa de … por
      $10,620,000! Excelente defensa.». Salieron tres en menos de un minuto, de
      glosas de otras entidades.
    - La plata va con comas. En el resto del motor es «$ 10.620.000».
    - El saludo decía «151 por vencer» y la línea de arriba «153 vencen en 3 días o
      menos», al mismo tiempo. Parece que una cuenta las del gestor y la otra las de
      todos; no se comprobó.

14. **Textos en técnico y de «tú».**
    - «Borradores del Auto-Pilot — tablero», «El worker deja aquí lo que pasa sus
      reglas», «Detenidas por OCR», «En cuarentena»;
    - «Es idempotente — puede ejecutarlo varias veces sin problema»;
    - «Texto de glosa muy corto (0 chars, mínimo 20). Sugerencia: Incluye al menos…»;
    - «Usá PNG/JPG/WEBP/HEIC», «usa Ctrl+C manual»;
    - «plantilla GOLD»;
    - «Preguntarle a los PDF», sin IA, contesta «No se pudo contestar la pregunta en
      este momento» y no dice por qué.

15. **Menores.**
    - **En oscuro, el resultado queda en blanco.** La caja y las pastillas se
      oscurecen; las tarjetas del resultado no.
    - **Un número de factura sin «HUS» se toma como CUPS.** «Factura 991012» →
      «CUPS 991012».
    - **Con dos códigos, la caja muestra solo el primero** mientras se escribe.
    - **Cuatro preguntas por glosa** (factura, fechas, etapa y valor aceptado),
      también cuando las pastillas ya muestran la etapa y el valor. Es lo que se
      decidió el 10-09 («un dato a la vez, nada se supone a escondidas»). Se anota por
      si Yesid quiere que pregunte solo lo que falta.
    - **El análisis en lote por archivo** (una lista y un ZIP de PDF) existe en el
      motor y no tiene botón.

**Una pregunta, más que un defecto: ¿cuándo cuenta una glosa como contestada?** Hoy,
apenas se analiza. Queda en estado RESPONDIDA aunque la pantalla diga «antes de
radicar, complete» y aunque el gestor no haya pulsado «Marcar respondida». Ese botón
solo cambia el otro campo, el del flujo. Si alguien pega una glosa solo para ver qué
dice el motor, ya cuenta como contestada. Lo decide Yesid.

**Lo que solo se prueba con IA, y cuánto cuesta.**
- **Qué gasta IA:**
  - analizar cualquier glosa que no sea de texto fijo: soportes, facturación,
    pertinencia, autorizaciones, o un texto sin código;
  - «Refinar con IA», «Preguntarle a los PDF» y «Auditar»;
  - «Foto de la glosa»;
  - leer un PDF escaneado;
  - «Pensar a fondo» y, para administración, «Lectura PDF avanzada» (la pantalla
    dice que es de pago y cuesta de 3 a 5 veces más).
- **Cuánto cuesta cada análisis no se puede saber desde aquí.** El motor del PC lo
  anota en cada llamada: lo dice el renglón 10 del comando de abajo, con sus
  registros de verdad.
- **Sigue pendiente la prueba con IA del 10-11:** analizar en el PC 3 glosas reales
  de entidades distintas y grabarlas (`tools/grabar_caso_real.py --salida`). Son 3
  análisis; el costo es 3 veces el promedio de ese renglón. Se hace con la orden de
  Yesid.

**Para ver en el PC (los dos solo leen).** En PowerShell, con la sesión normal, sin
ser administrador. No cambian nada del motor ni de la base. Muestran solo cuentas: ni
pacientes, ni facturas, ni nombres. Tardan unos segundos. El primero se probó aquí
contra la copia.

```
cd C:\motor-glosas\repo
@'
import os, sqlite3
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
SIN_GESTOR = "coalesce(trim(auditor_email),'')='' and coalesce(trim(gestor_nombre),'')=''"
q("1. glosas sin gestor que alguien analizo a mano, por estado:", "select estado, count(*), round(sum(valor_objetado)) from historial where " + SIN_GESTOR + " and coalesce(trim(responsable),'')<>'' group by 1 order by 2 desc")
q("2. texto fijo puesto en lote: tipo | codigo de respuesta | glosas:", "select modelo_ia, codigo_respuesta, count(*) from historial where modelo_ia like 'pre-analisis/texto_fijo%' group by 1,2 order by 3 desc")
q("3. de esas, por estado de hoy:", "select estado, count(*) from historial where modelo_ia like 'pre-analisis/texto_fijo%' group by 1 order by 2 desc")
q("4. extemporaneas del lote contadas por el motor, sin los dias de la hoja de Cartera | de esas, entre 21 y 23 dias:", "select count(*), sum(instr(dictamen,' 21 D')>0 or instr(dictamen,' 22 D')>0 or instr(dictamen,' 23 D')>0) from historial where modelo_ia like 'pre-analisis/texto_fijo/EXTEMPORANEA' and coalesce(dias_radicacion_dgh,0)=0")
q("5. extemporaneas por codigo de respuesta (todas):", "select codigo_respuesta, count(*) from historial where upper(coalesce(dictamen,'')) like '%NO ACEPTA GLOSA EXTEMPOR%' group by 1 order by 2 desc")
q("6. con valor aceptado negativo | con aceptado mayor que lo glosado:", "select sum(valor_aceptado < 0), sum(valor_aceptado > valor_objetado + 1) from historial")
q("7. con fecha de radicacion o de recepcion en el futuro:", "select count(*) from historial where fecha_recepcion > datetime('now','+1 day') or fecha_radicacion_factura > datetime('now','+1 day')")
q("8. con el aviso de codigos que no se pudieron procesar, por estado:", "select estado, count(*) from historial where dictamen like '%no pudieron procesarse autom%' group by 1 order by 2 desc")
q("9. veces que se uso Refinar (y la ultima) | plantillas Gold: todas | con plata recuperada anotada | repetidas:", "select (select count(*) from audit_log where accion='REFINAR_IA'), (select max(timestamp) from audit_log where accion='REFINAR_IA'), (select count(*) from plantillas_gold), (select sum(valor_recuperado>0) from plantillas_gold), (select count(*)-count(distinct glosa_origen_id) from plantillas_gold where glosa_origen_id is not null)")
q("10. llamadas a la IA de los ultimos 30 dias: proveedor | modelo | llamadas | costo en dolares | costo promedio:", "select proveedor, modelo, count(*), round(sum(cost_usd),2), round(avg(cost_usd),4) from ai_calls where creado_en >= datetime('now','-30 day') group by 1,2 order by 3 desc")
print("11. IA configurada: groq", bool(cfg.groq_api_key), "| anthropic", bool(cfg.anthropic_api_key), "| gemini", bool(cfg.gemini_api_key), "| la principal es", cfg.primary_ai)
print("12. piloto automatico encendido:", os.environ.get("AUTO_PILOT_ENABLED", "(sin poner)"))
'@ | .\venv\Scripts\python.exe -
```

- **Qué dice cada renglón.**
  - El 1: el tamaño del punto 3.
  - Del 2 al 5: lo que ha hecho el lote de texto fijo (punto 1): cuántas con RE9501,
    cuántas cerradas tocó y cuántas extemporáneas contó él mismo cerca del borde.
    Esas últimas son las que habría que volver a contar con festivos.
  - El 6 y el 7: valores y fechas raros que ya estén guardados (puntos 6 y 7).
  - El 8: glosas con un código sin contestar (punto 5).
  - El 9: si «Refinar» y «Gold» se usan.
  - El 10: cuánto cuesta cada llamada a la IA, con los registros del PC.
  - El 11 y el 12: «True» o «False». No muestra ninguna clave.

- **Si el aviso de la última visita se está cayendo allá** (punto 12). Cuenta las
  veces que el motor anotó ese error y muestra la última. Si el archivo es grande
  puede tardar un minuto.

```
cd C:\motor-glosas\repo
$e = @(Select-String -Path .\data\servidor.log -Pattern '\[500\] GET /usuarios/yo/digest')
"veces: " + $e.Count
if ($e.Count) { $u = $e[-1].Line; $u.Substring(0, [Math]::Min(220, $u.Length)) }
```

**¿Se queda o se va?** *(Lo propone Claude; decide Yesid, P-196.)*
- **La pantalla se queda:** es el corazón del motor, y el análisis de una glosa está
  bien hecho.
- **«⚡ Preparar el día»:** apagarlo mientras se corrige (punto 1). Es el que más
  daño puede hacer: contesta muchas glosas de un clic con una regla que no es la del
  área.
- **Se propone quitar:** «Pegar el correo de la entidad» (punto 9).
- Ninguno se quita sin que Yesid lo diga (PN-04).

#### PENDIENTE

- **Los quince puntos.** No se tocó nada: es la evaluación. Yesid dice cuáles se
  arreglan.
- **P-196** (registro de decisiones): «Preparar el día», qué hacer con lo que ya
  contestó, cuándo cuenta una glosa como contestada, de quién queda la que se analiza
  a mano, quién aprueba una plantilla Gold y si el PDF de la bandeja se le manda a la
  entidad.
- **Probar en el PC** (mandamiento 12): los dos comandos de arriba.
- **La prueba con IA** de 3 glosas reales, con la orden de Yesid (viene del 10-11).
- **P-195** («Configuración») y el PR #1136 siguen esperando.

#### LO QUE SIGUE

- Con el visto bueno de Yesid, los arreglos. Orden propuesto: primero lo que puede
  hacer daño (1 y 2), después lo que guarda mal (3 a 7) y al final lo demás.
- Del menú quedan sin probar: Auditoría, Papelera, Expediente, Sugerencias y
  Diagnóstico (grupo «Administración»), y Pre-auditoría antes de facturar y Salud
  Total (grupo «En prueba»).

#### CHANGELOG

- Sin cambios de código. Solo esta nota y la pregunta P-196 en
  `docs/DECISIONES_DEL_AUDITOR.md`.
- La prueba se hizo con archivos sueltos fuera del repositorio (la copia de la base,
  el motor de prueba y los guiones de las llamadas y de los clics). No se versionan.
