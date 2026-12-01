(() => {
'use strict';
const $=id=>document.getElementById(id),root=document.documentElement,grid=document.querySelector('.my42-grid'),options=$('my42-layout-options');
const defs=[['attendance','Attendance',6],['sync','Attendo login',3],['python','Python Piscine',3],['heat','Campus activity',12],['streak','My streak',6],['projects','Projects',6],['activity','Period activity',6],['registrations','Registrations',6],['updates','Recent updates',6],['results','Results & evaluations',6]];
const key='my42-studio-v1',read=()=>{try{return JSON.parse(localStorage.getItem(key)||'{}')||{}}catch{return {}}};
const saved=read(),cards=new Map(defs.map(([id])=>[id,grid.querySelector('.my42-'+id)]));
let layout=[],drag=null;
for(const row of Array.isArray(saved.layout)?saved.layout:[]){const d=defs.find(x=>x[0]===row.id);if(d&&!layout.some(x=>x.id===row.id))layout.push({id:d[0],on:row.on!==false,size:[3,4,6,12].includes(row.size)?row.size:d[2]})}
for(const [id,label,size]of defs)if(!layout.some(x=>x.id===id)){const i=id==='streak'?layout.findIndex(x=>x.id==='heat'):-1;if(i>=0)layout.splice(i+1,0,{id,on:true,size});else layout.push({id,on:true,size})}
const theme={accent:/^#[0-9a-f]{6}$/i.test(saved.accent)?saved.accent:'#a99aff',custom:saved.custom===true,radius:[8,12,18].includes(saved.radius)?saved.radius:12,font:[13,14,16].includes(saved.font)?saved.font:14};
function save(){try{localStorage.setItem(key,JSON.stringify({...theme,layout}))}catch{}}
const top=document.createElement('div'),right=document.createElement('div');top.className='my42-attendance-block';right.className='my42-attendance-stack';
function syncAccentControls(){const preset=$('v6-accent'),color=$('my42-custom-accent');preset.disabled=theme.custom;color.disabled=!theme.custom}
function rgb(hex){return [1,3,5].map(i=>parseInt(hex.slice(i,i+2),16))}
function luminance(hex){return rgb(hex).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0)}
function ratio(a,b){const x=luminance(a),y=luminance(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)}
function applyAccent(){const help=$('my42-accent-help');if(!theme.custom){root.style.removeProperty('--studio-accent');delete root.dataset.studioAccent;help.textContent='Enable the override to use a custom accent.';return}const style=getComputedStyle(root),backgrounds=['--page','--surface','--card'].map(k=>style.getPropertyValue(k).trim().replace(/^#([0-9a-f])([0-9a-f])([0-9a-f])$/i,'#$1$1$2$2$3$3'));const passes=color=>backgrounds.every(bg=>ratio(color,bg)>=4.5);let color=theme.accent;const toward=root.dataset.theme==='dark'?255:0;for(let i=1;!passes(color)&&i<=100;i++){color='#'+rgb(theme.accent).map(v=>Math.round(v+(toward-v)*i/100).toString(16).padStart(2,'0')).join('')}root.style.setProperty('--studio-accent',color);root.dataset.studioAccent='custom';help.textContent=color.toLowerCase()===theme.accent.toLowerCase()?'Custom accent meets 4.5:1 contrast on the default surfaces.':'Accent adjusted to '+color+' for readable text in this theme; your selected color is preserved.'}
function apply(){syncAccentControls();for(const item of layout){const card=cards.get(item.id);if(!card)continue;card.hidden=!item.on;card.style.setProperty('--studio-span',item.size);grid.append(card)}top.remove();right.remove();
 const i=layout.findIndex(item=>item.id==='attendance'),group=layout.slice(i,i+3);
 if(i>=0&&group.length===3&&group[0].id==='attendance'&&group[0].size===6&&group[1].id==='sync'&&group[1].size===3&&group[2].id==='python'&&group[2].size===3){
  const att=cards.get('attendance'),sync=cards.get('sync'),python=cards.get('python');
  grid.insertBefore(top,att);top.append(att,right);right.append(sync,python);
  right.hidden=sync.hidden&&python.hidden;top.hidden=att.hidden&&right.hidden;
  top.classList.toggle('my42-attendance-single',att.hidden||right.hidden);
  right.classList.toggle('my42-stack-single',sync.hidden||python.hidden);
 }root.style.setProperty('--studio-radius',theme.radius+'px');root.style.setProperty('--studio-font',theme.font+'px');applyAccent();save()}
function node(tag,text){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e}
function move(from,to){if(from<0||to<0||from===to||to>=layout.length)return;layout.splice(to,0,layout.splice(from,1)[0]);apply();render()}
function render(){options.replaceChildren();layout.forEach((item,i)=>{const row=node('div');row.className='v6-widget-option';row.draggable=true;const label=node('label');label.className='v6-option-label';const c=node('input');c.type='checkbox';c.checked=item.on;c.onchange=()=>{item.on=c.checked;apply()};label.append(c,node('span',defs.find(x=>x[0]===item.id)[1]));const size=node('select');size.setAttribute('aria-label','Card width');for(const [v,t]of [[3,['sync','python'].includes(item.id)?'Stacked / quarter':'Quarter'],[4,'Third'],[6,'Half'],[12,'Full']])size.append(new Option(t,String(v)));size.value=String(item.size);size.onchange=()=>{item.size=Number(size.value);apply()};const up=node('button','↑'),down=node('button','↓');up.className=down.className='button';up.disabled=i===0;down.disabled=i===layout.length-1;up.setAttribute('aria-label','Move up');down.setAttribute('aria-label','Move down');up.onclick=()=>move(i,i-1);down.onclick=()=>move(i,i+1);row.ondragstart=e=>{drag=item.id;e.dataTransfer.setData('text/plain',item.id)};row.ondragover=e=>e.preventDefault();row.ondrop=e=>{e.preventDefault();move(layout.findIndex(x=>x.id===drag),i);drag=null};row.append(node('span','⋮⋮'),label,size,up,down);options.append(row)})}
$('my42-layout-reset').onclick=()=>{layout=defs.map(([id,label,size])=>({id,on:true,size}));apply();render()};
for(const [id,k]of [['my42-custom-accent','accent'],['my42-use-accent','custom'],['my42-radius','radius'],['my42-font','font']]){const e=$(id);if(e.type==='checkbox')e.checked=theme[k];else e.value=String(theme[k]);e.onchange=()=>{theme[k]=e.type==='checkbox'?e.checked:e.type==='color'?e.value:Number(e.value);apply()}}
new MutationObserver(applyAccent).observe(root,{attributes:true,attributeFilter:['data-theme']});
apply();render();
})();
