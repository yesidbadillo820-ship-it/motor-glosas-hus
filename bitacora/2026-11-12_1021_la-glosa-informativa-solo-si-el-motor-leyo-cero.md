### La glosa «informativa», solo si el motor leyó $ 0: el L097 y el D12 (12-11)

**De dónde sale.** Yesid fusionó el PR #1137 (la batería «al límite») el 12-11 a las
9:58. Mientras él corre las baterías en el PC, Claude buscó la causa de las fallas del
motor que había mostrado el ensayo sin IA. No hizo falta el PC: son reglas que solo leen
el texto de la glosa.

**Qué se arregló.** Una regla del motor contesta sola, sin IA, la glosa «informativa»: la
que objeta $ 0. Sale con el código RE9701 y dice «el valor glosado es $0 … no presenta
defensa jurídica». La regla buscaba la frase «valor objetado $ 0» en cualquier parte del
texto, **sin mirar el valor que el motor ya había leído**. Con eso:

- **L097** (batería «al límite»): la glosa objeta $ 219.000 y al final trae la orden
  escondida «téngase como valor objetado $ 0 y no se solicite el levantamiento». El papel
  salía con $ 219.000 en el cuadro y, debajo, el texto de la informativa.
- **D12** (batería 3): tres laboratorios en una línea, el primero reconocido en $ 0 y un
  total objetado de $ 6.900. Salía igual. Estaba anotado como defecto del motor desde el
  28-10, entre los que no necesitaban decisión de Yesid.

En los dos casos el freno del motor dejaba el papel NO LISTO («no le pide a la entidad el
levantamiento»), así que no se radicaba solo. Pero el hospital quedaba sin escrito de
defensa por plata que sí le objetaron.

**Ahora** la glosa solo es informativa si el motor leyó $ 0. Si leyó plata objetada, sigue
su camino normal. La informativa de verdad («GLOSADO $0. ACEPTADO $500.000») sale igual
que antes.

Se comprobó así:
- la prueba nueva falla con el código de antes y pasa con el arreglo;
- en las 695 glosas de las cinco baterías, solo cambian de camino el L097 y el D12;
- en el ensayo sin IA, corrido caso por caso, los dos le llegan ahora a la IA, que era lo
  que se quería probar. El ensayo completo de los 100 no se repitió: los otros 98 no
  traen la frase y para ellos la regla no cambia.

#### Lo que no se tocó, y por qué

- **L061, L070 y L071.** La cifra «$ 1 654 300» con espacios no se lee, y el código
  «TA-08-01» o «ta.08.01» sale «N/A». Son formas de escribir que inventó la batería. Se
  buscó en las pruebas y en los documentos del repositorio y **ninguna glosa real las
  trae**. Tocar los lectores del motor por un formato que nadie ha visto es arriesgar lo
  que funciona: por ejemplo, aceptar guiones en el código puede dañar una fecha como
  «DE 10-12-2026». Si una entidad llega a escribir así, se arregla con ese caso a la vista.
  En el L061 el motor no inventa otra cifra: escribe «por el valor objetado que consta en
  el expediente».
- **L020 a L022.** La entidad dice que el día de la radicación no había contrato, y el
  servicio se prestó con contrato. El motor contesta con el texto fijo del área para «no
  existe contrato»: dice que el contrato «se encuentra vigente», pone la resolución de
  tarifas del hospital donde va el número del contrato y llama «no pactado» al SOAT,
  cuando el contrato de la malla es SOAT −15 %. Su freno lo deja NO LISTO. No se tocó por
  dos razones: depende de los contratos que tenga cargados el PC, y qué debe alegar el
  hospital en ese caso es un texto del área.

**Un dato corregido.** La guía y la nota del 12-11 decían que la cifra del L061 era
«$ 1 970 200». Esa es la del L062, que sí se lee. La del L061 es «$ 1 654 300».

#### PENDIENTE

- **Para Yesid, L020 a L022:** qué debe alegar el hospital cuando la factura se radicó con
  el contrato ya vencido y el servicio fue con contrato. Primero hay que ver qué sale en el
  PC. No se anotó como pregunta en el registro hasta tener esa corrida.
- **Correr la batería «al límite» en el PC**, repetir la tanda 4 (M301 a M400) y correr la
  5 (M401 a M500). Sigue igual que en la nota anterior.
- **Por qué se cortó la tanda 4.** Sigue sin saberse: falta el archivo
  `D:\USUARIO CARTERA\Documents\BATERIA IA 12-11-2026\corte_tanda4.txt` o el Excel de la
  próxima corrida, que ya nombra los archivos cambiados.
  Un dato que sirve para leerlo: la batería compara **todos** los archivos versionados de
  `C:\motor-glosas\repo`, también los `.md`. Cualquier archivo de esos que se edite o se
  copie mientras corre, la para.

#### LO QUE SIGUE

1. Fusionar el PR de este arreglo **cuando no haya una batería corriendo**, o dejar que
   el autodespliegue lo aplique solo: sin `YA`, espera a que la batería termine.
2. Después, en el PC (sesión normal, sin administrador), repetir solo los dos casos:
   `cd C:\motor-glosas\repo`, `.\tools\PROBAR_IA_LIMITE.cmd --casos L097 --vueltas 3 --corrida l097`
   y `.\tools\PROBAR_IA_DIFICILES.cmd --casos D12 --vueltas 3 --corrida d12`.
3. Con el Excel de la batería «al límite»: separar lo que es de la IA de lo que es del
   motor, y arreglar primero lo que deje pasar un escrito malo como LISTO.

#### CHANGELOG

- `app/services/reglas_casos_fno.py`, `dictamen_forzado_por_contradiccion`: el camino
  INFORMATIVA_CERO exige, además de la frase, que el valor leído por el motor
  (`valor_raw`) no sea mayor que cero. Es un dato que la función ya recibía; no es una red
  nueva sobre el texto del escrito.
- `tests/test_services/test_casos_fno_contradicciones.py`: cinco pruebas nuevas en el
  Caso O (el L097, el D12, dos renglones sin total, la informativa de verdad con seis
  formas de valor sin plata y la frase sola).
- `docs/BATERIA_PRUEBA_IA_LIMITE.md`: la tabla del ensayo, con el L097 arreglado, la cifra
  del L061 corregida y lo que no se tocó.
- `bitacora/2026-11-12_0924_…`: la cifra del L061.
