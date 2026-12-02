### Fase 1 de la normativa: las fichas del nivel A y lo que recibe la IA (01-12)

**El pedido.** Yesid, sobre el plan de normativa (MG-36): «dale, arranca la fase 1».

**Las fichas.** Se cargaron 71 artículos de 20 normas del nivel A. El texto de cada uno
salió del normograma de la Supersalud, letra por letra. Cada artículo dice:

- su título;
- para qué sirve en una glosa, en una línea que se ve en la biblioteca de normas;
- si se le da a la IA, para qué familias de glosa.

Lo principal:

- **Res. 2284 de 2023, el manual de glosas: completa, sus 13 artículos.**
  - Art. 3: la entidad no puede exigir soportes de más.
  - Art. 4: las causales son taxativas, la glosa infundada obliga a pagar intereses de
    mora y no se aplican porcentajes globales.
  - Art. 6: la devolución va una sola vez y dentro de los 5 días hábiles.
  - Art. 12: para el grupo 1, el de alta complejidad como el HUS, rige desde el
    01-02-2025.
  - El art. 5, que ya estaba, quedó completo: le faltaba la última oración.
- **Res. 2335 de 2023, la de autorizaciones.**
  - Arts. 8 y 9: si la entidad no contesta a tiempo, el hospital presta, factura con la
    prueba de la solicitud y la entidad «no podrá formular glosa» por servicio no
    autorizado.
  - Art. 10: cuánto dura una autorización.
  - Rige para el HUS desde el 01-02-2025, y la Res. 3047 de 2008 quedó derogada desde el
    01-04-2026.
- **Res. 948 de 2026, la del RIPS.**
  - Art. 15: 22 días hábiles para radicar la factura con el RIPS validado.
  - Art. 8: la glosa por la calidad de los datos del RIPS que no cambia el valor se
    contesta con nota de ajuste.
- **Res. 2718 de 2024**, el plan de beneficios de 2025, con los mismos artículos que ya
  tenía el de 2026.
- **Las demás del nivel A**, con su objeto, su transitoriedad y su vigencia:
  - Ley 2015 de 2020;
  - CIE-11;
  - SIIFA;
  - RDA;
  - lo no financiado con la UPC;
  - presupuestos máximos;
  - exclusiones;
  - las modificatorias de 2024. De estas, la ficha avisa las que ya no rigen porque
    otra las volvió a cambiar.

**Lo que recibe la IA.** Antes, de cada norma le llegaban los dos primeros artículos del
catálogo, recortados en 300 letras. En una glosa SO o FA no le llegaba ni un artículo de
la Res. 2284. Ahora:

- de cada norma le llegan los artículos de la familia de la glosa:
  - la SO recibe los arts. 3 y 4 de la 2284;
  - la FA, el 4;
  - la devolución, el 5 y el 6;
  - la AU, los arts. 8 y 9 de la 2335;
- cuando lo que importa está al final del artículo, la ficha dice qué pedazo literal le
  llega. Es el caso del «no podrá formular glosa»;
- no le llega una norma que no regía el primer día de la atención:
  - una glosa CO de 2025 recibe la Res. 2718 de 2024, y una de 2026, la 2765 de 2025;
  - sin fecha se mira hoy, como con el contrato;
  - la AU de antes del 01-02-2025 no recibe la 2335.

**Un defecto que destapó la carga, y su arreglo.** Al cargar un artículo se apagaba el
aviso «no se pudo verificar». La paráfrasis falsa de ese artículo pasaba callada. El papel
real c08 de la 549506 dice «RESOLUCIÓN 2284/2023, ARTÍCULO 1, QUE DELIMITA LOS CRITERIOS
DE EXCLUSIÓN», y el art. 1 es el objeto de la resolución.

Ahora el revisor compara lo que la cita le atribuye a un artículo cargado con su texto.
Si no trae ni una palabra suya, avisa en «baja», sin frenar el escrito. No mira:

- lo que va entre comillas, porque eso lo revisa la cita literal;
- lo que dice el escrito con su propia voz, como «… SE REAFIRMA QUE…».

**Cómo se probó.**

- 89 pruebas nuevas en `tests/test_services/test_la_fase_1_de_la_normativa.py`. Con el
  código de antes no cargan siquiera.
- El juego dorado da lo mismo antes y después: 27 papeles, 76 hallazgos, los mismos 26 con
  hallazgo grave.
- Los 11 dictámenes con defectos tampoco cambian.
- En los 282 escritos y plantillas guardados en el repositorio cambian 4, todos para
  bien:
  - tres citas literales verdaderas dejan de salir como falsas. Una es la plantilla FA-G02
    del banco, la de los 22 días hábiles, que salía marcada como cita falsa;
  - sale un aviso cierto: un escrito decía que el art. 20 del Decreto 4747 «exige
    demostración probatoria de nexo causal», y ese artículo trata del RIPS.
- Se actualizaron 4 pruebas que fijaban el estado de antes.
- Además se cambió la búsqueda de la biblioteca: la Ley 2015 le quitaba el primer
  puesto a la Ley 23 de 1981 en «historia clínica».

**El arreglo del registro de esta tarde** (P-277 → P-284 y P-278 → P-285) viaja en este
mismo PR. Así queda un PR por fase.

#### PENDIENTE

- **Verla en el PC**, cuando esté fusionada y desplegada: una glosa AU de 2026 debe traer
  los arts. 8 y 9 de la Res. 2335 con el «no podrá formular glosa». Hasta entonces la
  casilla de la Fase 1 del tablero no se marca.
- **P-285, para Jurídica**, tiene dos cosas nuevas:
  - la plantilla FA-G02 cita el art. 14 de la Res. 2275 de 2023, derogada desde el
    14-05-2026;
  - falta decidir desde qué fecha se le da a la IA la Res. 948 de 2026, que cuenta los
    plazos desde que se expide la factura. Mientras tanto la 948 está en el catálogo, pero
    no le llega a la IA.
- **El revisor no lee los artículos del Decreto 780 por su número con puntos**
  («2.5.3.4.10» lo lee como «2», sin la norma). Esas citas no se revisan. Arreglarlo
  hace falta antes de cargarle artículos al 780.
- **Ley 100 en las AU y en las devoluciones:** cuando la urgencia no viene al caso, el
  art. 168 no va, y entra el 177, que es la definición de EPS. Se arregla con las
  familias en sus artículos, como se hizo con la 2284.
- **P-284**, quién valida el plan y en qué orden van las familias, sigue esperando.

#### LO QUE SIGUE

- Lo de arriba que no espera a nadie: el número con puntos del Decreto 780 y las familias
  de la Ley 100.
- La Fase 2, el mapa de defensa por familia, cuando Yesid diga quién lo valida (P-284).

#### CHANGELOG

- `app/services/normativa_completa.py`:
  - 71 artículos literales en 20 normas, con `familias`, `pedazo_para_la_ia`,
    `ultimo_articulo`, `ultimo_articulo_fuente` y `articulos_completos`;
  - `rige_desde` en las Res. 2335 de 2023, 2718 de 2024 y 2765 de 2025;
  - nuevas `rige_el_dia()` y `articulos_para_la_familia()`;
  - en `normas_relevantes_para_codigo`, la AU suma la Res. 2335, y CO, IN y ME la 2718.
- `app/services/glosa_ia_prompts.py`, en el bloque de normativa literal:
  - filtra por `rige_el_dia` con el primer día de la atención;
  - escoge los artículos con `articulos_para_la_familia`;
  - el art. 5 de la 2284 va adelante si la glosa habla de radicación;
  - usa el `pedazo_para_la_ia`, de hasta 700 letras.
- `app/services/citation_verifier.py`: nueva `_lo_que_no_trae_el_articulo()`, y el
  aviso en «baja» de la paráfrasis que no trae ni una palabra del artículo cargado.
- Pruebas:
  - nueva: `tests/test_services/test_la_fase_1_de_la_normativa.py`;
  - actualizadas: `test_la_fase_0_de_la_normativa.py`, `test_articulos_sin_texto.py`,
    `test_la_3047_esta_derogada.py` y `test_lo_que_mostro_la_bateria_nueva_del_06_10.py`.
- Documentos:
  - `docs/DECISIONES_DEL_AUDITOR.md`: MG-36 con la Fase 1, y P-285 con dos cosas
    nuevas;
  - `docs/PLAN_NORMATIVA_DEL_MOTOR.md`: la sección 12;
  - `PROYECTO.md`: la Fase 1.
