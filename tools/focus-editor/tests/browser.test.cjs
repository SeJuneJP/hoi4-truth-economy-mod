const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('url');
const {chromium}=require(process.env.FOCUS_PLAYWRIGHT||'C:/Users/Sejune/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{
const browser=await chromium.launch({headless:true,executablePath:process.env.FOCUS_BROWSER||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',args:['--disable-gpu','--disable-background-timer-throttling','--disable-renderer-backgrounding']});
try{
const page=await browser.newPage({viewport:{width:1440,height:1000},acceptDownloads:true});const errors=[];page.on('pageerror',e=>errors.push(e.message));
const file=path.resolve(__dirname,'../index.html');assert.ok(fs.existsSync(file),'simple page exists');await page.goto(pathToFileURL(file).href);await page.bringToFront();
assert.equal(await page.locator('.node').count(),24);
const initialData=await page.locator('#focus-data').textContent().then(JSON.parse);
assert.ok(initialData.nodes.every(n=>typeof n.description==='string'&&n.description.length>=50),'all 24 focuses need player-facing descriptions');
assert.ok(initialData.nodes.every(n=>typeof n.canPause==='boolean'&&typeof n.canCancel==='boolean'&&n.invalidation&&n.bypass&&n.startCost),'all focuses need execution rules');
await page.locator('[data-node="C02"]').click();await page.locator('[data-field="name"]').fill('民工援助测试');await page.locator('[data-field="days"]').fill('70');await page.locator('[data-field="effects"]').fill('额外贡献5%民工，90天。');
await page.locator('[data-field="description"]').fill('加拿大将以一项有限的工业援助计划推动与英国的协商。我们希望明确合作的边界，并为将来的自主安排取得更有利的条件。');
await page.locator('[data-field="canPause"]').selectOption('false');await page.locator('[data-field="canCancel"]').selectOption('true');
await page.locator('#preview-focus').click();assert.equal(await page.locator('#focus-dialog').evaluate(d=>d.scrollTop),0,'focus preview starts at its title');assert.match(await page.locator('#focus-preview-description').textContent(),/有限的工业援助/);assert.match(await page.locator('#focus-preview-effects').textContent(),/5%/);assert.match(await page.locator('#focus-preview-requirements').textContent(),/C01/);assert.match(await page.locator('#focus-preview-rules').textContent(),/无法手动暂停/);assert.match(await page.locator('#focus-preview-rules').textContent(),/允许手动取消/);await page.screenshot({path:path.join(__dirname,'focus-preview.png'),fullPage:true});await page.locator('#close-focus').click();
await page.locator('[data-field="eventTitle"]').fill('新的协商事件');await page.locator('[data-field="eventBody"]').fill('测试正文 <script>不应执行</script>');
await page.locator('#preview-event').click();assert.equal(await page.locator('#event-preview-title').textContent(),'新的协商事件');assert.match(await page.locator('#event-preview-body').textContent(),/不应执行/);await page.locator('#close-event').click();
const pending=page.waitForEvent('download');await page.locator('#save-page').click();const download=await pending;const saved=await download.path();
const content=fs.readFileSync(saved,'utf8');assert.ok(content.startsWith('<!doctype html>'));const data=JSON.parse(content.match(/<script id="focus-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);const edited=data.nodes.find(n=>n.id==='C02');assert.equal(edited.days,70);assert.equal(edited.name,'民工援助测试');assert.match(edited.eventBody,/<script>/);
assert.equal(edited.canPause,false);assert.equal(edited.canCancel,true);assert.match(edited.description,/有限的工业援助/);
const savedHtml=path.join(fs.mkdtempSync(path.join(require('os').tmpdir(),'focus-page-')),'saved.html');fs.copyFileSync(saved,savedHtml);
const restored=await browser.newPage({viewport:{width:1440,height:1000}});await restored.goto(pathToFileURL(savedHtml).href);await restored.locator('[data-node="C02"]').click();assert.equal(await restored.locator('[data-field="name"]').inputValue(),'民工援助测试');assert.equal(await restored.locator('[data-field="days"]').inputValue(),'70');assert.match(await restored.locator('[data-field="effects"]').inputValue(),/5%/);assert.equal(await restored.locator('.node').count(),24);
assert.equal(await restored.locator('[data-field="canPause"]').inputValue(),'false');assert.match(await restored.locator('[data-field="description"]').inputValue(),/有限的工业援助/);
await page.screenshot({path:path.join(__dirname,'desktop.png'),fullPage:true});await page.setViewportSize({width:390,height:900});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);assert.deepEqual(errors,[]);
console.log('PASS: 24 descriptions and policies, editable rules, focus/event previews, portable HTML save and reopen, machine-readable booleans and descriptions, mobile width.');
}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
