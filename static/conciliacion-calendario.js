/* ═══════════════════════════════════════════════════════════════════
   EL CALENDARIO DE LAS MESAS, DENTRO DE «CONCILIACIÓN» (29-10-2026)

   Yesid, al ver el calendario de la página nueva (/v2): «tenemos una buena
   implementacion de el calendario pero me gustaria que fuera mas como el
   ejemplo […] ya tenemos la pagina de conciliaciones que es donde se hacen
   las mesas, me gustaria que esta parte estuviera alla, asi de esta manera
   optimizamos la pagina y colocamos todo donde debe ir sin tener paginas
   por aparte».

   El ejemplo es la maqueta docs/diseno_stitch_2026-10-29/
   conciliaciones_motor_de_glosas_ia: el mes grande con una pastilla por mesa
   (hora, entidad, tipo y las iniciales del responsable), al lado la ficha
   de la mesa con «Entrar a la reunión» y el acta, las próximas mesas, las
   que ya se hicieron y no tienen acta, y las cifras del mes abajo. La
   maqueta es un apoyo (PN-06): las cifras y los textos son del motor.

   Trae todo lo que hacía el calendario de /v2 (PN-04): el mes, la semana o
   la lista; los filtros; anotar, cambiar, marcar realizada, cancelar y
   quitar una mesa; las notas del mes; cargar el cronograma de Excel con la
   vista previa y bajarlo en Excel. Y une la mesa con su acta: «Abrir el
   acta» la carga en la «Mesa de conciliación» de abajo, y «Armar el acta»
   llena los datos de «Armar el acta» con los de la mesa.

   Rutas: /agenda-conciliaciones (app/api/routers/agenda_conciliaciones.py)
   y /conciliaciones/mesa para la lista de actas. Usa los colores de la
   página (claro, oscuro y los temas de temporada).
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  var TIPOS = [
    ['GLOSAS', 'Glosas'],
    ['SOAT', 'SOAT'],
    ['CARTERA', 'Cartera'],
    ['DEVOLUCIONES', 'Devoluciones'],
    ['COVID', 'Covid'],
    ['CIRCULAR_030', 'Circular 030'],
    ['OTRO', 'Otro'],
  ];
  var ESTADOS = [
    ['PROGRAMADA', 'Programada'],
    ['REALIZADA', 'Realizada'],
    ['REPROGRAMADA', 'Reprogramada'],
    ['CANCELADA', 'Cancelada'],
  ];
  var DIAS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
  var DIAS_LARGOS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
  var MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
  var MAX_EN_DIA = 3;
  // Lo que ya pasó sin acta se busca hasta esta cantidad de días atrás.
  var DIAS_SIN_ACTA = 120;

  var est = { mes: null, vista: 'mes', semana: null, filtros: { entidad: '', tipo: '', responsable: '' }, datos: null, elegida: null, pestana: 'ficha' };
  var raiz = null;
  var entidades = null;

  // ── Utilidades (la página ya tiene authH, escHtml, toast y fmtCOP) ───
  function esc(v) {
    return String(v === null || v === undefined ? '' : v)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }
  function cabeceras() {
    var t = (typeof TOKEN !== 'undefined' && TOKEN) || localStorage.getItem('hus_token') || '';
    return { Authorization: 'Bearer ' + t };
  }
  function api(url, opts) {
    opts = opts || {};
    var init = { method: opts.method || 'GET', headers: cabeceras() };
    if (opts.body !== undefined) {
      if (opts.body instanceof FormData) init.body = opts.body;
      else {
        init.headers['Content-Type'] = 'application/json';
        init.body = JSON.stringify(opts.body);
      }
    }
    return fetch(url, init).then(
      function (r) {
        if (!r.ok) {
          return r
            .json()
            .catch(function () {
              return {};
            })
            .then(function (d) {
              var det = d && d.detail;
              throw new Error(typeof det === 'string' ? det : r.status === 403 ? 'Su usuario no tiene permiso para esto.' : 'El motor respondió con error ' + r.status + '.');
            });
        }
        if (opts.blob) {
          var cd = r.headers.get('content-disposition') || '';
          var m = cd.match(/filename="?([^";]+)"?/i);
          return r.blob().then(function (b) {
            return { blob: b, nombre: m ? m[1] : '' };
          });
        }
        return r.status === 204 ? null : r.json();
      },
      function () {
        throw new Error('No hay conexión con el motor. Revise la red y vuelva a intentar.');
      }
    );
  }
  function aviso(texto, tipo) {
    if (typeof toast === 'function') toast(tipo === 'error' ? 'No se pudo' : 'Listo', texto, tipo === 'error' ? 'error' : 'success');
    else if (tipo === 'error') alert(texto);
  }
  function puedeEditar() {
    var rol = (window.USER_ROL || localStorage.getItem('hus_rol') || '').toUpperCase();
    return rol === 'SUPER_ADMIN' || rol === 'COORDINADOR' || rol === 'AUDITOR';
  }
  function cop(v) {
    return typeof fmtCOP === 'function' ? fmtCOP(v) : '$ ' + Math.round(v || 0).toLocaleString('es-CO');
  }
  function num(v) {
    return window.SDS_FMT ? window.SDS_FMT.num(v || 0) : String(v || 0);
  }
  function isoDe(d) {
    return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
  }
  function hoyISO() {
    return isoDe(new Date());
  }
  function deISO(iso) {
    var p = String(iso).slice(0, 10).split('-');
    return new Date(+p[0], +p[1] - 1, +p[2]);
  }
  function sumarDias(d, n) {
    var x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    x.setDate(x.getDate() + n);
    return x;
  }
  function lunesDe(d) {
    return sumarDias(d, -((d.getDay() + 6) % 7));
  }
  function fechaDia(iso) {
    if (!iso) return '—';
    var d = deISO(iso);
    return ('0' + d.getDate()).slice(-2) + '/' + ('0' + (d.getMonth() + 1)).slice(-2) + '/' + d.getFullYear();
  }
  function fechaLarga(iso) {
    var d = deISO(iso);
    return DIAS_LARGOS[d.getDay()] + ' ' + d.getDate() + ' de ' + MESES[d.getMonth()];
  }
  function fechaHora(v) {
    return window.SDS_FMT ? window.SDS_FMT.fecha(v) : String(v || '—');
  }
  // La frase termina en punto, pero una hora termina en «p. m.»: decía
  // «08:16 p. m..» (prueba del 10-11-2026).
  function conPunto(texto) {
    var t = String(texto || '');
    return /\.\s*$/.test(t) ? t : t + '.';
  }
  function enlaceSeguro(url) {
    var u = String(url || '').trim();
    return /^https?:\/\/[^\s"'<>]+$/i.test(u) ? u : '';
  }
  // «Claudia R. Méndez» → «CM»; «Gestor de prueba» → «GP». Solo cuentan las
  // palabras que empiezan por letra: «Gestor ficticio ()» salía «G(».
  function iniciales(nombre) {
    var p = String(nombre || '')
      .replace(/\b(dr|dra|de|del|la|las|los|y)\b\.?/gi, ' ')
      .trim()
      .split(/\s+/)
      .filter(function (x) {
        return /^[A-Za-zÁÉÍÓÚÑÜáéíóúñü]/.test(x);
      });
    if (!p.length) return '';
    return ((p[0][0] || '') + (p.length > 1 ? p[p.length - 1][0] : '')).toUpperCase();
  }
  function hora12(h) {
    var m = String(h || '').match(/^(\d{1,2}):(\d{2})/);
    if (!m) return '';
    var n = +m[1];
    return (n % 12 || 12) + ':' + m[2] + (n < 12 ? ' a. m.' : ' p. m.');
  }
  function claseTipo(m) {
    return 'cc-t-' + (m.tipo || 'SIN');
  }
  function yaPaso(m) {
    return m.fecha < hoyISO();
  }
  // Ya se hizo (o ya pasó sin que nadie la cancelara) y no tiene acta.
  function sinActa(m) {
    return !m.mesa_id && m.estado !== 'CANCELADA' && (m.estado === 'REALIZADA' || (m.estado === 'PROGRAMADA' && yaPaso(m)));
  }
  function etiquetaEstado(m) {
    if (m.estado === 'PROGRAMADA' && yaPaso(m)) return '<span class="cc-tag cc-tag-ambar">Programada · ¿se hizo?</span>';
    var tono = { PROGRAMADA: 'azul', REALIZADA: 'verde', REPROGRAMADA: 'morado', CANCELADA: 'gris' }[m.estado] || 'gris';
    return '<span class="cc-tag cc-tag-' + tono + '">' + esc(m.estado_nombre || m.estado) + '</span>';
  }

  // ── El armazón ─────────────────────────────────────────────────────
  // `op.entidad` (19-11-2026, PN-48): desde la ficha de una glosa, el
  // calendario llega filtrado por la entidad de la glosa.
  function mostrar(op) {
    raiz = document.getElementById('cc-calendario');
    if (!raiz) return;
    if (op && op.entidad) est.filtros.entidad = String(op.entidad).trim().slice(0, 200);
    if (!est.mes) {
      est.mes = hoyISO().slice(0, 7) + '-01';
      est.semana = isoDe(lunesDe(new Date()));
    }
    var editor = puedeEditar();
    raiz.innerHTML =
      '<div class="cc-cabeza"><div><h3 class="cc-titulo" id="cc-titulo-sec">Calendario de las mesas</h3>' +
      '<p class="cc-sub">Cada mesa con su fecha, su hora, el enlace de la reunión, el responsable y su acta. Haga clic en una mesa para ver su ficha' +
      (editor ? ', o en un día para anotar una.' : '.') + '</p></div>' +
      '<div class="cc-herr">' +
      (editor ? '<button type="button" class="btn btn-ghost btn-sm" id="cc-cargar">Cargar el cronograma de Excel</button>' : '') +
      '<button type="button" class="btn btn-ghost btn-sm" id="cc-bajar">Bajar en Excel</button></div></div>' +
      '<div class="cc-barra">' +
      '<div class="cc-nav"><button type="button" class="cc-btn-icono" id="cc-ant" aria-label="Anterior">‹</button>' +
      '<button type="button" class="cc-btn" id="cc-hoy">Hoy</button>' +
      '<button type="button" class="cc-btn-icono" id="cc-sig" aria-label="Siguiente">›</button>' +
      '<span class="cc-mes" id="cc-mes" aria-live="polite"></span></div>' +
      '<div class="cc-vistas" role="group" aria-label="Cómo ver el calendario">' +
      '<button type="button" data-vista="mes">Mes</button><button type="button" data-vista="semana">Semana</button><button type="button" data-vista="lista">Lista</button></div>' +
      '<input class="cc-control" id="cc-f-entidad" placeholder="Entidad" aria-label="Filtrar por entidad" value="' + esc(est.filtros.entidad) + '"/>' +
      '<select class="cc-control" id="cc-f-tipo" aria-label="Filtrar por tipo"><option value="">Todos los tipos</option>' +
      TIPOS.map(function (t) {
        return '<option value="' + t[0] + '"' + (est.filtros.tipo === t[0] ? ' selected' : '') + '>' + t[1] + '</option>';
      }).join('') +
      '<option value="SIN"' + (est.filtros.tipo === 'SIN' ? ' selected' : '') + '>Sin tipo</option></select>' +
      '<input class="cc-control" id="cc-f-resp" placeholder="Responsable" aria-label="Filtrar por responsable" value="' + esc(est.filtros.responsable) + '"/>' +
      '<div class="cc-leyenda" aria-hidden="true">' +
      TIPOS.slice(0, 6).map(function (t) {
        return '<span class="cc-ley cc-t-' + t[0] + '"><i></i>' + t[1] + '</span>';
      }).join('') +
      '</div></div>' +
      '<div class="cc-cuerpo"><div class="cc-principal"><div id="cc-grilla" class="cc-grilla-caja"><p class="cc-cargando">Leyendo el calendario…</p></div>' +
      '<div class="cc-cifras" id="cc-cifras"></div></div>' +
      '<aside class="cc-lado" aria-label="La mesa elegida y lo pendiente">' +
      '<div class="cc-pestanas" role="tablist"><button type="button" role="tab" data-pestana="ficha">Ficha de la mesa</button>' +
      (editor ? '<button type="button" role="tab" data-pestana="agendar">+ Agendar mesa</button>' : '') + '</div>' +
      '<div class="cc-caja cc-ficha" id="cc-ficha"></div>' +
      '<div class="cc-caja"><h4 class="cc-caja-t">Próximas mesas <span class="cc-tenue">esta semana</span></h4><div id="cc-proximas"></div></div>' +
      '<div class="cc-caja cc-sin-acta"><h4 class="cc-caja-t">Mesas sin acta <span id="cc-sin-acta-chip"></span></h4><div id="cc-sin-acta"></div></div>' +
      '<details class="cc-caja cc-notas"><summary class="cc-caja-t">Notas del mes</summary><div id="cc-notas"></div></details>' +
      '</aside></div>';

    raiz.querySelectorAll('.cc-vistas [data-vista]').forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-vista') === est.vista));
      b.onclick = function () {
        est.vista = b.getAttribute('data-vista');
        raiz.querySelectorAll('.cc-vistas [data-vista]').forEach(function (x) {
          x.setAttribute('aria-pressed', String(x === b));
        });
        cargar();
      };
    });
    raiz.querySelector('#cc-ant').onclick = function () {
      mover(-1);
    };
    raiz.querySelector('#cc-sig').onclick = function () {
      mover(1);
    };
    raiz.querySelector('#cc-hoy').onclick = function () {
      est.mes = hoyISO().slice(0, 7) + '-01';
      est.semana = isoDe(lunesDe(new Date()));
      cargar();
    };
    var demora;
    ['cc-f-entidad', 'cc-f-tipo', 'cc-f-resp'].forEach(function (id) {
      var el = raiz.querySelector('#' + id);
      el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', function () {
        clearTimeout(demora);
        demora = setTimeout(function () {
          est.filtros = {
            entidad: raiz.querySelector('#cc-f-entidad').value.trim(),
            tipo: raiz.querySelector('#cc-f-tipo').value,
            responsable: raiz.querySelector('#cc-f-resp').value.trim(),
          };
          cargar();
        }, 300);
      });
    });
    raiz.querySelectorAll('.cc-pestanas [data-pestana]').forEach(function (b) {
      b.onclick = function () {
        if (b.getAttribute('data-pestana') === 'agendar') formulario(null, null);
        else pintarFicha();
      };
    });
    if (editor) raiz.querySelector('#cc-cargar').onclick = cargarExcel;
    raiz.querySelector('#cc-bajar').onclick = function () {
      var b = this;
      b.disabled = true;
      api('/agenda-conciliaciones/exportar.xlsx?anio=' + est.mes.slice(0, 4), { blob: true })
        .then(function (r) {
          bajarArchivo(r.blob, r.nombre || 'CALENDARIO_CONCILIACIONES.xlsx');
        })
        .catch(function (e) {
          aviso(e.message, 'error');
        })
        .then(function () {
          b.disabled = false;
        });
    };
    cargar();
    cargarSinActa();
  }

  function bajarArchivo(blob, nombre) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = nombre;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 60000);
  }

  function mover(n) {
    if (est.vista === 'semana') {
      est.semana = isoDe(sumarDias(deISO(est.semana), 7 * n));
      est.mes = est.semana.slice(0, 7) + '-01';
    } else {
      var d = deISO(est.mes);
      d.setMonth(d.getMonth() + n);
      est.mes = isoDe(d);
    }
    cargar();
  }

  function rango() {
    if (est.vista === 'semana') {
      var l = deISO(est.semana);
      return { desde: isoDe(l), hasta: isoDe(sumarDias(l, 6)) };
    }
    var primero = deISO(est.mes);
    var ultimo = new Date(primero.getFullYear(), primero.getMonth() + 1, 0);
    if (est.vista === 'lista') return { desde: isoDe(primero), hasta: isoDe(ultimo) };
    // El mes completo en semanas de lunes a domingo, como el Excel.
    return { desde: isoDe(lunesDe(primero)), hasta: isoDe(sumarDias(lunesDe(ultimo), 6)) };
  }

  function cargar() {
    var caja = raiz.querySelector('#cc-grilla');
    var r = rango();
    var primero = deISO(est.mes);
    raiz.querySelector('#cc-mes').textContent =
      est.vista === 'semana'
        ? 'Semana del ' + fechaDia(r.desde)
        : MESES[primero.getMonth()].charAt(0).toUpperCase() + MESES[primero.getMonth()].slice(1) + ' de ' + primero.getFullYear();
    var q =
      '/agenda-conciliaciones?desde=' + r.desde + '&hasta=' + r.hasta +
      (est.filtros.entidad ? '&entidad=' + encodeURIComponent(est.filtros.entidad) : '') +
      (est.filtros.tipo ? '&tipo=' + encodeURIComponent(est.filtros.tipo) : '') +
      (est.filtros.responsable ? '&responsable=' + encodeURIComponent(est.filtros.responsable) : '');
    api(q)
      .then(function (d) {
        est.datos = d;
        if (est.vista === 'lista') pintarLista(caja, d);
        else pintarGrilla(caja, d, r);
        pintarCifras(d);
        pintarProximas();
        if (est.elegida) {
          var otra = d.mesas.filter(function (m) {
            return m.id === est.elegida.id;
          })[0];
          if (otra) est.elegida = otra;
        }
        if (est.pestana === 'ficha') pintarFicha();
      })
      .catch(function (e) {
        caja.innerHTML = '<div class="cc-error" role="alert">' + esc(e.message) + ' <button type="button" class="cc-btn" id="cc-reintentar">Reintentar</button></div>';
        caja.querySelector('#cc-reintentar').onclick = cargar;
      });
    cargarNotas(primero.getFullYear(), primero.getMonth() + 1);
  }

  // ── El mes, la semana o la lista ───────────────────────────────────
  function pastilla(m) {
    var ini = iniciales(m.responsable);
    var titulo =
      [hora12(m.hora_inicio), m.entidad, m.tipo_nombre, m.responsable, m.estado_nombre].filter(Boolean).join(' · ') +
      (m.revisar ? ' · Para revisar: ' + (m.revisar_motivo || '') : '');
    return (
      '<button type="button" class="cc-mesa ' + claseTipo(m) + (m.revisar ? ' cc-revisar' : '') + (m.estado === 'CANCELADA' ? ' cc-cancelada' : '') +
      (est.elegida && est.elegida.id === m.id ? ' cc-elegida' : '') + '" data-mesa="' + m.id + '" title="' + esc(titulo) + '">' +
      '<span class="cc-mesa-arriba"><span class="cc-mesa-hora">' + esc(hora12(m.hora_inicio) || 'Sin hora') + '</span>' +
      (ini ? '<span class="cc-mesa-ini" aria-hidden="true">' + esc(ini) + '</span>' : '') + '</span>' +
      '<span class="cc-mesa-nombre">' + esc(m.entidad) + (m.tipo ? ' · ' + esc(m.tipo_nombre) : '') + '</span></button>'
    );
  }

  function pintarGrilla(caja, d, r) {
    var porDia = {};
    d.mesas.forEach(function (m) {
      (porDia[m.fecha] = porDia[m.fecha] || []).push(m);
    });
    var hoy = hoyISO();
    var mesActual = est.mes.slice(0, 7);
    var dia = deISO(r.desde);
    var semana = est.vista === 'semana';
    var html = '<div class="cc-grilla' + (semana ? ' cc-semana' : '') + '" role="grid" aria-labelledby="cc-mes">';
    html += DIAS.map(function (n, i) {
      return '<div class="cc-dia-sem' + (i > 4 ? ' cc-finde' : '') + '" role="columnheader">' + n + '</div>';
    }).join('');
    while (isoDe(dia) <= r.hasta) {
      var iso = isoDe(dia);
      var mesas = porDia[iso] || [];
      var festivo = (d.festivos || {})[iso];
      var finde = dia.getDay() === 0 || dia.getDay() === 6;
      var max = semana ? 50 : MAX_EN_DIA;
      html +=
        '<div class="cc-dia' + (!semana && iso.slice(0, 7) !== mesActual ? ' cc-fuera' : '') + (iso === hoy ? ' cc-hoy' : '') +
        (festivo ? ' cc-festivo' : '') + (finde ? ' cc-finde' : '') + '" role="gridcell" data-dia="' + iso + '" aria-label="' +
        esc(fechaDia(iso) + (festivo ? ', festivo: ' + festivo : '') + ', ' + mesas.length + ' mesas') + '">' +
        '<span class="cc-num">' + dia.getDate() + (iso === hoy ? '<span class="cc-hoy-chip">Hoy</span>' : '') + '</span>' +
        (festivo ? '<span class="cc-festivo-t">' + esc(festivo) + '</span>' : '') +
        mesas.slice(0, max).map(pastilla).join('') +
        (mesas.length > max ? '<button type="button" class="cc-mas" data-dia-mas="' + iso + '">+' + (mesas.length - max) + ' más</button>' : '') +
        '</div>';
      dia = sumarDias(dia, 1);
    }
    html += '</div>';
    if (!d.mesas.length) {
      html += '<p class="cc-tenue cc-vacio-mes">No hay mesas ' + (semana ? 'esta semana' : 'este mes') + (puedeEditar() ? '. Haga clic en un día para anotar una.' : '.') + '</p>';
    }
    caja.innerHTML = html;
    activar(caja, d);
  }

  function pintarLista(caja, d) {
    if (!d.mesas.length) {
      caja.innerHTML = '<p class="cc-tenue cc-vacio-mes">No hay mesas este mes' + (puedeEditar() ? '. Use «+ Agendar mesa» cuando salga una conciliación.' : '.') + '</p>';
      return;
    }
    caja.innerHTML =
      '<div class="cc-tabla-caja"><table class="cc-tabla"><thead><tr><th>Fecha</th><th>Hora</th><th>Entidad</th><th>Tipo</th><th>Responsable</th><th>Estado</th><th>Acta</th><th>Reunión</th></tr></thead><tbody>' +
      d.mesas
        .map(function (m) {
          var enlace = enlaceSeguro(m.enlace);
          return (
            '<tr class="cc-fila" data-mesa="' + m.id + '" tabindex="0"><td>' + fechaDia(m.fecha) + '</td><td>' + esc(hora12(m.hora_inicio) || '—') + '</td><td><b>' +
            esc(m.entidad) + '</b>' + (m.revisar ? ' <span class="cc-tag cc-tag-ambar">Para revisar</span>' : '') + '</td><td><span class="cc-ley ' + claseTipo(m) + '"><i></i>' +
            esc(m.tipo_nombre) + '</span></td><td>' + esc(m.responsable || '—') + '</td><td>' + etiquetaEstado(m) + '</td><td>' +
            (m.mesa_id ? 'Acta ' + esc(m.acta_numero || m.mesa_id) : '—') + '</td><td>' +
            (enlace ? '<a href="' + esc(enlace) + '" target="_blank" rel="noopener noreferrer" data-no-abrir="1">Entrar</a>' : '—') + '</td></tr>'
          );
        })
        .join('') +
      '</tbody></table></div>';
    activar(caja, d);
  }

  function activar(caja, d) {
    var porId = {};
    d.mesas.forEach(function (m) {
      porId[m.id] = m;
    });
    caja.querySelectorAll('[data-mesa]').forEach(function (el) {
      function abrir(e) {
        if (e && e.target && e.target.getAttribute && e.target.getAttribute('data-no-abrir')) return;
        if (e) e.stopPropagation();
        elegir(porId[el.getAttribute('data-mesa')]);
      }
      el.addEventListener('click', abrir);
      if (el.tagName === 'TR') {
        el.addEventListener('keydown', function (e) {
          if (e.key === 'Enter') abrir(e);
        });
      }
    });
    caja.querySelectorAll('[data-dia-mas]').forEach(function (b) {
      b.addEventListener('click', function (e) {
        e.stopPropagation();
        var iso = b.getAttribute('data-dia-mas');
        listaDelDia(iso, d.mesas.filter(function (m) {
          return m.fecha === iso;
        }));
      });
    });
    if (puedeEditar()) {
      caja.querySelectorAll('.cc-dia[data-dia]').forEach(function (celda) {
        celda.addEventListener('click', function () {
          formulario(null, celda.getAttribute('data-dia'));
        });
      });
    }
  }

  function elegir(m) {
    est.elegida = m;
    raiz.querySelectorAll('.cc-mesa').forEach(function (b) {
      b.classList.toggle('cc-elegida', String(b.getAttribute('data-mesa')) === String(m.id));
    });
    pintarFicha();
    // En pantallas angostas la ficha queda debajo: se lleva la vista hasta ella.
    if (window.innerWidth < 1100) raiz.querySelector('#cc-ficha').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function listaDelDia(iso, mesas) {
    var v = ventana('Mesas del ' + fechaDia(iso), '<div class="cc-dia-lista">' + mesas.map(pastilla).join('') + '</div>');
    v.cuerpo.querySelectorAll('[data-mesa]').forEach(function (b) {
      b.onclick = function () {
        var m = mesas.filter(function (x) {
          return String(x.id) === b.getAttribute('data-mesa');
        })[0];
        v.cerrar();
        elegir(m);
      };
    });
  }

  // ── Las cifras del mes (abajo, como la maqueta) ────────────────────
  function pintarCifras(d) {
    var mesActual = est.mes.slice(0, 7);
    var delMes = d.mesas.filter(function (m) {
      return m.estado !== 'CANCELADA' && (est.vista !== 'mes' || m.fecha.slice(0, 7) === mesActual);
    });
    var conValor = delMes.filter(function (m) {
      return m.valor !== null && m.valor !== undefined;
    });
    var valor = conValor.reduce(function (a, m) {
      return a + (Number(m.valor) || 0);
    }, 0);
    var sin = delMes.filter(sinActa).length;
    var revisar = delMes.filter(function (m) {
      return m.revisar;
    }).length;
    var porConfirmar = delMes.filter(function (m) {
      return m.estado === 'PROGRAMADA' && yaPaso(m);
    }).length;
    function cifra(et, valorHtml, nota, tono) {
      return '<div class="cc-cifra' + (tono ? ' cc-cifra-' + tono : '') + '"><span>' + et + '</span><b>' + valorHtml + '</b><small>' + nota + '</small></div>';
    }
    raiz.querySelector('#cc-cifras').innerHTML =
      cifra('Mesas ' + (est.vista === 'semana' ? 'de la semana' : 'del mes'), num(delMes.length) + (delMes.length === 1 ? ' mesa' : ' mesas'), 'Sin contar las canceladas') +
      cifra('Valor a conciliar anotado', conValor.length ? cop(valor) : 'Sin valor', conValor.length ? 'En ' + conValor.length + ' de ' + delMes.length + ' mesas' : 'Ninguna mesa trae el valor', 'verde') +
      cifra('Ya pasaron sin acta', num(sin), porConfirmar ? porConfirmar + ' siguen «Programadas»: confirme si se hicieron' : 'Las realizadas sin acta unida', sin ? 'rojo' : '') +
      cifra('Para revisar', num(revisar), 'Del cronograma de Excel, con dudas', revisar ? 'ambar' : '');
  }

  // ── El lado: ficha, próximas y sin acta ────────────────────────────
  function marcarPestana(k) {
    est.pestana = k;
    raiz.querySelectorAll('.cc-pestanas [data-pestana]').forEach(function (b) {
      b.setAttribute('aria-selected', String(b.getAttribute('data-pestana') === k));
    });
  }

  function pintarFicha() {
    marcarPestana('ficha');
    var caja = raiz.querySelector('#cc-ficha');
    var m = est.elegida;
    if (!m) {
      caja.innerHTML = '<p class="cc-tenue cc-ficha-vacia">Haga clic en una mesa del calendario para ver su ficha: la hora, el enlace de la reunión, el responsable y el acta.</p>';
      return;
    }
    var enlace = enlaceSeguro(m.enlace);
    var editor = puedeEditar();
    var acta = m.mesa_id
      ? '<div class="cc-acta"><span>📄 Acta ' + esc(m.acta_numero || m.mesa_id) + '</span><span class="cc-tag cc-tag-gris">' + esc(m.acta_estado || 'Sin estado') + '</span></div>' +
        '<button type="button" class="cc-btn cc-btn-ancho" data-accion="abrir-acta">Abrir el acta en la mesa de abajo</button>'
      : sinActa(m) && editor
      ? '<div class="cc-acta cc-acta-falta"><span>Todavía no tiene acta</span></div>' +
        '<button type="button" class="cc-btn cc-btn-primario cc-btn-ancho" data-accion="armar-acta">Armar el acta con los datos de esta mesa</button>'
      : '';
    caja.innerHTML =
      '<div class="cc-ficha-tags"><span class="cc-ley ' + claseTipo(m) + '"><i></i>' + esc(m.tipo_nombre) + '</span>' + etiquetaEstado(m) +
      (m.revisar ? '<span class="cc-tag cc-tag-ambar">Para revisar</span>' : '') + '</div>' +
      '<h4 class="cc-ficha-titulo">' + esc(m.entidad) + '</h4>' +
      '<p class="cc-ficha-cuando">' + esc(fechaLarga(m.fecha)) + ' · ' + esc([hora12(m.hora_inicio), hora12(m.hora_fin)].filter(Boolean).join(' a ') || 'sin hora') + '</p>' +
      (m.revisar ? '<p class="cc-cita">' + esc(m.revisar_motivo || '') + '</p>' : '') +
      (m.valor !== null && m.valor !== undefined ? '<div class="cc-valor"><span>Valor a conciliar</span><b>' + cop(m.valor) + '</b></div>' : '') +
      acta +
      '<div class="cc-donde">' +
      (m.modalidad === 'VIRTUAL' || enlace
        ? '<span>🎥 Virtual</span>' + (enlace ? '<a class="cc-btn cc-btn-primario cc-btn-ancho" href="' + esc(enlace) + '" target="_blank" rel="noopener noreferrer">Entrar a la reunión</a>' +
            '<button type="button" class="cc-btn cc-btn-ancho" data-accion="copiar">Copiar el enlace</button>' : '<span class="cc-tenue">Sin enlace anotado</span>')
        : m.lugar || m.modalidad === 'PRESENCIAL'
        ? '<span>📍 ' + esc(m.lugar || 'Presencial, sin lugar anotado') + '</span>'
        : '<span class="cc-tenue">Sin enlace ni lugar</span>') +
      '</div>' +
      '<dl class="cc-datos"><div><dt>Responsable (HUS)</dt><dd>' + esc(m.responsable || '—') + '</dd></div>' +
      '<div><dt>NIT</dt><dd>' + esc(m.nit || '—') + '</dd></div></dl>' +
      (m.notas ? '<p class="cc-cita">' + esc(m.notas) + '</p>' : '') +
      (m.origen === 'EXCEL' ? '<p class="cc-tenue cc-chico">Del cronograma de Excel (' + esc(m.origen_detalle || '') + '): «' + esc(m.texto_original || '') + '»</p>' : '') +
      '<p class="cc-tenue cc-chico">' + esc(conPunto('Anotada por ' + (m.creado_por || '—') + ' el ' + fechaHora(m.creado_en) +
        (m.actualizado_por ? '; último cambio de ' + m.actualizado_por + ' el ' + fechaHora(m.actualizado_en) : ''))) + '</p>' +
      (editor
        ? '<div class="cc-ficha-acciones">' +
          (m.revisar ? '<button type="button" class="cc-btn" data-accion="revisada">Ya la revisé</button>' : '') +
          (m.estado !== 'REALIZADA' ? '<button type="button" class="cc-btn" data-accion="realizada">Marcar realizada</button>' : '') +
          '<button type="button" class="cc-btn" data-accion="editar">Cambiar</button>' +
          (m.estado !== 'CANCELADA' ? '<button type="button" class="cc-btn" data-accion="cancelada">Cancelar la mesa</button>' : '') +
          '<button type="button" class="cc-btn cc-btn-peligro" data-accion="quitar">Quitar del calendario</button></div>'
        : '');
    caja.querySelectorAll('[data-accion]').forEach(function (b) {
      b.onclick = function () {
        accion(m, b.getAttribute('data-accion'), enlace);
      };
    });
  }

  function accion(m, k, enlace) {
    if (k === 'copiar') {
      try {
        navigator.clipboard.writeText(enlace).then(function () {
          aviso('Enlace copiado.');
        });
      } catch (e) {
        aviso('No se pudo copiar: ' + enlace, 'error');
      }
      return;
    }
    if (k === 'editar') return formulario(m);
    if (k === 'abrir-acta') return abrirActa(m);
    if (k === 'armar-acta') return armarActa(m);
    if (k === 'quitar') {
      if (!confirm('¿Quitar esta mesa del calendario? No se borra: queda guardada con su nombre y la fecha, y se puede recuperar.')) return;
      api('/agenda-conciliaciones/' + m.id, { method: 'DELETE' }).then(function () {
        est.elegida = null;
        aviso('Mesa quitada del calendario.');
        cargar();
        cargarSinActa();
      }, falla);
      return;
    }
    var cambios = k === 'revisada' ? { revisada: true } : k === 'realizada' ? { estado: 'REALIZADA' } : { estado: 'CANCELADA' };
    api('/agenda-conciliaciones/' + m.id, { method: 'PATCH', body: cambios }).then(function (nueva) {
      est.elegida = nueva || m;
      aviso(k === 'realizada' ? 'Mesa marcada como realizada.' : k === 'cancelada' ? 'Mesa cancelada.' : 'Listo.');
      cargar();
      cargarSinActa();
    }, falla);
  }
  function falla(e) {
    aviso(e.message, 'error');
  }

  // La mesa del calendario y su acta, en la misma pestaña: el acta se abre
  // en «Mesa de conciliación» (mesaCargar) y lo que falta se llena en
  // «Armar el acta», sin copiar a mano el NIT, la entidad ni la fecha.
  function abrirActa(m) {
    var tarjeta = document.getElementById('mesa-card');
    if (typeof mesaCargar === 'function') mesaCargar(m.mesa_id);
    if (tarjeta) tarjeta.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  function armarActa(m) {
    var campos = { 'armar-nit': m.nit || '', 'armar-razon': m.entidad || '', 'armar-fecha': m.fecha || '' };
    var primero = null;
    Object.keys(campos).forEach(function (id) {
      var el = document.getElementById(id);
      if (!el) return;
      primero = primero || el;
      if (!el.value && campos[id]) el.value = campos[id];
    });
    if (primero) {
      primero.scrollIntoView({ behavior: 'smooth', block: 'center' });
      aviso('Los datos de la mesa quedaron en «Armar el acta»: suba la hoja de trabajo y arme el acta. Después únala a la mesa con «Cambiar».');
    }
  }

  function pintarProximas() {
    var caja = raiz.querySelector('#cc-proximas');
    var hoy = hoyISO();
    var fin = isoDe(sumarDias(lunesDe(new Date()), 6));
    api('/agenda-conciliaciones?desde=' + hoy + '&hasta=' + fin)
      .then(function (d) {
        var vivas = d.mesas.filter(function (m) {
          return m.estado !== 'CANCELADA' && m.estado !== 'REALIZADA';
        });
        if (!vivas.length) {
          caja.innerHTML = '<p class="cc-tenue">No quedan mesas esta semana.</p>';
          return;
        }
        caja.innerHTML = vivas
          .slice(0, 5)
          .map(function (m) {
            var enlace = enlaceSeguro(m.enlace);
            return (
              '<div class="cc-renglon" data-mesa="' + m.id + '"><div><b>' + esc(m.entidad) + (m.tipo ? ' · ' + esc(m.tipo_nombre) : '') + '</b>' +
              '<span class="cc-tenue cc-mono">' + (m.fecha === hoy ? 'Hoy' : esc(fechaLarga(m.fecha))) + (m.hora_inicio ? ' · ' + esc(hora12(m.hora_inicio)) : '') +
              (m.responsable ? ' · ' + esc(m.responsable) : '') + '</span></div>' +
              (enlace ? '<a class="cc-ir" href="' + esc(enlace) + '" target="_blank" rel="noopener noreferrer" title="Entrar a la reunión" data-no-abrir="1">🎥</a>' : '<span class="cc-ir" aria-hidden="true">›</span>') +
              '</div>'
            );
          })
          .join('');
        caja.querySelectorAll('.cc-renglon[data-mesa]').forEach(function (el) {
          el.onclick = function (e) {
            if (e.target.getAttribute('data-no-abrir')) return;
            var m = vivas.filter(function (x) {
              return String(x.id) === el.getAttribute('data-mesa');
            })[0];
            elegir(m);
          };
        });
      })
      .catch(function () {
        caja.innerHTML = '<p class="cc-tenue">No se pudieron leer las próximas mesas.</p>';
      });
  }

  function cargarSinActa() {
    var caja = raiz.querySelector('#cc-sin-acta');
    var chip = raiz.querySelector('#cc-sin-acta-chip');
    var desde = isoDe(sumarDias(new Date(), -DIAS_SIN_ACTA));
    api('/agenda-conciliaciones?desde=' + desde + '&hasta=' + hoyISO())
      .then(function (d) {
        var sin = d.mesas.filter(sinActa).sort(function (a, b) {
          return a.fecha < b.fecha ? -1 : 1;
        });
        chip.className = sin.length ? 'cc-chip cc-chip-rojo' : 'cc-chip';
        chip.textContent = sin.length ? sin.length + (sin.length === 1 ? ' pendiente' : ' pendientes') : 'al día';
        if (!sin.length) {
          caja.innerHTML = '<p class="cc-tenue">Todas las mesas que ya se hicieron tienen su acta.</p>';
          return;
        }
        var editor = puedeEditar();
        caja.innerHTML =
          sin
            .slice(0, 5)
            .map(function (m) {
              var dias = Math.round((deISO(hoyISO()) - deISO(m.fecha)) / 86400000);
              return (
                '<div class="cc-renglon cc-renglon-rojo"><div><b>' + esc(m.entidad) + (m.tipo ? ' · ' + esc(m.tipo_nombre) : '') + '</b>' +
                '<span class="cc-mono">' + (dias === 0 ? 'Hoy' : 'Hace ' + dias + (dias === 1 ? ' día' : ' días')) + ' · ' +
                (m.estado === 'REALIZADA' ? 'realizada' : 'sin confirmar si se hizo') + '</span></div>' +
                '<button type="button" class="cc-btn cc-btn-chico" data-sin-acta="' + m.id + '">' + (editor ? 'Ver' : 'Ver') + '</button></div>'
              );
            })
            .join('') +
          (sin.length > 5 ? '<p class="cc-tenue cc-chico">Y ' + (sin.length - 5) + ' más de los últimos ' + DIAS_SIN_ACTA + ' días.</p>' : '');
        caja.querySelectorAll('[data-sin-acta]').forEach(function (b) {
          b.onclick = function () {
            var m = sin.filter(function (x) {
              return String(x.id) === b.getAttribute('data-sin-acta');
            })[0];
            elegir(m);
          };
        });
      })
      .catch(function () {
        caja.innerHTML = '<p class="cc-tenue">No se pudieron leer las mesas pasadas.</p>';
      });
  }

  // ── Anotar o cambiar una mesa (en el lado, como «+ Agendar mesa») ──
  function opciones(lista, actual, vacio) {
    return (
      (vacio ? '<option value="">' + vacio + '</option>' : '') +
      lista
        .map(function (o) {
          return '<option value="' + o[0] + '"' + (o[0] === actual ? ' selected' : '') + '>' + o[1] + '</option>';
        })
        .join('')
    );
  }

  function formulario(m, fecha) {
    if (!puedeEditar()) return;
    m = m || {};
    var nueva = !m.id;
    marcarPestana(nueva ? 'agendar' : 'ficha');
    var caja = raiz.querySelector('#cc-ficha');
    caja.innerHTML =
      '<form id="cc-form" class="cc-form" novalidate><h4 class="cc-ficha-titulo">' + (nueva ? 'Agendar una mesa' : 'Cambiar la mesa') + '</h4>' +
      '<div class="cc-form-fila"><label>Fecha<input id="cf-fecha" type="date" required value="' + esc(m.fecha || fecha || hoyISO()) + '"/></label>' +
      '<label>Desde<input id="cf-hi" type="time" value="' + esc(m.hora_inicio || '') + '"/></label>' +
      '<label>Hasta<input id="cf-hf" type="time" value="' + esc(m.hora_fin || '') + '"/></label></div>' +
      '<label>Entidad<input id="cf-entidad" list="cf-entidades" required autocomplete="off" value="' + esc(m.entidad || '') + '"/><datalist id="cf-entidades"></datalist></label>' +
      '<div class="cc-form-fila"><label>NIT<input id="cf-nit" value="' + esc(m.nit || '') + '"/></label>' +
      '<label>Tipo<select id="cf-tipo">' + opciones(TIPOS, m.tipo || '', 'Sin tipo') + '</select></label></div>' +
      '<label>Responsable del HUS<input id="cf-resp" value="' + esc(m.responsable || '') + '"/></label>' +
      '<div class="cc-form-fila"><label>Modalidad<select id="cf-modalidad">' + opciones([['VIRTUAL', 'Virtual'], ['PRESENCIAL', 'Presencial']], m.modalidad || 'VIRTUAL', 'Sin decir') + '</select></label>' +
      '<label>Valor a conciliar<input id="cf-valor" type="number" min="0" step="1" value="' + esc(m.valor !== null && m.valor !== undefined ? m.valor : '') + '"/></label></div>' +
      (nueva ? '' : '<label>Estado<select id="cf-estado">' + opciones(ESTADOS, m.estado || 'PROGRAMADA') + '</select></label>') +
      '<label>Enlace de la reunión<input id="cf-enlace" type="url" placeholder="https://…" value="' + esc(m.enlace || '') + '"/><small>Teams, Meet, Zoom… Tiene que empezar con https://</small></label>' +
      '<label>Lugar (si es presencial)<input id="cf-lugar" value="' + esc(m.lugar || '') + '"/></label>' +
      '<label>Acta de la mesa<select id="cf-acta"><option value="">Todavía no tiene acta</option></select><small>Las actas se arman abajo, en «Armar el acta».</small></label>' +
      '<label>Notas<textarea id="cf-notas" rows="3">' + esc(m.notas || '') + '</textarea></label>' +
      '<div id="cf-error" class="cc-error" role="alert" hidden></div>' +
      '<div class="cc-ficha-acciones"><button type="submit" class="cc-btn cc-btn-primario">' + (nueva ? 'Agendar la mesa' : 'Guardar los cambios') + '</button>' +
      '<button type="button" class="cc-btn" id="cf-volver">Volver</button></div></form>';
    var f = caja.querySelector('#cc-form');
    caja.querySelector('#cf-volver').onclick = pintarFicha;
    cargarEntidades().then(function (lista) {
      var dl = caja.querySelector('#cf-entidades');
      if (!dl) return;
      dl.innerHTML = lista
        .map(function (e) {
          return '<option value="' + esc(e.nombre) + '">' + (e.nit ? 'NIT ' + esc(e.nit) : '') + '</option>';
        })
        .join('');
      caja.querySelector('#cf-entidad').addEventListener('change', function () {
        var nombre = this.value.trim().toUpperCase();
        var e = lista.filter(function (x) {
          return x.nombre === nombre;
        })[0];
        var nit = caja.querySelector('#cf-nit');
        if (e && e.nit && !nit.value) nit.value = e.nit;
      });
    });
    var actaSel = caja.querySelector('#cf-acta');
    api('/conciliaciones/mesa?limite=100')
      .then(function (actas) {
        (actas.mesas || actas || []).forEach(function (a) {
          var o = document.createElement('option');
          o.value = a.id;
          o.textContent = 'Acta ' + (a.numero_acta || a.id) + ' · ' + (a.razon_social || '') + ' · ' + (a.estado || '');
          if (m.mesa_id === a.id) o.selected = true;
          actaSel.appendChild(o);
        });
      })
      .catch(function () {
        /* sin actas a la vista: el campo queda en «Todavía no tiene acta» */
      });
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var err = caja.querySelector('#cf-error');
      err.hidden = true;
      var valor = caja.querySelector('#cf-valor').value;
      var datos = {
        fecha: caja.querySelector('#cf-fecha').value,
        hora_inicio: caja.querySelector('#cf-hi').value,
        hora_fin: caja.querySelector('#cf-hf').value,
        entidad: caja.querySelector('#cf-entidad').value,
        nit: caja.querySelector('#cf-nit').value,
        tipo: caja.querySelector('#cf-tipo').value || null,
        responsable: caja.querySelector('#cf-resp').value,
        modalidad: caja.querySelector('#cf-modalidad').value,
        valor: valor === '' ? null : Number(valor),
        enlace: caja.querySelector('#cf-enlace').value,
        lugar: caja.querySelector('#cf-lugar').value,
        notas: caja.querySelector('#cf-notas').value,
        mesa_id: actaSel.value ? Number(actaSel.value) : null,
      };
      if (!nueva) datos.estado = caja.querySelector('#cf-estado').value;
      if (!datos.fecha || !datos.entidad.trim()) {
        err.textContent = 'Faltan la fecha y la entidad.';
        err.hidden = false;
        return;
      }
      if (datos.enlace && !enlaceSeguro(datos.enlace)) {
        err.textContent = 'El enlace de la reunión tiene que empezar con https:// (o http://).';
        err.hidden = false;
        return;
      }
      var boton = f.querySelector('button[type=submit]');
      boton.disabled = true;
      var pedido = nueva
        ? api('/agenda-conciliaciones', { method: 'POST', body: datos })
        : api('/agenda-conciliaciones/' + m.id, { method: 'PATCH', body: datos });
      pedido
        .then(function (guardada) {
          aviso(nueva ? 'Mesa agendada.' : 'Cambios guardados.');
          est.elegida = guardada || null;
          if (guardada && guardada.fecha && est.vista !== 'semana') est.mes = guardada.fecha.slice(0, 7) + '-01';
          est.pestana = 'ficha';
          cargar();
          cargarSinActa();
        })
        .catch(function (ex) {
          err.textContent = ex.message;
          err.hidden = false;
          boton.disabled = false;
        });
    });
    caja.querySelector('#cf-entidad').focus();
  }

  function cargarEntidades() {
    if (entidades) return Promise.resolve(entidades);
    return api('/agenda-conciliaciones/entidades')
      .then(function (l) {
        entidades = l || [];
        return entidades;
      })
      .catch(function () {
        return [];
      });
  }

  // ── Notas del mes ──────────────────────────────────────────────────
  function cargarNotas(anio, mes) {
    var caja = raiz.querySelector('#cc-notas');
    api('/agenda-conciliaciones/notas/' + anio + '/' + mes)
      .then(function (n) {
        if (!puedeEditar()) {
          caja.innerHTML = n.texto ? '<p class="cc-cita">' + esc(n.texto) + '</p>' : '<p class="cc-tenue">Sin notas este mes.</p>';
          return;
        }
        caja.innerHTML =
          '<textarea class="cc-control cc-nota" id="cc-nota-texto" aria-label="Notas del mes" rows="4">' + esc(n.texto) + '</textarea>' +
          '<div class="cc-ficha-acciones"><span class="cc-tenue cc-chico">' + (n.actualizado_por ? 'Última: ' + esc(n.actualizado_por) : '') + '</span>' +
          '<button type="button" class="cc-btn" id="cc-nota-guardar">Guardar la nota</button></div>';
        caja.querySelector('#cc-nota-guardar').onclick = function () {
          api('/agenda-conciliaciones/notas/' + anio + '/' + mes, { method: 'PUT', body: { texto: caja.querySelector('#cc-nota-texto').value } }).then(function () {
            aviso('Nota del mes guardada.');
          }, falla);
        };
      })
      .catch(function (e) {
        caja.innerHTML = '<p class="cc-tenue">' + esc(e.message) + '</p>';
      });
  }

  // ── Una ventana (para el cronograma de Excel y los días llenos) ────
  function ventana(titulo, html) {
    var d = document.createElement('dialog');
    d.className = 'cc-ventana';
    d.innerHTML =
      '<div class="cc-ventana-cab"><h3>' + esc(titulo) + '</h3><button type="button" class="cc-btn-icono" aria-label="Cerrar">×</button></div>' +
      '<div class="cc-ventana-cuerpo">' + html + '</div>';
    document.body.appendChild(d);
    function cerrar() {
      try {
        d.close();
      } catch (e) {}
      d.remove();
    }
    d.querySelector('.cc-ventana-cab button').onclick = cerrar;
    d.addEventListener('cancel', function (e) {
      e.preventDefault();
      cerrar();
    });
    d.addEventListener('click', function (e) {
      if (e.target === d) cerrar();
    });
    d.showModal();
    return { cuerpo: d.querySelector('.cc-ventana-cuerpo'), cerrar: cerrar };
  }

  // ── Cargar el cronograma de Excel ──────────────────────────────────
  function cargarExcel() {
    var v = ventana(
      'Cargar el cronograma de Excel',
      '<p>Escoja el cronograma (una hoja por mes, un renglón «ENTIDAD - tipo - responsable» por mesa). Primero se muestra lo que se cargaría; nada se guarda ' +
        'hasta que lo confirme. No se repiten las mesas que ya están en el calendario (el mismo día, la misma entidad y el mismo tipo), ' +
        'aunque el archivo sea el que bajó «Bajar en Excel».</p>' +
        '<label class="cc-form">Archivo (.xlsx)<input id="cx-archivo" type="file" accept=".xlsx,.xlsm"/></label>' +
        '<div class="cc-ficha-acciones"><button type="button" class="cc-btn cc-btn-primario" id="cx-ver">Ver qué se cargaría</button></div><div id="cx-previa"></div>'
    );
    var c = v.cuerpo;
    c.querySelector('#cx-ver').onclick = function () {
      var archivo = c.querySelector('#cx-archivo').files[0];
      var caja = c.querySelector('#cx-previa');
      if (!archivo) {
        aviso('Escoja primero el archivo.', 'error');
        return;
      }
      caja.innerHTML = '<p class="cc-cargando">Leyendo el cronograma…</p>';
      var fd = new FormData();
      fd.append('archivo', archivo);
      api('/agenda-conciliaciones/importar/vista-previa', { method: 'POST', body: fd })
        .then(function (p) {
          pintarPrevia(caja, p, archivo, v);
        })
        .catch(function (e) {
          caja.innerHTML = '<div class="cc-error" role="alert">' + esc(e.message) + '</div>';
        });
    };
  }

  function pintarPrevia(caja, p, archivo, v) {
    function tabla(cab, filas) {
      return '<div class="cc-tabla-caja"><table class="cc-tabla"><thead><tr>' + cab.map(function (t) { return '<th>' + t + '</th>'; }).join('') + '</tr></thead><tbody>' + filas + '</tbody></table></div>';
    }
    var tipos = Object.keys(p.por_tipo)
      .map(function (t) {
        return '<tr><td>' + esc(t) + '</td><td class="cc-num-col">' + num(p.por_tipo[t]) + '</td></tr>';
      })
      .join('');
    var meses = Object.keys(p.por_mes)
      .map(function (k) {
        return '<tr><td>' + MESES[+k.slice(5, 7) - 1] + ' ' + k.slice(0, 4) + '</td><td class="cc-num-col">' + num(p.por_mes[k]) + '</td></tr>';
      })
      .join('');
    var filas = p.mesas
      .slice(0, 400)
      .map(function (m) {
        return (
          '<tr><td>' + fechaDia(m.fecha) + '</td><td>' + esc(m.entidad) + '</td><td>' + esc(m.tipo_nombre) + '</td><td>' + esc(m.responsable || '—') +
          '</td><td class="cc-mono">' + esc(m.origen_detalle) + '</td><td>' +
          (m.ya_en_calendario ? '<span class="cc-tag cc-tag-gris">Ya está</span>' : m.revisar ? '<span class="cc-tag cc-tag-ambar">Para revisar</span>' : '<span class="cc-tag cc-tag-verde">Nueva</span>') +
          (m.revisar_motivo ? '<div class="cc-tenue">' + esc(m.revisar_motivo) + '</div>' : '') + '</td></tr>'
        );
      })
      .join('');
    caja.innerHTML =
      '<div class="cc-cifras cc-cifras-previa">' +
      '<div class="cc-cifra"><span>Mesas leídas</span><b>' + num(p.total) + '</b></div>' +
      '<div class="cc-cifra cc-cifra-verde"><span>Nuevas</span><b>' + num(p.nuevas) + '</b></div>' +
      '<div class="cc-cifra"><span>Ya estaban</span><b>' + num(p.ya_en_calendario) + '</b></div>' +
      '<div class="cc-cifra' + (p.para_revisar ? ' cc-cifra-ambar' : '') + '"><span>Para revisar</span><b>' + num(p.para_revisar) + '</b></div></div>' +
      (p.avisos.length ? '<div class="cc-error">' + p.avisos.map(esc).join('<br>') + '</div>' : '') +
      '<div class="cc-dos">' + tabla(['Tipo', 'Mesas'], tipos) + tabla(['Mes', 'Mesas'], meses) + '</div>' +
      '<h4 class="cc-caja-t">Renglón por renglón</h4>' + tabla(['Fecha', 'Entidad', 'Tipo', 'Responsable', 'Celda', 'Queda'], filas) +
      (p.mesas.length > 400 ? '<p class="cc-tenue">Se muestran 400 de ' + num(p.mesas.length) + '.</p>' : '') +
      '<div class="cc-ficha-acciones"><button type="button" class="cc-btn cc-btn-primario" id="cx-confirmar"' + (p.nuevas ? '' : ' disabled') + '>Cargar las ' + num(p.nuevas) + ' mesas nuevas</button></div>';
    var confirmar = caja.querySelector('#cx-confirmar');
    confirmar.onclick = function () {
      confirmar.disabled = true;
      var fd = new FormData();
      fd.append('archivo', archivo);
      api('/agenda-conciliaciones/importar/confirmar', { method: 'POST', body: fd })
        .then(function (r) {
          v.cerrar();
          aviso('Listo: ' + r.cargadas + ' mesas cargadas (' + r.para_revisar + ' para revisar)' + (r.notas_cargadas ? ' y ' + r.notas_cargadas + ' notas de mes' : '') + '.');
          cargar();
          cargarSinActa();
        })
        .catch(function (e) {
          confirmar.disabled = false;
          aviso(e.message, 'error');
        });
    };
  }

  window.CalendarioConciliacion = { mostrar: mostrar };
  // Si la página abrió ya en «Conciliación» (/#conciliacion), la pestaña se
  // mostró antes de que este archivo cargara: se pinta ahora.
  var panel = document.getElementById('p-conciliacion');
  if (panel && panel.offsetParent !== null && localStorage.getItem('hus_token')) mostrar();
})();
