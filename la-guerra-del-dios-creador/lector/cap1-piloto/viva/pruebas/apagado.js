// p10.3: los círculos se apagan uno a uno. Captura la viñeta a los 1, 8, 15 y 26 s de entrar la página
// y cuenta cuántos círculos quedan encendidos (brillo medio dentro de cada uno) en cada captura.
// Uso (con el servidor de pruebas en 8765): NODE_PATH=$(npm root -g) node pruebas/apagado.js
const { chromium } = require('playwright');
const OUT = __dirname + '/../capturas/';
(async () => {
  const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium-1194/chrome-linux/chrome' });
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  const err = [];
  page.on('console', m => { if (m.type() === 'error') err.push(m.text()); });
  page.on('pageerror', e => err.push(e.message));
  await page.goto('http://127.0.0.1:8765/_prueba_index.html#p8');
  await page.waitForFunction(() => window.__viva && window.__viva.S.listo);
  const t0 = Date.now();
  await page.keyboard.press('ArrowRight');           // de 8-9 a 10-11, hacia adelante
  const res = [];
  for (const s of [1, 8, 15, 26]) {
    await page.waitForTimeout(Math.max(0, s * 1000 - (Date.now() - t0)));
    const el = await page.$('.vineta[data-id="p10.3"]');
    await el.screenshot({ path: OUT + `pc_p10-3_${s}s.png` });
    // un círculo está apagado cuando su sombra ya lo cubre (alfa medio en el centro > 50 %)
    const encendidos = await page.evaluate(() => {
      const pg = window.__viva.pagina(10), f = pg.fx.find(x => x.tipo === 'apagado');
      const c = f.cs, g = c.getContext('2d'), W = c.width, H = c.height;
      return f.ef.circulos.filter(([cx, cy, r]) => {
        const R = Math.max(2, Math.round(r * W * 0.5)), d = g.getImageData(Math.round(cx * W) - R, Math.round(cy * H) - R, 2 * R, 2 * R).data;
        let a = 0; for (let i = 3; i < d.length; i += 4) a += d[i];
        return a / (d.length / 4) < 128;
      }).length;
    });
    res.push({ segundos: s, circulos_encendidos: encendidos });
  }
  // volver atrás y adelante: al volver atrás debe quedar apagada
  await page.keyboard.press('ArrowRight'); await page.waitForTimeout(800);
  await page.keyboard.press('ArrowLeft'); await page.waitForTimeout(1200);
  const atras = await page.evaluate(() => { const pg = window.__viva.pagina(10); return pg.atras; });
  console.log(JSON.stringify({ res, al_volver_atras_queda_apagada: atras, errores: err }, null, 1));
  await browser.close();
})();
