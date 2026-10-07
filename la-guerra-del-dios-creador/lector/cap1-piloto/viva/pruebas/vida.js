// Comprueba que la vida de cada escena se mueve: dos capturas de la viñeta con 400 ms de diferencia.
const { chromium } = require('playwright');
const OUT = __dirname + '/vida/';
require('fs').mkdirSync(OUT, { recursive: true });
(async () => {
  const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium-1194/chrome-linux/chrome' });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  const errores = []; page.on('pageerror', e => errores.push(e.message));
  await page.goto('http://127.0.0.1:8765/_prueba_index.html');
  await page.waitForFunction(() => window.__viva && window.__viva.S.listo);
  for (const [n, vid] of [[1, 'p1.1'], [3, 'p3.1'], [3, 'p3.2'], [10, 'p10.2'], [10, 'p10.3'], [13, 'p13.1'], [14, 'p14.1']]) {
    await page.evaluate(n => window.__viva.irA(n), n);
    await page.waitForTimeout(4500);
    const el = await page.$(`.vineta[data-id="${vid}"]`);
    await el.screenshot({ path: `${OUT}${vid}_a.png` });
    await page.waitForTimeout(400);
    await el.screenshot({ path: `${OUT}${vid}_b.png` });
  }
  console.log('errores:', errores.length ? errores : 'ninguno');
  await browser.close();
})();
