### El «cerebro»: registro de las decisiones del auditor (09-10, tarde)

Yesid pidió que la solución quedara «también en tu cerebro para que no me ande
preguntando la misma chingadera cada vez que suba un trabajo». Claude no guarda
memoria de un chat a otro, y lo que se sube a un chat se pierde. Lo único que
cada chat lee al arrancar es lo que está escrito en el repositorio. Por eso
quedó **`docs/DECISIONES_DEL_AUDITOR.md`**: las decisiones y preferencias
permanentes de Yesid, con la regla de oro «lo que está aquí no se vuelve a
preguntar: se hace».

- Se armó barriendo `BITACORA.md`, la carpeta `bitacora/`, `CLAUDE.md`, los
  `docs/CONTEXTO_*.md` y los mensajes de Yesid en el chat del 22-09 al 09-10.
  Se usaron cuatro buscadores, uno por frente. Cada decisión la volvió a
  comprobar contra su fuente un agente escéptico: se sostuvieron 249 y se cayó
  1.
- Tiene 7 secciones:
  1. General y forma de trabajo, que abre con lo que más le ha molestado;
  2. COOSALUD;
  3. OBJECIONES para DGH, comunes a todas las entidades;
  4. Dispensario/SIMED;
  5. ADRES y demás entidades;
  6. lo que otros documentos todavía dicen distinto;
  7. lo pendiente de decidir (eso sí se pregunta, una vez).
- Cada decisión lleva un código para corregirla («corrija la CO-12»), qué se
  hace sin preguntar, la fecha y la fuente.
- `CLAUDE.md` ahora manda leerlo antes de preguntarle algo al auditor: la
  sección 1, la del frente, la 3 si toca OBJECIONES y los pendientes del
  frente. También manda anotar ahí cada decisión nueva, en el mismo commit.
- Al guardarlo se corrigieron dos cosas de la sección 6:
  - `CLAUDE.md` ya nombra el registro;
  - se quitó de `docs/CONTEXTO_COOSALUD.md` el usuario del portal VCO que traía
    el ejemplo de `setx`. Es el código de habilitación del hospital, que es
    público, pero no va junto a las credenciales.

#### PENDIENTE

- Que Yesid lo lea y corrija lo que no sea así. Lo que él corrija manda.
- La sección 6 lista documentos y bots que todavía dicen otra cosa:
  - `respuesta_tramites_dgh.py`: trae 499 por defecto y cuenta la
    extemporaneidad con la fecha del cargue;
  - varias guías: dicen `C:\temp-notas` y `git pull`;
  - `docs/OBJECIONES_DGH_WEB.md`: la celda vacía;
  - y otros más.

  Se corrigen cuando se toque cada frente.
- La sección 7 tiene las decisiones que faltan. Se preguntan una vez, cuando el
  frente aparezca.

#### LO QUE SIGUE

- Cada chat nuevo: leer el registro antes de preguntar, y anotar ahí cada
  decisión nueva de Yesid.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md` (nuevo).
- `CLAUDE.md`, protocolo de bitácora: leer el registro al iniciar y anotar en
  él las decisiones nuevas.
- `docs/CONTEXTO_COOSALUD.md` §4: el ejemplo de `setx` sin el usuario real.
