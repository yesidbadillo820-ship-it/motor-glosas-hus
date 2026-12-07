### SIIFA ISABU — su informe de respuestas, y el cruce listo para armar el cargue (07-12)

**Lo que pidió el auditor:** «ya tengo el de isabu para cargarlos a la
plataforma». Mandó `2026_INFORME_RTA.xlsx`.

**Lo que trae.** No es la hoja POR_RESPONDER del Excel del 25-11. Es el
registro propio del ISABU, con sus respuestas a todas las EPS en 2026:
- 184.579 renglones de 66.278 facturas, enviados del 14-01 al 04-12-2026;
- por cada renglón: factura, entidad, valor de la glosa, causal, lo que dijo la
  EPS, la respuesta, el valor aceptado y el no aceptado, el consecutivo GI y
  la fecha de envío;
- casi todo es de COOSALUD (129.585) y NUEVA EPS (46.196). De SANITAS hay 988,
  de EPS SURA 950, de FAMISANAR 1.856 y de Salud Mía 468.

| Lo que respondió el ISABU | Renglones |
|---|---|
| No acepta nada | 183.353 |
| Acepta todo | 786 |
| Acepta una parte | 430 |
| Glosa en cero | 10 |

Lo que no se puede subir tal cual:
- 1.601 renglones no traen respuesta, y 72 dicen «FALTA RESPUESTA
  PERTINENCIA», que no es una respuesta;
- 9 textos pasan de 1.500 caracteres, que es el tope de SIIFA;
- 17 respuestas alegan que la glosa es extemporánea.

**Dos cosas que le faltan al archivo:**
- **No trae devoluciones.** No hay ningún código DE, y los 988 renglones de
  SANITAS son glosas. Las 597 devoluciones que el ISABU tenía sin responder en
  SIIFA el 24-11 (51.983 registros, casi todas de SANITAS) no se pueden
  responder con este archivo.
- **No trae el número de seguimiento de SIIFA.** Hay que cruzarlo con el
  pendiente por factura, causal y valor.

**Hace falta el pendiente de hoy.** Los informes del 24-11 se borraron cuando
se reinició la máquina del chat, y el cargue necesita los números de
seguimiento de hoy. Se le dio al auditor el comando para bajar solo las glosas
(`PENDIENTES_GLOSA_07DIC.xlsx`), que tarda unos 10 minutos.

**El cruce ya está escrito y probado.** Está en la carpeta de trabajo del chat
(`cruzar_isabu_rta.py`), no en el repositorio. Sigue el orden de
`docs/CONTEXTO_SIIFA.md`:
1. EXACTO: misma factura, misma causal y mismo valor.
2. SUMA: misma factura y causal, y la suma de los servicios del ISABU da el
   valor de SIIFA.
3. Lo que no cuadra con ninguna de las dos no se sube.

Deja un Excel con estas hojas:
- RESPUESTAS, la primera, con el piloto arriba;
- LEEME;
- DECIDE_EL_AUDITOR;
- REVISAR;
- SIN_RESPUESTA_ISABU;
- NO_VAN.

Se probó con un pendiente armado a propósito, de 14 registros hechos con
renglones reales del ISABU, y cada caso cayó donde debía:
- exacto, también repetido tres veces;
- suma de dos servicios;
- acepta todo y acepta una parte;
- extemporánea;
- sin texto;
- factura que no está;
- valor distinto;
- respuesta anterior a la formulación;
- devolución;
- dos respuestas distintas para lo mismo;
- factura y causal escritas con otro formato.

El revisor del repositorio (`revisar()`) no dejó ninguna por fuera, y el
lector del bot de cargue leyó la hoja.

**Lo propuso Claude; no es decisión del auditor:**
- **El código sale de lo que el ISABU aceptó:** no acepta nada, RE9901; acepta
  todo, RE9702; acepta una parte, RE9801. El valor aceptado va en el texto del
  ISABU.
- **Las que alegan glosa extemporánea van a DECIDE_EL_AUDITOR:** RE9502 o
  RE9901. La guía dice que el código tiene que seguir el argumento del
  hospital.
- **La fecha de respuesta es la FECHA DE ENVIO del ISABU.** La guía ya lo
  dice: va el día en que el hospital respondió de verdad, no el del cargue.

#### PENDIENTE
- Que el auditor baje `PENDIENTES_GLOSA_07DIC.xlsx` del ISABU y lo suba. Con
  eso se corre el cruce y sale el archivo de cargue, con su piloto.
- Las devoluciones del ISABU: el informe no las trae. Hay que pedirle al ISABU
  sus respuestas a las devoluciones de SANITAS.
- Con el cruce real, que el auditor confirme los códigos y decida las
  extemporáneas.
- Pasar el cruce a una herramienta del repositorio, con sus pruebas, cuando el
  caso real lo confirme. Hoy vive en la carpeta de trabajo del chat y se
  pierde si la máquina se reinicia.

#### LO QUE SIGUE
- Después del piloto, ver si al responder un registro repetido se cierran los
  otros. De eso depende cuánto tarda el cargue de las devoluciones.
