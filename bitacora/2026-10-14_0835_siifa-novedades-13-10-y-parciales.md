### SIIFA — qué subieron las EPS del 30-09 al 13-10, y los informes que salieron «_PARCIAL» (14-10)

**Lo que pidió el auditor:** los comandos para ver qué subieron nuevo las EPS
a SIIFA. Bajó el informe del 13-10 de las cuatro IPS (HUS, Socorro, Girón y
Guane) y los cuatro salieron marcados «_PARCIAL».

**Qué se encontró al comparar con los informes del 30-09:**

- **Socorro sí está incompleto de verdad.** Trae 39.608 renglones; el del
  30-09 traía 69.115. Faltan unas 31.700 glosas, todas formuladas de enero a
  abril de 2026. De mayo en adelante el informe está completo. Entre lo que
  no se ve están 170 devoluciones de SANITAS de enero que el 30-09 seguían
  sin respuesta.
- **HUS, Girón y Guane traen todo lo del 30-09 más lo nuevo.** No falta ni
  un renglón de los que había entonces. Sólo en Guane dejaron de salir las 4
  glosas de Salud Mía ($1.843; GUAN31580 y GUAN31524). Todavía no se sabe por
  qué la herramienta marcó estos tres como «_PARCIAL»: hace falta lo que
  dijo la pantalla al terminar.
- **Lo cargado antes quedó bien en SIIFA:** las 860 de Socorro del 30-09 y
  las 93 de Guane del 06-10 (las 91 más las 2 corregidas).
- **Las EPS no decidieron nada nuevo** entre el 30-09 y el 13-10, en ninguna
  de las cuatro (ni levantadas ni reiteradas).

**Lo nuevo que subieron las EPS (del 30-09 al 13-10):**

| IPS | Renglones nuevos | Valor | Lo grueso |
|---|---|---|---|
| Socorro | 2.199 | $78.843.602 | SANITAS: 2.177 glosas, 793 facturas, $76.217.736 |
| HUS | 26 | $6.229.197 | Famisanar 3, Seguros de Vida SURA 3, Bolívar 1, EPS SURA 19 de una factura |
| Girón | 10 | $466.639 | EPS SURA 8 glosas y 1 devolución; Asoc. Indígena del Cauca 1 devolución |
| Guane | 29 | $350.768 | EPS SURA: 29 glosas de 19 facturas |

**Para revisar:**
- El 07-10, EPS SURA subió en las cuatro IPS glosas formuladas en marzo. El
  semáforo las da por vencidas desde marzo. Le toca al auditor decidir cómo
  se responden y si se alega que la EPS las subió tarde.
- Dos devoluciones de SURA en Socorro (DHMB1184949 y DHMB1176137) aparecen
  respondidas el 05-10. Esas respuestas no salieron de nuestros cargues.

**Entregables** (no van al repositorio; quedan en la carpeta de trabajo del
chat): `PENDIENTES_SIIFA_<IPS>_14OCT.xlsx`, uno por IPS, con lo que falta
responder ordenado por vencimiento. Cada uno trae hojas LEEME, PENDIENTES y
RESUMEN. El de Socorro trae además la hoja FECHA_FUTURA_YA_RESPONDIDAS, con
las 748. También quedó `ESTADO_TRAMITE_<IPS>_14OCT.xlsx`, el semáforo de
cada IPS.

**La carpeta del programa cambió (14-10).** Al ir a bajar Socorro, la
carpeta `D:\USUARIO CARTERA\Documents\motor-glosas-hus` ya no existía. El
30-09 estaba y el 13-10 todavía se usó. Se buscaron otras copias en D: y en
`C:\Users\cartera`. Aparecieron cinco, en `D:\temp-notas` y en
`D:\USUARIO CARTERA\Downloads`, todas de julio a principios de septiembre y
ninguna con los arreglos del 30-09. **El auditor dijo que se trabaja desde
`C:\motor-glosas`**: los comandos se corren desde `C:\motor-glosas\repo`, la
copia del Motor, que el autodespliegue pone al día solo. Ahí no se hace
`git pull`, y los informes se siguen guardando en
`D:\USUARIO CARTERA\Documents\SIIFA`. Eso ya estaba decidido desde el 15-09
(G-09 de `docs/DECISIONES_DEL_AUDITOR.md`). Este chat lo pasó por alto y siguió
dando los comandos desde la carpeta de `Documents`, así que el auditor tuvo que
repetirlo. Quedó anotado en G-09 como «lo repitió» y en `CLAUDE.md`, con el
comando para forzar la actualización
(`C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`). También se
corrigieron las dos guías de SIIFA, que todavía mandaban a `cd C:\temp-notas`
con `git pull`.

**Socorro de enero a abril no bajó (14-10, tarde).** Desde
`C:\motor-glosas\repo`, SIIFA no contestó ninguna consulta. Cada intento se
quedaba un minuto esperando, y el bot siguió partiendo cada mes en pedazos de
dos días: 53 períodos fallidos, horas de pantalla y 176 registros. **Se
arregló el bot:** si SIIFA no contesta 6 consultas seguidas, para, guarda lo
bajado y dice desde qué fecha repetir.

**«¿Por qué salió tanto?»** El auditor vio en la hoja RESUMEN del informe de
Socorro $3.487 millones en devoluciones de SANITAS. Eran 224 facturas por
$102.142.747. SIIFA trae cada devolución en muchos renglones, cada uno con
el valor de la factura entera (DHMB1105004 venía en 171), y el RESUMEN los
sumaba todos. **Se arregló:** ahora cuenta cada devolución una vez, trae
columna de facturas y una fila TOTAL, y aclara que es todo lo registrado, no
solo lo del mes. Comprobado con el informe real de Socorro del 13-10: total
$1.907.038.841 en 39.608 renglones y 12.678 facturas. Ese informe todavía
está incompleto: le falta enero a abril.

#### PENDIENTE
- Hay unas 40 guías y avisos de uso de otros frentes (COOSALUD, ADRES,
  Dispensario, Mutual Ser…) que todavía dicen `desde C:\temp-notas`. Sólo
  se corrigieron las de SIIFA. Las carpetas `C:\temp-notas\zonaser-chrome` y
  `pdfs_mutualser` son carpetas de datos de los bots de Mutual Ser, no el
  repositorio: esas no se tocan.
- Averiguar qué pasó con `D:\USUARIO CARTERA\Documents\motor-glosas-hus`: se
  le dio al auditor un comando para buscarla en la Papelera.
- **Socorro:** volver a bajar sólo de enero a abril (`--por-meses --desde
  2026-01-01 --hasta 2026-04-30`) y juntarlo con el del 13-10. El intento del
  14-10 en la tarde no trajo casi nada, porque SIIFA no contestaba: hay que
  repetirlo temprano en la mañana o en la noche, cuando el bot ya tenga el
  arreglo (llega solo con el autodespliegue).
- **Socorro:** cargar las 526 glosas con fecha 09-10-2026 ($29.881.076), que
  ya se pueden cargar y vencen el 30-10. Para armar el cargue hace falta
  `CARGAR_SOCORRO_785.xlsx` (hoja FECHA_FUTURA), que está en el PC del
  auditor. Las 222 con fecha 09-11 se cargan desde el 09-11.
- **Socorro:** 2.177 glosas nuevas de SANITAS sin responder. Vencen así: 23
  el 13-10 (ya vencidas), 382 hoy 14-10, 220 el 15-10 y 134 el 16-10. Una
  devolución de Seguros de Vida SURA ($169.480) vence el 15-10.
- **HUS:** 183 renglones sin responder ($48.356.947), 141 de ellos vencidos.
  SANITAS HUS524626 (30 glosas, $10.590.515) vence el 16-10.
- **Guane:** 20 glosas de SURA vencen hoy 14-10. Hay que averiguar si Salud
  Mía retiró sus 4 glosas.
- Saber por qué HUS, Girón y Guane salieron «_PARCIAL»: pedir las últimas
  líneas de la pantalla. Cuando se sepa la causa, conviene que el informe
  diga dentro del Excel por qué quedó parcial.

#### LO QUE SIGUE
- Con la descarga de enero a abril de Socorro, rehacer el barrido completo de
  Socorro.
- Armar los cargues a medida que las clínicas devuelvan las listas
  respondidas.

#### CHANGELOG
- `CLAUDE.md` (Notas técnicas útiles): en el PC de cartera, el repositorio
  es `C:\motor-glosas\repo`. Ahí no se hace `git pull` ni `git switch`, y lo
  que producen los bots se guarda fuera del repositorio.
- `tools/README_siifa.md` («Ir a la carpeta del repo») y
  `docs/CARGUE_SIIFA_PASO_A_PASO.md` (paso 0): `cd C:\motor-glosas\repo` en
  vez de `cd C:\temp-notas` y `git pull`. Explican por qué y cómo ver si ya
  llegó un arreglo (`git -C C:\motor-glosas\repo log -1`).
- `tools/siifa_reporte_seguimientos.py`:
  - `_resumen()` y la hoja RESUMEN cuentan cada devolución una vez por
    factura, con `valor_total()` de `siifa_novedades`. La hoja trae columna
    «Facturas», fila TOTAL y una nota de qué abarca.
  - `_bajar_rango()` lleva una racha de consultas caídas y lanza
    `SiifaNoContesta` a las 6 seguidas (`SIN_RESPUESTA_SEGUIDAS`).
    `_bajar_por_meses()` reemplaza los dos bucles de meses de `main()`: para,
    anota el tramo que faltó y dice con qué `--desde` y `--hasta` repetir.
- `tests/test_tools/test_siifa_reporte_seguimientos.py`: 5 pruebas nuevas.
  Cuatro fallan con el código anterior. La quinta comprueba que un mes pesado
  que sí sale en pedazos no haga parar el bot.
- `tools/README_siifa.md`: qué hace el bot si SIIFA no contesta, y qué dice
  la hoja RESUMEN.
