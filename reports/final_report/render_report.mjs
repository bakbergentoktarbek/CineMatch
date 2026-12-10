import { chromium } from '../../frontend/node_modules/@playwright/test/index.mjs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { dirname, join } from 'node:path';
import { writeFile } from 'node:fs/promises';

const dir=dirname(fileURLToPath(import.meta.url));
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
try {
  const page=await browser.newPage({viewport:{width:624,height:1000},deviceScaleFactor:1.5});
  await page.goto(pathToFileURL(join(dir,'CineMatch_Esep_KK.html')).href);
  await page.emulateMedia({media:'print'});
  await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(img=>img.complete?Promise.resolve():new Promise(resolve=>{img.onload=resolve;img.onerror=resolve;})));});
  const measures=await page.locator('.report-page').evaluateAll(nodes=>nodes.map((node,i)=>({page:i+1,height:node.getBoundingClientRect().height,width:node.getBoundingClientRect().width,heading:node.querySelector('h1').textContent})));
  const missingImages=await page.locator('img').evaluateAll(nodes=>nodes.filter(img=>!img.complete||!img.naturalWidth).map(img=>img.src));
  await page.pdf({path:join(dir,'CineMatch_Esep_KK.pdf'),format:'A4',preferCSSPageSize:true,printBackground:true,displayHeaderFooter:true,headerTemplate:'<span></span>',footerTemplate:'<div style="font-family:Times New Roman;font-size:9pt;text-align:center;width:100%"><span class="pageNumber"></span></div>'});
  for (const index of [0,3,8,10,14,15,16]) await page.locator('.report-page').nth(index).screenshot({path:join(dir,'assets',`preview-page-${index+1}.png`)});
  await writeFile(join(dir,'render_check.json'),JSON.stringify({missingImages,measures},null,2));
  console.log(JSON.stringify({missingImages,tallPages:measures.filter(p=>p.height>975),sections:measures.length}));
} finally {await browser.close();}
