### Prueba y error de «Papelera» (12-11)

**Lo que pidió Yesid el 12-11-2026:** «dale, arregle todos y siga con el siguiente
botón». Los arreglos van en su nota
(`2026-11-12_1203_arreglos-de-auditoria-y-de-la-papelera.md`). Esta es la prueba del
botón que sigue en «Administración»: «Papelera». **Es solo la evaluación.** Lo que se
le arregló a la Papelera ese día salió de la prueba de «Auditoría» y está en la otra
nota; aquí va lo que queda.

**Qué es.** Adonde van las glosas que se eliminan. Se pueden restaurar durante 30 días;
después el motor las saca para siempre.

**Cómo se probó, y su límite.**
- En la copia de prueba, con glosas **ficticias**, ya con los arreglos del día. Como
  administración, coordinación, gestor y consulta, por las rutas del motor y en el
  navegador a 1366.
- Se borraron glosas una por una y 300 de un golpe, se restauraron y se purgaron. Se
  restauró una glosa cuya factura se había vuelto a cargar.
- **Lo que no se pudo probar aquí:** con glosas de verdad. En el PC la Papelera está
  vacía y nunca se ha restaurado ni purgado nada a mano (lo dijo el comando del
  12-11), y en cuatro días la pantalla se abrió una vez.

**Qué tiene la pantalla.**

| Parte | Qué hace |
|---|---|
| La lista | Entidad, factura, código, valor, quién la eliminó, la fecha y cuántos días le quedan. |
| «Restaurar» | Devuelve la glosa a la bandeja. Solo coordinación y administración. |
| «Purgar» | La borra para siempre. Solo coordinación y administración. |
| «Actualizar» | Vuelve a traer la lista. |

A la Papelera se llega por dos sitios: «Eliminar» en la ficha de la bandeja nueva, y la
«X» de «Historial», en la página de siempre.

**Nota (la pone Claude): 6 de 10.** Antes de los arreglos de hoy habría sido 3: no
restauraba las glosas ya trabajadas, y las que restauraba volvían sin sus conceptos.

| Parte | Nota | Por qué |
|---|---|---|
| Guardar y devolver | 8 | Desde hoy guarda la glosa con todo lo suyo y la devuelve igual. Falta que avise si la factura ya se volvió a cargar. |
| Cuidar lo que se borra | 4 | Deja borrar cualquier glosa, también una radicada, y desde «Historial» sin dar razón. «Purgar» está a un clic. |
| La pantalla | 6 | Clara y rápida. No muestra el motivo ni deja buscar. |

**Lo que sí está bien, para que conste.**
- **Abre en 0,9 s.** Con 300 glosas en la Papelera, la lista llegó en 0,03 s.
- **Cada rol hace lo suyo.** El gestor mira y no puede restaurar ni purgar, ni
  llamando al motor directo. Solo coordinación y administración borran glosas.
- **Desde hoy** borrar, restaurar y purgar quedan anotados en «Auditoría» con la
  factura, y la glosa vuelve con sus conceptos, sus versiones del escrito, sus
  comentarios y su conciliación.
- **El aviso al restaurar** dice si volvió con su mismo número.
- **Borrar de a muchas aguanta:** 300 glosas en 1 segundo, cada una con su renglón en
  el registro.
- La pantalla cabe a 1366 y no dio errores de la página.

**Lo que no cuadra, de lo más grave a lo menos.**

1. **Restaurar puede dejar dos glosas de la misma factura.** Se borró una glosa, se
   cargó otra vez su factura y se restauró la primera: quedaron dos, sin ningún aviso.
   *Se propone:* que antes de restaurar el motor mire si ya hay una glosa de esa
   factura, con el mismo código y la misma entidad, y lo diga.

2. **Se puede borrar cualquier glosa, sin freno.** También una radicada, una conciliada
   o una con nota crédito. En la prueba se borraron radicadas sin que nada preguntara.
   - Desde «Historial» la pregunta es «¿Enviar glosa #7913 a la papelera?»: nombra el
     número interno, no la factura, y no pide razón.
   - Desde la bandeja nueva sí nombra la factura y pide la razón, pero es opcional.
   *Se propone:* la misma pregunta en los dos sitios, con la factura y el valor; la
   razón, obligatoria; y un aviso aparte si la glosa ya se radicó o tiene decisión.
   *Lo que decide Yesid:* si a esas se les avisa o no se dejan borrar.

3. **«Purgar» está a un clic de «Restaurar».** La pregunta dice «⚠️ PURGAR
   permanentemente esta glosa? No se podrá restaurar jamás», sin decir cuál es.
   Cualquier cuenta de coordinación puede borrar y purgar: dos clics y la glosa se va
   con todo. Desde hoy queda anotado, pero no se puede deshacer.
   *Se propone:* que se llame «Borrar para siempre» y que la pregunta diga la factura
   y el valor. *Lo que decide Yesid:* si purgar es solo de administración.

4. **El número de una glosa borrada lo puede tomar otra.** Si se borra la última glosa
   que entró, la base le da ese mismo número a la siguiente. Lo que nombraba a la
   vieja por el número (renglones del registro, de la mesa de conciliación, las
   sugerencias) queda apuntando a la nueva. Al restaurar, el motor ya lo resuelve:
   si el número está tomado, le da otro. Pero el cruce de números queda.
   *Se propone:* que la base no vuelva a usar un número. Es un cambio delicado en la
   tabla de las glosas: iría con copia de seguridad y con piloto. *Lo decide Yesid.*

5. **El usuario de consulta ve el botón, y adentro no puede ver nada.** Le sale «Su
   usuario no tiene permiso para ver la papelera (se requiere rol AUDITOR o superior)»
   y un aviso rojo. Es lo mismo que pasaba en «Auditoría».
   *Se propone:* quitarle el botón del menú.

6. **La lista no dice por qué se borró.** El motivo se guarda y llega a la pantalla,
   pero no se muestra. Tampoco la hora, el nombre de quien la borró (sale el correo),
   el estado que tenía ni cuánto colgaba de ella. Y no hay cómo buscar: con 300
   glosas toca bajar por la lista.
   *Se propone:* motivo, hora y nombre en la lista; un buscador por factura o
   entidad; y cuántas hay.

7. **El nombre del paciente viaja a la pantalla sin que se muestre.** El motor lo manda
   con cada renglón y la pantalla no lo usa.
   *Se propone:* no mandarlo.

8. **La pregunta de «Restaurar» no dice cuál glosa:** «¿Restaurar esta glosa desde la
   papelera?». *Se propone:* que diga la factura.

9. **A los 30 días se va para siempre, y la pantalla no lo dice claro.** Dice
   «restaurables dentro de 30 días». No dice que después el motor las borra cada
   noche. *Se propone:* decirlo. *Lo que decide Yesid:* si 30 días es el plazo que
   quiere; las copias de seguridad guardan 60.

10. **Menores.**
    - La columna dice «EPS», y ahí salen también aseguradoras y el ADRES.
    - El motor tiene borrado en lote (hasta 200), una cuenta de la Papelera y una
      búsqueda, pero ningún botón los usa.
    - La búsqueda por quien borró exige el correo completo.

**Para ver en el PC.** No hace falta un comando nuevo. La Papelera del PC está vacía,
y eso ya lo dijo el comando del 12-11. El cruce de números del punto 4 lo dicen los
renglones 6 y 7 del otro comando de ese día, que está pendiente de correr.

#### PENDIENTE

- **P-201** (registro de decisiones; nació como P-200), lo que decide Yesid:
  - si se arreglan los diez puntos;
  - si una glosa radicada o con decisión se puede borrar, o solo se avisa;
  - si la razón del borrado es obligatoria;
  - si «Purgar» es solo de administración;
  - si se cambia la tabla de las glosas para que no reuse números;
  - si 30 días es el plazo que quiere.
- **Probar la Papelera en el PC** con una glosa de verdad, cuando llegue el arreglo:
  borrarla, mirar el registro y restaurarla (mandamiento 12).

#### LO QUE SIGUE

- Los arreglos de «Papelera», cuando Yesid lo ordene.
- La prueba de «Expediente», el botón que sigue. Después, Sugerencias y Diagnóstico, y
  los dos de «En prueba».

#### CHANGELOG

- Ninguno: es la evaluación. Los cambios del día están en la nota de los arreglos.
