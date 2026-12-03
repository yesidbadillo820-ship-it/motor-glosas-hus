### NUEVA EPS: el consolidado nuevo, corrido con todos los certificados (03-12)

**Qué mandó Yesid (1:30 p. m.).** La pantalla de dos ventanas del PC. Las dos arman el
mismo Excel y dan cifras distintas:

| | El consolidado nuevo (versión D) | El viejo (versión A) |
|---|---|---|
| Certificados leídos | 7.623 | 7.287 |
| Facturas radicadas | 77.130 | 73.442 |
| Valor radicado | $ 338.429.252.257,25 | $ 318.446.581.034,25 |
| No cuadran o no se leyeron | 0 | 212 |
| Facturas en más de un lote | 0 | 3 |

- **El nuevo** corrió al final de una corrida del robot desde `C:\motor-glosas\repo`, de
  las 12:17 a las 12:27 (`_robot\registro_20261203_121720.log`). También dijo: 3 notas de
  ajuste por $ 16.321.901,00, y 226 certificados sin facturas radicadas (203 vacíos y 23
  con todas sus facturas como NO RADICADAS).
- **El viejo** es el de la carpeta `D:\USUARIO CARTERA\Documents\ROBOT CERTIFICADOS NUEVA
  EPS\`, el del primer paquete. Arrancó antes, cuando había 336 certificados menos, y trae
  el error de lectura que ya se arregló.

**Qué quedó comprobado.**
- El lector nuevo leyó los 7.623 certificados reales sin dejar ninguno en REVISAR. Antes
  solo se había probado con la muestra que mandó Yesid.
- Las 3 facturas «en más de un lote» del viejo ya no salen. El nuevo trae justo 3 notas
  de ajuste: lo más probable es que fueran esas. No se miró una por una.

**Qué no se sabe.**
- **Cuál de los dos Excel quedó en el disco.** Los dos escriben el mismo archivo
  (`CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_03122026.xlsx`) y queda el del que terminó de
  último. Se distingue en la hoja LEEME, segundo renglón, que dice la versión y la hora.
  Se le dijo a Yesid que lo rehiciera con el nuevo: ya tiene las lecturas guardadas y
  tarda menos de un minuto.
- **Si ya están todos los certificados.** Mis Radicaciones tenía 7.671 lotes entre las
  tres cuentas (1.300, 3.048 y 3.323) y en el disco había 7.623 certificados: faltaban
  48. A esa hora una cuenta seguía bajando.

**Lo que se supo con el Excel que subió Yesid (1:37 p. m.).**
- **El Excel del disco es el viejo.** Su hoja LEEME dice «Hecho el 03-12-2026 a las 12:33
  … versión 03-12-2026-A». Lo escribió encima la ventana vieja de la cuenta que terminó de
  última. No trae las hojas NOTAS DE AJUSTE ni SIN FACTURAS RADICADAS, y pone un enlace
  por fila (77.788; Excel admite 65.530 por hoja).
- **Ya están los certificados de todos los lotes listados:** 7.671, los mismos que
  Mis Radicaciones mostró entre las tres cuentas.
- **Lo que debe dar el consolidado nuevo con esos 7.671** (sacado del Excel viejo,
  quitando las 3 notas):
  - 77.785 facturas radicadas por $ 339.421.754.551,25;
  - 3 notas de ajuste por $ 16.321.901,00;
  - 229 lotes sin facturas radicadas: 204 vacíos, que dicen tener 2.342 facturas, y 25
    con todas como NO RADICADAS (295 facturas).
- **El valor cuadra con los certificados:** en los 7.439 que traen facturas, la suma de
  los «Total Radicado» es igual a la suma de las filas, peso por peso.
- **Las 3 facturas «en varios lotes» sí eran las 3 notas de ajuste:** lotes 314755, 553743
  y 707640. Ya no es una suposición.
- **Las no radicadas:** 383 renglones, de 340 facturas distintas. De esas, 297 quedaron
  radicadas después en otro lote y 43 no aparecen radicadas en ningún certificado
  ($ 24.123.605,00). Puede que estén en un lote vacío: de esos no se sabe qué traían.
- **En qué días se radica.** Según la fecha de los certificados, en los 16 meses con lotes
  todo cae entre el día 1 y el 20. Después del 20 solo hay 3 lotes (24-10-2025, 22-12-2025
  y 27-11-2026, que es una nota de ajuste). Por eso no hay lotes el último día de ningún
  mes. Era la única pista de que el «Hasta» del portal dejara ese día por fuera: ahora lo
  más probable es que no falte ningún lote por eso. La versión E lo dirá de todas formas.
- **Se le envió `ROBOT_CERTIFICADOS_NUEVA_EPS_E.zip`** (robot E y consolidado D), igual a
  lo fusionado. Lo pidió «para mirar si quedó algo pendiente».

#### PENDIENTE

- **En el PC:** correr la versión E del robot (`--todos`) en cada cuenta, una primero.
  Falta su resultado: si el «Hasta» del portal incluye su día y cuántos lotes faltaban.
- **No usar más** la carpeta `D:\USUARIO CARTERA\Documents\ROBOT CERTIFICADOS NUEVA EPS\`:
  tiene la versión A. Todo se corre desde `C:\motor-glosas\repo`.
- **Rehacer el Excel con el consolidado nuevo:** el que quedó en el disco es el viejo.
- **Los 229 lotes sin facturas radicadas, las 43 facturas no radicadas que no aparecen en
  ningún certificado y las 3 notas de ajuste:** Yesid decide qué se hace con ellos (P-304
  de `docs/DECISIONES_DEL_AUDITOR.md`).

#### LO QUE SIGUE

- Leer lo que diga la versión E en la primera cuenta, antes de correr las otras dos.

#### CHANGELOG

- Sin cambios de código.
