### Números repetidos en el registro: G-42 pasa a G-46, y P-59, P-82 y P-140 a P-171, P-172 y P-173 (05-11)

Yesid, 05-11-2026, dos pedidos seguidos:
- «Haz esta tarea aquí: “Renumerar el G-42 repetido del registro de
  decisiones”»;
- «Haz esta tarea aquí: “Renumerar P-59, P-82 y P-140 repetidas del
  registro”».

**Lo que estaba mal.** En `docs/DECISIONES_DEL_AUDITOR.md`, cuatro números
nombraban cada uno dos cosas distintas. La causa es siempre la misma: dos chats
toman a la vez el siguiente número libre.
- **G-42 (04-11):**
  - «Un PR por fase»;
  - «Lo que producen los bots va a `D:\USUARIO CARTERA\Documents\<FRENTE>
    <fecha>\`». Esa entrada y las tres siguientes (G-43 a G-45) quedaron
    después del separador de la sección 1, fuera de la lista.
- **P-59 (14-10):**
  - «El párrafo de tarifa cuando la glosa ya trae su liquidación», a las 18:23;
  - «¿Lo del 14-10 vale para todo lote…?» (Dispensario), a las 19:01.
- **P-82 (19-10):**
  - «AXA: el valor de cada servicio (VR ENT)», a las 20:23;
  - «Factura que no está en la hoja de Cartera: ¿qué recepción?» (COOSALUD), a
    las 22:07.
- **P-140 (28-10):**
  - «La CO-G05 cita entre comillas el art. 8 de la Ley 1751…», a las 21:27;
  - «El art. 57 en una glosa de soportes a tiempo», que nació como P-125 y pasó
    a P-140 en un merge un minuto después.

**La regla que se usó.** Conserva el número la que se anotó primero, según el
historial de git (contando los merges). La otra pasa al siguiente número libre,
con una línea que dice cómo se llamaba antes. No se le cambia el texto.
- **«Lo que producen los bots…» → G-46.** G-43 a G-46 vuelven a la sección 1,
  en orden. A G-45 se le anotó que una bitácora la llama «PN-25».
- **El Dispensario → P-171.**
- **COOSALUD → P-172.**
- **El art. 57 → P-173.**

Antes se comprobó que:
- la rama de la otra sesión ya estaba fusionada (#1079);
- ninguna rama abierta tocaba el registro;
- nadie usaba esos números (el más alto era P-170).

**Las citas: a cuál de las dos apuntaba cada una (mandamiento 10).** Se
buscaron todas en el código, las pruebas y los documentos.
- **Se quedaron como estaban,** porque son de la que conserva el número:
  - las de AXA y VR ENT (P-82), entre ellas `organizar_objeciones_axa.py`;
  - las de la CO-G05 y el art. 8 (P-140): `main.py`, `few_shot_gold.py`,
    `normativa_completa.py` y dos pruebas;
  - las del párrafo de tarifa (P-59): una prueba y la batería.
- **Se cambiaron:**
  - el lote del Dispensario, en el registro → P-171;
  - COOSALUD → P-172: en el registro, en `docs/CONTEXTO_COOSALUD.md` y en
    `tools/README_consolidar_coosalud.md`;
  - «cuál manda es la P-140», que es la del art. 57 → P-173: en
    `tools/bateria_ia_casos_3.json` y en el documento de la batería. Una
    prueba exige que esos dos digan lo mismo, y siguen iguales.
- **Las bitácoras no se tocaron:** son el registro de lo que pasó.

**Contra la causa (mandamiento 11).** Una prueba nueva pone el gate en ROJO si
un número se define dos veces. Contra el registro de la base atrapa el G-42.
También comprueba que cada renumerada y cada cita cambiada quedaron donde
deben.

#### PENDIENTE

- Esto viaja en la rama con el siguiente cambio de código (la fase 4), sin PR
  propio (`CLAUDE.md`).

#### LO QUE SIGUE

- **Fase 4 de «Radicar facturas», Seguimiento,** en pantalla y sin correos
  (RF-10).
- **El menú (G-45):** arriba, el recorrido de Yesid; lo demás a «Más
  herramientas», sin borrar nada.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`:
  - G-42 de los bots → G-46; G-43 a G-46 a la sección 1; una nota en G-45
    (PN-25);
  - P-59 del Dispensario → P-171, P-82 de COOSALUD → P-172, P-140 del art. 57
    → P-173, cada una con su nota;
  - las dos citas que eran de las renumeradas.
- `docs/CONTEXTO_COOSALUD.md` y `tools/README_consolidar_coosalud.md`: P-82 →
  P-172.
- `tools/bateria_ia_casos_3.json` y `docs/BATERIA_PRUEBA_IA_DIFICILES.md`: la
  cita del art. 57 → P-173.
- `tests/test_tools/test_el_registro_no_repite_numeros.py` (nuevo, 5 pruebas).
