### El robot de GENESIS lee los soportes por Z: y dice lo que falta en una línea (25-11) (Claude Code)

**El piloto de PROTEGER** (NG-454-68001, HUS0000574344, GI-33-5751-2026, se vence el 26-11)
tropezó tres veces antes de llegar al portal:

1. **Le llegó una ruta de ejemplo, con corchetes.** Fue error mío: le pasé a Yesid el
   comando con «[ruta del .txt…]» en vez de la ruta real. El robot soltó un error largo
   de Python. Ahora dice en una línea «No encuentro el escrito», y si la ruta trae
   corchetes, que es un ejemplo y hay que cambiarla por la del .txt.
2. **No abrió el CUV por `\\Prime`** («[Errno 22] Invalid argument»). El índice de soportes
   del motor guarda las rutas con `\\Prime\radicacion_2026`, y en la sesión de Yesid esa
   ruta no abre. La misma carpeta abre por la letra que Windows tiene mapeada con la clave
   guardada.
   - Yo le dije Y:, como en el bot de COOSALUD, pero Yesid mostró que en el PC de cartera
     es **Z:**. La letra cambia de un PC a otro.
   - Por eso ahora el robot le pregunta a Windows qué letra apunta a esa carpeta de red
     (aunque el servidor esté escrito con su número y no con «Prime»), y prueba esa ruta
     solo. La tabla del bot de COOSALUD (Y: y X:) queda de respaldo.
   - Lo dice en pantalla: «… no abrió; uso Z:\…».
3. **Si el Chrome de GENESIS no está abierto**, el mensaje común de los robots hablaba del
   puerto 9222 y de la carpeta de Zona Ser. Ahora dice que se abra con
   `tools\ABRIR_CHROME_GENESIS.cmd`.
4. **Ya en el portal, la casilla «Observaciones» borró el signo «$»** del escrito (en la
   foto de Yesid: «VALOR OBJETADO DE  1.012.500»). El robot comparó lo que quedó con el
   escrito, vio que no era igual y paró antes de pedir GUARDAR: no guardó nada.
   - Ahora el robot escribe los valores con «PESOS» y el porcentaje con «POR CIENTO». Que
     el «%» también se borre no se alcanzó a ver: va así por precaución. El PDF del .zip
     sigue con sus signos.
   - Si la casilla vuelve a cambiar el escrito, el robot dice qué signo borró, avisa que
     no se oprima GUARDAR en Chrome (que se recargue con F5) y deja la foto.
   - En la segunda foto de Yesid salía la pregunta del correo, que solo aparece al oprimir
     GUARDAR. A él se le dijo que recargara sin contestarla y que mirara si la NG seguía
     en la lista, para no radicar dos veces.

**El PDF consolidado del motor** (`respuesta-consolidada-HUS0000574344 (3).pdf`) sirve para
el .zip: TA0101, RE9602, objetado $ 1.012.500, aceptado $ 0. Comparado palabra por palabra
con el texto para «Observaciones», cambiaban dos cosas: el PDF dice «INTERPUESTA POR LA
ENTIDAD PROTEGER EPS S.A.S. SUBSIDIADO» y el texto decía «INTERPUESTA POR PROTEGER EPS
S.A.S.». A Yesid le pasé el texto del PDF, para que GENESIS y el PDF digan lo mismo.

#### PENDIENTE
- **El resultado del piloto**: que GENESIS acepte el CUV y el .json de la factura, y que
  la NG salga de la lista de pendientes. Después, «Marcar radicada» con el
  GI-33-5751-2026 y las fotos.
- **Dos defectos del PDF consolidado**, que no frenan la radicación:
  - la «RELACIÓN DE SOPORTES APORTADOS» no nombra el Acuerdo 03, aunque el escrito dice
    «SE APORTA COPIA DEL ACUERDO 03 DE 2018» (el Acuerdo va en el .zip igual);
  - la página 4 sale con un solo renglón, el de los correos.
- **Sin probar en el PC**: que Windows le dé al robot la letra Z:. Se prueba en la próxima
  corrida con una ruta `\\Prime`.

#### LO QUE SIGUE
- Con la salida del piloto, cerrar lo que diga el portal.
- Los dos defectos del PDF, en el mismo PR que este arreglo.

#### CHANGELOG
- `tools/radicador_comun.py`: `unidades_de_red` (las letras mapeadas, preguntadas a
  Windows) y `rutas_equivalentes` (la misma ruta por la letra o por la carpeta de red; la
  tabla `EQUIVALENCIAS_DE_RADICACION`, igual a la de `clasificar_regimen_coosalud.py`,
  queda de respaldo; una prueba comprueba que las dos tablas digan lo mismo).
- `tools/responder_glosas_genesis.py`: `ruta_que_abre` para el .txt, el CUV, el .json, el
  .zip y los adjuntos; `leer_escrito` y `conectar_a_genesis`, que dicen en una línea lo
  que falta; `--explorar` también. El uso de arriba del archivo dice Z:.
- `tests/test_tools/test_responder_glosas_genesis.py`: 16 pruebas nuevas, entre ellas
  una de punta a punta con las rutas `\\Prime` del índice, que llega hasta el Chrome.
  Sin el arreglo fallan las 16.
- `tools/responder_glosas_genesis.py`: `texto_para_genesis` (los signos en letras),
  `lo_que_cambio` y `PortalNoAcepto`, que sale en una línea con la foto `_sin_guardar`.
  La copia de GENESIS de las pruebas (`genesis_de_prueba.html`) tiene la variante
  `?sinpesos=1`, que borra el «$» como el portal. 11 pruebas más, que sin el arreglo
  fallan; pasan las 61 del robot.
