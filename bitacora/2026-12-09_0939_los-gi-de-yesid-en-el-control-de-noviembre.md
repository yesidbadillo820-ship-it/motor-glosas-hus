### Los GI de Yesid en el control de noviembre (09-12)

**Fecha:** 09-12-2026.

**Lo que pidió Yesid.** Subió cinco archivos:
- los controles de Cartera de noviembre y diciembre (`11_NOVIEMBRE.xlsx` y
  `12_DICIEMBRE.xlsx`);
- su registro de consecutivos (`GI - GR - DEV.xlsx`);
- las entregas del 1 y el 4 de diciembre.

Su frase: «necesito que de esos archivos mirar cuales de las mias de YESID ya tienen su
GI y todo para colocarlo hay en los excel, tambien le paso el archivo de los GI donde e
sacado las entidades que he tenido, aun me faltan por responder esas de diciembre 1 y 4».

Se aplicó lo que ya estaba decidido:
- solo las filas a nombre de YESID PEREZ (G-70 y OT-10);
- una celda que ya trae algo no se cambia (P-197);
- el control de Z: no se reemplaza: se entrega la copia llena y él pasa las celdas.

**Lo que se encontró.**
- **El registro.** Sus consecutivos (código 33) desde octubre son 22 GI y 2 GR. Los de
  octubre y los del 03 y el 06-11 ya están en el control de octubre: se llenaron el 11-11.
- **El control de noviembre.** La hoja INICIAL tiene 895 filas a su nombre, ninguna con GI.
  RATIFICADA y DEVOLUCIONES no tienen ninguna suya.
- **El control de diciembre** no tiene ninguna suya.
- **La entrega del 4 de diciembre** no trae ninguna a nombre de YESID PEREZ.
- **La del 1 de diciembre** trae 2 de FAMISANAR: la HUS0000576726 y la HUS0000577354. Se
  entregaron el 24-11 y vencían el 02-12.

**Lo que se entregó.** Va en el chat y no en el repositorio, porque trae las facturas
reales.
- `11_NOVIEMBRE_GI.xlsx`: la copia, con el GI, la fecha y el medio de 877 facturas.
  - Se escribió directo en la hoja. Con openpyxl, al guardar, 19 valores cambiaban en el
    último decimal (40048226.620000005 salía 40048226.62).
  - Así, de 53.940 celdas cambian 2.627, todas vacías antes. LibreOffice la abre bien.
- `11_NOVIEMBRE_GI_CONTROL.xlsx`, con cinco hojas:
  - LEAME;
  - CELDAS: de dónde sale cada una; en amarillo, las por confirmar;
  - POR GI;
  - PENDIENTES;
  - NO CUADRA.

| GI | Facturas | De dónde sale |
|---|---|---|
| GI-33-5701-2026 | 808 de COOSALUD: 806 con el cierre de VCO del 11-11, y 2 sin cierre (HUS0000559276 y HUS0000570220), que llevan el GI sin fecha ni medio | CO-31 y la bitácora del 09-11 |
| GI-33-5738-2026 | 56 del Dispensario del lote del 11-11, subidas al SIMED el 23-11, por $ 8.679.242 (cuadra con la bitácora). Las 2 parciales no entran | La bitácora del 23-11 |
| GI-33-5751-2026 | PROTEGER HUS0000574344: GENESIS, 25-11 | La bitácora del 25-11 |
| GI-33-5755-2026 | FAMISANAR HUS0000576192 y HUS0000577566: correo del 27-11 | La bitácora del 27-11 |
| GI-33-5766-2026 | FOMAG HUS0000580849: Horus, 27-11 | La bitácora del 27-11 |
| GI-33-5784-2026 | SALUD TOTAL HUS0000566818 y HUS0000568783: su servidor, 30-11 | Las bitácoras del 30-11 y el 01-12 |
| GI-33-5808-2026 | Dispensario HUS0000568991: SIMED, 01-12 | La bitácora del 04-12 |
| GI-33-5780, 5781, 5782, 5785, 5794 y 5795 | Una factura de cada entidad: MUNDIAL, BOLÍVAR, PPL, SANITAS, POSITIVA y SEGUROS DEL ESTADO | Solo el registro. Cada una es la única factura suya de esa entidad, y vencía el día del GI. Van como POR CONFIRMAR |

**Lo que no se puso:** 18 facturas, por $ 147.164.109.
- Las 13 del 30-11. El 04-12 ninguna estaba contestada.
  - La de MUTUAL SER (HUS0000572027) venció el 03-12.
  - Cinco vencen el 11-12.
- Las 2 del 24-11, de FAMISANAR.
- SURA ARL HUS0000574652. Se contestó en su plataforma, pero en el registro no hay ningún
  GI-33 de SURA.
- Las 2 parciales del Dispensario: la HUS0000574667 y la HUS0000574679.

**Lo que no cuadraba** se le preguntó en el chat. Era:
- el GI-33-5803, que el motor daba para la 576726;
- el GI-33-5783, que era de una factura que en el control está a nombre de Karen;
- el GI-33-5796, sin factura;
- las seis que solo cuadraban por el registro;
- el medio de Salud Total.

**Lo que confirmó Yesid (09-12, más tarde).** Dijo a qué entidad fue cada GI: «si coloque
5780 para mundial, 5781 bolivar, 5782 ppl, 5783 salud mia, 5784 salud total, 5785 sanitas,
5808 dispensario, 5803 famisanar, 5794 positiva, 5795 seguros, 5796 dispensario».

En las preguntas con opciones escogió:
- la HUS0000577354 salió en el mismo correo que la 576726, con el GI-33-5803;
- el GI-33-5796 va en las 2 del Dispensario del 30-11: la HUS0000582761 y la
  HUS0000583503;
- la HUS0000577180 (SALUD MIA) se deja como está, a nombre de Karen con su GI;
- para Salud Total, el medio es PLATAFORMA.

Quedó en OT-10 y en P-197.

**El archivo final.** Se volvió a armar `11_NOVIEMBRE_GI.xlsx`.
- Tiene **881 facturas** llenas: 869 con constancia en la bitácora, 10 confirmadas por
  Yesid y 2 de COOSALUD sin cierre en VCO, que llevan solo el GI.
- De 53.940 celdas cambian 2.639, todas vacías antes. LibreOffice lo abre bien.
- Donde no había otra constancia, la fecha es la del registro.

Quedan sin GI **14 facturas, por $ 129.295.196**:
- las 11 del 30-11 que siguen abiertas:
  - MUTUAL SER HUS0000572027, vencida el 03-12;
  - cinco que vencen el 11-12;
  - dos que vencen el 14-12;
  - tres que vencen el 15-12;
- SURA ARL HUS0000574652, que no tiene GI en su registro;
- las 2 parciales del Dispensario, que no tienen GI ni constancia de envío.

#### PENDIENTE

- Que Yesid pase las celdas al control de Z:.
- El GI de SURA ARL HUS0000574652, y qué pasó con las 2 parciales del Dispensario
  (HUS0000574667 y HUS0000574679).
- Contestar las 11 del 30-11 que siguen abiertas. Van primero MUTUAL SER, que ya venció,
  y las cinco del 11-12.
- En el motor faltan por «Marcar radicada» varias de las ya contestadas, entre ellas la
  POSITIVA HUS0000573099 y las dos del Dispensario del 30-11. Mientras tanto, POR_VENCER las
  sigue contando.

#### LO QUE SIGUE

- Con su respuesta, se completa la copia corriendo el mismo script. El script quedó en la
  carpeta de trabajo de la sesión (`gi_diciembre/scripts/llenar_gi.py`) y no se sube al
  repositorio, porque trae las facturas reales.

#### CHANGELOG

- Sin cambios de código.
