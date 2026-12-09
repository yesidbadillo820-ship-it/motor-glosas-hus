# La cobertura de las pruebas: la línea base (07-12-2026)

**Qué es.** Cuántos renglones del código del motor (`app/`) recorre al menos una prueba
cuando corre la batería completa. La pidió la auditoría de Yesid del 07-12-2026 (hallazgo
4.3, Fase 0.2: «un informe guardado con el porcentaje por archivo»), porque hasta ese día
nadie lo había medido. Es el número contra el que se compara de aquí en adelante.

**De dónde sale.** De `motor-glosas` en el commit `008c2e99d` (07-12-2026), con la batería
completa: 38.109 pruebas pasaron y 84 se omitieron, en 24 minutos con 4 núcleos (la batería
sola tarda 19: medir la hace más lenta). El detalle de cada uno de los 415 archivos de
`app/` está en `docs/COBERTURA_LINEA_BASE_07122026.csv`.

## El resultado

| Parte | Archivos | Renglones de código | Recorridos | Cobertura |
|---|---|---|---|---|
| Todo `app/` | 415 | 96.717 | 86.589 | **89,5 %** |
| `app/services` | 279 | 66.872 | 61.260 | **91,6 %** |
| `app/api` | 94 | 24.724 | 20.993 | **84,9 %** |

Los tres archivos que nombra la auditoría:

| Archivo | Renglones de código | Cobertura |
|---|---|---|
| `app/services/glosa_service.py` | 8.129 | 87,7 % (1.000 sin recorrer) |
| `app/services/paquete_coosalud.py` | 1.896 | 89,2 % |
| `app/services/preauditoria_service.py` | 1.007 | 94,0 % |

Cómo se reparten los 415 archivos: 73 al 100 %, 222 entre 90 y 99 %, 62 entre 75 y 89 %,
27 entre 50 y 74 %, y 31 por debajo de 50 % (casi todos pequeños). Ninguno queda en cero.

**Donde más renglones quedan sin recorrer:**

| Archivo | Renglones de código | Sin recorrer | Cobertura |
|---|---|---|---|
| `app/services/glosa_service.py` | 8.129 | 1.000 | 87,7 % |
| `app/api/routers/glosas.py` | 4.085 | 700 | 82,9 % |
| `app/arranque/ciclo.py` | 881 | 510 | 42,1 % |
| `app/api/routers/glosas_stats.py` | 3.877 | 232 | 94,0 % |
| `app/api/routers/usuarios.py` | 1.281 | 223 | 82,6 % |
| `app/services/paquete_coosalud.py` | 1.896 | 205 | 89,2 % |
| `app/api/routers/analizar.py` | 1.709 | 176 | 89,7 % |
| `app/services/extractor_clausulas_contrato.py` | 176 | 161 | 8,5 % |

**Los de menos cobertura, entre los de 100 renglones o más:**

| Archivo | Renglones de código | Cobertura |
|---|---|---|
| `app/services/extractor_clausulas_contrato.py` | 176 | 8,5 % |
| `app/services/ia_tools.py` | 103 | 10,7 % |
| `app/api/routers/dictamen_pdf.py` | 106 | 15,1 % |
| `app/api/routers/busqueda_semantica.py` | 102 | 17,6 % |
| `app/api/routers/rutas_factura.py` | 162 | 19,8 % |
| `app/api/routers/herramientas_avanzadas.py` | 118 | 34,7 % |
| `app/arranque/ciclo.py` | 881 | 42,1 % |

Dos que se cruzan con la auditoría:

- `app/arranque/ciclo.py` (42,1 %) es donde se arma el esquema a mano al arrancar
  (hallazgo 4.5): los `ALTER TABLE` solo corren con una base vieja, y las pruebas arrancan
  con una nueva.
- `app/services/extractor_clausulas_contrato.py` (8,5 %) es el que saca las cláusulas de
  un contrato con la IA. El anexo de la auditoría dejó «sin verificar» el aviso de cuando
  no saca ninguna: casi nada de ese archivo está probado.

## Cómo leer el número

- **Dice qué renglones corren, no si las pruebas comprueban bien lo que pasa en ellos.**
  Un renglón recorrido por una prueba que no mira el resultado cuenta igual. Por eso el
  89,5 % no quiere decir «el motor está sano»: quiere decir que el 10,5 % restante no lo
  toca ninguna prueba.
- Es cobertura de renglones, no de caminos: un `if` cuenta como recorrido aunque las
  pruebas solo pasen por uno de sus lados. La de caminos (`--cov-branch`) no se midió.
- No cuenta lo que corre en otro proceso: el motor que arrancan las pruebas del navegador
  no se mide. En los archivos que solo usan esas pruebas, el número real es más alto.
- Cuando se midió esta línea base, la batería no la medía: medir la hace más lenta. El umbral que no baje es la
  Fase 1.3 del plan de la auditoría, hecha esa misma noche: el gate del contenedor
  (`scripts/verificar.sh`) mide solo `glosa_service.py` en cada batería, y
  `tools/piso_de_cobertura.py` sale ROJO si baja de su piso
  (`tests/golden/piso_de_cobertura.json`). El piso arrancó en esta línea base, 87,7 %,
  menos 0,3 puntos de margen (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3b).

## Cómo se vuelve a medir

En el contenedor o en Linux, desde la raíz del repositorio, con `requirements-dev.txt`
instalado (trae `pytest-cov` y `coverage`):

```
python -m pytest -q -n auto --dist worksteal --no-header -p no:cacheprovider --cov=app --cov-report=
python -m coverage report --format=total
python -m coverage json -o cobertura.json
```

El primero corre la batería midiendo (deja el archivo `.coverage`, que git no sube); el
segundo da el porcentaje total, y el tercero, el detalle por archivo, del que salió el
`.csv` de esta línea base.
