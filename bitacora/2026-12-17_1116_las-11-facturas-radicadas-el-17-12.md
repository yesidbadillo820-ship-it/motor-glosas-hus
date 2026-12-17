### Las 11 facturas «radicadas» del 17-12: el motor tiene 6 radicadas y 5 no

**Qué pasó.** El 17-12-2026 Yesid escribió «Ya quedaron todas radicadas» sobre once facturas.
Con su salida de `.\tools\POR_VENCER.cmd --factura …` (solo lectura, 17-12) el motor dice
otra cosa: **6 radicadas y 5 todavía contra el reloj.**

Radicadas en el motor:

| Factura | Entidad | Radicada | GI | Por dónde |
|---|---|---|---|---|
| HUS0000583503 | Dispensario | 17/12 | GI-33-5881-2026 | robot del SIMED (SIMED-583503) |
| HUS0000585335 | FAMISANAR | 16/12 | GI-33-5882-2026 | correo desde el motor |
| HUS0000580254 | FAMISANAR | 16/12 | GI-33-5882-2026 | correo desde el motor |
| HUS0000566059 | DUSAKAWI | 10/12 | GI-33-5829-2026 | robot, confirmó una persona |
| HUS0000565486 | ASMET SALUD | 09/12 | GI-33-5826-2026 | correo desde el motor |
| HUS0000585876 | FOMAG (La Previsora) | 17/12 | GI-33-5883-2026 | robot de Horus (FOMAG-17803868) |

Siguen contra el reloj en el motor:

| Factura | Entidad | Valor | Vence | En el motor |
|---|---|---|---|---|
| HUS0000578311 | FAMISANAR | $ 47.875.403 | hoy 17/12 | sin escrito, 0 de 882 renglones |
| HUS0000586304 | Salud Mía | $ 3.397.900 | hoy 17/12 | sin escrito, 0 de 1 |
| HUS0000586319 | Salud Mía | $ 2.853.000 | hoy 17/12 | sin escrito, 0 de 1 |
| HUS0000582761 | Dispensario | $ 8.832.193 | venció 16/12 | NO LISTO, marcada respondida, 36 de 36 |
| HUS0000585496 | SANITAS | $ 18.992.698 | venció 16/12 | NO LISTO, marcada respondida, 22 de 22 |

Puede ser una de dos cosas: Yesid las radicó por fuera del motor, o todavía no las ha
radicado. Se le preguntó, y se buscó.

**Lo que mostró la búsqueda (17-12, 11:2x).** Yesid buscó en `D:\USUARIO CARTERA\Documents`
y en `Downloads`, por el número de cada factura en el nombre de archivos y carpetas:
- **no hay nada** de la 578311, la 586304, la 586319 ni la 585496;
- de la 582761, solo los escritos del 16-12 (`escritos_HUS0000582761.json`, el `.txt` y
  el PDF).

Sus pantallazos:
- el SIMED, en «Respuesta a Glosas», todavía tiene la 582761 (radicado 1352382, glosas
  $ 8.832.193);
- la Bandeja tiene la 585496 NO LISTO: «Responde a otra cosa» en los CO2301 y SO2103,
  calificada el 16-12 a las 08:38.

Conclusión: las 5 **no se han radicado**.

Ese análisis de la 585496 fue antes de que entraran el #1532 (11:58) y el #1536 (13:49),
con los que el motor contesta solo las validaciones de SANITAS. Por eso se le dijo que la
vuelva a analizar.

**Salud Mía:** sus dos facturas ya no aparecen en la plataforma. Yesid: «LAS DE SALUD MIA
YA NO APARECEN ENTONCES TOCARIA ENVIARLAS POR CORREO». Su ejemplo es el correo del
GI-33-4385-2026 (30-01-2026) a edwinmelgarejo@saludmia.org y
glosasydevoluciones@saludmia.org. El motor ya tiene esas dos direcciones
(`app/data/correo_de_respuesta_de_glosas.json`).

**SANITAS:** subió el `900006037.xlsx` de SANITAS. Trae 56 renglones: 39 de la HUS585496 y
17 de la **HUS581265**, con las columnas de respuesta vacías. Es el que llena el motor desde
la ficha (PN-91).

Del motor: el PR #1551 salió VERDE (41.205 pruebas) y quedó al 100 % para fusionar; con él
sale el CL0101 de la 582761.

**Lo demás que le vence (`POR_VENCER.cmd --gestor YESID`, 17-12).** Hay otras 7 vencidas en
los últimos 10 días hábiles, que no estaban en su lista:
- HUS0000572027, MUTUAL SER;
- HUS0000580908, CAPRESOCA;
- HUS0000576726, FAMISANAR;
- HUS0000573099, POSITIVA;
- HUS0000570942, SEGUROS DEL ESTADO;
- HUS0000577048, La Previsora PPL;
- HUS0000220099, BOLÍVAR SOAT.

Además hay 4.383 vencidas más viejas que solo se cuentan; 3.999 son de COOSALUD.

Lo que dejó la búsqueda en `D:\USUARIO CARTERA\` de esas 7 (solo nombres de archivo, sin
abrirlos):
- **576726 (FAMISANAR):** `GI-33-5803-2026\SOPORTES` trae la constancia del correo enviado
  el 02-12 a las 14:30 (`…constancia-envio-correo…pdf` y el `.eml`). Esos nombres son los que
  deja «Marcar radicada» del motor, y aun así el motor la tiene contra el reloj. Puede que
  ese envío sea anterior al control de envíos, que es de donde POR_VENCER saca lo radicado.
  No está comprobado: hay que mirarlo.
- **577048 (La Previsora PPL):** los CSV del robot de SIAIS del 01-12, entre las 08:02 y las
  08:36.
- **572027 (MUTUAL SER):** evidencia del robot del 06-11 con «error» y «sin_confirmacion».
  Puede que no haya quedado radicada.
- **573099 (POSITIVA):** `RESPUESTAS_POSITIVA_HUS0000573099.xlsx` (01-12) y el `ESTADO DE
  GLOSA INICIAL` (02-12).
- **570942 (SEGUROS DEL ESTADO):** varios PDF del 01-12.
- **220099 (BOLÍVAR SOAT):** RECP, NC, TRAMITE y DEV del 30-11.
- **580908 (CAPRESOCA):** nada.

#### PENDIENTE
- **Radicar las 5 hoy**, en este orden:
  - la 578311 de FAMISANAR («Analizar todos»: 882 renglones, la más larga);
  - las dos de Salud Mía, por correo con un solo GI;
  - la 585496 de SANITAS (volver a analizar, el Excel lleno y el correo), y la HUS581265
    del mismo Excel;
  - la 582761 del Dispensario: fusionar el #1551, pegar los escritos y el robot del SIMED,
    con el GI-33-5881-2026.
- **Las otras 7 vencidas recientes:** ver si ya se radicaron.
- **HUS0000585876:** después de fusionar el PR #1551, correr `corregir_el_gi.py` sin
  `--aplicar`, por si la doble corrida dañó la nota de la observación.
- **FOMAG sin ventana (G-76):** verlo la próxima vez que se use el robot de FOMAG.

#### LO QUE SIGUE
- La respuesta de Yesid sobre las 5.

#### CHANGELOG
- Sin cambios de código.
