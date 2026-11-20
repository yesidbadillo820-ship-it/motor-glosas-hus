### la glosa del libro cuenta una sola vez (PN-62) (20-11)

Al medir en el PC cómo quedó PN-61 apareció la cifra que se iba a mirar antes de
`--arreglar`: **la misma plata contada dos veces**.

| Lo que mostró el PC (solo lectura) | Glosas | Plata |
|---|---|---|
| Glosas del libro en juego (una por factura, con sus conceptos del DGH) | 413 | $ 666.552.717 |
| Glosas del concepto en juego encima de ellas | 2.214 | $ 451.451.758 |
| Glosas del libro cuyos conceptos suman exactamente lo mismo | 295 | |
| Conceptos contestados dos veces o más (glosas de sobra) | 104 (112) | $ 32.473.486 |

Una «glosa del concepto» nace cuando un gestor pega en «Analizar glosa» un renglón de
la hoja de conceptos del DGH: el motor la guarda aparte, encima de la glosa del libro,
que ya trae ese concepto. Ya pasaba antes de PN-61. PN-61 lo dejó a la vista, porque
cada una nombra ahora su glosa del libro, y con la fecha puesta también entraron a
«Vencimientos». Yesid escogió «La del libro (Recomendado)» (P-235, PN-62).

**Lo que se hizo.**
- La herramienta `tools/concepto_en_su_glosa_del_libro.py`, como las dos anteriores:
  sin opciones solo lee y deja la lista en Excel; `--piloto` lo hace con una glosa;
  `--arreglar`, con todas; `--deshacer` lo devuelve. A cada glosa del concepto le
  pasa la respuesta a su concepto, dentro de la glosa del libro (sin pisar la que
  tenía; de las repetidas, la más reciente), y la deja de contar aparte. No la
  borra: queda como duplicada oculta, con su nota en «Auditoría».
- La glosa que tiene una factura distinta de la de su concepto no se toca: va a la
  hoja «NO SE TOCAN», para Cartera. Las 36 con fecha y sin factura (P-234) entran
  como las demás.
- Las listas de las tres herramientas (fecha, factura y esta) llevan ahora la hora
  en el nombre. El 19-11 el ensayo corrido después de `--arreglar` pisó la lista de
  las 2.219, porque las dos se llamaban con el mismo día.

**Cómo se comprobó.** 38 pruebas nuevas: cada regla, la respuesta que pasa o no, las
repetidas, que la plata en juego cuente la glosa una sola vez, que no toque la glosa
del libro ni la plata, las notas, el piloto, `--deshacer` y el comando con su lista.
Además se armó una base de prueba con las 2.219 glosas del Excel que mandó Yesid
(sin nombres), y la herramienta dio lo esperado:

| En la base armada con el Excel real | Resultado |
|---|---|
| Glosas del concepto que dejan de contarse aparte | 2.219 |
| Respuestas que pasan a su concepto / repetidas | 2.107 / 112 |
| Plata en juego antes → después | $ 1.152.380.675 → $ 666.552.717 |
| `--deshacer` | devuelve las 2.219 y suelta las 2.107 respuestas |

Ojo: 5 de las 2.219 ($ 34.376.200) son conceptos de la glosa GL-9 del libro, que ya
está LEVANTADA. Como cuenta la del libro, esas 5 también salen de la plata en juego.

**Lo que se arregló de paso: la batería y la versión de ruff.** El #1216 llegó a la
rama principal con un archivo mal acomodado para el ruff 0.16.0 que fija el CI, y otra
sesión tuvo que arreglarlo (39fbb8ea). La causa: las dos baterías locales instalaban
ruff sin versión, y la de este contenedor tenía la 0.11.8, que acomoda distinto. Por
eso dio VERDE. Ahora `scripts/verificar.sh` lee la versión del CI y, si la que hay es
otra, pone esa; si no puede, sale ROJO. `tools\VERIFICAR.cmd` pone la 0.16.0 en cada
corrida. Una prueba compara las tres versiones, y otras cuatro corren la batería de
verdad con versiones distintas. Las dos principales fallaban con el script anterior.

#### PENDIENTE

- **En el PC (Yesid):** fusionar el PR, `autodeploy_motor_local.cmd YA` y correr la
  herramienta: primero sin opciones (mandar lo que diga), luego `--piloto` y mirar
  la factura que dice en «Analizar glosa» (el concepto debe salir con ✓), y al final
  `--arreglar`.
- Lo que se pegue desde ahora en «Analizar glosa» vuelve a quedar aparte. Falta que
  «Analizar glosa» lo haga sola al guardar: con el resultado del lunes se ve cómo.
- Las 4 glosas con otra factura que su concepto (por ejemplo «511001») y P-233 (690
  sin fecha y sin factura) siguen para Cartera.

#### LO QUE SIGUE

- Lunes 23-11-2026: las pruebas con facturas reales. Yesid, el 19-11: «esperemos con
  todos estos ajustes que hemos echo para el lunes de la otra semana ya empezar con
  todo».

#### CHANGELOG

- `app/services/concepto_en_su_glosa_del_libro.py` (nuevo): `diagnostico`, `unir` y
  `deshacer`, con las reglas de PN-61 (`factura_del_concepto_dgh`).
- `tools/concepto_en_su_glosa_del_libro.py` (nuevo): el comando del PC.
- `tools/factura_del_concepto_dgh.py` y `tools/fecha_de_recepcion_del_libro.py`:
  `ruta_de_la_lista(momento)` con la hora en el nombre.
- `app/services/registro_actividad.py`: el nombre en claro de las dos acciones.
- `tests/test_services/test_concepto_en_su_glosa_del_libro.py` (38 pruebas) y la
  prueba del nombre de la lista en las dos anteriores.
- `scripts/verificar.sh` (`RUFF_FIJO`, `sirve_ruff`) y `tools/VERIFICAR.cmd`
  (`ruff==0.16.0`, con CRLF): ruff con la versión que fija `.github/workflows/ci.yml`.
  Pruebas en `tests/test_tools/test_verificar_prepara_herramientas.py`
  (`TestLaVersionDeRuff` y `test_las_dos_baterias_usan_la_version_que_fija_el_ci`).
- Registro (PN-62, P-235, P-234 resuelta) y guía (4.8).
