// Prueba rápida: abre la página, junta errores de consola y toma una captura por pliego.
// Uso: NODE_PATH=$(npm root -g) node pruebas/humo.js [pc|movil] [url]
const { chromium, devices } = require('playwright');
const modo = process.argv[2] || 'pc';
const url = process.argv[3] || 'http://127.0.0.1:8765/_prueba_index.html';
const OUT = __dirname + '/../capturas/';
(async () => {
  const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium-1194/chrome-linux/chrome', args: ['--autoplay-policy=no-user-gesture-required'] });
  const ctx = modo === 'pc'
    ? await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
    : await browser.newContext({ ...devices['iPhone 13'], viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const page = await ctx.newPage();
  const errores = [];
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errores.push(m.type() + ': ' + m.text()); });
  page.on('pageerror', e => errores.push('pageerror: ' + e.message));
  page.on('requestfailed', r => errores.push('requestfailed: ' + r.url()));
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__viva && window.__viva.S.listo, null, { timeout: 15000 });
  const total = await page.evaluate(() => (window.__viva.S.modo === 'doble' ? 8 : 14));
  for (let i = 0; i < total; i++) {
    await page.waitForTimeout(i === 0 ? 2500 : 300);
    await page.evaluate(() => window.__viva.terminar());
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${OUT}${modo}_pliego_${String(i + 1).padStart(2, '0')}.png` });
    await page.keyboard.press('ArrowRight');
    await page.waitForTimeout(400);
  }
  console.log('errores:', errores.length ? errores : 'ninguno');
  await browser.close();
})();
