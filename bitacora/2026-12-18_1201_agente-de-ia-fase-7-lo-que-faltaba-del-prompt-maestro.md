### Agente de IA, Fase 7: lo que faltaba del prompt maestro (18-12)

Yesid, el 18-12: «de lo que le habia pedido ya esta todo echo?». Se revisó el «PROMPT
MAESTRO — AGENTE DE IA DEL MOTOR DE GLOSAS HUS» contra el código y faltaban cinco cosas.
Las cinco quedaron hechas en la rama `opencode/agente-fase-7`, encima de la de velocidad
(`opencode/motor-mas-rapido`):

1. **El tono se configura.** El código del agente decía «conciliador» fijo, y el prompt
   pide lo contrario (sección 11). Ahora sale de `AGENTE_TONO` en el `.env` del PC
   (`conciliador`, `neutral` o `firme`, los tres de «Analizar glosa»). Si no está, el agente
   usa el mismo tono con que re-analiza el motor. En una ratificación el motor ya escribe
   firme. Lo que no se configura es que el agente defienda: aceptar es de una persona
   (MG-25). Cada trabajo anota en su paso de redacción con qué tono escribió.
2. **La clave de idempotencia** (sección 18). Antes, si la pantalla no alcanzaba a recibir
   la respuesta y la persona volvía a oprimir «Tomar la siguiente glosa», el agente tomaba
   *otra* glosa y gastaba otra vez la IA. Ahora la pantalla manda una clave con cada pedido
   y la guarda hasta que el motor contesta. Un pedido repetido devuelve el mismo trabajo:
   «Ese pedido ya se hizo» o «Ese pedido ya está corriendo». La clave es de cada persona:
   la de otra no le devuelve nada.
   - En la revisión de la rama, antes de la batería, salió un hueco. Las rutas del agente
     corren «por detrás» con un trabajo por persona, y el pedido repetido mientras el
     primero seguía corriendo recibía «Usted ya tiene un trabajo pesado corriendo» antes
     de llegar a mirar la clave. La pantalla perdía la respuesta del primero.
   - Ahora la capa de «por detrás» también mira la clave. Con la misma clave, el pedido se
     engancha a ese trabajo, siga corriendo o ya haya terminado, y la pantalla baja su
     respuesta.
   - Lo mismo cuando dos pedidos iguales llegan casi a la vez: queda un solo trabajo, y el
     segundo recibe el del primero, no el 409 ni «no hay glosas».
3. **`POST /agente/glosas/{glosa_id}/analizar`**, el nombre que pide el prompt (sección
   17). Hace lo mismo que «preparar», por detrás y con los mismos permisos. La pantalla
   usa la nueva, y las de siempre siguen.
4. **Los tokens de cada paso** (sección 3.13). El paso que escribe el borrador guarda los
   tokens de la IA que gastó, de Claude y de Groq, que es la principal del motor. Los
   suman los dos puntos por donde pasa cada llamada. Un paso que no llamó a la IA queda
   sin dato, no en cero, porque cero diría que llamó y no gastó nada.
5. **El redactor recibe lo que el agente comprobó** (sección 11). Antes de redactar, el
   agente arma sus argumentos con lo que leyó: plazo, contrato, tarifa, soportes, normas
   vigentes y precedentes. Se los pasa al análisis del motor, del más fuerte al más
   débil, para que el escrito no los contradiga. Van al final del pedido a la IA, hasta
   2.500 letras, y solo cuando pide el agente: el análisis de siempre no cambia (lo prueba
   el análisis completo con la IA de mentira, con y sin plan).

Las pruebas son 37 en `tests/test_services/test_agente_fase7.py` y 4 en
`tests/test_api/test_por_detras.py` (el pedido repetido mientras corre). Con las de las
fases 0 a 6, las de «por detrás», la del esquema de la base y las de calidad: 789 de 789. El contrato congelado de
«analizar» se volvió a grabar: el único cambio es el campo nuevo `plan_del_agente` del
`GlosaInput`, que solo llena el agente.

**De paso: el CI de GitHub volvió a correr y se caía antes de la primera prueba.**
El 18-12, al abrir el PR #1572, GitHub sí corrió el CI: ya no salió el aviso del cobro.
Ruff y pip-audit pasaron, pero las cuatro partes de las pruebas cayeron en el paso que
prepara las herramientas. El navegador de las pruebas se bajaba como administrador y
quedaba en la carpeta del administrador (`/root/.cache`), mientras las pruebas lo
buscaban en la del usuario que corre (`/home/runner/.cache`). Nunca se había visto
porque desde septiembre el CI no corría.

Importa por el autodespliegue del PC: un rojo que sí corrió (no el del cobro) hace que
la pasada automática de cada 5 minutos NO aplique lo fusionado. Con `YA` se aplica
igual. Quedó arreglado aquí: las bibliotecas del sistema se piden como administrador y
el navegador se baja como el usuario que corre las pruebas. El arreglo tiene su prueba,
que falla con el script de antes.

Con eso corrieron en GitHub las pruebas completas, por primera vez desde septiembre, y
salieron dos más que solo caían allá. Dependían del orden en que el disco lista los
archivos, y la causa de fondo era el reconocimiento de la auditoría. Quedó ordenando por
nombre, como NTFS en el PC; el detalle está en la bitácora de la velocidad (#1572). El
18-12 el CI de GitHub pasó completo en verde en el #1572 y en este PR, y Yesid fusionó el
#1572 a las 2:00 p. m.

#### PENDIENTE

- La batería completa de esta rama y su PR, cuando el de velocidad esté listo (G-77).
- P-342 (reparaciones automáticas del agente) y P-341 (`AGENTE_MODO=completo`): las decide
  Yesid. El primer lote real (Dispensario, 18-12) dejó 8 de 13 frenadas por el motor.
- Que Groq también deje su fila en `ai_calls` (hoy solo Claude, porque es la que cuesta
  plata y tiene tope del mes). Los tokens de cada paso del agente ya cuentan los dos.
- Desde el 18-12 el CI de GitHub corre de verdad y la regla «Proteger motor-glosas» se
  cumple: sin sus 4 revisiones en verde, GitHub no deja fusionar. Cada PR y cada fusión
  gastan minutos de GitHub. Una prueba que solo caiga allá se arregla de raíz, como las
  de este día.

#### LO QUE SIGUE

- Probar en el PC, con el motor desplegado: un lote pequeño con el agente, mirar en el
  trabajo el paso «redactar_dictamen» (tono y tokens) y comparar el escrito con uno de
  antes.
- Si Yesid quiere otro tono para el agente, va `AGENTE_TONO=firme` (o `neutral`) en el
  `.env` del PC.

#### CHANGELOG

- `app/services/agente/config.py`: `TONOS`, `MODO_RESPUESTA` (MG-25) y `tono()` con
  `AGENTE_TONO`. `herramientas.redactar_dictamen(ctx, plan="")` usa los dos y pasa el plan
  al re-análisis; `_resumen_redaccion` anota el tono.
- `app/core/cuenta_de_tokens.py` (nuevo): la cuenta de tokens de un trabajo (`ContextVar`).
  Suman ahí `gasto_de_claude.anotar` (Claude) y `GlosaService._llamar_groq_con_retry`
  (Groq, con el `usage` de su respuesta); `ejecutor.Ejecutor.correr` abre una cuenta por
  paso y guarda `tokens_entrada` y `tokens_salida`.
- Idempotencia: `agente_trabajos.clave_idempotencia` + índice único parcial
  `ux_agente_trabajos_clave` (persona y clave) en el modelo y en la migración
  `alembic/versions/agente_clave_18122026_clave_de_idempotencia.py`;
  `repositorio.reclamar(..., clave=)` y `repositorio.el_de_la_clave`;
  `orquestador._lo_ya_pedido`, `preparar_glosa(..., clave=)` y
  `preparar_siguiente(..., clave=)`.
- La capa de «por detrás»: `app/services/por_detras.py` guarda la clave en cada trabajo
  (`Trabajo.clave`, `nuevo(..., clave=)`) y la busca (`el_de_la_clave`, también los ya
  terminados); `app/core/por_detras.py` engancha el pedido repetido a ese trabajo antes del
  cupo de uno por persona, y también cuando el cupo lo frena (`_sin_cupo`). La regla de la
  clave es una sola, `PATRON_DE_LA_CLAVE`, para la capa y para la cabecera de la ruta.
  `orquestador._preparar_glosa` contesta con el trabajo de la clave cuando el índice único
  frena el segundo, y `preparar_siguiente` ya no sigue con la próxima glosa.
- `app/api/routers/agente_bandeja.py`: cabecera `Idempotency-Key` en las dos rutas y
  `router_glosas` con `POST /agente/glosas/{glosa_id}/analizar` (la misma función que
  «preparar»); incluida en `app/arranque/rutas.py` y en `RUTAS_SIEMPRE_POR_DETRAS`.
- `static/v2/v2-base.js`: `api()` acepta `opts.cabeceras`. `static/v2/v2-agente.js`: una
  clave por pedido, guardada hasta que el motor contesta, y la ruta nueva.
- `app/services/agente/argumentos.py`: `para_el_redactor`. `orquestador._preparar` arma el
  plan antes de redactar. `GlosaInput.plan_del_agente` (`app/models/schemas.py`),
  `_reanalizar_impl(..., plan_del_agente=)` (`app/api/routers/glosas.py`) y el bloque al
  final del pedido en `glosa_service._el_pedido_de_la_ia`.
- `tests/golden/contrato_de_analizar.json`: grabado otra vez (solo el campo nuevo).
- `scripts/preparar_entorno_pruebas.sh`: con sudo, primero `playwright install-deps
  chromium` como administrador y después `playwright install chromium` como el usuario
  (antes, `sudo ... install --with-deps chromium` dejaba el navegador en `/root/.cache`).
  `tests/test_tools/test_preparar_entorno_pruebas.py`: un node, un npm, un id y un sudo
  de mentiras, y la clase `TestElNavegadorQuedaParaQuienCorreLasPruebas`.
- Documentos: `docs/PLAN_AGENTE_BANDEJA.md` (Fase 7),
  `docs/GUIA_PRUEBA_PILOTO_AGENTE_BANDEJA.md` (sección 10), `PROYECTO.md` (módulo 19).
