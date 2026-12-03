### COOSALUD en el motor: el mapa de lo que se hace por fuera y la propuesta por partes (03-12)

Yesid, 03-12-2026: «quiero que revises todo lo relacionado con la entidad coosalud,
lee la bitacora porque quiero que todo eso que hacemos por fuera el motor lo haga
directamente».

**Lo que se leyó:** `docs/CONTEXTO_COOSALUD.md`, `docs/ENTREGA_MODULO_COOSALUD.md`, las
secciones 2 (CO-01 a CO-31), 5.17 (PRI) y 5.18 (PU) y los pendientes de COOSALUD de
`docs/DECISIONES_DEL_AUDITOR.md`, las 13 bitácoras de COOSALUD de `bitacora/` (del 07-10
al 30-11) y lo que el motor ya tiene: `app/services/lotes_service.py`, `bots_hus.py`,
`objeciones_dgh_service.py` y `radicacion_entidades.py`.

**Lo que se encontró.** Un paquete COOSALUD tiene 12 pasos, y el motor no hace ninguno
completo:
- **a medias, 2:**
  - contestar en VCO: la cola de Lotes existe (sube la planilla, piloto y resto, y el
    agente del PC corre el robot), pero los paquetes del 09-10 y del 09-11 se contestaron
    en 4 ventanas de PowerShell con los comandos del LEEME;
  - el MASIVO para el Ing.: la ficha «Trámites masivos en DGH» está en Robots, con las
    casillas de la hoja de Cartera y del tope de 400, pero pide rutas del PC.
- **por fuera, 10:** organizar el ZIP, consolidar, la radicación del hospital, los
  plazos, la planilla de VCO con el Excel de CALIDAD y las listas, la base de DGH, los
  OBJECIONES en VERDE, el reintento cuando DGH devuelve errores, el correo al Ing. y la
  carpeta del GI.
  - La pantalla de OBJECIONES del motor trae «VCO (acta del portal)»
    (`organizar_objeciones_vco.py`): convierte el consolidado del acta, no arma el de
    recepción del paquete con la base de DGH.
  - La ficha «Carpeta del GI o del GR» arma la carpeta con los trámites de DGH, no con
    los pantallazos de cierre de VCO.
- Fuera del ciclo también va a mano: las facturas de radicación por régimen, buscar el
  GI de facturas viejas, el MASIVO de facturas sueltas y el índice de soportes.

**La propuesta**, en una página, como pide PRI-08 para todo lo de /prime:
<https://claude.ai/artifact/W8t1LTuDiVUk2jVmDxV6AL>, con copia en
`docs/ARQUITECTURA_COOSALUD_EN_EL_MOTOR.html`. Seis partes, cada una con su PR, la
batería en VERDE y una prueba de 2 minutos con Yesid:
1. el paquete nuevo (pasos 1 a 5): ZIP y hoja de Cartera → consolidados, plazos,
   planilla de VCO, CALIDAD, listas, piloto y SOPORTES;
2. contestar en VCO desde el paquete, por la cola de Lotes;
3. OBJECIONES para DGH: la base la busca el agente del PC, verificador, REVISAR y el
   reintento completo;
4. el MASIVO y el correo para el Ing.;
5. el GI y la carpeta;
6. lo suelto, como fichas de Robots sin consola.

Con el mismo código de `tools/`, llamado desde el motor, sin reglas nuevas. No gasta IA:
COOSALUD se contesta con los textos fijos del área (CO-07).

**Lo que no cuadra** (se le dijo):
- Unas 500 de las 707 glosas que listó hoy `recomponer_texto_de_conceptos.py` son de
  COOSALUD (contadas a mano en lo que pegó). Están en la bandeja del motor, traídas de
  DGH, y se contestan en VCO con la planilla del paquete. En el motor podrían contar
  como sin respuesta. Sin comprobar en la base del PC.
- El plan único pide un frente a la vez y ninguno nuevo (PU-01, PU-05); en /prime,
  COOSALUD iba después de PROTEGER (PRI-16).
- Supuestos para la Parte 1: que la cuenta del motor escriba en
  `D:\USUARIO CARTERA\Documents`, y que el ZIP pase por Cloudflare (100 MB como máximo en
  los planes Free y Pro, según su documentación; no probado en este túnel).

#### PENDIENTE

- **Lo decide Yesid (P-299):** si aprueba las seis partes en ese orden y se arranca ya
  con la Parte 1.
- **Lo decide Yesid (P-300):** si las glosas de COOSALUD de la bandeja se marcan
  respondidas con el código y el texto que fueron a VCO cuando se conteste el paquete
  (lo propuso Claude), o siguen aparte.

#### LO QUE SIGUE

- Con su OK, la Parte 1: la pantalla del paquete nuevo en /prime, con el ZIP y la hoja de
  Cartera, y su prueba con un ZIP chico.

#### CHANGELOG

- `docs/ARQUITECTURA_COOSALUD_EN_EL_MOTOR.html`: la propuesta, copia de la página.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-299 y P-300 en los pendientes de COOSALUD.
- No se tocó código.
