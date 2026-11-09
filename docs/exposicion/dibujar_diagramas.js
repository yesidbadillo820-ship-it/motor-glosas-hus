// Dibuja los diagramas de la exposición (diagramas.html) como PNG en img/.
// Se usa solo si cambia un dibujo. Necesita Node y Playwright con Chromium:
//   node docs/exposicion/dibujar_diagramas.js
// Sale en escala 3 (para imprimir). Los PNG del repositorio, además, se
// redujeron a 96 colores para que pesen menos (427 KB en vez de 1,2 MB).
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const carpeta = __dirname;
  const html = process.argv[2] || path.join(carpeta, 'diagramas.html');
  const salida = process.argv[3] || path.join(carpeta, 'img');
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 800, height: 1200 }, deviceScaleFactor: 3 });
  await page.goto('file://' + path.resolve(html));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(300);
  const avisos = await page.evaluate(() => window.__avisos || []);
  if (avisos.length) console.log('Texto que no cabe en su caja:', avisos.join(', '));
  for (const id of ['d1', 'd2', 'd3a', 'd3b', 'd4', 'd5']) {
    const el = await page.$('#' + id);
    await el.screenshot({ path: path.join(salida, id + '.png') });
    console.log('Listo:', id + '.png');
  }
  await browser.close();
})();
