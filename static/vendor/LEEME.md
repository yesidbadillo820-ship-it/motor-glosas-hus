# Librerías que el motor sirve él mismo

Hasta el 06-10-2026, la pantalla las bajaba de internet (`cdn.jsdelivr.net`)
cada vez que se abría. Si la red del hospital no alcanzaba ese sitio, el
tablero no cargaba y salía «No se pudo cargar: el tablero». Ahora las sirve el
propio motor, desde esta carpeta, y no hace falta salir a internet.

Plan de estética, etapa 8, aprobado por Yesid el 06-10-2026.

| Archivo | Qué es | Versión | Licencia | Dónde se usa |
|---|---|---|---|---|
| `chart.umd-4.4.0.js` | Chart.js, los gráficos del tablero | 4.4.0 | MIT | `static/index.html`, en el `<head>` |
| `xlsx.full.min-0.18.5.js` | SheetJS, para leer y armar Excel en la pantalla | 0.18.5 | Apache-2.0 | `static/index.html`, se carga solo cuando hace falta |
| `three.module.min-0.160.0.js` | Three.js, el dibujo en 3D de D.A.N.Y en Navidad | 0.160.0 | MIT | `static/dany3d.js`, solo en Navidad, con D.A.N.Y a la vista y en un equipo con tarjeta de video |

## De dónde salieron, para comprobarlo

Del registro oficial de npm, con `npm pack chart.js@4.4.0 xlsx@0.18.5`. Son
`package/dist/chart.umd.js` y `package/dist/xlsx.full.min.js`, sin tocar.

Three.js se agregó el 02-12-2026 (P-291), con `npm pack three@0.160.0`. Es
`package/build/three.module.min.js`, sin tocar: un solo archivo, que no pide
otros. `static/dany3d.js` lo carga con `import()` y lee el muñeco con su propio
lector (no usa el cargador de modelos de Three.js, que pediría dos archivos más).
Pesa 655 KB, más que el tope de 500 KB de `.pre-commit-config.yaml`, como
SheetJS: no se puede achicar sin cambiar el archivo, y se baja solo en Navidad.

La huella del paquete coincide con la que publica el registro
(`npm view <paquete> dist.integrity`):

- `chart.js@4.4.0`:
  `sha512-vQEj6d+z0dcsKLlQvbKIMYFHd3t8W/7L2vfJIbYcfyPcRx92CsHqECpueN8qVGNlKyDcr5wBrYAYKnfu/9Q1hQ==`
- `xlsx@0.18.5`:
  `sha512-dmg3LCjBPHZnQp5/F/+nnTa+miPJxUXB6vtk42YjBBKayDNagxGEeIdWApkYPOf3Z3pm3k62Knjzp7lMeTEtFQ==`
- `three@0.160.0`:
  `sha512-DLU8lc0zNIPkM7rH5/e1Ks1Z8tWCGRq6g8mPowdDJpw1CFBJMU7UoJjC6PefXW7z//SSl0b2+GCw14LB+uDhng==`

La huella de cada archivo de esta carpeta (`sha256sum`):

- `chart.umd-4.4.0.js`:
  `321e3a3fa98da4aaa957d10be57cbb514de0989eed8f9d726b5d05902cd01904`
- `xlsx.full.min-0.18.5.js`:
  `c9506197caf809a075b6dee1da0d36fb19da7158ffe8a88e7b0c96c5d8623c99`
- `three.module.min-0.160.0.js`:
  `3e690ac7d180b0aadf0891bea39eec643e29e2d3e75c99b18689518665f69ba6`

## Para cambiar de versión

1. Bajar el paquete nuevo con `npm pack` y comprobar su huella.
2. Copiar el archivo con la versión en el nombre (así el navegador no se queda
   con el viejo).
3. Cambiar la dirección en `static/index.html` (o, la de Three.js, en
   `static/dany3d.js`) y actualizar esta tabla.

La prueba `tests/test_frontend/test_el_motor_no_depende_de_internet.py`
comprueba que la pantalla no vuelva a cargar librerías de internet, y
`tests/test_frontend/test_dany_en_3d.py`, la huella de Three.js.
