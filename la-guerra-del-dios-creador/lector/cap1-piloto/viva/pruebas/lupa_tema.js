// Lupa en el celular y el tema oscuro en PC (capturas para revisar a ojo).
const { chromium } = require('playwright');
const OUT = __dirname + '/../capturas/';
(async () => {
  const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium-1194/chrome-linux/chrome' });
  const errores = [];
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const page = await ctx.newPage();
  page.on('pageerror', e => errores.push(e.message)); page.on('console', m => { if (m.type() === 'error') errores.push(m.text()); });
  await page.goto('http://127.0.0.1:8765/_prueba_index.html#p5');
  await page.waitForFunction(() => window.__viva && window.__viva.S.listo);
  await page.waitForTimeout(3500);
  await page.click('#b-lupa'); await page.waitForTimeout(400);
  await page.screenshot({ path: OUT + 'movil_lupa.png' });
  // arrastrar con un dedo para moverse dentro de la página ampliada
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: 200, y: 500 }] });
  for (let i = 1; i <= 8; i++) { await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: 200 + i * 15, y: 500 - i * 20 }] }); await page.waitForTimeout(16); }
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await page.waitForTimeout(300);
  const z = await page.evaluate(() => ({ ...window.__viva.S.zoom, pagina: +document.querySelector('.pagina.activa').dataset.n }));
  await page.screenshot({ path: OUT + 'movil_lupa_movida.png' });
  await ctx.close();
  const ctx2 = await browser.newContext({ viewport: { width: 1440, height: 900 }, colorScheme: 'dark' });
  const p2 = await ctx2.newPage();
  p2.on('pageerror', e => errores.push(e.message)); p2.on('console', m => { if (m.type() === 'error') errores.push(m.text()); });
  await p2.goto('http://127.0.0.1:8765/_prueba_index.html#p13');
  await p2.waitForFunction(() => window.__viva && window.__viva.S.listo);
  await p2.waitForTimeout(5000);
  await p2.screenshot({ path: OUT + 'pc_oscuro_pag12-13.png' });
  console.log(JSON.stringify({ lupaTrasArrastrar: z, errores }));
  await browser.close();
})();
