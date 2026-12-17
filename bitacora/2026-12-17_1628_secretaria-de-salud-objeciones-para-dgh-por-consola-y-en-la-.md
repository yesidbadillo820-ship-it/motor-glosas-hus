### Secretaría de Salud: objeciones para DGH por consola y en la pantalla (17-12)

**Qué se pidió.** Yesid mandó dos archivos: la glosa de la SECRETARÍA DE SALUD
(`SECRETRIA_CARGAR.xlsx`, 68 facturas, $332.890.021,20) y el export de
servicios del DGH (`SERVICIOS_FACTURADOS_DGH_2.xlsx`). Sus palabras:

> «en las observaciones viene la codificación de la glosa y el servicio glosado
> para que homologues el servicio que le corresponde a cada valor / la glosa va
> hacia la derecha se tiene que ingresar todos los códigos y al final la glosa
> me debe sumar el vaor que indica el valor total glosado»

Es decir: el OBJECIONES para DGH con todos los códigos de los dos bloques, cada
valor con su servicio del DGH, y cada factura sumando su VALOR TOTAL GLOSA. Era
la primera vez que llegaba esta entidad: según DGH-16, lleva su propio bot,
armado con su lote real.

**Lo que se entregó:**

- `OBJECIONES_SECRETARIA_17122026.xlsx` (el que se sube): 326 renglones de 68
  facturas, por $332.890.021. Cada factura suma su VALOR TOTAL GLOSA. Las
  reglas fijas se comprobaron sobre el archivo terminado:
  - ningún SLNSERPRO vacío ni inventado;
  - CTNCENCOS vacía;
  - CROTIPOBJ por factura: 231 renglones MIXTA, 70 MÉDICA y 25 ADMINISTRATIVA.
- `CRUCE_SECRETARIA_17122026.xlsx` (el respaldo): 143 renglones en ALTA, 146 en
  MEDIA y 37 en BAJA, ninguno sin cruce. La hoja REVISAR trae 160 para mirar.
- **Se reenvió corregido el mismo día.** El primer archivo llevaba centavos en
  un renglón de la HUS0000531087 (1.962.912,2), y el formato de la celda los
  escondía. DGH solo recibe pesos enteros, como se vio con el ADRES. Ahora ese
  renglón va en 1.962.912 y el lote suma $332.890.021: los $0,20 no van. No
  cambió nada más.
- Se avisó en el chat lo de la HUS0000455838: trae la misma glosa dos veces
  (2 × $226.800, las dos con CL0801), y en el DGH esos laboratorios suman
  $263.300. Lo que sobra, $190.300, se completó en otros laboratorios de la
  factura y quedó en REVISAR.

**Cómo arma el archivo el bot** (`tools/organizar_objeciones_secretaria.py`):

- **Un renglón por cada valor del texto.** Cada «$…» de OBJ. ESPECIFICA es un
  renglón, con el servicio que nombra su «SE GLOSA». Los subtotales («TOTAL
  GLOSA $…») y lo que se reconoce («SE RECONOCE A…») no son renglones.
- **Cada bloque suma su columna VALOR.** Si los valores del texto no suman, se
  busca por qué y se dice en REVISAR. Puede ser una cifra con dos dígitos
  cambiados de puesto o un «SE GLOSA» sin valor, al que se le pone lo que falta.
  Si nada lo explica, la diferencia va al renglón mayor.
- **Todos los códigos.** Los códigos de OBJ. GENERAL se reparten en el orden del
  texto, sin saltarse ninguno, cada uno con el valor de su concepto: 01
  estancia, 06 dispositivos, 07 medicamentos, 08 apoyo diagnóstico. El código
  viejo de la Res. 3047 («5 06») pasa al nuevo (CO0601), con aviso.
- **El servicio.** Sale del export del DGH de esa misma factura, por el nombre y
  el valor. Cuando un valor es de varios servicios, se reparte de la forma que
  da el valor exacto:
  - «5 días de estancia con manejo diario» son la habitación y el manejo;
  - «el 30 % del MOTS» es el 30 % de cada material de osteosíntesis;
  - «12 días de estancia $11.726.400» son 12 × (cuidado intermedio −
    habitación).
- **El tope del DGH (DGH-09).** Ningún servicio lleva más de lo que tiene
  facturado. Lo que sobra se completa en otro servicio de la misma factura y del
  mismo concepto (la venda en otra venda, la transfusión en otra transfusión), y
  va a REVISAR.

**En la pantalla «Objeciones DGH».** Como con la Policía, la Secretaría también
se trabaja desde la pantalla, que la reconoce por las columnas OBJ. GENERAL y
OBJ. ESPECIFICA. Se comprobó con los archivos reales: da el mismo archivo que
por consola (326 renglones, $332.890.021, reglas en verde), en 21 segundos. Con
ella, la pantalla reconoce 18 entidades.

#### PENDIENTE

- **Subir a DGH** el `OBJECIONES_SECRETARIA_17122026.xlsx` corregido y contar
  qué respondió. Si sale con error, se vuelve a subir el archivo completo
  (DGH-01).
- **Mirar la hoja REVISAR** antes de subir, sobre todo los 37 renglones en BAJA:
  - la HUS0000481647: el SO3601 por $36.749.788 («SE GLOSA EL MONTO PARA LA
    VIGENCIA 2026…») no nombra servicio, y va al de más cupo (110A01);
  - las estancias por mayor valor (MVC) de la HUS0000504072 y la HUS0000540729;
  - las estancias de la HUS0000526202, HUS0000540045, HUS0000541213,
    HUS0000550805 y HUS0000556068;
  - la HUS0000529064: la Secretaría dice $4.778.000 por 9 días de estancia con
    manejo, y 9 × ($426.500 + $105.500) son $4.788.000;
  - la HUS0000556681: los mayores valores de la cirugía y del material de
    osteosíntesis van, por el cupo, al 795502A y al FMO00848;
  - la HUS0000528291: el texto dice ATIPLASE, y va al ALTEPLASE por el valor.
- **HUS0000455838:** la glosa repetida (2 × $226.800) se confirma con la
  Secretaría.
- **Lo que propuso Claude** (DGH-16): cómo se reparten los valores, que los
  centavos no van y que la pantalla reciba a la Secretaría. Falta que Yesid lo
  confirme.

#### LO QUE SIGUE

Cuando se fusione el PR, el autodespliegue deja el bot y la pantalla en el PC de
cartera. Si se necesita ya, se corre con la sesión normal, sin administrador y
sin bots corriendo:

```
cd C:\motor-glosas\repo
tools\autodeploy_motor_local.cmd YA
```

Por consola, también con la sesión normal:

```
cd C:\motor-glosas\repo
py tools\organizar_objeciones_secretaria.py --entrada "D:\USUARIO CARTERA\Downloads\SECRETRIA_CARGAR.xlsx" --servicios-dgh "D:\USUARIO CARTERA\Downloads\SERVICIOS_FACTURADOS_DGH_2.xlsx" --fecha 2026-12-17
```

Los dos archivos quedan en la misma carpeta del de la Secretaría.

#### CHANGELOG

- `tools/organizar_objeciones_secretaria.py` (nuevo): el bot por consola, con
  `--entrada`, `--servicios-dgh`, `--salida`, `--reporte-cruce` y `--fecha`.
  Usa el lector y el verificador del motor común (`_cruce_dgh`) y el escritor
  de AXA, sin cambiarles nada (DGH-17).
  - Lee los bloques que vengan hacia la derecha, no solo dos.
  - `pesos_enteros`: CROVALOBJ va en pesos enteros, truncando la suma de la
    factura y no cada renglón.
  - El resultado no cambia de una corrida a otra: dos servicios empatados
    cambiaban de lugar con el orden de los conjuntos de Python, y ahora la
    cobertura se redondea.
- `app/services/objeciones_dgh_service.py`: la entidad `secretaria` (se
  reconoce por FACTURA, OBJ. GENERAL, OBJ. ESPECIFICA y VALOR TOTAL GLOSA),
  `_filas_secretaria` y su escritor.
- Pruebas:
  - `tests/test_tools/test_organizar_objeciones_secretaria.py` (nuevo, 35
    pruebas, con datos armados): códigos, piezas, cuadre, reparto de códigos,
    homologación, tope, pesos enteros y el lote completo, con una corrida con
    dos semillas distintas;
  - 3 más en `tests/test_services/test_objeciones_dgh_service.py`: reconoce el
    archivo, no le quita el archivo a otra entidad y lo arma de punta a punta.
- Comprobado con el lote real, por consola y por la pantalla: el mismo archivo.
- Verificador completo (`bash scripts/verificar.sh`), sobre la rama al día con
  `motor-glosas` (`185fec3e`, con el #1560): **VERDE**, 41.253 pruebas pasaron
  y 304 se saltaron, en 24 min 14 s. Cobertura de `glosa_service.py`: 88,59 %
  (piso: 88,30 %).
- Documentos:
  - `docs/DECISIONES_DEL_AUDITOR.md`: la Secretaría en DGH-16, con la frase de
    Yesid y lo que propuso Claude;
  - `docs/OBJECIONES_DGH_WEB.md`: el renglón de la Secretaría.
