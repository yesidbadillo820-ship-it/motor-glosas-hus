### Agente de IA, Fase 5: la pantalla y las métricas (17-12)

Sexta y última fase del prompt maestro del agente (G-80), encima de la Fase 4. Lo que
cambia para el área:

- **El agente ya tiene su pantalla, sin consola.** En la página nueva, menú
  «2 · Responder → Agente de IA» (con la etiqueta «En prueba»):
  - «Tomar la siguiente glosa» o «Preparar esta glosa» con su número. Tarda minutos, y la
    pantalla dice cuánto lleva.
  - Los trabajos van por grupo: por aprobar, esperando datos, aprobados, corriendo y
    cerrados.
  - Cada trabajo se abre en una ventana con el resumen, lo que falta, lo que impide
    liberarlo y lo que hay que mirar. También trae el borrador completo, los pasos y la
    evidencia.
  - El título del escrito dice de quién es. Dice «El borrador del agente» solo si el
    escrito es el mismo que dejó el agente, comparado por su huella. Si alguien lo cambió
    después, dice «cambiado después». Si el trabajo no guardó esa huella, dice solo «El
    escrito que la glosa tiene ahora», sin afirmar quién lo escribió. Se agregó el 18-12.
  - Si espera datos, el cuestionario se contesta ahí mismo y el agente vuelve a preparar
    la glosa.
- **Los botones son de la persona.** «Aprobar y liberar» aprueba el borrador que se ve.
  Si el verificador lo frena, sale «Aprobar igual» (G-79). Los demás:
  - «Rechazar» pide el motivo.
  - «Preparar radicación» muestra la lista de chequeo.
  - «Radicar» dice los pasos de «Marcar radicada» o, en modo completo y con robot, pide
    el GI del día.
  - «Seguimiento» cierra el trabajo cuando la entidad ya tiene la glosa radicada.
- **«Ver lo que cambió»** compara el borrador del agente con el escrito de ahora: qué
  palabras quitó o agregó la persona. Con eso se mejoran las reglas.
- **Las métricas, para coordinación y sin datos de pacientes:**
  - los trabajos de los últimos 30 días y los que esperan a una persona;
  - los aprobados, los aprobados igual, los rechazados y los **corregidos antes de
    aprobar**;
  - el tiempo por trabajo y por qué se detuvieron;
  - los días de la recepción a la respuesta, con el agente y a mano.

Lo propuso Claude: lo «a mano» se cuenta con el cambio a RESPONDIDA que deja el registro
de actividad. Si otra forma de responder no deja esa marca, esa glosa no entra en la
cuenta.

#### PENDIENTE

- Usar la pantalla con glosas reales en el PC cuando las fases estén fusionadas.
- Decidir si en el PC se prende el modo completo (`AGENTE_MODO=completo`).
- Que Yesid diga si quiere reparaciones automáticas.

#### LO QUE SIGUE

- Las baterías de cada fase, una por una, y su PR cuando cada una salga VERDE (G-77).
- Con la primera semana de uso en el PC: mirar en las métricas por qué se detienen los
  trabajos y qué corrigen las personas, y ajustar las reglas.

#### CHANGELOG

- `static/v2/v2-agente.js` (nuevo), `static/v2.html` y `static/v2/v2-base.js`: la
  pantalla, su lugar en el menú y su dibujo (`agente`); estilos `ag-*` en
  `static/v2/v2.css`.
- `app/services/agente/metricas.py` (nuevo): las métricas sin datos de pacientes.
- `app/services/agente/consulta.py`: `listar` (lo de cada quien, una sola consulta) y
  `diferencias` (la versión `AGENTE_BORRADOR` contra el escrito de ahora).
- `app/services/agente/huella.py`: `del_contenido` y `CAMPOS_DEL_CONTENIDO`, de donde
  ahora los toma la aprobación.
- `orquestador.py`: el trabajo guarda `borrador_huella`, `borrador_listo` y `bloqueos`.
- `app/api/routers/agente_trabajos.py`: `GET /agente/trabajos`,
  `GET …/{id}/diferencias` y `GET /agente/trabajos/metricas` (coordinación).
- Pruebas: `tests/test_services/test_agente_fase5_pantalla.py`, tres más en
  `tests/test_api/test_agente_trabajos.py`, y las del menú (44 botones) y de las rutas que
  llama la pantalla.
