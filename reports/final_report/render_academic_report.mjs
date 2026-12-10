import { chromium } from '../../frontend/node_modules/@playwright/test/index.mjs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { dirname, join } from 'node:path';
import { writeFile } from 'node:fs/promises';

const dir=dirname(fileURLToPath(import.meta.url));
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
try {
  const page=await browser.newPage({viewport:{width:624,height:1000},deviceScaleFactor:1.5});
  await page.goto(pathToFileURL(join(dir,'CineMatch_Esep_KK_Academic.html')).href);
  await page.emulateMedia({media:'print'});
  await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(img=>img.complete?Promise.resolve():new Promise(resolve=>{img.onload=resolve;img.onerror=resolve;})));});
  const missingImages=await page.locator('img').evaluateAll(nodes=>nodes.filter(img=>!img.complete||!img.naturalWidth).map(img=>img.src));
  const cover=await page.locator('.cover').boundingBox();
  await page.pdf({path:join(dir,'CineMatch_Esep_KK_Academic_preview.pdf'),format:'A4',preferCSSPageSize:true,printBackground:true,displayHeaderFooter:true,headerTemplate:'<span></span>',footerTemplate:'<div style="font-family:Times New Roman;font-size:10pt;text-align:center;width:100%"><span class="pageNumber"></span></div>'});
  await page.locator('.cover').screenshot({path:join(dir,'assets','academic-cover-preview.png')});
  for (const [i,name] of [[3,'table'],[0,'data']]) await page.locator('table').nth(i).screenshot({path:join(dir,'assets',`academic-${name}-preview.png`)});
  await writeFile(join(dir,'academic_render_check.json'),JSON.stringify({missingImages,coverHeightPx:cover.height,tableCount:await page.locator('table').count()},null,2));
  console.log(JSON.stringify({missingImages,coverHeightPx:cover.height,tables:await page.locator('table').count()}));
} finally {await browser.close();}
