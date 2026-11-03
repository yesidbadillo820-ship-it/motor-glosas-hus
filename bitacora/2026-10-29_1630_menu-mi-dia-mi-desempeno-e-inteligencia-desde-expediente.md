### El menú: «Mi día», «Mi desempeño» e «Inteligencia» se abren desde «Expediente» (29-10)

**Qué pidió Yesid.** Mandó los tres botones del menú de la página de siempre:
«estos apartados me gustaria quitarlos o unificarlos en el boton que dice
EXPEDIENTE porque veo que son cosas que no me aportan nada y si me llenan
todo». Quedó como PN-16 en `docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que se hizo.**
- Para coordinación y administración, «Mi día», «Mi desempeño» e
  «Inteligencia» salen del menú.
- «Expediente» tiene arriba un renglón «También desde aquí», con los tres
  botones. Al abrir una de esas pantallas, el menú deja marcado «Expediente».
  Pasa lo mismo si se llega por la barra de arriba o por el buscador.
- No se borró ninguna pantalla: siguen funcionando igual.

**Lo que no cuadra.**
- «Expediente» es solo de coordinación. Para el gestor, «Mi día» es una de sus
  seis pantallas de todos los días: Yesid lo decidió el 06-10, «6 arriba, el
  resto plegado». Si se las quitáramos también a él, se quedaría sin ellas.
  Por eso al gestor le siguen saliendo, y queda la pregunta P-157.

#### PENDIENTE
- **P-157:** ¿al gestor también se le quitan «Mi día» y «Mi desempeño»?
- Verlo en el PC después del autodespliegue: el menú de Yesid sin los tres y
  «Expediente» con su renglón.

#### LO QUE SIGUE
- Lo que Yesid diga de P-157, y de P-153 a P-156, que siguen abiertas.

#### CHANGELOG
- `static/index.html`:
  - los tres botones llevan `data-en-expediente="1"`;
  - `aplicarPermisosDelMenu` los esconde solo para coordinación;
  - `sidebarTab` marca «Expediente» cuando se abren desde un botón escondido;
  - el panel `#p-expediente` tiene el renglón `.exp-otras`.
- `tests/test_frontend/test_lo_que_se_abre_desde_expediente.py` (nuevo).
