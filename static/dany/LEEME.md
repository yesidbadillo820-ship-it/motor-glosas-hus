# D.A.N.Y en 3D: el muñeco de nieve de Yesid

En Navidad, D.A.N.Y (el robotcito del motor) es este muñeco de nieve en 3D. Lo
pone `static/dany3d.js` en el mismo botón del D.A.N.Y plano (`static/glosin.js`):
sentado sobre la caja de «Analizar» y en la barra de arriba. Fuera de Navidad,
o en un equipo sin tarjeta de video, se ve el D.A.N.Y plano.

## De dónde salió

- **La imagen:** el muñeco que escogió Yesid el 02-12-2026: «quiero este muñeco
  tal cual literal osea el mismo no quiero otro».
- **El 3D:** Yesid mismo pasó la imagen a 3D con TRELLIS (Hugging Face), desde
  su celular, porque la red del hospital no deja entrar a Hugging Face. Mandó el
  archivo el mismo día (`sample.glb`, el nombre que le pone TRELLIS).
- **Lo que salió distinto de su imagen:** una rama quedó oscura y la del otro
  lado, corta. TRELLIS solo tuvo la vista de frente, y ahí un menú tapaba esa
  rama. Se arregla repitiendo TRELLIS con una imagen donde se vean las dos.
- **Entró al motor** con el «si» de Yesid a «¿lo meto así al motor de verdad,
  en lugar del D.A.N.Y plano de hoy?» (P-291, `docs/DECISIONES_DEL_AUDITOR.md`).

## El archivo

`dany-navidad-20261202.glb`: el mismo muñeco que mandó Yesid (14.798 vértices,
23.757 triángulos), preparado con `tools/preparar_modelo_dany.py`:

- la foto de su color pasó de PNG a JPG y de 1024 a 512 puntos de lado. En el
  botón el muñeco mide 80 puntos: se comparó foto a foto y se ve idéntico;
- la lista de triángulos usa números cortos (los mismos triángulos).

| | Bytes | Huella (`sha256sum`) |
|---|---|---|
| El que mandó Yesid (`sample.glb`) | 1.694.012 | `da400fb24c5b19f03017f8a8c26091e2909aa5d3dff44c49fe3fd104bc5f7d69` |
| El del motor | 487.120 | `3c14cdbdb38806ba9baf205f79138734f5b5b21200d28a8cff241113cef86f2b` |

La prueba `tests/test_frontend/test_dany_en_3d.py` comprueba la huella y que
el lector de `static/dany3d.js` lo sepa leer.

## Si llega otro muñeco

1. `python -I tools/preparar_modelo_dany.py <el_nuevo.glb> static/dany/dany-navidad-<AAAAMMDD>.glb`
   (dice si el archivo trae algo que el motor no sabe leer).
2. Cambiar el nombre en `static/dany3d.js` (`MODELO`), en esta página y en la
   prueba. Con un nombre nuevo, ningún navegador se queda con el muñeco viejo
   (el service worker guarda las imágenes y los modelos).
3. Borrar el archivo viejo.
