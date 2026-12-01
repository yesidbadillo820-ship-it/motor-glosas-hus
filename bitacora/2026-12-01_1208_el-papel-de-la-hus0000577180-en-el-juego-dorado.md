### El papel de la HUS0000577180 en el juego dorado, y el grabador lee el papel de hoy (01-12)

**Qué pasó.** Yesid subió el «PDF radicable» de la HUS0000577180 (SALUD MIA), ya enviada
por correo a la entidad, para grabarlo en el juego dorado (regla del 26-10: cada caso real
se graba, una vez y para siempre).

**Lo que destapó el caso real.** El grabador (`tools/grabar_caso_real.py`) no conocía el
papel radicable de hoy:
- una portada con una fila por concepto;
- una hoja por concepto que arranca con «RESPUESTA A GLOSA / OBJECIÓN» (MG-27 y PN-82,
  desde el 23-11).

Solo sabía leer el consolidado de septiembre («EMPRESA SOCIAL DEL ESTADO», «CONCEPTO:
n / m · CUPS:»), así que con este PDF sacó **un solo escrito sin factura, sin código y sin
CUPS**. Desde el 23-11, ningún papel real se podía grabar bien.

**Y un riesgo de privacidad.** En el papel de hoy, el nombre de la paciente va en su propio
renglón, «Paciente <nombre>». El grabador lo buscaba en «DEFENSA TÉCNICA:» o en frases como
«LA PACIENTE <nombre>,», y aquí el escrito no la nombra. **El nombre habría entrado al
repositorio.** No se pasó nada al juego hasta arreglarlo.

**Qué se hizo.**
- El grabador lee los dos papeles, cada uno por su lado.
  - En el de hoy, la portada da por cada consecutivo GL-… el código, el valor objetado y
    la respuesta.
  - Sin portada, esos datos salen de la tabla de la hoja. El código de la respuesta
    (RE…) no se toma por el de la glosa.
  - El CUPS sale del mismo renglón y debe llevar algún número. En el SO0801, lo que
    seguía a «(CUPS» era «ACEPTADA», que es de otra columna.
- El renglón «Paciente <nombre>» se borra, y el nombre que trae se busca y se borra en todo
  el texto. La prueba de privacidad del juego dorado (`test_golden_set.py`) ahora también
  vigila ese renglón.
- Los defectos que el grabador anota al guardar siguen la misma regla del juego dorado para
  el papel que acepta (la respuesta de la médica en una CL): no le exige el levantamiento,
  y si acepta fuera de una CL lo anota (MG-25). Una prueba cuida que los dos usen los
  mismos códigos (RE9701 y RE9801).

**El caso, grabado.** Cinco hojas, sin el nombre de la paciente, y el juego dorado no les
encuentra ningún defecto:

| Hoja | Código | Objetado | Respuesta | Consecutivo |
|---|---|---|---|---|
| `real_577180_c01_FA0101_129A02` | FA0101 | $ 438.400 | RE9901 | GL-11530 |
| `real_577180_c02_SO5801_662201` | SO5801 | $ 353.463 | RE9901 | GL-11537 |
| `real_577180_c03_FA0802_898201` | FA0802 | $ 202.775 | RE9901 | GL-11531 |
| `real_577180_c04_SO0801_903883H` | SO0801 | $ 23.500 | RE9901 | GL-11532 |
| `real_577180_c05_CL0701_SINCUPS` | CL0701 | $ 25.880 | RE9801 | GL-11529 |

**Pruebas.** 14 nuevas en `tests/test_tools/test_el_grabador_lee_el_papel_de_hoy.py`, con
un papel inventado igual al real.
- Con el grabador de antes fallaban 7, entre ellas la del nombre que solo va en el renglón
  «Paciente».
- Las otras 7 cuidan lo de siempre y el caso real grabado.
- Pasan también las del juego dorado (con los 5 papeles nuevos) y las del grabador que ya
  existían.

#### PENDIENTE

- Nada de este frente. Con esto se cierra la HUS0000577180.

#### LO QUE SIGUE

- Nada más de este frente.

#### CHANGELOG

- `tools/grabar_caso_real.py`:
  - `_partir_hoja_por_concepto()` (nueva) y sus moldes (`_HOJA_POR_CONCEPTO`,
    `_FILA_PORTADA`, los rótulos y los de la tabla de la hoja);
  - `_PACIENTE_ROTULO`;
  - `_CODIGOS_QUE_ACEPTAN` y `defectos_del_papel` para el papel que acepta;
  - el uso, en la cabecera.
- `tests/golden/casos_glosas.json`: los 5 papeles de la HUS0000577180.
- `tests/test_golden_set.py`: la privacidad del renglón «Paciente».
- `tests/test_tools/test_el_grabador_lee_el_papel_de_hoy.py`: nuevo.
