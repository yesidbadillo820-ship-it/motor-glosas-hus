# D.A.N.Y en 3D: el muñeco de nieve de Yesid

En Navidad, D.A.N.Y (el robotcito del motor) es este muñeco de nieve en 3D. Lo
pone `static/dany3d.js` en el mismo botón del D.A.N.Y plano (`static/glosin.js`):
sentado sobre la caja de «Analizar» (130 puntos de alto) y en la barra de arriba
(del tamaño del plano). Fuera de Navidad, o en un equipo sin tarjeta de video, se
ve el D.A.N.Y plano.

## De dónde salió

- **La imagen:** el muñeco que escogió Yesid el 02-12-2026: «quiero este muñeco
  tal cual literal osea el mismo no quiero otro».
- **El 3D:** Yesid mismo pasó la imagen a 3D con TRELLIS (Hugging Face), desde
  su celular, porque la red del hospital no deja entrar a Hugging Face. Mandó el
  archivo el mismo día (`sample.glb`, el nombre que le pone TRELLIS).
- **Entró al motor** con el «si» de Yesid a «¿lo meto así al motor de verdad,
  en lugar del D.A.N.Y plano de hoy?» (P-291, `docs/DECISIONES_DEL_AUDITOR.md`).
- **El brazo que faltaba:** en el motor se vio que tenía un solo brazo. Yesid:
  «es que solo salio con un solo brazo». En su imagen, la rama izquierda pasa
  por encima del menú del visor («Rotar 360°», «Malla») y es café oscura sobre
  fondo gris oscuro: TRELLIS la borró casi toda al quitar el fondo. Se le copió
  en espejo la rama derecha (`tools/preparar_modelo_dany.py --espejar-rama`).
  Yesid vio la propuesta, con la nieve blanca y más grande: «me gusta la
  propuesta» (02-12-2026). Esa rama es la copia de la otra, no la de su imagen:
  para tener la de su imagen hay que repetir TRELLIS con la imagen limpia, sin
  el menú y con fondo claro.

## El archivo

`dany-navidad-dos-ramas-20261202.glb`: el muñeco que mandó Yesid (14.798
vértices y 23.757 triángulos), con la rama copiada (574 vértices y 685
triángulos más), preparado con `tools/preparar_modelo_dany.py --espejar-rama`:

- la foto de su color pasó de PNG a JPG y de 1024 a 512 puntos de lado. Se
  comparó foto a foto y en el botón se ve igual;
- la lista de triángulos usa números cortos (los mismos triángulos);
- la rama derecha, copiada en espejo al lado izquierdo y un poco metida en el
  cuerpo, para que no se vea el corte.

| | Bytes | Huella (`sha256sum`) |
|---|---|---|
| El que mandó Yesid (`sample.glb`) | 1.694.012 | `da400fb24c5b19f03017f8a8c26091e2909aa5d3dff44c49fe3fd104bc5f7d69` |
| El del motor | 502.676 | `6306dc91ca345684b5421ae72bd111848e016d83d49a9ee8ec34e09549c78f64` |

La prueba `tests/test_frontend/test_dany_en_3d.py` comprueba la huella, que tenga
los dos brazos y que el lector de `static/dany3d.js` lo sepa leer.

Del 02-12-2026, unas horas, hubo otro archivo, `dany-navidad-20261202.glb`
(487.120 bytes, huella `3c14cdbd…6f2b`): el mismo, con un solo brazo. Se borró
al llegar este.

## Si llega otro muñeco

1. `python -I tools/preparar_modelo_dany.py <el_nuevo.glb> static/dany/dany-navidad-<AAAAMMDD>.glb`
   (dice si el archivo trae algo que el motor no sabe leer). `--espejar-rama`
   solo si le vuelve a faltar un brazo; sus medidas son las de este modelo.
2. Cambiar el nombre en `static/dany3d.js` (`MODELO`), en esta página y en la
   prueba. Con un nombre nuevo, ningún navegador se queda con el muñeco viejo
   (el service worker guarda las imágenes y los modelos).
3. Borrar el archivo viejo.
