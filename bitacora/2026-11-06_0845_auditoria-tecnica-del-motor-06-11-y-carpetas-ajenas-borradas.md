### Auditoría técnica del motor y las dos carpetas ajenas, borradas (06-11)

Yesid, 06-11-2026, pidió revisar el motor antes de seguir con MUTUAL y FAMISANAR:
«comienza por el punto 1… Primero realiza la auditoría, presenta los hallazgos y
plantea el plan de trabajo». En la auditoría solo se leyó y se midió. Lo único que
se cambió fue lo que él ordenó: «edicion-coleccionista/ y la-guerra-del-dios-creador/
eliminalos».

**Las dos carpetas, borradas.**
- Eran dos proyectos personales, un libro y un manga, guardados dentro del
  repositorio del motor:
  - `edicion-coleccionista/`: 31 archivos, unos 24 MB;
  - `la-guerra-del-dios-creador/`: 665 archivos, unos 105 MB.
- Nada del motor las usaba: ni el código, ni las pruebas, ni la configuración. Solo
  las nombraban `BITACORA.md` (el punto 13 del MAPA y una entrada vieja) y la nota
  `bitacora/2026-10-05_1816_manga-arte-real-con-animagine.md`.
- Siguen en el historial de git. Si algún día se necesitan, se recuperan de ahí.
- El punto 13 del MAPA de `BITACORA.md` todavía las nombra. No se tocó a mano, que
  es la regla de ese archivo: se corrige cuando se junte la bitácora.
- En el PC, el autodespliegue las quita solo de `C:\motor-glosas\repo`.

**Lo que se encontró.** Cada cifra se volvió a medir el 06-11 contra el código.

1. **Seis consultas de cartera suman el saldo de una factura una vez por cada
   glosa.** Si una factura tiene tres glosas, su saldo cuenta tres veces.
   - Están en `app/api/routers/glosas_stats.py`:
     - cobranza-eps-vencidas, renglón 2512;
     - eps-totales-snapshot, 4219;
     - saldo-evolucion-mensual, 5127;
     - eps-tiempo-en-pipeline, 5334;
     - aging-cartera-saldo, 6897;
     - cartera-por-eps, 6967.
   - Hoy ninguna pantalla las llama, solo sus propias pruebas. Dos de ellas están
     en `docs/CONTRATO_CONSTRUCCION_SINAC_OS.md`, para una pantalla futura.
   - La que sí usa la pantalla de inicio, dashboard-cobranza, ya cuenta cada
     factura una sola vez (arreglo «Ronda 30»).
2. **«Glosa cerrada» está definida en 119 sitios, con cuatro listas distintas.**
   - 116 copias dicen ACEPTADA, LEVANTADA, ARCHIVADA y CONCILIADA. Están en
     `glosas_stats.py` (52), `admin.py` (28), `usuarios.py` (16), `glosas.py` (15),
     `sistema.py` (4) y `contratos.py` (1), todos en `app/api/routers/`.
   - `app/services/mi_dia.py:32` agrega RATIFICADA y ANULADA.
   - `app/api/routers/diagnostico_calidad.py:39` agrega RATIFICADA y quita
     ARCHIVADA.
   - `app/services/motor_vencimientos.py:54` agrega RADICADA_EN_EPS, RESUELTA y
     PARCIALMENTE_ACEPTADA.
   - Por eso una glosa RATIFICADA sale cerrada en «Mi día» y abierta en los
     tableros. Si RATIFICADA es cerrada o sigue viva lo decide Yesid: no está en
     el registro de decisiones.
3. **La regla del CROTIPOBJ (regla fija 2) está copiada en los 15 bots de
   OBJECIONES** (`tools/organizar_objeciones_*.py`).
   - Cuando un renglón llega sin código de glosa, cuatro de ellos (dispensario,
     famisanar, saludtotal y savia) lo cuentan como administrativo. Con eso, una
     factura solo médica saldría MIXTA (2) y no MÉDICA (1).
   - Los otros once no lo cuentan.
   - No se ha visto en un lote real. No está comprobado que haya pasado.
4. **Dos archivos vacíos que nadie usa:** `app/services/digest_ejecutivo.py`
   (11 renglones) y `app/services/exportar_gerencial.py` (7).
5. **La clave que firma las sesiones.**
   - Si el PC no tiene configurada SECRET_KEY, el motor arranca con la clave que
     viene escrita en el código y solo deja un aviso (`app/core/config.py`,
     renglones 303 a 309).
   - Con esa clave, alguien de la red podría fabricar una sesión.
   - Desde la nube no se ve cómo está configurado el PC.
   - La clave del administrador no es riesgo: si no se configuró, el motor crea
     una al azar (`app/main.py`, desde el renglón 1153). Esto corrige lo que se
     había anotado al empezar la auditoría.
6. **Errores que se callan.**
   - En `app/` hay 1.111 lugares que atrapan cualquier error.
   - En 218 de ellos no se hace nada: ni se avisa ni se anota.
   - Los que más tienen son `app/main.py` (45) y `app/services/glosa_service.py`
     (20).
   - No se cambian a ciegas: se revisa uno cuando un defecto real pase por ahí.
7. **Dependencias.**
   - `requirements.txt` tiene 33 paquetes: 27 con la versión exacta y 6 con un
     rango.
   - Dos de esos seis no tienen tope: `cryptography>=42.0.0` y
     `anthropic[vertex]>=0.40.0`. Una versión nueva de cualquiera de los dos
     podría cambiar el motor en una instalación nueva.
   - `pip-audit` no está instalado, así que no se revisaron las fallas de
     seguridad conocidas de los paquetes.
8. **El XML de los Excel.**
   - `app/services/recepcion_excel_response.py` lee por dentro, con `xml.etree`,
     los Excel que mandan las entidades.
   - Con el Python 3.11 y el expat 2.6.1 del contenedor no hay riesgo. La
     documentación de Python dice que desde el expat 2.4.1 esas «bombas» de XML ya
     no funcionan.
   - Falta confirmar la versión de Python del PC.
9. **Lo que está bien.**
   - Las 281 llamadas de las pantallas (`static/`) van a rutas que existen. No hay
     una pantalla rota como la que tuvo «Salud Total».
   - Los avisos de posibles errores (bugbear) que se revisaron eran falsas
     alarmas.
10. **La batería y las fusiones.**
    - El CI de GitHub sigue caído, así que la batería local es el único control.
    - Ayer el #1084, el #1086, el #1087 y el #1088 se fusionaron antes de que la
      batería dijera VERDE. Todos salieron VERDE después.
    - Del #1089 no quedó anotada ninguna batería. Se corrió el 06-11 sobre
      `8df09478`, que tiene el #1089 y el borrado: **VERDE**, con 25.217 pruebas
      en 14 min 26 s.

**Lo que no se midió:** el rendimiento con la base real del PC, es decir, cuánto
tardan las pantallas. Para eso hace falta el motor corriendo con los datos de
verdad.

#### PENDIENTE

- **Decide Yesid:**
  - el plan del día, que se le presentó en el chat como punto 2;
  - si RATIFICADA es una glosa cerrada o abierta (hallazgo 2);
  - si las seis consultas de cartera se arreglan o se retiran (hallazgo 1).
- **Comprobar en el PC si el motor usa la clave por defecto.** Se busca la frase
  «SECRET_KEY por defecto» en `C:\motor-glosas\repo\data\servidor.log`. El comando
  no muestra ninguna clave.

#### LO QUE SIGUE

- En el orden de Yesid:
  - MUTUAL (punto 3): la HUS0000554729 que el robot no encuentra;
  - FAMISANAR (punto 4): los pendientes y el informe de los GI del mes;
  - los arreglos de la auditoría que él apruebe.

#### CHANGELOG

- Se borran `edicion-coleccionista/` (31 archivos) y `la-guerra-del-dios-creador/`
  (665 archivos), por orden de Yesid del 06-11-2026. No cambia el código del motor.
