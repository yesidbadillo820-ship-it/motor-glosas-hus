### Auditoría, Fase 3.4, lo que faltó: el tope de las exportaciones (11-12)

Sigue la orden de Yesid del 11-12: «sigue y no te detengas, completa todo el plan». Al
repasar la sección 7 de su auditoría («Cómo sabremos que mejoró»), Claude vio que una señal
no se había cumplido del todo: «Rutas con límite propio: … todas las de IA y exportación».
El 07-12 solo se les puso tope a las 13 rutas de IA. El plan (punto 3.4) y el hallazgo 4.8
nombraban también las exportaciones.

Lo que se hizo:

- **El inventario.** De las rutas del motor, 90 entregan un archivo (Excel, PDF, ZIP, CSV),
  en 27 archivos. Solo una tenía tope, y era de IA. Se miró cada una: cuáles arman el
  archivo en el momento (las caras) y cuáles entregan uno ya guardado.
- **El tope, por persona y por minuto, en las 61 que arman el archivo** (lo propuso
  Claude, P-323; Yesid lo aprobó el 13-12-2026):
  - 10 para el motor entero o un informe de muchas entidades (22 rutas: el respaldo, todas
    las glosas a Excel, el formato DGH, el informe de gestión…);
  - 30 para un paquete de muchos documentos o una acción que lo arma (15: el ZIP de los PDF
    radicables, el consolidado, la carpeta de una entidad…);
  - 60 para un documento (24: el PDF de una glosa, un acta, un oficio, el PDF que baja el
    robot), como «Analizar».
- **Las 28 que no llevan tope dicen por qué:** entregan un archivo ya guardado (soportes,
  adjuntos, el paquete ya armado), son los avisos en vivo de la pantalla o son archivos
  fijos de la página.
- **Los robots no lo alcanzan.** El que más baja es el PDF radicable de cada factura
  (`tools/radicador_comun.py`), y pide uno por factura, entre los pasos del portal. La
  página nueva baja el ZIP de lo LISTO de a 50, uno tras otro. Si alguien lo alcanza, ve
  «Se pidió este archivo muchas veces seguidas. Espere un minuto y vuelva a intentar.»
- **Por qué no con el decorador de siempre.** `@limiter.limit` envuelve la función. Con las
  anotaciones diferidas, que usan 12 de los 21 archivos tocados, el motor no arranca: es lo
  que pasó el 08-12 con cinco archivos. El tope nuevo va en la ruta como dependencia, y
  cuenta en el mismo lugar que los de IA.
- **La prueba** (`tests/test_api/test_las_exportaciones_tienen_tope.py`, 96 casos): cada ruta
  con su tope; una guardia que no deja entrar una ruta nueva que entregue un archivo sin
  tope ni razón; y la undécima exportación de todas las glosas en un minuto responde 429.
  Comprobado al revés: con una ruta sin tope y otra con el tope cambiado, la prueba falla
  en las dos.
- **Las pruebas que ya usaban esas rutas** (102 archivos, sin los del navegador): 2.430
  pruebas, todas pasan. Ninguna pide un archivo más veces de las que deja su tope.
- **Yesid aprobó los topes** el 13-12-2026: «Si me sirve los topes, agregalos» (P-323). Si alguien se topa con
  el aviso haciendo su trabajo normal, se sube el de esa ruta.

#### PENDIENTE

- Verlo en el PC después de fusionar: bajar un Excel, un PDF y un ZIP como siempre. Es la
  prueba con datos reales.
- Fusionarla de último, después de la cadena de la Fase 2 y la 2b: la rama sale de la parte 4,
  porque toca `glosas.py`, que la parte 3 también parte (sobre `motor-glosas` solo, los dos PR
  chocarían en ese archivo).

#### LO QUE SIGUE

- Encender la CSP de verdad (lo que falta de la Fase 3): semanas, pantalla por pantalla.

#### CHANGELOG

- `app/core/rate_limit.py`: `tope_por_minuto(tope)`, dependencia de FastAPI con el mismo
  almacén y la misma llave que `limiter`; responde 429 con `Retry-After: 60`.
- `app/api/routers/` (21 archivos): `dependencies=[Depends(tope_por_minuto(...))]` en 61
  rutas. Las actas de la mesa tienen dos direcciones (`.xlsx` y `.xlsm`), y el tope va en
  las dos.
- `tests/test_api/test_las_exportaciones_tienen_tope.py`: nueva.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md` (sección 3c), `PROYECTO.md` (Fase 3) y
  `docs/DECISIONES_DEL_AUDITOR.md` (P-323, resuelta el 13-12-2026).
