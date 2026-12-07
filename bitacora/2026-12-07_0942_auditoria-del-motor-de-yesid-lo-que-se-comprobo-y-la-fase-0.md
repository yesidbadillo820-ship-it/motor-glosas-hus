### La auditoría del motor de Yesid: lo que se comprobó y la Fase 0 (07-12)

**07-12-2026.** Es del frente del Motor de Glosas. Yesid auditó el motor y mandó al chat diez
hallazgos y un plan en seis fases: «bueno aparte de lo pendiente le hice una auditoria a el
motor y estos son los hallazgos que encontre». Para que no se pierda con el chat, el texto
completo quedó en `docs/AUDITORIA_DEL_MOTOR_07122026.md`, con lo que se comprobó.

**Lo que se comprobó en el código, hallazgo por hallazgo.**

- **Cuadran:** la función `analizar` mide 9.328 renglones; la sesión vive en el navegador
  480 minutos y no hay CSP; no se medía la cobertura; las dos rutas públicas contaban de
  más; el esquema de la base se arma a mano al arrancar (38 `ALTER TABLE`) y Alembic tiene
  una sola migración; la migración de emergencia era solo de PostgreSQL; los documentos de
  la auditoría de mayo quedaron viejos.
- **Además de lo que dice la auditoría:** cambiar la clave no bota las sesiones abiertas
  (se anota la fecha del cambio, pero nadie la mira al validar el token).
- **No cuadran del todo:**
  - las cuatro rutas de «Analizar» sí tienen tope de peticiones (60 por minuto; el masivo,
    6);
  - en `app/` no quedaban `except: pass` mudos (192, todos con su comentario) ni archivos
    de texto abiertos sin codificación (el único es una prueba de permiso que no escribe
    nada);
  - el motor monta 1.039 rutas, no 862, y la batería completa corre 38.111 pruebas más 347
    del juego dorado, en 19 minutos.
- **Ya existía:** los «casos de oro» que pide la Fase 1 son el juego dorado (347 papeles
  reales en cada batería).
- **Visto de paso:** el chequeo «profundo» de la salud del motor nunca miró el programador
  del pre-análisis (pide un nombre que ese módulo no tiene) y siempre dice «ok». No se tocó:
  qué debe decir cuando los programadores están apagados a propósito lo decide Yesid.
- **No se midió:** los 911 lugares con consultas dentro de un bucle ni las 23 rutas
  públicas.

**La Fase 0, hecha de una vez (G-71)**, en la rama `opencode/auditoria-fase-0`:

- `/sistema/healthcheck-profundo`: si la base falla, ya no muestra el error, que puede traer
  la ruta del archivo; el error va al registro del servidor.
- `/sistema/ia-presence`: ya no dice cuántos caracteres tiene cada clave, ni la nota
  interna. Sigue diciendo si cada una llegó, que es lo que mira el indicador de la IA.
- La migración de emergencia: en SQLite responde «solo sirve en PostgreSQL; no se cambió
  nada», sin tocar la base.
- `AUDITORIA.md`, `ARCHITECTURE.md` y `AUDIT_CHECKLIST.md` dicen arriba que son históricos;
  la lista trae cómo está hoy cada pendiente y dónde se ve.
- La línea base de cobertura: `docs/COBERTURA_LINEA_BASE_07122026.md`. Las pruebas recorren
  el **89,5 %** de los renglones del motor (`app/`), y el 87,7 % de `glosa_service.py`. Lo
  menos probado es el que saca las cláusulas de los contratos con la IA (8,5 %). Ojo: dice
  qué renglones corren, no si las pruebas comprueban bien lo que pasa en ellos.
- Cada arreglo se deshizo una vez a propósito y las pruebas lo notaron (4 de 4).

#### PENDIENTE
- Que Yesid decida P-311: si el plan de la auditoría va antes de F14, después o a la par;
  qué dice el chequeo de los programadores cuando están apagados; la vida del token; y,
  con los números de la Fase 4, SQLite o PostgreSQL.
- Fusionar el PR de la Fase 0 (Yesid).

#### LO QUE SIGUE
- La Fase 1 de la auditoría, cuando Yesid diga dónde entra: congelar lo que entra y lo que
  sale de `analizar` (1.2) y un umbral de cobertura que no baje (1.3).

#### CHANGELOG
- `app/api/routers/sistema.py`: `healthcheck-profundo` sin el error de la base en la
  respuesta (va al registro); `ia-presence` sin el largo de las claves, sin `rol` y sin
  `nota`.
- `app/api/routers/admin.py`: `migracion-emergencia` responde 409 fuera de PostgreSQL.
- `requirements-dev.txt`: `pytest-cov==7.1.0` y `coverage==7.18.0`.
- `AUDITORIA.md`, `ARCHITECTURE.md`, `AUDIT_CHECKLIST.md`: el aviso de histórico.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`, `docs/COBERTURA_LINEA_BASE_07122026.md` y su
  `.csv` (nuevos),
  `docs/DECISIONES_DEL_AUDITOR.md` (P-311) y `PROYECTO.md` («La auditoría del motor»).
- Pruebas: `tests/test_api/test_healthcheck_profundo.py`,
  `tests/test_api/test_ia_presence_no_muestra_las_claves.py` y
  `tests/test_api/test_migracion_emergencia_solo_postgres.py` (nueva).
