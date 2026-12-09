"""El arranque del motor, en piezas (F1 del plan del fin de semana, 28-11-2026).

Antes todo esto vivía en `app/main.py`, que tenía 2.438 renglones y era el archivo que
más tocaban las sesiones a la vez. Se partió sin cambiar lo que hace: el código se
movió tal cual, y `app/main.py` sigue entregando los nombres de siempre
(`from app.main import app`, `CONTRATOS_DEFAULT`, `lifespan`…).

- `ciclo.py`: lo que corre al arrancar y al cerrar el motor (`lifespan`): la conexión a
  la base, las columnas y tablas que faltan, los índices, las semillas, los relojes de
  fondo y el vigía.
- `semillas.py`: los contratos que se siembran si faltan, y la huella de la plantilla
  que ya trae la norma vigente.
- `indices.py`: los índices que el arranque les pone a las bases que ya existían.
- `capas.py`: los manejadores de errores y las capas (middlewares) por las que pasa
  cada petición, en el orden de siempre.
- `rutas.py`: las rutas que monta el motor, en el orden de siempre.
- `esquema_alembic.py` (08-12-2026, Fase 4.1 de la auditoría): Alembic sella la base que
  nunca lo tuvo y le aplica las migraciones nuevas, después de los ALTER congelados de
  `ciclo.py`.
"""
