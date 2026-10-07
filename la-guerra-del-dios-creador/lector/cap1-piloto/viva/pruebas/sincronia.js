// Sincronía: con el sonido activado por un clic real, recorre el capítulo en PC (1440x900) y, para cada
// onomatopeya con sonido, mide:
//   - cuándo se pidió el sonido y cuándo se mostró la imagen (registro del lector);
//   - cuándo arrancó de verdad el sonido en el motor (un analizador en la salida, leído cada cuadro);
//   - cuándo arrancó la animación de entrada de la onomatopeya (Web Animations, startTime).
// También toma capturas en el instante del golpe. Uso: NODE_PATH=$(npm root -g) node pruebas/sincronia.js
const { chromium } = require('playwright');
const fs = require('fs');
const OUT = __dirname + '/../capturas/';
(async () => {
  const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium-1194/chrome-linux/chrome', args: ['--autoplay-policy=user-gesture-required'] });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const errores = [];
  page.on('console', m => { if (m.type() === 'error') errores.push(m.text()); });
  page.on('pageerror', e => errores.push('pageerror: ' + e.message));
  await page.goto('http://127.0.0.1:8765/_prueba_index.html');
  await page.waitForFunction(() => window.__viva && window.__viva.S.listo);
  const antes = await page.evaluate(() => window.__viva.audio.estado);
  await page.click('#b-sonido');                       // gesto real del lector
  await page.waitForFunction(() => window.__viva.audio.estado === 'running', null, { timeout: 5000 });
  // las grabaciones escogidas por el autor se decodifican al activar el sonido: esperar a que estén
  await page.waitForFunction(() => window.__viva.audio.viento === 'grabacion', null, { timeout: 10000 });
  // analizador en la salida del motor; el viento (del motor o grabado) se baja a 0 para ver limpio el
  // arranque de cada golpe
  await page.evaluate(() => {
    const V = window.__viva._grab().viento;
    if (V) { V.v = 0; V.g.gain.cancelScheduledValues(0); V.g.gain.value = 0; }
    window.__traza = [];
    const S = window.__viva;
    const snd = S._snd && S._snd();
    const c = snd.motor.c, an = c.createAnalyser();
    an.fftSize = 512;
    snd.motor.master.connect(an);
    snd.volumen('amb', 0);
    const buf = new Float32Array(an.fftSize);
    (function mirar() {
      an.getFloatTimeDomainData(buf);
      let e = 0; for (const x of buf) e += x * x;
      const ts = c.getOutputTimestamp ? c.getOutputTimestamp() : null;
      window.__traza.push([performance.now(), c.currentTime, Math.sqrt(e / buf.length), ts ? ts.performanceTime : null, ts ? ts.contextTime : null]);
      requestAnimationFrame(mirar);
    })();
  });
  const capturas = { 'p3.1_sfx_fwooom': 'golpe_fwooom', 'p7.1_sfx_graaaah': 'golpe_graaaah', 'p13.2_sfx_kachik': 'golpe_kachik', 'p14.1_sfx_zsh3': 'golpe_zsh' };
  const resultados = [];
  for (let i = 0; i < 7; i++) {
    const t0 = await page.evaluate(() => performance.now());
    await page.keyboard.press('ArrowRight');
    // mientras corre la secuencia, captura en el instante del golpe (~120 ms después de que se ve)
    const fin = Date.now() + 7000;
    const vistos = new Set();
    while (Date.now() < fin) {
      const ev = await page.evaluate(t0 => window.__viva.LOG.filter(e => e.ev === 'visual' && e.t > t0).map(e => e.k), t0);
      for (const k of ev) if (capturas[k] && !vistos.has(k)) { vistos.add(k); await page.waitForTimeout(90); await page.screenshot({ path: OUT + 'pc_' + capturas[k] + '.png' }); }
      const pend = await page.evaluate(() => window.__viva.Q().length);
      if (!pend && Date.now() > fin - 5000) break;
      await page.waitForTimeout(40);
    }
    await page.waitForTimeout(1200);
  }
  const datos = await page.evaluate(() => {
    const L = window.__viva.LOG, T = window.__traza;
    const out = [];
    const sonidos = L.filter(e => e.ev === 'sonido');
    for (const s of sonidos) {
      const v = L.find(e => e.ev === 'visual' && e.k === s.k && e.t >= s.t);
      // arranque real del sonido en el motor: primer cuadro, desde el pedido, con energía > 4x el fondo
      const ventana = T.filter(x => x[0] >= s.t - 20 && x[0] <= s.t + 400);
      const fondo = Math.max(1e-4, ...T.filter(x => x[0] < s.t && x[0] > s.t - 200).map(x => x[2]));
      const on = ventana.find(x => x[0] > s.t && x[2] > fondo * 4 && x[2] > 0.003);
      // convertir el tiempo del contexto del arranque a reloj de la página con la marca de salida
      let audible = null;
      const marca = T.find(x => x[0] >= s.t && x[3] != null && x[3] > 0);
      if (marca) audible = marca[3] + (s.ctx + 0.03 - marca[4]) * 1000;
      const el = document.querySelector(`.sfx[data-k="${s.k}"] .sfx-in`);
      const an = el ? el.getAnimations()[0] : null;
      out.push({ k: s.k, pedido: s.t, visual: v ? v.t : null, lat: s.lat, motorOnset: on ? on[0] : null, audibleCalc: audible, animStart: an && an.startTime != null ? an.startTime : null });
    }
    return { out, golpes: window.__viva.audio.golpes };
  });
  const filas = datos.out.map(d => ({
    onomatopeya: d.k,
    'imagen - pedido (ms)': d.visual != null ? +(d.visual - d.pedido).toFixed(1) : null,
    'sonido programado - imagen (ms)': d.visual != null ? +((d.pedido + 30 + d.lat * 1000) - d.visual).toFixed(1) : null,
    'arranque en el motor - imagen (ms)': d.motorOnset != null && d.visual != null ? +(d.motorOnset - d.visual).toFixed(1) : null,
    'salida por parlante - imagen (ms)': d.audibleCalc != null && d.visual != null ? +(d.audibleCalc - d.visual).toFixed(1) : null,
    'latencia del aparato (ms)': +(d.lat * 1000).toFixed(1),
    'animación - imagen (ms)': d.animStart != null && d.visual != null ? +(d.animStart - d.visual).toFixed(1) : null,
  }));
  console.table(filas);
  console.log('estado del audio antes del clic:', antes);
  console.log('golpes que sonaron:', datos.golpes.join(', '));
  console.log('errores de consola:', errores.length ? errores : 'ninguno');
  fs.writeFileSync(__dirname + '/sincronia.json', JSON.stringify({ filas, golpes: datos.golpes, errores, antes }, null, 1));
  await browser.close();
})();
