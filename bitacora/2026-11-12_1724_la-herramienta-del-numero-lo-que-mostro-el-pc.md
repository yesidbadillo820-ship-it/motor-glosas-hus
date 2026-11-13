### La herramienta del número de las glosas: lo que mostró el PC (12-11)

**De dónde sale.** Es el punto 4 de «Papelera» (PN-35): que el número de una glosa
eliminada no lo tome otra. La base del PC se convierte con una herramienta de tres
pasos (`tools/glosas_sin_reusar_numeros.py`), que corre Yesid. El 12-11-2026 a las
4:39 p. m. pegó en el chat lo que le salió con los pasos 1 y 2.

**Lo que mostró el PC.**

| Paso | Lo que dijo |
|---|---|
| 1, mirar | 9.283 glosas; el número más alto, 9.283; ninguno más alto en la papelera ni en el registro; la próxima glosa tomaría el 9.284. La base pesa 873 MB y hay 5.271 MB libres. «HOY SÍ SE REUSAN». «Se puede convertir.» |
| 2, ensayo | 9.284 glosas (entró una entre un paso y el otro). Copió la base, la convirtió y la revisó: «EL ENSAYO SALIÓ BIEN en 22.2 s: 9.284 glosas, todas iguales». |

**Corrió con la versión vieja de la herramienta.** Se sabe por tres cosas de lo que
pegó:
- debajo del título no salió «versión que se puede correr con el motor abierto»;
- la copia avanzó por pedazos (11 %, 22 %… 100 %); la nueva copia de un solo paso;
- al final dijo «cierre el motor y corra lo mismo con --aplicar». La nueva no pide
  cerrar el motor.

*Por qué tenía la vieja:* **muy probable, sin comprobar.** El cambio (PR #1147) se
fusionó a las 4:36 p. m. y los pasos se corrieron enseguida. El autodespliegue revisa
cada 5 minutos, espera si alguien está usando la página, y no corre dos veces en
menos de 30 minutos: lo más seguro es que todavía no lo había bajado. Desde aquí no
se puede ver el PC.

**Lo que sí sirve de esa corrida** (es el primer dato real, mandamiento 12):
- la base de verdad **se deja convertir**: el ensayo pasó sobre una copia de los 873
  MB, con las 9.284 glosas iguales antes y después;
- copiar, convertir y revisar tardó **22 segundos**. Aquí se había probado con 210 MB;
- hay disco de sobra: se necesitan unos 873 MB libres y hay 5.271.

**Lo que NO se debe hacer con esa versión:** el paso 3 (`--aplicar`). La vieja convierte
sin preguntarle al motor si hay gente trabajando y sin pedir confirmación. Yesid quedó
avisado en el chat.

**Para saber si el PC ya tiene la nueva.** PowerShell, sesión normal, sin ser
administrador. Solo lee.

```
cd C:\motor-glosas\repo
Select-String -Path tools\glosas_sin_reusar_numeros.py -Pattern 'VERSION = '
```

Si sale un renglón, ya la tiene. Si no sale nada, todavía no. Para ver qué ha hecho
el autodespliegue:

```
cd C:\motor-glosas\repo
Get-Content data\autodeploy.log -Tail 12
```

#### PENDIENTE

- **Que el PC tenga la versión nueva.** Se pone al día solo. Se comprueba con el primer
  comando de arriba.
- **Volver a correr los pasos 1 y 2** con la nueva (están en
  `2026-11-12_1600_la-herramienta-del-numero-de-las-glosas-con-el-motor-abierto.md`).
  El 2 nuevo dice además cuántos segundos tendría ocupada la base y cuánto crecería.
- **El paso 3**, si el ensayo sale bien, en un rato quieto. Pide escribir CONVERTIR.
- **13-11:** el PC ya tiene la versión nueva y los pasos 1 y 2 salieron bien con ella
  (`2026-11-13_0842_lo-que-mostro-el-pc-con-expediente-desplegado-y-la-herramien.md`).
  Solo falta el paso 3.

#### LO QUE SIGUE

- Nada más de este tema hasta que Yesid pegue la salida de la versión nueva.

#### CHANGELOG

- Ninguno: es lo que mostró el PC.
