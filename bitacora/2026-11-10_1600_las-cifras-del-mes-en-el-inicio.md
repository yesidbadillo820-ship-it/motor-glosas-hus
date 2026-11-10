### Las cifras del mes en el Inicio (10-11)

**Lo que pidió Yesid el 10-11-2026**, con dos imágenes de ejemplo: «me gustaria que
en el inicio salga valores y datos asi» (el embudo del dinero) y «algo asi» (las
normas que más se citan y el caso del mes, contado completo). Las cifras de las
imágenes son de ejemplo, no del hospital.

**Lo que se hizo.** El Inicio de la página nueva lleva, debajo de las tarjetas, tres
piezas con las cifras del motor:
1. **El embudo del dinero del mes:**
   - facturado → glosado → respondido dentro del plazo → levantado en conciliación
     → glosa que se sostuvo;
   - cada etapa con su barra, su porcentaje y, al pasar el ratón, de dónde sale;
   - al pie, lo que aún no tiene mesa agendada: las glosas ratificadas sin mesa en
     el calendario, cuándo vence la más próxima y cuántas ya vencieron.
2. **Las normas que más se citan:** en cuántos escritos del mes sale cada norma,
   con barras.
3. **El caso del mes, contado completo:**
   - la glosa con más plata en discusión entre las que llegaron este mes, con sus
     cinco pasos: llegó, análisis, radicada, mesa y en qué terminó;
   - la entidad, lo que está en discusión y el plazo;
   - su número la abre en la bandeja.

**La regla de la casa: no se inventa ninguna cifra.**
- Cada cifra sale de una tabla del motor y lo dice.
- Lo que el motor no tiene sale «sin dato», con el motivo. Por ejemplo, lo
  facturado sale de la Radicación de Cuentas del DGH; si no se ha cargado en
  Pre-auditoría, dice que falta esa carga, no «$ 0».
- **De dónde sale cada cifra** lo propuso Claude y está pendiente de que Yesid lo
  confirme (P-181 en el registro). Lo principal:
  - son las cifras del mes, no las de un mismo grupo de glosas: lo que se concilia
    en noviembre son glosas de meses anteriores;
  - lo levantado y lo que se sostuvo se miden contra lo que entró a las mesas, y
    suman el 100 %.

**Lo que no cuadraba en la imagen de ejemplo** (se dice en una línea): «42,0 % de lo
respondido» era $ 828 M de $ 1.973 M, es decir, de lo glosado. De lo respondido
habría sido 51,4 %.

**La prueba, en la copia de prueba con datos ficticios:**
- **La ruta contesta en 0,11 s** y el Inicio pinta las tres piezas en 0,4 s, sin
  errores en la página.
- **Lo facturado sale «sin dato»:** la copia no tiene la Radicación de Cuentas del
  DGH.
- **Lo glosado:** $ 404 M en 791 facturas.
- **Lo levantado y lo que se sostuvo salen de la mesa 999:**
  - $ 76.800 levantado (35,6 %);
  - $ 138.900 que se sostuvo (64,4 %).
- **Al pie:** 92 ratificadas sin mesa, por $ 60,3 M.
- **Las cifras pequeñas** («$ 76.800» al lado de «$ 404 M») van al lado de su
  barra, donde se leen.
- **La batería la puso una vez en ROJO, y se arregló:**
  - la prueba de «Radicar facturas» entra por el Inicio y sale enseguida;
  - cuando llegaban las cifras del mes, sus cajas ya no estaban y saltaba «Cannot
    set properties of null»;
  - ahora, si el Inicio ya no está en pantalla, no se pinta nada (dos pruebas
    nuevas).

#### PENDIENTE

- **Que Yesid confirme de dónde sale cada cifra (P-181)**, o diga qué cambia.
- **En el PC, con los datos reales:**
  - ver el Inicio;
  - comprobar que lo facturado coincide con la Radicación de Cuentas del DGH
    cargada, y que las normas y el caso del mes tienen sentido.

#### LO QUE SIGUE

- **Radicación y plazos** ya se evaluó
  (`bitacora/2026-11-10_1608_prueba-y-error-de-radicacion-y-plazos.md`): faltan sus
  arreglos, si Yesid dice «dale».

#### CHANGELOG

- `app/services/inicio_del_mes.py`, nuevo: `cifras_del_mes`, con `embudo`,
  `normas_mas_citadas` y `caso_del_mes`. Si una pieza falla, las otras salen.
- `app/api/routers/inicio_del_mes.py`, nuevo: `GET /inicio/cifras-del-mes`
  (registrado en `app/main.py`).
- `static/v2/v2-inicio.js`: el bloque `#ini-mes`, `cargarCifrasDelMes`,
  `pintarEmbudo`, `pintarNormas` y `pintarCaso`; `static/v2/v2.css`, sus estilos.
- **Pruebas:**
  - `tests/test_services/test_inicio_del_mes.py` (17);
  - `tests/test_api/test_inicio_del_mes_api.py` (3);
  - `tests/test_frontend/test_el_inicio_dice_las_cifras_del_mes.py` (15).
- **Documentos:**
  - `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.1);
  - `docs/DECISIONES_DEL_AUDITOR.md`: PN-27 (el pedido, con sus palabras) y P-181
    (de dónde sale cada cifra, pendiente).
- Lo que se usó para probar está en el scratchpad de la sesión, no en el
  repositorio: `inicio/ver_inicio.js` y las capturas.
