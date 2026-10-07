// Celular simulado (390x844, pantalla táctil): pasa las 14 páginas tocando y deslizando, mide cuadros
// por segundo en las páginas con más vida (sin freno y con el procesador frenado 4x, como un teléfono
// de gama media), y prueba el modo de movimiento reducido. Uso: NODE_PATH=$(npm root -g) node pruebas/movil.js
const { chromium } = require('playwright');
const fs = require('fs');
const OUT = __dirname + '/../capturas/';
const URL = process.argv[2] || 'http://127.0.0.1:8765/_prueba_index.html';
const ESC = process.argv[3] || 'movil';
(async () => {
  const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium-1194/chrome-linux/chrome' });
  const res = { errores: [], fps: {}, reducido: {} };
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true,
    userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Mobile Safari/537.36' });
  const page = await ctx.newPage();
  page.on('console', m => { if (m.type() === 'error') res.errores.push(m.text()); });
  page.on('pageerror', e => res.errores.push('pageerror: ' + e.message));
  await page.goto(URL);
  await page.waitForFunction(() => window.__viva && window.__viva.S.listo, null, { timeout: 20000 });
  const cdp = await ctx.newCDPSession(page);
  const actual = () => page.evaluate(() => +document.querySelector('.pagina.activa').dataset.n);
  async function deslizar(x0, x1, y) {
    const pts = 8;
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x0, y }] });
    for (let i = 1; i <= pts; i++) { await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x0 + ((x1 - x0) * i) / pts, y }] }); await page.waitForTimeout(16); }
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  }
  async function medirFps(ms) {
    return page.evaluate(ms => new Promise(r => {
      let n = 0, peor = 0, prev = performance.now(); const t0 = prev, fx0 = window.__viva.S.fx;
      (function f(t) { n++; peor = Math.max(peor, t - prev); prev = t; if (t - t0 < ms) requestAnimationFrame(f); else r({ fps: +(n / ((t - t0) / 1000)).toFixed(1), peorCuadroMs: +peor.toFixed(1), dibujosVidaPorSeg: +((window.__viva.S.fx - fx0) / ((t - t0) / 1000)).toFixed(1), nivel: window.__viva.nivel }); })(prev);
    }), ms);
  }
  // 1) recorrer: tocar a la derecha (pág. 1 a 8), deslizar (8 a 14), deslizar atrás una vez y volver
  const recorrido = [await actual()];
  for (let i = 0; i < 7; i++) { await page.touchscreen.tap(320, 420); await page.waitForTimeout(700); recorrido.push(await actual()); }
  for (let i = 0; i < 6; i++) { await deslizar(330, 80, 420); await page.waitForTimeout(700); recorrido.push(await actual()); }
  await deslizar(80, 330, 420); await page.waitForTimeout(600); recorrido.push(await actual());
  await page.touchscreen.tap(320, 420); await page.waitForTimeout(600); recorrido.push(await actual());
  res.recorrido = recorrido;
  // 2) capturas y cuadros por segundo en las páginas con más vida
  for (const n of [1, 3, 7, 10, 13, 14]) {
    await page.evaluate(n => window.__viva.irA(n), n);
    await page.waitForTimeout(n === 14 ? 4500 : 3500);
    await page.screenshot({ path: `${OUT}${ESC}_pag${String(n).padStart(2, '0')}.png` });
    if ([3, 10, 13, 14].includes(n)) res.fps['p' + n] = await medirFps(3000);
  }
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  for (const n of [10, 13, 14]) { await page.evaluate(n => window.__viva.irA(n), n); await page.waitForTimeout(3000); res.fps['p' + n + '_cpu4x'] = await medirFps(4000); }
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 1 });
  // 3) lupa: ampliar, mover y volver
  await page.click('#b-lupa'); await page.waitForTimeout(300);
  res.lupa = await page.evaluate(() => ({ z: window.__viva.S.zoom.z, transform: document.getElementById('libro').style.transform }));
  await page.screenshot({ path: `${OUT}${ESC}_lupa.png` });
  await page.click('#b-lupa'); await page.waitForTimeout(200);
  res.lupaFuera = await page.evaluate(() => window.__viva.S.zoom.z);
  // ancho: sin desborde horizontal
  res.desborde = await page.evaluate(() => ({ scrollW: document.documentElement.scrollWidth, innerW: innerWidth }));
  await ctx.close();

  // 4) movimiento reducido (prefers-reduced-motion)
  const ctx2 = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, reducedMotion: 'reduce' });
  const p2 = await ctx2.newPage();
  p2.on('pageerror', e => res.errores.push('reducido pageerror: ' + e.message));
  await p2.goto(URL + '#p7');
  await p2.waitForFunction(() => window.__viva && window.__viva.S.listo);
  await p2.waitForTimeout(250);
  res.reducido = await p2.evaluate(() => {
    const pg = document.querySelector('.pagina.activa');
    const its = pg.querySelectorAll('.it'), vis = pg.querySelectorAll('.it.ver');
    const lz = getComputedStyle(pg.querySelector('.lienzo'));
    const anims = pg.getAnimations ? pg.getAnimations({ subtree: true }).filter(a => a.playState === 'running').length : -1;
    return { quieto: document.documentElement.classList.contains('quieto'), pagina: +pg.dataset.n, textosVisibles: `${vis.length}/${its.length}`, escalaImagen: lz.scale, desplazamiento: lz.translate, animacionesCorriendo: anims, botonMovimiento: document.getElementById('b-mov').getAttribute('aria-pressed') };
  });
  await p2.screenshot({ path: `${OUT}${ESC}_reducido_pag07.png` });
  await ctx2.close();
  console.log(JSON.stringify(res, null, 1));
  fs.writeFileSync(__dirname + `/${ESC}.json`, JSON.stringify(res, null, 1));
  await browser.close();
})();
