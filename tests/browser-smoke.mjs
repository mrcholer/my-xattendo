import { chromium, firefox } from 'playwright';
import assert from 'node:assert/strict';

const engine = process.argv[2] || 'chromium';
const engines = {chromium, firefox};
assert.ok(Object.hasOwn(engines,engine),'Unknown browser: '+engine);
const browser = await engines[engine].launch({headless:true});
console.log('Browser:',engine);
const context = await browser.newContext({viewport:{width:1440,height:900},timezoneId:'Africa/Casablanca',serviceWorkers:'block'});
const page = await context.newPage();
const errors=[];
page.on('pageerror',e=>errors.push(e.message));
page.on('console',m=>{if(m.type()==='error'&&m.text().includes('My 42 live update:'))errors.push(m.text())});
const origin='http://127.0.0.1:8765';
await context.route('**/*',route=>{
  const url=new URL(route.request().url());
  if(url.origin!==origin)return route.abort();
  if(url.pathname.startsWith('/api/'))return route.fulfill({json:{configured:false,connected:false,launch_at_login:false}});
  return route.continue();
});
await page.routeWebSocket('**/api/live',ws=>{
  const today=new Intl.DateTimeFormat('en-CA',{timeZone:'Africa/Casablanca',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());
  const parts=Object.fromEntries(today.map(p=>[p.type,p.value]));
  const date=parts.year+'-'+parts.month+'-'+parts.day;
  const sessions={attendo:true,intra:true,active:true,errors:[]};
  const dashboard={date,report:{date,username:'smoke-student',logged_seconds:3600,attendo_seconds:3600,attendo_recorded_seconds:3600,attendance_periods:[],attendance_goal:{daily_seconds:28800},warnings:[]},locks:{periods:[],locked_seconds:0,warnings:[]},errors:[]};
  ws.onMessage(raw=>{
    const {id,method,params}=JSON.parse(raw);
    let data;
    if(method==='session')data=sessions;
    else if(method==='dashboard')data=dashboard;
    else if(method==='profile')data={login:'smoke-student',profile:{name:'Smoke Student',cursus:[],projects:[],projects_available:true}};
    else if(method==='catalog')data={login:'smoke-student',projects:[],complete:true,note:'Synthetic catalog'};
    else if(method==='evaluations')data={login:'smoke-student',evaluations:[]};
    else if(method==='sessions')data={start:date+'T00:00:00Z',end:date+'T23:59:59Z',observed_through:date+'T12:00:00Z',locations:[],locks:[],notes:[]};
    else if(method==='archive:state')data={login:'smoke-student',enabled:false,count:0};
    else if(method==='mongo:state')data={login:'smoke-student',configured:false};
    else {ws.send(JSON.stringify({type:'reply',id,error:'Not included in synthetic fixture'}));return}
    ws.send(JSON.stringify({type:'reply',id,data}));
  });
  ws.send(JSON.stringify({type:'snapshot',sessions,dashboard}));
});
try{
  await page.goto(origin+'/index.html');
  await page.locator('#overview').waitFor({state:'visible',timeout:15000});
  await page.locator('#my42-home').waitFor({state:'visible'});
  const routes=['overview','attendance','analytics','profile','sessions','history','calendar','reports','insights','notifications','customize','system','focus','settings'];
  for(const route of routes){
    await page.evaluate(route=>location.hash='#/'+route,route);
    await page.waitForFunction(route=>document.getElementById('overview').dataset.view===route,route);
    assert.match(await page.title(),/My 42/);
    assert.equal(await page.locator('main:visible').count(),1);
    console.log('Route:',route);
  }
  for(const theme of ['light','dark','system']){
    await page.locator('#theme').selectOption(theme);
    const expected = theme === 'system' ? await page.evaluate(()=>matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light') : theme;
    assert.equal(await page.locator('html').getAttribute('data-theme'),expected);

  // Check resolved theme tokens against the three standard opaque surfaces.
  const contrast=await page.evaluate(()=>{
    const style=getComputedStyle(document.documentElement);
    const luminance=value=>{
      const hex=value.trim().replace(/^#/,'');
      if(!/^(?:[0-9a-f]{3}|[0-9a-f]{6})$/i.test(hex))throw Error('Expected hex color: '+value);
      const full=hex.length===3?[...hex].map(c=>c+c).join(''):hex;
      return [0,2,4].map(i=>parseInt(full.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
    };
    const failures=[];
    for(const fg of ['--ink','--secondary','--muted','--logged','--recorded','--locked','--error']){
      for(const bg of ['--page','--surface','--card']){
        const a=luminance(style.getPropertyValue(fg)),b=luminance(style.getPropertyValue(bg));
        const ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
        if(ratio<4.5)failures.push({fg,bg,ratio:Number(ratio.toFixed(2))});
      }
    }
    return failures;
  });
  assert.deepEqual(contrast,[],'Default theme token contrast: '+theme);

  }
  await page.locator('#theme').selectOption('light');
  await page.evaluate(()=>location.hash='#/customize');
  await page.locator('#my42-use-accent').check();
  await page.locator('#my42-custom-accent').fill('#ffffff');
  assert.notEqual(await page.locator('html').evaluate(e=>e.style.getPropertyValue('--studio-accent')),'#ffffff');
  assert.equal(await page.locator('#my42-custom-accent').inputValue(),'#ffffff');
  await page.evaluate(()=>location.hash='#/settings');
  await page.locator('#theme').selectOption('dark');
  await page.waitForFunction(()=>document.documentElement.style.getPropertyValue('--studio-accent')==='#ffffff');
  await page.evaluate(()=>location.hash='#/customize');
  await page.locator('#my42-custom-accent').fill('#000000');
  assert.notEqual(await page.locator('html').evaluate(e=>e.style.getPropertyValue('--studio-accent')),'#000000');
  await page.locator('#my42-use-accent').uncheck();
  await page.evaluate(()=>location.hash='#/settings');
  await page.locator('#theme').selectOption('system');
  await page.locator('#v5-private').check();
  await page.evaluate(()=>location.hash='#/calendar');
  await page.waitForFunction(()=>document.querySelector('#v6-calendar .v6-day'));
  const labels=await page.locator('#v6-calendar .v6-day').evaluateAll(nodes=>nodes.map(n=>n.title));
  assert.ok(labels.every(label=>/^\d{4}-\d{2}-\d{2}$/.test(label)),'Private calendar leaks tooltip values');
  await page.evaluate(()=>location.hash='#/settings');
  await page.locator('#v5-private').uncheck();
  await page.evaluate(()=>location.hash='#/overview');
  await page.locator('#my42-home').waitFor({state:'visible'});
  await page.locator('#my42-name').filter({hasText:'Smoke Student'}).waitFor({state:'visible'});
  for(const width of [360,390,768,1024,1280,1440,1920]){
    await page.setViewportSize({width,height:900});
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    const dimensions=await page.evaluate(()=>{const width=document.documentElement.clientWidth,scroll=document.documentElement.scrollWidth;const overflow=scroll>width+2?[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.right>width+2&&!e.closest('.my42-heat-scroll,.table-wrap,.my42-chart')}).map(e=>({tag:e.tagName,id:e.id,className:typeof e.className==='string'?e.className:'',text:e.textContent.trim().slice(0,80),parent:e.parentElement?.className,right:Math.round(e.getBoundingClientRect().right)})).slice(0,25):[];return {width,scroll,overflow}});
    assert.ok(dimensions.scroll<=dimensions.width+2,'Horizontal overflow at '+width+': '+JSON.stringify(dimensions));
    console.log('Viewport:',width);
  }
  await page.setViewportSize({width:360,height:900});
  await page.locator('#my42-nav-toggle').click();
  await page.keyboard.press('Escape');
  await page.waitForFunction(()=>document.activeElement?.id==='my42-nav-toggle');
  await page.setViewportSize({width:1440,height:900});
  await page.keyboard.press('Control+k');
  await page.locator('#v5-palette[open]').waitFor();
  await page.keyboard.press('Escape');
  await page.locator('#v5-palette[open]').waitFor({state:'hidden'});
  assert.deepEqual(errors,[],'Browser runtime errors');
  console.log('Browser smoke checks passed');
} finally {
  await browser.close();
}
