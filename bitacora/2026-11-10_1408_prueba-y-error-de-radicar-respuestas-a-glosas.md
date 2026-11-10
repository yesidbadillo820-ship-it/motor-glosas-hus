### Prueba y error de Radicar respuestas a glosas (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, arregle los seis y siga con Radicar
respuestas». Es el séptimo botón de la prueba y error del menú (3 · Enviar).

**Cómo se probó, y su límite.**
- En la copia de prueba, con 7.910 glosas ficticias, como administración, como
  coordinación y como gestor.
- **No se lanzó ningún robot.** No se oprimió «Radicar 1 de piloto», «Radicar más…»,
  «Subir y mandar al robot» ni «Ejecutar». En la copia no hay agente del PC, y aun
  así no se encoló nada: los robots que suben a portales corren solo con su piloto
  y con la orden de Yesid.
- Lo único que escribió fue «Mandar al libro», que solo apunta en la base de la
  copia.
- Las entidades de la copia son ficticias: ningún portal las reconoce y la ficha
  de entidades de la Suite no está.

**El botón abre tres pestañas.**

#### Robots en portales (la página vieja): nota 7 de 10

**Qué hace:** sube a los portales de COOSALUD, SIMED (Dispensario) y MUTUAL SER las
respuestas que coordinación manda al libro de radicación. También lleva ese libro.
- Una tarjeta por portal, con sus cifras: listas, en el libro, radicadas, por
  mirar, a mano y fallidas.
- «Radicar 1 de piloto» y, después de revisarlo en el portal, «Radicar más…» con la
  casilla de «ya revisé el piloto».
- Arriba, el letrero del agente del PC: si está conectado o qué le falta.
- «Subir Excel de respuestas al portal» (COOSALUD y SIMED): el robot carga el
  Excel factura por factura.
- «Respuestas listas para radicar»: se marcan y coordinación las manda al libro.
- «Lo radicado en el servidor (Y:)»: el informe por mes, entidad y quién radicó.

**La prueba:**
- Abre en 1,06 s, sin errores.
- El letrero del agente dice claro qué falta: en la copia no está la llave
  `AGENTE_LOTES_TOKEN`, como era de esperar.
- Sin nada en el libro, los botones del robot quedan apagados y dicen «Primero
  mande respuestas al libro».
- **El gestor** ve «Mandar al libro» apagado, con la explicación «Solo coordinación
  puede mandar respuestas al libro. Usted puede verlas y lanzar el robot».
- **Coordinación** mandó dos al libro, y los escudos las rechazaron en 0,15 s, con
  su motivo: «Control de calidad con hallazgo grave: Dictamen muy corto» (los
  escritos ficticios son cortos). Los escudos funcionan.

#### Por entidad (la nueva, «En prueba»): nota 6 de 10

**Qué hace:** por entidad muestra:
- lo abierto y lo LISTO, con su valor;
- la glosa que vence primero;
- por dónde se radica: robot, persona, correo o portal;
- cómo va el libro.

Al abrir una entidad salen sus glosas y dos acciones:
- «Bajar el paquete de lo LISTO»: los PDF radicables, en ZIP de a 50;
- «Mandar lo LISTO al libro», solo coordinación y solo donde hay robot o portal con
  persona.

No envía nada.

**La prueba:**
- Abre en 0,08 s con las 26 entidades. El detalle abre en 0,11 s.
- El paquete de 5 PDF bajó en 0,38 s (11 KB).
- Todas dicen «Sin canal en la ficha», porque la copia no tiene la ficha de la
  Suite.

#### Centro de robots (la página vieja): nota 7 de 10

**Qué hace:** los 39 bots del hospital con su estado, su cola y su historial, y tres
pestañas más:
- herramientas PDF: unir, partir, comprimir…;
- el visor de JSON y XML;
- los conversores de los Excel de los pagadores.

**La prueba:** abre en 0,18 s. Las herramientas PDF cargan en 0,3 s, y el visor y
los conversores en menos de 0,1 s. No se corrió ningún bot.

#### La familia completa: nota 7 de 10, se queda

Es el único camino para radicar desde la página. Los escudos y el piloto obligatorio
protegen al hospital de radicar dos veces o de mandar un escrito malo.

**Lo que no cuadra:**
1. **«Por entidad» deja por fuera lo LISTO en las entidades grandes.**
   - El detalle trae solo las primeras 500 glosas por vencimiento
     (`TOPE_DEL_LOTE` en `app/services/radicacion_entidades.py`).
   - Lo LISTO que queda más abajo no entra al paquete ni al libro.
   - **Comprobado** en las 8 entidades de la copia con más de 500 abiertas. En la
     ENTIDAD FICTICIA A el resumen dice 18 listas y el paquete bajaría 10.
   - **Arreglo que propongo:** el detalle trae aparte todas las LISTAS, que son
     pocas, y el paquete y el libro usan esas.
2. **«Listas» quiere decir dos cosas distintas en la misma familia.**
   - En «Robots en portales» son las RESPONDIDAS con escrito que no están en el
     libro: 901 en la copia.
   - En «Por entidad» son las calificadas LISTO: 106 en la copia, todas en 8 entidades.
   - Una LISTA de «Por entidad» que todavía no está RESPONDIDA, el libro la rechaza:
     «solo se radica lo que está RESPONDIDA».
   - **Para Yesid:** si se les pone nombre distinto («Calificadas LISTO» y
     «Respondidas sin radicar»), o si una sola regla manda en las dos.
3. **Dice «Siguiente paso: Radicar 1 de piloto» aunque no entró ninguna al libro.**
   En la prueba las dos quedaron rechazadas, y el aviso igual mandaba a radicar el
   piloto. Debe decirlo solo cuando entró alguna.
4. **Las tarjetas de «Subir Excel» hablan de «vos»:** «Subí el Excel… salvo que
   marqués la casilla» (COOSALUD) y «Subí el Excel de respuestas del Dispensario»
   (SIMED, que además mezcla con «cárguela»). Están en
   `app/services/perfiles_lote.py`.
5. **«Radicar más…» apagado se ve igual que prendido:** azul lleno. Es menor.

**Lo que parece raro pero está decidido:**
- La lista de «Respuestas listas para radicar» muestra algunas que los escudos van
  a rechazar. Los escudos corren al mandar al libro: «aquí se ve, allá se decide»
  (`app/api/routers/radicacion.py`).
- Solo coordinación manda al libro (`get_coordinador_o_admin`).

#### PENDIENTE

- **Para Yesid:**
  - si se arreglan los puntos 1, 3, 4 y 5;
  - cómo se llaman las «listas» de cada pestaña (punto 2).
- **En el PC:** abrir «Por entidad» con los datos reales y ver si alguna entidad
  pasa de 500 glosas abiertas. Si alguna pasa, el punto 1 ya le está quitando
  glosas al paquete.

#### LO QUE SIGUE

- El siguiente botón del menú: **Glosas ADRES** (3 · Enviar).

#### CHANGELOG

- Sin cambios de código: es una evaluación.
- Lo que se usó para probar está en el scratchpad de la sesión, no en el
  repositorio: `radicar/probar_radicar.js` y sus capturas.
