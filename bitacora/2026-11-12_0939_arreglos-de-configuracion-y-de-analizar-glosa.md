### Los arreglos de «Configuración» y de «Analizar glosa» (12-11)

**Lo que pidió Yesid el 12-11-2026:** «dale, arregle todos y siga con el siguiente
botón». Antes mandó lo que contestaron en el PC las dos consultas que solo leen. Aquí
están los arreglos de los trece puntos de «Configuración» y de los quince de «Analizar
glosa» (notas del 11-11). La prueba del botón siguiente, «Auditoría», va en su propia
nota.

**Cómo se comprobó.**
- Con pruebas automáticas nuevas, que primero se vieron fallar con el motor de antes.
- En vivo, en una copia con datos **ficticios** (7.910 glosas y 76 cuentas
  inventadas), como administración, coordinación, gestor y consulta. Sin IA: no se
  gastó nada.
- **La batería completa del motor: VERDE**, con 27.524 pruebas y las 297 del juego
  dorado, en 12 minutos. La primera vez salió en ROJO (abajo).
- **Falta probarlo en el PC**, con los datos de verdad (mandamiento 12). Al final
  está el comando.

#### «Analizar glosa»

| Punto de la prueba | Cómo quedó |
|---|---|
| 1. «⚡ Preparar el día» contestaba con otra regla | Se corrigió, no se apagó (detalle abajo). |
| 2. «Copiar texto» se llevaba los avisos internos | Copia solo el escrito. Las descargas en texto, igual. |
| 3. Lo que analiza un gestor quedaba sin gestor | Queda a su nombre, si la glosa no tenía gestor. |
| 4. «Refinar con IA» decía que refinó sin IA | Dice que la IA no está y no guarda nada. |
| 5. Dos códigos, uno sin contestar, y «respondida» | Queda «en revisión». La suma de los valores se probó y se quitó (abajo). |
| 6. El valor aceptado se leía con manga ancha | Solo números claros. «5mil» se pregunta. |
| 7. Las fechas en el futuro pasaban | No se reciben fechas de después de hoy. |
| 8. Los PDF que no servían se ignoraban callados | El resultado dice cuál no se leyó y por qué. |
| 9. «Pegar el correo» dejaba peor el texto | Se quedó (PN-04) y deja el correo completo en la caja. |
| 10. Quién ve qué | Consulta ya no ve «Analizar». El gestor, tampoco «Preparar el día». |
| 11. «Guardar como Gold» sin filtro | La guarda coordinación, sin plata inventada y sin repetir. |
| 12. El aviso de la última visita se caía | Ya no se cae y cuenta con el reloj de Vencimientos. |
| 13. Avisos que distraen y plata con comas | Cada logro sale una vez; la plata va «$ 10.620.000». |
| 14. Textos en técnico y de «tú» | Pasados a español claro y a «usted». |
| 15. Menores | Dos arreglados; tres se dejaron (abajo). |

**«Preparar el día», el más delicado.**
- Cuenta los días con festivos, como «Analizar».
- A la extemporánea le pone RE9502 (CO-04), no RE9501.
- El escrito lleva las dos fechas cuando la glosa las trae.
- No toca glosas levantadas, aceptadas, conciliadas, anuladas ni ya radicadas.
- Deja un renglón por glosa en el registro de actividad, a nombre de quien lo pulsó.
- Primero dice a cuántas se lo pondría, y pide confirmar. En la copia dijo: «Se le
  pondría el texto fijo a 32 glosa(s) y se marcarían respondidas 11». Antes, en esa
  misma copia, cambió 333 sin avisar.
- Solo lo ven coordinación y administración.

**El código de la extemporánea.** El PC mostró 1.919 extemporáneas sin código de
respuesta guardado. Esas las escribe la importación de la recepción, que no guarda el
código.
- Antes: el Formato DGH les ponía RE9901, y al robot le llegaba el código vacío.
- Ahora: los dos les ponen **RE9502**, leyéndolo del escrito. Lo mismo con la
  ratificada y RE9901.
- No se tocó ninguna glosa guardada. Un código guardado le dice al motor que una
  persona ya decidió esa glosa, y por eso no se escribió en bloque.

**Los festivos de 2027 y 2028.** La lista vieja que usa «Analizar» tenía seis festivos
de 2027 mal puestos. Se cambiaron por los que calcula el motor. Estaba anotado desde
el 08-09 como «para decidirlo aparte».

**Lo que se dejó como estaba, y por qué.**
- **El resultado en modo oscuro sigue en papel claro.** La nota del 11-11 lo marcó
  como defecto, y fue un error de Claude: Yesid lo aprobó así el 06-10-2026, porque
  con fondo oscuro el escrito no se leía.
- **«Preguntarle a los PDF» ya decía por qué no contestaba.** La nota decía que no.
  Se volvió a probar: debajo de la frase sale «La inteligencia artificial no está
  configurada en este motor. Avísele al administrador». No había nada que arreglar.
- **Las cuatro preguntas por glosa** son la decisión del 10-09.
- **El análisis en lote por archivo** sigue sin botón.
- **«Cinco mil», en letras, ya no se recibe como valor aceptado.** Antes lo entendía.
  Es parte de «solo números claros»; si Yesid lo quiere de vuelta, se pone.
- **El valor de una glosa con varias causales no se suma. Fue un error de la
  propuesta de Claude.** La nota del 11-11 proponía «que se guarde el valor de los
  dos», y así se hizo primero. La batería lo frenó con una glosa de verdad que el
  motor tiene grabada, la GL-4966 de COOSALUD: el renglón vale $ 157.659 y trae tres
  causales sobre el mismo examen, de $ 157.659, $ 40.659 y $ 157.659. Sumadas daban
  $ 355.977: más del doble de lo glosado. Las causales de un mismo servicio se pisan.
  - Se quitó la suma. El motor guarda lo que guardaba: el total si la glosa lo trae
    escrito y, si no, el valor que lee (el primero o el mayor).
  - Sí quedó lo otro del punto 5: con un código sin contestar, la glosa queda «en
    revisión» y no «respondida».
  - Qué guardar cuando la glosa no dice su total lo decide Yesid (P-199.9).

#### «Configuración»

| Punto de la prueba | Cómo quedó |
|---|---|
| 1. Una cuenta borrada volvía sola, con clave fácil | Ya no vuelve. La clave inicial es al azar. |
| 2. «Borrar todo» | Apagado y fuera de la pantalla. |
| 3. Borrar una cuenta dejaba sus glosas sin dueño | Se desactiva, y dice cuántas glosas tiene. |
| 4. «Enviar alertas vencimiento» | Apagado y fuera de la pantalla. |
| 5. «Rellenar datos antiguos» | Apagado y fuera de la pantalla. |
| 6. La llave de larga duración no dejaba rastro | Queda anotada, y no se da a administración. |
| 7. Coordinación veía botones que no podía usar | Cada rol ve lo que puede usar. |
| 8. Lo personal estaba donde el gestor no entra | «Mi cuenta», para todos. |
| 9. Vacaciones: aceptaba lo que no debía | Solo a un gestor activo; no periodos pasados. |
| 10. Reglas flojas de clave y de correo | Una sola regla de clave; el correo se revisa. |
| 11. La lista sin buscador | Buscador, inactivas aparte y rol de una lista. |
| 12. Textos en técnico y en inglés | Pasados a español claro. |
| 13. Menores | Arreglados (abajo). |

**La pantalla ahora son dos pestañas.**
- **«Mi cuenta»**, para todos los roles: el tema, los sonidos, los atajos de texto,
  las vacaciones y la doble clave.
- **«Usuarios»**, para coordinación y administración: crear una cuenta (solo
  administración) y la lista.
- Lo que era solo de administración pasó a **«Diagnóstico»**: «Por qué la confianza
  no sube», los conteos y la llave del programa de soportes.

**Las cuentas.**
- **La «X» ahora es «Desactivar».** La cuenta no puede entrar, pero no se borra: sus
  glosas siguen teniendo dueño. Antes de desactivar dice, por ejemplo, «Tiene 881
  glosas a su nombre, y 430 sin contestar ($ 353.832.214)», y pregunta a qué gestor se
  le pasan. Las inactivas se ven marcando una casilla, y se pueden volver a activar.
- **Coordinación puede desactivar y activar**, menos las cuentas de administración.
  Nadie se desactiva a sí mismo.
- **Al cambiar el correo de una cuenta, sus glosas pasan al correo nuevo.**
- **Las cuentas del equipo ya no vuelven solas.** El motor las crea solo en una base
  nueva. Se vio en vivo: la copia tenía 76 cuentas, se arrancó el motor y siguió con
  76. Antes le agregaba 24.
- **La clave inicial es al azar y no la conoce nadie.** Para que la persona entre,
  administración le pone una con «Clave», y el motor le pide cambiarla al entrar.
- **Una sola regla de clave:** mínimo 8, con una letra y un número. «123456» ya no
  pasa. «a@b» ya no pasa por correo.
- **El rol se escoge al crear la cuenta**, de una lista con los nombres del menú:
  Gestor, Coordinación, Administración y Consulta.

**Los tres botones apagados.** Se quitaron de la pantalla, y si alguien llama al motor
por detrás, contesta por qué están apagados y no hace nada.
- **«Borrar todo».** En el PC se usó cinco veces, la última el 09-09, antes de la
  carga de verdad. Hoy esa base es el trabajo del área.
- **«Rellenar datos antiguos».** En el PC nunca se usó.
- **«Enviar alertas vencimiento».** En el PC nunca se usó. Escogía por un color
  guardado: de las 2.426 glosas guardadas en rojo o negro allá, 2.260 ya estaban
  respondidas. Los avisos de plazo que sí cuentan bien están en «Vencimientos».

**Menores.**
- El resumen de usuarios cuenta la doble clave de quien la **activó**, no de quien
  solo empezó a configurarla.
- El aviso de administración ya no dice que la doble clave es obligatoria: dice que se
  recomienda. El motor no obliga.
- El número del escritorio remoto se recibe con espacios, como lo muestra el programa.
- El pedido del código al entrar dice «Código de su celular», no «Código 2FA».

#### Lo que frenó la batería

La primera corrida completa salió en **ROJO: 11 fallas de 27.460**. No se subió nada
hasta arreglar la causa de cada una y repetirla entera.

| Fallas | Qué era | Qué se hizo |
|---|---|---|
| 3 | El valor de la glosa con varias causales: se estaba guardando la suma. Una de las tres pruebas es de una glosa de verdad (GL-4966). | Se quitó la suma (arriba) y queda la pregunta P-199.9. |
| 1 | El bot del semáforo lleva adentro una copia del programa de los festivos, y no se había vuelto a armar. | Se volvió a armar. |
| 5 | Pruebas viejas que vigilaban cosas que Yesid pidió cambiar: el menú con «Mi cuenta», los dos botones apagados, «Guardar como Gold» para el gestor, y dos frases. | Se pusieron al día. El aviso del cambio de rol volvió a decir «El rol NO se cambió». |
| 2 | Dos pruebas de navegador en las que el recorrido de bienvenida tapaba el botón «Analizar». Es una carrera de tiempos de la propia prueba, que con el equipo cargado se pierde; no es de estos cambios. | La prueba ya no deja arrancar el recorrido. |

La lección es la del mandamiento 12: la suma se había probado con una glosa inventada
y pasaba; la glosa de verdad mostró que estaba mal.

Después se repitió dos veces, y las dos salieron en VERDE:
- con los arreglos solos: 27.461 pruebas;
- ya juntos con lo que otro chat fusionó ese mismo día (los PR #1137 y #1138):
  27.524 pruebas. Esa es la que cuenta, porque es lo que se sube.

#### Lo que mostró el PC, y lo que falta saber

- **6 cuentas de gestor nunca han cambiado la clave que les pusieron.** Si es la
  inicial de antes, se deduce del correo. Conviene ponerles una nueva con «Clave», o
  desactivar las que no se usan (P-199.1). Claude no ve cuáles son.
- **Las 4 glosas sin dueño** son de una cuenta borrada el 28-09, un minuto después
  del clic de «Auto-balancear». Están respondidas.
- **Ninguna cuenta tiene doble clave.** Tampoco las tres de administración.
- **2.931 glosas respondidas sin gestor** ($ 919.695.646). La consulta las llamó
  «analizadas a mano», y eso no es seguro: el dato que se miró también lo llenan
  otros caminos del motor. El comando de abajo dice qué son (P-199.2).
- **En 30 días hubo 126 llamadas a la IA de pago: US$ 12,83**, a diez centavos cada
  una. G-24 dice que no se gasta en IA de pago hasta que el motor funcione al 100 %.
  Pueden ser las baterías que Yesid ordenó; no se comprobó (P-199.7).

**Para ver en el PC (solo lee).** Después de fusionar y de que el motor se actualice.
En PowerShell, con la sesión normal, sin ser administrador. No cambia nada. Muestra
solo cuentas: ni pacientes, ni facturas, ni nombres. Tarda unos segundos. Se probó
aquí contra la copia.

```
cd C:\motor-glosas\repo
@'
import sqlite3
from collections import Counter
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
SIN = "coalesce(trim(h.auditor_email),'')='' and coalesce(trim(h.gestor_nombre),'')='' and coalesce(trim(h.responsable),'')<>''"
q("1. las contestadas sin gestor: por el rol de quien quedo en 'responsable' | glosas | personas distintas:", "select coalesce(u.rol,'(no es una cuenta)'), count(*), count(distinct lower(trim(h.responsable))) from historial h left join usuarios u on lower(u.email)=lower(trim(h.responsable)) where " + SIN + " group by 1 order by 2 desc")
q("2. de esas, por como se escribio la respuesta:", "select coalesce(h.modelo_ia,'(sin dato)'), count(*) from historial h where " + SIN + " group by 1 order by 2 desc limit 8")
q("3. de esas, por mes de cargue | con fecha de radicado:", "select substr(h.creado_en,1,7), count(*), sum(h.radicado_en is not null) from historial h where " + SIN + " group by 1 order by 1")
EXT = "upper(coalesce(dictamen,'')) like '%NO ACEPTA GLOSA EXTEMPOR%' and coalesce(trim(codigo_respuesta),'')=''"
q("4. las extemporaneas sin codigo guardado: como se escribieron | estado | glosas:", "select coalesce(modelo_ia,'(sin dato)'), estado, count(*) from historial where " + EXT + " group by 1,2 order by 3 desc limit 8")
try:
    from app.services.codigo_de_respuesta import del_texto_fijo
    cuenta = Counter(del_texto_fijo(d or "") or "(ninguno)" for (d,) in c.execute("select dictamen from historial where " + EXT))
    print("5. el codigo que hoy les pone el motor al armar el Formato DGH y al mandarlas al robot:", dict(cuenta))
except Exception as e:
    print("5. NO SE PUDO (el motor del PC todavia no tiene el arreglo del 12-11):", e)
q("6. sobrantes de los borrados viejos, pegados a glosas de otro numero: comentarios | notas privadas | versiones de escrito:", "select (select count(*) from comentarios_glosa x join historial h on h.id=x.glosa_id where x.creado_en < h.creado_en), (select count(*) from notas_privadas x join historial h on h.id=x.glosa_id where x.creado_en < h.creado_en), (select count(*) from dictamen_versiones x join historial h on h.id=x.glosa_id where x.creado_en < h.creado_en)")
q("7. renglones del registro de actividad anteriores a la glosa que nombran:", "select count(*) from audit_log a join historial h on h.id=a.registro_id where a.tabla in ('glosas','historial') and a.timestamp < h.creado_en")
q("8. cuentas que nunca han cambiado la clave que les pusieron, por rol | con glosas a su nombre:", "select u.rol, count(*), sum((select count(*) from historial h where lower(trim(h.auditor_email))=lower(u.email))>0) from usuarios u where u.must_change_password=1 group by 1")
q("9. llaves de larga duracion generadas (desde el 12-11 quedan anotadas):", "select count(*), max(timestamp) from audit_log where accion='LLAVE_DE_INTEGRACION'")
'@ | .\venv\Scripts\python.exe -
```

- **Qué dice cada renglón.**
  - Del 1 al 3: qué son las 2.931 respondidas sin gestor. Quién quedó anotado, cómo se
    escribió la respuesta y de qué mes son.
  - El 4 y el 5: las 1.919 extemporáneas. El 5 tiene que decir `{'RE9502': 1919}`, o
    el número que haya ese día. Si dice «NO SE PUDO», el motor todavía no se ha
    actualizado.
  - El 6 y el 7: si de los cinco «Borrar todo» de antes quedaron comentarios, notas o
    renglones pegados a glosas que hoy son otra factura (punto 2 de «Configuración»).
  - El 8: las cuentas que siguen con la clave que les pusieron.
  - El 9: tiene que decir 0, hasta que alguien genere una llave.

- **El aviso de la última visita.** El comando del 11-11 para contar cuántas veces se
  caía en el PC sigue sirviendo (está en la nota de «Analizar glosa»). Después de
  actualizar, no debe subir más.

#### PENDIENTE

- **Probarlo en el PC** (mandamiento 12): el comando de arriba, y abrir
  «Configuración» con una cuenta de administración y otra de gestor.
- **P-199** (registro de decisiones), lo que decide Yesid. Por unas horas se llamó
  P-197; otro chat tomó ese número primero y esta pasó a P-199:
  - las 6 cuentas que nunca han cambiado la clave;
  - las 2.931 respondidas sin gestor;
  - si se guarda el código en las 1.919 extemporáneas;
  - si la «FECHA DOCUMENTO DGH» es el día en que se notificó la glosa;
  - la nota «Verificar antes de radicar ante la EPS» del PDF y del Excel radicables;
  - si se usan la llave de larga duración y el escritorio remoto;
  - las 126 llamadas a la IA de pago;
  - qué valor se guarda en una glosa pegada a mano con varias causales y sin total.
- **Siguen abiertas de antes:** cuándo cuenta una glosa como contestada (P-196.2) y la
  prueba con IA de 3 glosas reales (P-196.7).
- **El Word de la guía de uso** está atrás desde el 10-11. La guía en texto sí está al
  día, con dos figuras nuevas de «Configuración».
- **Las figuras de «Analizar glosa»** de la guía no se volvieron a tomar: ahí cambiaron
  textos y qué botones ve cada rol.

#### LO QUE SIGUE

- La prueba de «Auditoría» ya está, en su nota
  (`2026-11-12_0959_prueba-y-error-de-auditoria.md`): 5 de 10, doce puntos (P-198).
- Sigue la «Papelera». Al probar «Auditoría» se le encontraron dos defectos: uno se
  arregló de una vez («Restaurar» fallaba en las glosas ya trabajadas) y el otro
  queda para su ronda (al borrar una glosa se pierde lo que cuelga de ella).
- Después: Expediente, Sugerencias y Diagnóstico, y los dos de «En prueba».

#### CHANGELOG

- **Servicios nuevos:** `app/services/cuentas.py` (las reglas de las cuentas),
  `app/services/desde_la_ultima_visita.py` (el aviso al entrar) y
  `app/services/codigo_de_respuesta.py` (el código de un texto fijo, leído del escrito).
- **«Preparar el día» y el texto fijo en lote:** `app/services/texto_fijo_detector.py`,
  `app/services/texto_fijo_batch.py`, `app/api/routers/autopilot.py`.
- **Extemporánea con RE9502:** `app/services/exportar_dgh.py`,
  `app/services/radicacion_eps.py`.
- **Festivos de 2027 y 2028:** `app/services/glosa_service.py`,
  `tools/semaforo_vencimientos.py`, `tools/extraer_detalle_glosas.py`.
- **Analizar:** `app/api/routers/analizar.py` (valor aceptado, fechas, gestor, PDF sin
  leer, correo, todos los códigos, ruta de «Copiar texto»),
  `app/services/multi_codigo.py`,
  `app/services/marcas_de_bloqueo.py`, `app/api/routers/glosas.py` (Refinar y descargas
  en texto), `app/utils/html_a_texto.py`, `app/services/nota_del_pie.py`,
  `app/utils/parsers_glosa.py` (una factura no es un CUPS),
  `app/api/routers/plantillas_gold.py`, `app/services/copy_calido.py`,
  `app/services/quality_gate/pre_validator.py`, `app/api/routers/vida.py`.
- **Configuración:** `app/api/routers/usuarios.py`, `app/api/routers/admin.py` (los tres
  apagados), `app/api/routers/auth_router.py` (la llave y la regla de clave),
  `app/main.py` (la siembra), `app/services/email_service.py` (nota de «sin uso»).
- **Pantallas:** `static/index.html`, `static/healthtech.js`, `static/v2/v2-base.js`,
  `static/v2/v2-bandeja.js`.
- **Guía y registro:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`, `docs/guia/README.md`,
  `docs/guia/img/27-configuracion.png`, `docs/guia/img/30-mi-cuenta.png`,
  `docs/DECISIONES_DEL_AUDITOR.md` (PN-33 y P-199).
- **El bot del semáforo:** `tools/SEMAFORO_GLOSAS.cmd` lleva adentro una copia de
  `tools/semaforo_vencimientos.py`; se volvió a armar con los festivos corregidos.
- **Papelera** (de paso, detalle en la nota de «Auditoría»):
  `app/api/routers/papelera.py`.
- **Pruebas nuevas:** 11 archivos (lista en el PR). Pruebas viejas ajustadas: las del
  menú por rol, la de los dibujos del menú, la del diagnóstico de calidad, la de la
  lista de asignables, la del resumen de usuarios, la de seguridad E00, la de la nota
  del pie, la del renglón de vencimientos de «Analizar», la de los avisos de carga y
  dos de navegador (el gestor ya no ve «Guardar como Gold»; el recorrido de bienvenida
  no entra en la prueba de la recarga).
