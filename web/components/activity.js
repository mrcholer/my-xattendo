(() => {
'use strict';
const $=id=>document.getElementById(id),api=window.xattendoV6,main=$('overview'),grid=$('my42-heat-grid'),year=$('my42-heat-year');
const valid=h=>typeof h==='number'&&Number.isFinite(h)&&h>=0;
const shift=(d,n)=>new Date(Date.parse(d+'T12:00:00Z')+n*86400000).toISOString().slice(0,10);
const fmt=h=>{const m=Math.round(h*60);return Math.floor(m/60)+'h '+String(m%60).padStart(2,'0')+'m'};
const set=(id,v)=>{$(id).textContent=v};
let selected=null,signature='',owner=null,records=new Map(),today='';
function selectDay(d){selected=d;for(const b of grid.querySelectorAll('[data-date]'))b.setAttribute('aria-pressed',String(b.dataset.date===d));set('my42-heat-detail',d+' · '+(records.has(d)?fmt(records.get(d))+' recorded':'No recorded attendance data'));$('my42-heat-open').disabled=false}
function cell(tag,label,col,row){const n=document.createElement(tag);n.textContent=label;n.style.gridColumn=col;n.style.gridRow=row;grid.append(n);return n}
function render(force=false){
 const s=api.read();if(main.hidden||s.prefs.privacy||main.dataset.view!=='overview'){if(signature){grid.replaceChildren();signature='';selected=null;$('my42-heat-open').disabled=true;set('my42-heat-detail','Select a date')}return}
 if(owner!==s.account){owner=s.account;year.replaceChildren();selected=null;signature=''}
 today=s.today;const archive=window.my42Archive?.read()||{years:[],records:[]};records=new Map([...archive.records,...s.records].filter(([d,h])=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&d<=today&&valid(h)));
 const current=Number(today.slice(0,4)),years=new Set([current,...archive.years,...[...records.keys()].map(d=>Number(d.slice(0,4)))]);const sorted=[...years].sort((a,b)=>b-a);const old=Number(year.value);if([...year.options].map(x=>Number(x.value)).join(',')!==sorted.join(',')){year.replaceChildren(...sorted.map(y=>new Option(String(y),String(y))));year.value=String(years.has(old)?old:current)}
 const chosen=Number(year.value)||current;window.my42Archive?.history(chosen);const start=chosen+'-01-01',end=chosen===current?today:chosen+'-12-31',fullEnd=chosen+'-12-31';
 const sig=JSON.stringify([owner,today,chosen,[...records].sort()]);if(!force&&sig===signature)return;signature=sig;grid.replaceChildren();
 const offset=(new Date(start+'T12:00:00Z').getUTCDay()+6)%7,base=shift(start,-offset),weeks=Math.floor((Date.parse(fullEnd)-Date.parse(base))/604800000)+1;grid.style.setProperty('--heat-weeks',weeks);
 ['Mon','','Wed','','Fri','','Sun'].forEach((d,i)=>cell('span',d,1,i+2));
 let month='',total=0,active=0,known=0,longest=0,run=0;
 for(let w=0;w<weeks;w++)for(let j=0;j<7;j++){const d=shift(base,w*7+j);if(d<start||d>fullEnd)continue;const m=d.slice(0,7);if(m!==month){month=m;cell('span',new Date(d+'T12:00:00Z').toLocaleString('en-GB',{month:'short',timeZone:'UTC'}),w+2,1)}
 const h=records.get(d),future=d>end;const b=cell('button','',w+2,j+2);b.type='button';b.dataset.date=d;b.dataset.level=future?'future':h===undefined?'unknown':h===0?'0':h<2?'1':h<5?'2':h<8?'3':'4';b.disabled=future;b.title=d+' · '+(future?'Future date':h===undefined?'No record':fmt(h));b.setAttribute('aria-label',b.title);b.setAttribute('aria-pressed',String(d===selected));b.onclick=()=>selectDay(d);
 if(!future){if(h!==undefined){known++;total+=h;if(h>0)active++}run=h>0?run+1:0;longest=Math.max(longest,run)}}
 let streak=0,d=today;if(!records.has(d)||records.get(d)===0)d=shift(d,-1);while(records.get(d)>0){streak++;d=shift(d,-1)}
 set('my42-heat-total',known?fmt(total):'—');set('my42-heat-active',known?String(active):'—');set('my42-heat-streak',records.size?streak+' days':'—');set('my42-heat-longest',known?longest+' days':'—');set('my42-heat-average',known?fmt(total/known):'—');const elapsed=Math.round((Date.parse(end)-Date.parse(start))/86400000)+1;set('my42-heat-coverage',known+' / '+elapsed+' elapsed dates recorded · average per known date');
 if(selected&&selected>=start&&selected<=end)selectDay(selected);else{selected=null;set('my42-heat-detail','Select a date');$('my42-heat-open').disabled=true}
}
year.onchange=()=>{selected=null;render(true)};$('my42-heat-open').onclick=()=>{if(selected&&selected<=today&&!api.read().prefs.privacy)api.selectDate(selected)};
window.addEventListener('my42:archive',()=>render());window.addEventListener('my42:state',()=>render());window.addEventListener('my42:snapshot',()=>render());window.addEventListener('xattendo:analytics-data',()=>render());new MutationObserver(()=>render()).observe(main,{attributes:true,attributeFilter:['hidden','data-view']});render();
})();
