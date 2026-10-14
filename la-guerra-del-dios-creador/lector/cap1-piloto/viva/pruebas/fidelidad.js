// Captura cada página viva al tamaño exacto de la impresa (1654 px de ancho), quieta y con todo el
// texto a la vista, para compararla con paginas/pagina_NN.webp (pruebas/comparar.py).
const { chromium } = require('playwright');
const OUT = __dirname + '/fidelidad/';
require('fs').mkdirSync(OUT, { recursive: true });
(async () => {
  const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium-1194/chrome-linux/chrome' });
  // celular: una página a lo ancho (358 px CSS); el factor de escala lleva la página a 1654 px reales
  const pw = 358, dsf = 1654 / pw;
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: dsf });
  await ctx.addInitScript(() => { try { localStorage.setItem('viva-mov', '0'); } catch (e) {} });
  const page = await ctx.newPage();
  const errores = [];
  page.on('pageerror', e => errores.push(e.message));
  await page.goto('http://127.0.0.1:8765/_prueba_index.html');
  await page.waitForFunction(() => window.__viva && window.__viva.S.listo);
  const cajas = {};
  for (let n = 1; n <= 14; n++) {
    await page.evaluate(n => window.__viva.irA(n), n);
    await page.waitForFunction(n => { const p = window.__viva.pagina(n); return p && p.el.isConnected; }, n);
    await page.evaluate(n => window.__viva.pagina(n).cargada, n);
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(250);
    await page.evaluate(() => window.__viva.terminar());
    await page.waitForTimeout(150);
    const el = await page.$(`.pagina[data-n="${n}"]`);
    const bb = await el.boundingBox();
    // captura de la pantalla entera y recorte exacto en Python (el recorte de Playwright redondea el borde)
    await page.screenshot({ path: `${OUT}pantalla_${String(n).padStart(2, '0')}.png` });
    cajas[n] = { x: bb.x * dsf, y: bb.y * dsf, w: bb.width * dsf, h: bb.height * dsf };
    process.stdout.write(`p${n} ${bb.width.toFixed(1)}x${bb.height.toFixed(1)} `);
  }
  require('fs').writeFileSync(OUT + 'cajas.json', JSON.stringify(cajas));
  console.log('\nerrores:', errores.length ? errores : 'ninguno');
  await browser.close();
})();
