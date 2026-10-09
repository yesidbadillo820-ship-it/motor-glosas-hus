### COOSALUD: los OBJECIONES del 09-10 corregidos y un verificador que queda para siempre (09-10, tarde)

**El pedido.** Una revisión independiente de los OBJECIONES de recepción del
paquete COOSALUD del 09-10 (399 facturas) encontró dos fallas serias en lo
entregado, y Yesid pidió la solución y que quedara guardada «para que no me
ande preguntando la misma chingadera cada vez que suba un trabajo».

**Lo que estaba mal en la entrega 1:**
- 19 glosas de fórmulas (NEPRO y NEOCATE, que el portal manda sin nombre)
  quedaron objetadas sobre estancias, laboratorios y terapias. La factura sí
  tenía el renglón correcto, con el mismo valor, libre. El bot comparaba la
  glosa contra la SUMA del código en DGH, y DGH trae la fórmula en un renglón
  por unidad.
- $3.697.166 sin objetar: 31 renglones por fuera y 10 recortados, aunque la
  misma factura tenía en DGH otro renglón del MISMO servicio (mismo CUPS) con
  cupo. Ejemplo: la HUS358506 tiene el 881437 y el 31126F, los dos con CUPS
  881437. Eso incumplía la regla 5 (el 100 % de los renglones).

**Lo que se arregló en el bot** (`tools/consolidar_coosalud.py`):
- El completado reconoce el renglón que vale lo mismo que la glosa, uno por
  uno, y también por el valor unitario del portal.
- Si al renglón del cruce no le cabe la glosa, o no tiene ninguno de ese
  valor y otro del mismo servicio sí, la glosa pasa ENTERA a ese otro renglón
  de la misma factura. Queda en una hoja nueva del REVISAR, **REUBICADOS**,
  con el por qué. No se parte una glosa en dos filas, no se usa cuando lo que
  limita es el copago o el saldo, y no le quita el cupo a un servicio que es
  de ese renglón.
- El copago (DGH trae el valor bruto) ya no lo puede llenar un completado ni
  un reubicado.
- Lo que queda por fuera ya no le resta saldo a la factura. Este defecto no
  venía en la revisión: salió al probar.
- Los códigos que en la base traen espacios (el 37915AV con espacio duro) se
  escriben limpios y se avisan en la hoja **CODIGO_CON_ESPACIOS**.
- La pantalla cuenta aparte «no están en DGH» y «sin cupo». El resumen final
  dice por lote cuántos COMPLETADOS y REUBICADOS hay que confirmar, y los
  motivos dicen la verdad: «saldo $0» y no «ya cubierto por otras glosas».
- **Verificador nuevo y versionado:** `tools/verificar_objeciones_dgh.py`. El
  consolidado lo corre solo al final de cada lote y dice VERDE o ROJO. Revisa
  el archivo terminado: las 16 columnas y el formato del modelo, el CDCONSEC,
  las reglas 1 a 4 y que nada pase del valor ni del saldo en DGH. También se
  corre a mano:
  `py tools\verificar_objeciones_dgh.py CARPETA --base BASE.xlsx --modelo OBJECIONES.xlsx`
- Documentación al día: el README del consolidado, `docs/ENTREGA_MODULO_COOSALUD.md`,
  la ayuda y el mensaje final de HACER TODO COOSALUD.

**La entrega 2 (corregida)** se armó con los mismos datos, la misma base y la
misma fecha. No va al repositorio porque trae datos de pacientes.
- LOTE 01: 24.474 renglones (antes 24.443) y $2.173.753.911,17 (antes
  $2.170.056.745,17), o sea **+$3.697.166**. Entraron 31 renglones
  ($3.365.295), 10 dejaron de estar recortados ($331.871), 19 completados
  cambiaron a NEPRO/NEOCATE y hay 36 REUBICADOS.
- LOTE 02: sin cambios (17.995 renglones, $1.451.057.590,21).
- Además, 3 cambios que no venían en la revisión, sin plata: paracetamol en
  tableta o jarabe que el cruce por nombre mandaba al paracetamol
  inyectable.
- El verificador dio VERDE en los dos lotes, contra la base y el modelo.
- Va con un «CAMBIOS FRENTE A LA ENTREGA ANTERIOR.txt», que lista los 69
  renglones que cambiaron con su fila de Excel, y con el LEEME actualizado.

**Para no volver a preguntar.** Esto ya lo decidió el auditor y se aplica
sin consultarlo:
- La fecha de CDFECDOC y CROFECOBJ es la del cargue. La decidió Yesid el
  09-10.
- Los nombres de la entrega son `OBJECIONES COOSALUD DD-MM-AAAA LOTE NN.xlsx`
  y `REVISAR COOSALUD DD-MM-AAAA LOTE NN (no se sube).xlsx`.
- Con la base DGH, todo servicio glosado va en el OBJECIONES. El bot lo
  completa o lo reubica, y solo queda fuera lo que no tiene de dónde salir.
- Antes de entregar, el verificador tiene que decir VERDE.

**Gate:** `bash scripts/verificar.sh` VERDE (17.614 pruebas). En este
contenedor salía ROJO por 4 pruebas ajenas, porque el lector de la versión
del motor no entendía las copias hechas con `git worktree`. Se arregló la
causa en `app/core/version.py`, en un commit aparte.

#### PENDIENTE

- **Decisión del auditor:** mirar en DGH cómo está guardado el **37915AV**
  en la cuenta HUS362378. La base lo trae con espacio duro (carácter 160) y el
  OBJECIONES lo escribe limpio. Si DGH lo tiene con el espacio, hay que
  corregir esa celda antes de subir el LOTE 01. Los demás (19792G y 862802B)
  traen un espacio común al final. Según la revisión del 09-10, hay un
  antecedente en DGH de que eso no molesta; en esta sesión no se comprobó.
- **Decisión del auditor:** confirmar las hojas COMPLETADOS (50) y
  REUBICADOS (36) antes de subir. Esos renglones sí van en el cargue.
- 2 observaciones del LOTE 02 (HUS554153) tienen 4.848 caracteres. No está
  comprobado cuánto acepta DGH en CRDOBSERV.
- Las 12 facturas sin base DGH (marzo y abril de 2025) siguen esperando esa
  base.
- Hueco técnico que queda: si el servicio con copago del portal NO viene
  glosado, el bot no conoce ese copago y no lo puede reservar.

#### LO QUE SIGUE

- Subir la entrega 2 (no la 1) cuando el auditor confirme el 37915AV.
- Pasar a `docs/CONTEXTO_COOSALUD.md` (sección 3.1) que la receta ya trae
  el verificador versionado. Ese archivo lo estaba editando otra sesión y por
  eso no se tocó aquí.

#### CHANGELOG

- `tools/consolidar_coosalud.py`:
  - `cargar_base_dgh` guarda `renglones` (Vr_SERVICIO de cada renglón),
    `codigos_fila` y `raros`.
  - `_mismo_valor` compara por renglón, por valor unitario y por suma.
  - `_reubicar_en_la_factura` y `_tiene_renglon_de` son nuevas.
  - `generar_objeciones`:
    - el parámetro nuevo `reubicados`;
    - `reserva_copago`, que ven el completado y el reubicado;
    - `pendiente`, para proteger lo que todavía cruza directo;
    - acumula solo lo que entra al archivo;
    - cuenta el uso del completado después del guardián;
    - con `--incluir-no-cruzados`, el completado sin cupo va con el código
      del portal;
    - el CDCONSEC usa la factura normalizada y agrupa también sin base.
  - Motivos nuevos `MOTIVO_*` y `es_motivo_no_esta`.
  - `codigos_con_caracteres_raros`.
  - En el REVISAR, las hojas nuevas REUBICADOS y CODIGO_CON_ESPACIOS.
  - El resumen LISTO va por lote.
  - `consolidar_detalles` lleva `valor_unitario`.
- `tools/verificar_objeciones_dgh.py` (nuevo): `verificar`,
  `verificar_varios`, `indice_desde_base`, `indice_desde_cruces` y la
  consola.
- `app/core/version.py`: `commit_del_repo` sigue el `gitdir:` de un worktree
  (commondir, packed-refs).
- Pruebas nuevas:
  - `tests/test_tools/test_coosalud_reubicar_y_cupos.py` (18);
  - `tests/test_tools/test_verificar_objeciones_dgh.py` (22);
  - `tests/test_core/test_version_en_un_worktree.py` (5);
  - 2 casos reales en `test_coosalud_completar_de_la_factura.py`. La prueba
    de las palabras ahora usa el bisoprolol real; antes usaba una
    descripción que el portal no trae.
- Los casos de defecto se corrieron también contra el código anterior, y
  fallan allá.
