### El registro: P-284 y P-285 tenían dos dueños (01-12)

**01-12-2026, 8 p. m.** Yesid fusionó el #1368 a las 5:33 p. m. Es la segunda parte de F0,
la que se congela. Al revisar cómo quedó `motor-glosas`, apareció un cruce de números en el
registro de decisiones:
- **Las dos preguntas que espera el plan de normativa (MG-36) se llaman P-284 y P-285**
  (sección 7). Ese chat las pasó a esos números a las 4:12 p. m., porque P-277 y P-278
  chocaban con el plan único.
- **Cinco minutos después, en la rama del #1368, este chat anotó como P-284 a P-287** las
  cuatro preguntas de la revisión de F0 contra el motor de hoy. Yesid las contestó esa misma
  tarde: hoy son PU-23 a PU-26.
- Ninguna de las dos ramas veía la otra. La prueba del registro no lo frena: las de F0 ya no
  son entradas, y quedaron solo como «antes P-284» y «antes P-285».

**Lo que podía confundir:**
- **PU-03 todavía decía «no se congela hasta que Yesid conteste P-284 a P-287».** P-284 es
  hoy una pendiente de normativa que sigue sin contestar, y quien lo leyera podía creer que
  F0 no se puede congelar. **La congelación no espera ninguna pregunta.**
- **La nota de numeración de PU-12 decía que P-277 y P-278 «son de allá»** (de normativa).
  Ya no: normativa los dejó, y hoy ninguna entrada se llama P-277 a P-282.

**Lo que se arregló.** Solo se cambiaron las entradas del plan único; las de normativa
quedaron como estaban.
- PU-03 dice que Yesid ya contestó y que P-284 y P-285 no frenan F0.
- PU-12 cuenta bien lo de P-277 y P-278.
- PU-23 lleva la nota del segundo choque, con los dos commits (cbe3537a y a566170b).
- En `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`, el título de las respuestas ya no dice P-284 a
  P-287, y una línea explica el nombre viejo.
- `PROYECTO.md`: F0 dice que el #1368 está fusionado; faltan el despliegue y congelar.
- Las bitácoras viejas no se tocan: son lo que pasó, como dice la prueba del registro.

**Probado:** pasan las pruebas del registro, la bitácora y el tablero. No hubo cambio de
código.

**Este arreglo no lleva PR propio** (`CLAUDE.md`: una nota no justifica un PR). Queda en la
rama `opencode/linea-base-glosas` y viaja con los tres archivos de la línea base congelada.

#### PENDIENTE
- **Yesid:** desplegar con `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (PowerShell normal, sin administrador, sin bots corriendo) y confirmar que el motor
  arranca. Después, en el PC:
  - el ensayo;
  - CONTAR con `--dias 365`;
  - si todo cuadra, congelar una sola vez, con `--salida` fuera del repositorio.

  Al final, subir los tres archivos al chat.
- **Claude:** revisar los tres archivos (que no traigan datos personales y que la huella
  coincida), dejarlos en `data/linea_base/` junto con este arreglo, y entregar el reporte
  de las siete cifras.

#### LO QUE SIGUE
- Con la línea base congelada, el reporte entregado y el motor arrancando: F1 (el reloj de
  los cinco hitos) y F3 (la ficha del pagador, con los cinco servicios que ya existen).

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - PU-03: la congelación ya no espera ninguna pregunta;
  - la nota de numeración de PU-12, corregida;
  - una nota nueva en PU-23.
- `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`: el título de las respuestas y la línea del nombre
  viejo.
- `PROYECTO.md`: el estado de F0.
