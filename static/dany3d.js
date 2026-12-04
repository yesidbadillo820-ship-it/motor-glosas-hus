/* ═══════════════════════════════════════════════════════════════════
   D.A.N.Y en 3D: el muñeco de nieve de Yesid, en Navidad (02-12-2026, P-291)

   Yesid, 02-12-2026: «quiero este muñeco tal cual literal osea el mismo no
   quiero otro». Él mismo pasó la imagen de su muñeco a 3D con TRELLIS (Hugging
   Face) y mandó el modelo. Lo vio moverse en la vista previa y, a la pregunta
   de si entraba al motor en lugar del D.A.N.Y plano, contestó: «si».

   Qué hace:
   · En Navidad (html[data-skin="navidad"]: del 1 de noviembre al 31 de
     diciembre, lo decide static/temas-festivos.js), pone el muñeco 3D dentro
     del mismo botón del D.A.N.Y plano (static/glosin.js) y del mismo tamaño:
     sentado sobre la caja en «Analizar» y en la barra de arriba.
   · Hace lo del plano en cada estado: respira, se mece al saludar, piensa
     (con los puntos), salta al celebrar (con chispas), tiembla si está
     preocupado (con la gota) y duerme (con las z). Gira un poco hacia el
     cursor. Es una sola pieza: se mueve entero, como en la vista previa.
   · El globo, los corazones, el teclado y «Esconder a D.A.N.Y» siguen siendo
     los del plano: este archivo solo cambia el dibujo.

   Cuándo se queda el D.A.N.Y plano:
   · fuera de Navidad;
   · si el equipo no tiene aceleración de video (WebGL);
   · si el 3D lo dibujaría el procesador y no una tarjeta de video (un PC sin
     tarjeta o sin su controlador, una máquina virtual): se midió el
     02-12-2026, con el 3D por software (SwiftShader) el navegador pasó de
     gastar el 5 % de un núcleo del procesador a gastar el 363 %;
   · si algo falla al cargar o al dibujar.
   El motivo se lee en la consola (F12): Dany3D.motivo().
   Three.js (la librería 3D) y el muñeco se bajan del propio motor, y solo
   cuando D.A.N.Y está a la vista y el equipo tiene tarjeta de video:
   static/vendor/three.module.min-0.160.0.js y static/dany/ (ver sus
   LEEME.md). Nada sale a internet.

   Mejorado el mismo 02-12. Yesid: «es que solo salio con un solo brazo»; vio la
   propuesta y dijo «me gusta la propuesta»:
   · los dos brazos: el que faltaba es la copia en espejo del otro
     (tools/preparar_modelo_dany.py --espejar-rama, ver static/dany/LEEME.md);
   · la nieve blanca, como en su imagen: el material es mate (ver armar());
   · más nítido: se dibuja con el doble de puntos aunque la pantalla sea normal;
   · más grande sobre la caja de «Analizar»: 130 puntos en lugar de 80
     (--gl-lado, que static/glosin.js usa para acomodarlo). En la barra de
     arriba sigue del tamaño del plano.
   · los 3 botones en línea, como en su imagen (Yesid: «los botones salieron
     torcidos»; TRELLIS le había puesto 4 en zigzag): tools/preparar_modelo_dany.py
     --enderezar-botones, ver static/dany/LEEME.md.

   Cuida el equipo: dibuja 30 cuadros por segundo como mucho y se para cuando
   D.A.N.Y no se ve (escondido, en otra pantalla o en otra pestaña). Si el
   equipo pide menos movimiento (prefers-reduced-motion), se queda quieto.

   La luz, el material y los movimientos son los de la vista previa que vio
   Yesid (anotada en PN-97, docs/DECISIONES_DEL_AUDITOR.md).
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  if (window.Dany3D) return;

  var TRES = '/static/vendor/three.module.min-0.160.0.js';
  // Con la fecha en el nombre: si llega otro muñeco, cambia el nombre y ningún
  // navegador se queda con el viejo (el service worker guarda las imágenes).
  var MODELO = '/static/dany/dany-navidad-botones-en-linea-20261202.glb';
  var CUADROS_POR_SEGUNDO = 30;
  // El muñeco mide 3,35 de alto (las medidas de la vista previa, donde se
  // ajustaron la luz y los movimientos).
  var ALTO = 3.35;
  // Lo que se ve en el botón: el muñeco, el salto de celebrar y los adornos. Con los
  // dos brazos abiertos mide 3,07 de ancho.
  var VISTA_ALTO = 3.85;
  var VISTA_ANCHO = 3.2;
  // El lado del muñeco sobre la caja de «Analizar» (el plano mide 80).
  var LADO_EN_LA_CAJA = 130;
  var MARGEN_ABAJO = 0.16;
  // Los nombres de quien dibuja cuando no hay tarjeta de video.
  var POR_SOFTWARE = /swiftshader|llvmpipe|softpipe|lavapipe|software|basic render/i;

  var quieto = false;
  try {
    quieto = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  } catch (e) {}

  var caja = null; // #glosin, la caja del D.A.N.Y plano
  var boton = null;
  var lienzo = null;
  var T = null; // Three.js, cuando llega
  var gl = null; // el contexto 3D del lienzo
  var render = null;
  var escena = null;
  var camara = null;
  var muneco = null; // lo que se mueve entero
  var sombra = null;
  var adornos = null;
  var detalle = null; // el color de los puntos y las z (cambia con el modo oscuro)
  var estado = 'reposo';
  var cargando = false;
  var listo = false;
  var fallo = false;
  var perdido = false; // la tarjeta de video se reinició
  var motivoFallo = '';
  var aLaVista = false;
  var pedido = 0;
  var ultimo = 0;
  var cuadrosPorSegundo = CUADROS_POR_SEGUNDO;
  var dibujados = 0;
  var revisadoEn = -1;
  var cursorX = null;
  var centroX = 0;
  var puesto = { w: 0, h: 0, dpr: 0 };

  function esNavidad() {
    return document.documentElement.getAttribute('data-skin') === 'navidad';
  }

  var CSS =
    '.gl-boton .gl-3d{display:none}' +
    '.gl.gl-con-3d .gl-boton svg{display:none}' +
    '.gl.gl-con-3d .gl-boton .gl-3d{display:block}' +
    // Sobre la caja va más grande que el plano; glosin.js lo acomoda con --gl-lado.
    '.gl.gl-caja.gl-con-3d{--gl-lado:' + LADO_EN_LA_CAJA + 'px}' +
    '.gl-caja .gl-boton .gl-3d{width:var(--gl-lado,80px);height:var(--gl-lado,80px)}' +
    '.gl-barra .gl-boton .gl-3d{width:31px;height:40px}';

  function ponerEstilos() {
    if (document.getElementById('dany3d-estilos')) return;
    var s = document.createElement('style');
    s.id = 'dany3d-estilos';
    s.textContent = CSS;
    (document.head || document.documentElement).appendChild(s);
  }

  // ── Engancharse al D.A.N.Y plano ────────────────────────────────────
  function enganchar(c) {
    if (!c || c === caja) return;
    var b = c.querySelector('.gl-boton');
    if (!b) return;
    caja = c;
    boton = b;
    ponerEstilos();
    lienzo = document.createElement('canvas');
    lienzo.className = 'gl-3d';
    lienzo.setAttribute('aria-hidden', 'true');
    boton.appendChild(lienzo);
    lienzo.addEventListener('webglcontextlost', function (e) {
      e.preventDefault();
      perdido = true;
      alCambiar();
    });
    lienzo.addEventListener('webglcontextrestored', function () {
      perdido = false;
      alCambiar();
    });
    // El D.A.N.Y plano dice su estado en data-estado y se esconde con hidden.
    new MutationObserver(alCambiar).observe(caja, { attributes: true, attributeFilter: ['data-estado', 'hidden'] });
    if (window.IntersectionObserver) {
      new IntersectionObserver(function (vistos) {
        aLaVista = vistos[vistos.length - 1].isIntersecting;
        alCambiar();
      }).observe(boton);
    } else {
      aLaVista = true;
    }
    alCambiar();
  }

  function activo() {
    return !!(caja && listo && !fallo && !perdido && esNavidad() && !caja.hidden && aLaVista && !document.hidden);
  }

  function alCambiar() {
    if (!caja) return;
    estado = caja.getAttribute('data-estado') || 'reposo';
    var debe = esNavidad() && !fallo && !caja.hidden;
    if (debe && aLaVista && !listo && !cargando) cargar();
    caja.classList.toggle('gl-con-3d', debe && listo && !perdido);
    if (activo()) {
      if (quieto) pintarYa();
      else seguir();
    } else {
      parar();
    }
  }

  // ── Cargar Three.js y el muñeco (solo la primera vez que se ve) ────
  function cargar() {
    cargando = true;
    try {
      gl = contextoConTarjeta();
    } catch (err) {
      cargando = false;
      rendirse(err);
      return;
    }
    Promise.all([
      import(TRES),
      fetch(MODELO, { credentials: 'same-origin' }).then(function (r) {
        if (!r.ok) throw new Error('el motor contestó ' + r.status + ' al pedir el muñeco');
        return r.arrayBuffer();
      }),
    ])
      .then(function (r) {
        T = r[0];
        return armar(r[1]);
      })
      .then(function () {
        cargando = false;
        listo = true;
        alCambiar();
      })
      .catch(function (err) {
        cargando = false;
        rendirse(err);
      });
  }

  // El contexto 3D del lienzo, pedido antes de bajar nada. Las pruebas, que corren
  // en equipos sin tarjeta de video, ponen window.DANY3D_ACEPTAR_SIN_TARJETA_DE_VIDEO
  // para ver el 3D de todos modos; nadie más lo usa.
  function contextoConTarjeta() {
    var aceptar = !!window.DANY3D_ACEPTAR_SIN_TARJETA_DE_VIDEO;
    var op = {
      alpha: true,
      antialias: true,
      depth: true,
      stencil: false,
      premultipliedAlpha: true,
      preserveDrawingBuffer: false,
      powerPreference: 'low-power',
      failIfMajorPerformanceCaveat: !aceptar,
    };
    var g = null;
    try {
      g = lienzo.getContext('webgl2', op) || lienzo.getContext('webgl', op);
    } catch (e) {
      g = null;
    }
    if (!g) throw new Error('el equipo no tiene aceleración de video (WebGL)');
    var quien = quienDibuja(g);
    if (POR_SOFTWARE.test(quien)) {
      if (!aceptar) {
        soltar(g);
        throw new Error('el 3D lo dibujaría el procesador (' + quien + ') y pondría lento el equipo');
      }
      // En las pruebas, despacio, para no cargar el equipo que las corre.
      cuadrosPorSegundo = 4;
    }
    return g;
  }
  function quienDibuja(g) {
    try {
      var r = String(g.getParameter(g.RENDERER) || '');
      if (r && !/webkit webgl/i.test(r)) return r;
      var info = g.getExtension('WEBGL_debug_renderer_info');
      return info ? String(g.getParameter(info.UNMASKED_RENDERER_WEBGL) || '') : r;
    } catch (e) {
      return '';
    }
  }
  function soltar(g) {
    try {
      var x = g.getExtension('WEBGL_lose_context');
      if (x) x.loseContext();
    } catch (e) {}
  }

  function rendirse(err) {
    fallo = true;
    motivoFallo = String((err && err.message) || err || 'sin detalle');
    parar();
    if (caja) caja.classList.remove('gl-con-3d');
    try {
      if (render) {
        render.dispose();
        render.forceContextLoss();
      } else if (gl) {
        soltar(gl);
      }
    } catch (e) {}
    render = null;
    gl = null;
    try {
      console.info('D.A.N.Y en 3D no se pudo mostrar en este equipo; se queda el dibujo plano. Motivo: ' + motivoFallo);
    } catch (e) {}
  }

  // ── Leer el archivo del muñeco (.glb) ──────────────────────────────
  // Es el formato glTF en un solo archivo: una descripción en texto y un bloque
  // de datos. El de D.A.N.Y es una sola pieza con la foto de su color. Este
  // lector lee solo eso; tools/preparar_modelo_dany.py deja el archivo así y
  // tests/test_frontend/test_dany_en_3d.py lo comprueba.
  function leerModelo(buf) {
    try {
      var dv = new DataView(buf);
      if (dv.getUint32(0, true) !== 0x46546c67 || dv.getUint32(4, true) !== 2) throw new Error('no es un modelo GLB 2.0');
      var largo = dv.getUint32(12, true);
      if (dv.getUint32(16, true) !== 0x4e4f534a) throw new Error('le falta la descripción');
      var d = JSON.parse(new TextDecoder('utf-8').decode(new Uint8Array(buf, 20, largo)));
      if (dv.getUint32(20 + largo + 4, true) !== 0x004e4942) throw new Error('le faltan los datos');
      var base = 20 + largo + 8;
      var prim = d.meshes[0].primitives[0];
      var datos = function (i, tipo, comps) {
        var a = d.accessors[i];
        var v = d.bufferViews[a.bufferView];
        var Tipo = { 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array }[a.componentType];
        if (!Tipo || a.type !== tipo || v.byteStride || a.sparse) throw new Error('trae datos en un formato que este lector no conoce');
        var desde = base + (v.byteOffset || 0) + (a.byteOffset || 0);
        return new Tipo(buf.slice(desde, desde + a.count * comps * Tipo.BYTES_PER_ELEMENT));
      };
      var color = d.materials[prim.material].pbrMetallicRoughness.baseColorTexture;
      var img = d.images[d.textures[color.index].source];
      var vi = d.bufferViews[img.bufferView];
      var ini = base + (vi.byteOffset || 0);
      return {
        posiciones: datos(prim.attributes.POSITION, 'VEC3', 3),
        uv: datos(prim.attributes.TEXCOORD_0, 'VEC2', 2),
        triangulos: datos(prim.indices, 'SCALAR', 1),
        foto: new Blob([new Uint8Array(buf, ini, vi.byteLength)], { type: img.mimeType }),
      };
    } catch (err) {
      throw new Error('el archivo del muñeco no se pudo leer: ' + ((err && err.message) || err));
    }
  }

  function leerFoto(blob) {
    var conImagen = function () {
      return new Promise(function (ok, mal) {
        var img = new Image();
        var url = URL.createObjectURL(blob);
        img.onload = function () {
          URL.revokeObjectURL(url);
          ok(img);
        };
        img.onerror = function () {
          URL.revokeObjectURL(url);
          mal(new Error('no se pudo leer la foto del color del muñeco'));
        };
        img.src = url;
      });
    };
    var foto = window.createImageBitmap ? createImageBitmap(blob, { premultiplyAlpha: 'none' }).catch(conImagen) : conImagen();
    return foto.then(function (f) {
      // Como lo hace el cargador de Three.js (GLTFLoader) con este formato.
      var t = new T.Texture(f);
      t.flipY = false;
      t.colorSpace = T.SRGBColorSpace;
      t.wrapS = t.wrapT = T.RepeatWrapping;
      t.needsUpdate = true;
      return t;
    });
  }

  // Junta las normales de los vértices repetidos (las costuras de la foto), para
  // que no se vean rayas. La misma función de la vista previa.
  function unirNormales(geo) {
    var p = geo.attributes.position;
    var n = geo.attributes.normal;
    var grupos = new Map();
    var s = new T.Vector3();
    var u = new T.Vector3();
    for (var i = 0; i < p.count; i++) {
      var k = p.getX(i).toFixed(4) + ',' + p.getY(i).toFixed(4) + ',' + p.getZ(i).toFixed(4);
      var g = grupos.get(k);
      if (g) g.push(i);
      else grupos.set(k, [i]);
    }
    grupos.forEach(function (ids) {
      if (ids.length < 2) return;
      s.set(0, 0, 0);
      ids.forEach(function (j) {
        s.add(u.fromBufferAttribute(n, j));
      });
      s.normalize();
      ids.forEach(function (j) {
        n.setXYZ(j, s.x, s.y, s.z);
      });
    });
    n.needsUpdate = true;
  }

  // La luz que se refleja: un cuarto con una caja de luz grande, un contraluz
  // frío, el techo y el rebote de la nieve (el mismo de la vista previa).
  function cuartoDeLuz() {
    var cuarto = new T.Scene();
    cuarto.add(new T.Mesh(new T.BoxGeometry(12, 8, 12), new T.MeshBasicMaterial({ color: 0x2a2f38, side: T.BackSide })));
    var panel = function (w, h, x, y, z, c, k) {
      var m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(k), side: T.DoubleSide }));
      m.position.set(x, y, z);
      m.lookAt(0, 0.5, 0);
      cuarto.add(m);
    };
    panel(5, 3.5, -3.6, 3, 4, 0xfff4e6, 5);
    panel(3, 4, 4.6, 1.5, -2.6, 0xcfe0ff, 3);
    panel(8, 2, 0, 3.9, 0, 0xffffff, 1.5);
    panel(10, 4, 0, -3.9, 0, 0xdde6f2, 0.8);
    var pm = new T.PMREMGenerator(render);
    var luz = pm.fromScene(cuarto, 0.035).texture;
    pm.dispose();
    cuarto.traverse(function (o) {
      if (o.isMesh) {
        o.geometry.dispose();
        o.material.dispose();
      }
    });
    return luz;
  }

  function texturaDe(lado, pinta) {
    var c = document.createElement('canvas');
    c.width = c.height = lado;
    pinta(c.getContext('2d'), lado);
    return new T.CanvasTexture(c);
  }

  // ── Armar la escena ─────────────────────────────────────────────────
  function armar(buf) {
    var modelo = leerModelo(buf);
    try {
      render = new T.WebGLRenderer({ canvas: lienzo, context: gl, alpha: true, antialias: true });
    } catch (err) {
      throw new Error('el equipo no tiene aceleración de video (WebGL)');
    }
    if (render.debug) {
      render.debug.onShaderError = function () {
        rendirse(new Error('la tarjeta de video no pudo armar el dibujo'));
      };
    }
    render.toneMapping = T.ACESFilmicToneMapping;
    render.toneMappingExposure = 1.05;
    render.shadowMap.enabled = true;
    render.shadowMap.type = T.PCFSoftShadowMap;
    escena = new T.Scene();
    camara = new T.PerspectiveCamera(36, 1, 0.1, 60);
    // La luz de la vista previa: una principal arriba a la izquierda que echa
    // sombras suaves, un contraluz frío y el cuarto que se refleja.
    escena.add(new T.HemisphereLight(0xffffff, 0x9fb3d1, 0.5));
    var sol = new T.DirectionalLight(0xfff3e2, 2.3);
    sol.position.set(-3, 6, 5);
    sol.target.position.set(0, 1.4, 0);
    sol.castShadow = true;
    sol.shadow.mapSize.set(512, 512);
    sol.shadow.bias = -0.0004;
    sol.shadow.normalBias = 0.025;
    Object.assign(sol.shadow.camera, { left: -2.7, right: 2.7, top: 2.9, bottom: -2.9, near: 1, far: 17 });
    sol.shadow.camera.updateProjectionMatrix();
    escena.add(sol, sol.target);
    var contra = new T.DirectionalLight(0x9cc2ff, 1.0);
    contra.position.set(3, 3, -4);
    escena.add(contra);
    escena.environment = cuartoDeLuz();

    // La sombra de los pies, como la del dibujo plano.
    sombra = new T.Mesh(
      new T.PlaneGeometry(2.3, 1.4),
      new T.MeshBasicMaterial({
        transparent: true,
        depthWrite: false,
        map: texturaDe(64, function (g, l) {
          var gr = g.createRadialGradient(l / 2, l / 2, 0, l / 2, l / 2, l / 2);
          gr.addColorStop(0, 'rgba(11,20,38,0.34)');
          gr.addColorStop(1, 'rgba(11,20,38,0)');
          g.fillStyle = gr;
          g.fillRect(0, 0, l, l);
        }),
      })
    );
    sombra.rotation.x = -Math.PI / 2;
    sombra.position.y = 0.01;
    escena.add(sombra);

    return leerFoto(modelo.foto).then(function (foto) {
      var geo = new T.BufferGeometry();
      geo.setAttribute('position', new T.BufferAttribute(modelo.posiciones, 3));
      geo.setAttribute('uv', new T.BufferAttribute(modelo.uv, 2));
      geo.setIndex(new T.BufferAttribute(modelo.triangulos, 1));
      // El archivo no trae normales: se calculan suaves, para que no se vea facetado.
      geo.computeVertexNormals();
      unirNormales(geo);
      // Mate, como la nieve (02-12-2026). El archivo no dice qué tan metálico es, y el
      // formato glTF dice que entonces lo es del todo (1): así salía, y la nieve se
      // veía gris. Se midió la mediana de la nieve en el dibujo: metálico, 156 de 255;
      // mate, 200, como en la imagen de Yesid (191 a 202). Su propio color le da un
      // poco de luz de relleno: la nieve blanca y la rama café.
      var mat = new T.MeshStandardMaterial({
        map: foto,
        metalness: 0,
        roughness: 0.9,
        emissive: 0xffffff,
        emissiveMap: foto,
        emissiveIntensity: 0.32,
      });
      var pieza = new T.Mesh(geo, mat);
      pieza.castShadow = true;
      pieza.receiveShadow = true;
      // Tan alto como en la vista previa, parado en el piso y centrado por el cuerpo
      // (los vértices del 30 % de abajo), no por las ramas.
      geo.computeBoundingBox();
      var bb = geo.boundingBox;
      var alto = bb.max.y - bb.min.y;
      var k = ALTO / alto;
      var x0 = Infinity;
      var x1 = -Infinity;
      var z0 = Infinity;
      var z1 = -Infinity;
      var p = geo.attributes.position;
      for (var i = 0; i < p.count; i++) {
        if (p.getY(i) < bb.min.y + alto * 0.3) {
          x0 = Math.min(x0, p.getX(i));
          x1 = Math.max(x1, p.getX(i));
          z0 = Math.min(z0, p.getZ(i));
          z1 = Math.max(z1, p.getZ(i));
        }
      }
      pieza.scale.setScalar(k);
      pieza.position.set(-((x0 + x1) / 2) * k, -bb.min.y * k, -((z0 + z1) / 2) * k);
      muneco = new T.Group();
      muneco.add(pieza);
      escena.add(muneco);
      armarAdornos();
      // Se dibuja una vez, todavía escondido, y se comprueba que se vea algo antes
      // de quitar el dibujo plano.
      if (!pintar(0, 0)) throw new Error('el botón de D.A.N.Y no tiene tamaño');
      comprobarQueSeVe();
    });
  }

  // Lo que acompaña a cada estado, como en el dibujo plano.
  function armarAdornos() {
    var esfera = new T.SphereGeometry(1, 16, 12);
    detalle = new T.MeshBasicMaterial({ color: 0x1d3a66 });
    var ambar = new T.MeshBasicMaterial({ color: 0xffc46b });
    var gotaMat = new T.MeshStandardMaterial({ color: 0x7cc8f2, roughness: 0.25, metalness: 0 });
    adornos = { puntos: [], chispas: [], zetas: [], gota: null };
    // Pensando: tres puntos arriba, a la derecha del sombrero.
    for (var i = 0; i < 3; i++) {
      var pt = new T.Mesh(esfera, detalle);
      pt.position.set(0.66 + i * 0.2, 2.86 + i * 0.22, 0.55);
      escena.add(pt);
      adornos.puntos.push(pt);
    }
    // Celebra: chispas ámbar alrededor de la cabeza.
    var octa = new T.OctahedronGeometry(0.11);
    [
      [-1.15, 2.95],
      [1.1, 3.05],
      [-0.85, 3.4],
    ].forEach(function (xy) {
      var c = new T.Mesh(octa, ambar);
      c.position.set(xy[0], xy[1], 0.3);
      escena.add(c);
      adornos.chispas.push(c);
    });
    // Duerme: dos z que suben.
    var letra = texturaDe(64, function (g) {
      g.fillStyle = '#ffffff';
      g.font = '800 54px system-ui, sans-serif';
      g.textAlign = 'center';
      g.textBaseline = 'middle';
      g.fillText('z', 32, 34);
    });
    [0.42, 0.3].forEach(function (tam) {
      var z = new T.Sprite(new T.SpriteMaterial({ map: letra, color: 0x1d3a66, transparent: true, depthWrite: false }));
      z.scale.set(tam, tam, 1);
      escena.add(z);
      adornos.zetas.push(z);
    });
    // Preocupada: la gota, pegada a la cabeza (se mueve con el muñeco).
    adornos.gota = new T.Mesh(esfera, gotaMat);
    adornos.gota.scale.set(0.07, 0.1, 0.07);
    adornos.gota.position.set(0.58, 2.95, 0.42);
    muneco.add(adornos.gota);
  }

  // Lee la columna del medio, que cruza el cuerpo: si no se dibujó nada (una
  // tarjeta de video que contesta pero no pinta), se queda el dibujo plano. Se
  // lee una sola vez, al arrancar.
  function comprobarQueSeVe() {
    var gl = render.getContext();
    var h = gl.drawingBufferHeight;
    var px = new Uint8Array(4 * h);
    gl.readPixels(Math.floor(gl.drawingBufferWidth / 2), 0, 1, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    var vistos = 0;
    for (var i = 3; i < px.length; i += 4) if (px[i] > 0) vistos++;
    if (vistos < h * 0.2) throw new Error('la tarjeta de video no dibujó el muñeco');
  }

  // ── Medidas y cámara ───────────────────────────────────────────────
  function medir() {
    var cs = getComputedStyle(lienzo);
    var w = Math.round(parseFloat(cs.width)) || lienzo.clientWidth;
    var h = Math.round(parseFloat(cs.height)) || lienzo.clientHeight;
    // Con el doble de puntos aunque la pantalla sea normal (como la del PC de
    // cartera): la cara y las ramas se ven nítidas. A la tarjeta de video le cuesta poco.
    var dpr = 2;
    if (!w || !h) return false;
    if (w === puesto.w && h === puesto.h && dpr === puesto.dpr) return true;
    puesto = { w: w, h: h, dpr: dpr };
    render.setPixelRatio(dpr);
    render.setSize(w, h, false);
    // Todo el muñeco a la vista, con los pies abajo como el dibujo plano.
    var aspecto = w / h;
    var visto = Math.max(VISTA_ALTO, VISTA_ANCHO / aspecto);
    var lejos = visto / 2 / Math.tan(((camara.fov / 2) * Math.PI) / 180);
    var centro = visto / 2 - MARGEN_ABAJO;
    camara.aspect = aspecto;
    camara.position.set(0, centro + 0.12, lejos);
    camara.lookAt(0, centro, 0);
    camara.updateProjectionMatrix();
    return true;
  }

  // Lo que no hace falta en cada cuadro: el color de los adornos (modo claro u
  // oscuro) y dónde está D.A.N.Y en la pantalla (para mirar hacia el cursor).
  function revisarAlrededor(t) {
    if (revisadoEn >= 0 && t - revisadoEn < 1) return;
    revisadoEn = t;
    var c = getComputedStyle(caja).getPropertyValue('--gl-detalle').trim();
    if (c) {
      try {
        detalle.color.set(c);
        adornos.zetas.forEach(function (z) {
          z.material.color.set(c);
        });
      } catch (e) {}
    }
    var r = lienzo.getBoundingClientRect();
    if (r.width) centroX = r.left + r.width / 2;
  }

  // ── Dibujar ────────────────────────────────────────────────────────
  // Los movimientos son los de la vista previa. «hacia» suaviza igual a cualquier
  // velocidad del equipo.
  function pintar(t, dt) {
    if (!medir()) return false;
    revisarAlrededor(t);
    var e = estado;
    var mueve = quieto ? 0 : 1;
    var hacia = function (a, b, k) {
      return quieto || !dt ? b : a + (b - a) * (1 - Math.pow(1 - k, dt * 60));
    };
    var mx = cursorX == null || quieto ? 0 : Math.max(-1, Math.min(1, (cursorX - centroX) / ((window.innerWidth || 1) / 2)));
    var g = muneco;
    var salto = e === 'celebra' ? Math.abs(Math.sin(t * 7)) * 0.22 * mueve : 0;
    g.rotation.y = hacia(g.rotation.y, e === 'duerme' ? 0 : Math.max(-0.45, Math.min(0.45, mx * 0.4)), 0.06);
    var inclina = { pensando: -0.07, duerme: 0.09 }[e] || 0;
    var mece = e === 'saluda' ? Math.sin(t * 6) * 0.07 : e === 'preocupada' ? Math.sin(t * 24) * 0.015 : Math.sin(t * 1.3) * 0.012;
    g.rotation.z = hacia(g.rotation.z, inclina + mece * mueve, 0.25);
    g.rotation.x = hacia(g.rotation.x, e === 'duerme' ? 0.06 : 0, 0.08);
    g.scale.set(1, 1 + Math.sin(t * (e === 'duerme' ? 1.2 : 1.85)) * 0.008 * mueve, 1);
    g.position.y = salto;
    sombra.scale.setScalar(1 - salto * 1.1);
    sombra.material.opacity = 1 - salto * 2;

    adornos.puntos.forEach(function (p, i) {
      p.visible = e === 'pensando';
      p.scale.setScalar(0.07 * (quieto ? 1 : 0.7 + 0.5 * Math.max(0, Math.sin(t * 5 - i * 0.9))));
    });
    adornos.chispas.forEach(function (c, i) {
      c.visible = e === 'celebra';
      c.rotation.y = t * 2.5 * mueve;
      c.scale.setScalar(quieto ? 1 : 0.6 + 0.5 * Math.abs(Math.sin(t * 6 + i)));
    });
    adornos.gota.visible = e === 'preocupada';
    adornos.gota.position.y = 3.0 - ((t * 0.45) % 1) * 0.4 * mueve;
    adornos.zetas.forEach(function (z, i) {
      z.visible = e === 'duerme';
      var f = quieto ? 0.25 + i * 0.4 : (t * 0.38 + i * 0.5) % 1;
      z.position.set(0.62 + f * 0.4, 2.8 + f * 0.7, 0.8);
      z.material.opacity = quieto ? 1 : Math.sin(f * Math.PI);
    });
    render.render(escena, camara);
    dibujados++;
    return true;
  }

  function cuadro(ahora) {
    pedido = 0;
    if (!activo()) return;
    pedido = requestAnimationFrame(cuadro);
    if (ahora - ultimo < 1000 / cuadrosPorSegundo - 4) return;
    var dt = ultimo ? Math.min((ahora - ultimo) / 1000, 0.1) : 0;
    ultimo = ahora;
    try {
      pintar(ahora / 1000, dt);
    } catch (err) {
      rendirse(err);
    }
  }
  function seguir() {
    if (!pedido) {
      ultimo = 0;
      pedido = requestAnimationFrame(cuadro);
    }
  }
  function parar() {
    if (pedido) cancelAnimationFrame(pedido);
    pedido = 0;
  }
  // Con menos movimiento: un solo cuadro cada vez que cambia algo.
  function pintarYa() {
    try {
      pintar(performance.now() / 1000, 0);
    } catch (err) {
      rendirse(err);
    }
  }

  // ── Lo de afuera ───────────────────────────────────────────────────
  document.addEventListener(
    'pointermove',
    function (ev) {
      cursorX = ev.clientX;
    },
    { passive: true }
  );
  document.addEventListener('visibilitychange', alCambiar);
  window.addEventListener('resize', function () {
    revisadoEn = -1;
    if (activo() && quieto) pintarYa();
  });
  // El tema cambia con la fecha o con la vista previa de «Usuarios».
  new MutationObserver(alCambiar).observe(document.documentElement, { attributes: true, attributeFilter: ['data-skin'] });
  // static/glosin.js avisa cuando monta a D.A.N.Y; si ya estaba, se engancha de una.
  document.addEventListener('glosin:montado', function (e) {
    enganchar(e.detail);
  });
  enganchar(document.getElementById('glosin'));

  // Para las pruebas y para revisar en el PC (F12, Consola: Dany3D.activo()).
  window.Dany3D = {
    activo: function () {
      return !!(caja && caja.classList.contains('gl-con-3d'));
    },
    motivo: function () {
      return motivoFallo;
    },
    // Cuántos cuadros lleva dibujados (para comprobar que se para cuando no se ve).
    cuadros: function () {
      return dibujados;
    },
    // Los adornos que se ven ahora: puntos, chispas, gota o zetas.
    adornos: function () {
      if (!adornos) return [];
      var v = [];
      if (adornos.puntos[0].visible) v.push('puntos');
      if (adornos.chispas[0].visible) v.push('chispas');
      if (adornos.gota.visible) v.push('gota');
      if (adornos.zetas[0].visible) v.push('zetas');
      return v;
    },
    // El cuadro de ahora, como imagen PNG en texto (null si no hay 3D).
    foto: function () {
      if (!render || !listo) return null;
      render.render(escena, camara);
      return lienzo.toDataURL('image/png');
    },
  };
})();
