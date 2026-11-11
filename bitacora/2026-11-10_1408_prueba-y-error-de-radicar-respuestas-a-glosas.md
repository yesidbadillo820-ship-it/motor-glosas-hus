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
- La lista de «Respondidas sin radicar» (antes «Respuestas listas para radicar»)
  muestra algunas que los escudos van a rechazar. Los escudos corren al mandar al libro: «aquí se ve, allá se decide»
  (`app/api/routers/radicacion.py`).
- Solo coordinación manda al libro (`get_coordinador_o_admin`).

#### Arreglado el mismo día

Yesid: «dale, arregle los cuatro, nombres distintos y siga con Glosas ADRES».

1. **«Por entidad» trae todas las calificadas LISTO.**
   - El detalle trae aparte todas las que no están en el libro, aunque la tabla
     muestre solo las primeras 500. El paquete y el libro salen de esa lista.
   - En la copia: la ENTIDAD FICTICIA B bajaba 5 de sus 9; ahora baja las 9.
2. **Nombres distintos.**
   - «Robots en portales» dice **«Respondidas sin radicar»**: las RESPONDIDAS, con
     su escrito, que todavía no están en el libro.
   - «Por entidad» dice **«Calificadas LISTO»**: el veredicto guardado de la
     bandeja.
   - Las dos pantallas explican que no son lo mismo, y que el libro solo recibe
     las RESPONDIDAS.
3. **El siguiente paso dice lo que pasó.** Según lo que haya entrado al libro:
   - «Radicar 1 de piloto»;
   - que lo radique una persona;
   - «ya estaban en el libro»;
   - o, si los escudos rechazaron todas, «No entró ninguna al libro: corrija en la
     bandeja lo que dice cada motivo y vuelva a mandarlas».
4. **Las tarjetas de «Subir Excel» hablan de «usted»:** «Suba el Excel… salvo que
   marque la casilla».
5. **Un botón apagado se ve apagado.**
   - La causa era la regla de los botones pequeños (`.btn-sm`): pinta de azul lleno
     también los botones «fantasma», y solo los principales tenían cómo verse
     apagados.
   - Ahora todo botón apagado de la página vieja se ve más tenue y no se puede
     oprimir.

- **Comprobado en vivo** en la copia de prueba, con los tres perfiles y sin
  errores.
- La guía (4.13 y 4.14) usa los nombres nuevos.

#### PENDIENTE

- **En el PC:** abrir «Por entidad» con los datos reales. Si alguna entidad pasa de
  500 glosas abiertas, comprobar que el paquete trae todas sus calificadas LISTO.

#### LO QUE SIGUE

- El siguiente botón del menú: **Glosas ADRES** (3 · Enviar).

#### CHANGELOG

- **La evaluación** no cambió código. **Los arreglos del mismo día:**
  - `app/services/radicacion_entidades.py`: `lote` devuelve `listas`, que son todas
    las calificadas LISTO fuera del libro, sin el tope.
  - `static/v2/v2-radicacion.js`: usa `d.listas`; los nombres «Calificadas LISTO».
  - `static/index.html`:
    - «Respondidas sin radicar»;
    - `radicarSiguientePaso`, nueva;
    - el aspecto de los botones apagados (`.btn:disabled`, `.btn-sm:disabled`,
      `.btn-ghost:disabled`).
  - `app/services/perfiles_lote.py`: las dos ayudas en «usted».
  - **Pruebas:**
    - `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_radicar.py`, nueva;
    - `tests/test_services/test_radicacion_entidades.py`, tres pruebas nuevas.
  - **Documentos:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (4.13 y 4.14).
- Lo que se usó para probar está en el scratchpad de la sesión, no en el
  repositorio: `radicar/probar_radicar.js`, `estilo_boton.js` y sus capturas.
