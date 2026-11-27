(() => {
'use strict';
const $=id=>document.getElementById(id),api=window.xattendoV6,main=$('overview'),form=$('mongo-form'),uri=$('mongo-uri'),db=$('mongo-database'),status=$('mongo-status');
if(!api||!form)return;
let owner=null,busy=false,serial=0,last=0,configured=false,remoteBusy=false;
const active=()=>!main.hidden&&main.dataset.view==='settings'&&!api.read().prefs.privacy&&!!api.read().account;
function buttons(){for(const e of [uri,db,$('mongo-connect')])e.disabled=!active()||busy||remoteBusy;$('mongo-sync').disabled=$('mongo-disconnect').disabled=!active()||busy||remoteBusy||!configured}
function reset(){serial++;owner=null;busy=configured=remoteBusy=false;last=0;uri.value='';db.value='my42';$('mongo-state').textContent='Disconnected';status.textContent='Sign in to manage your database connection.';buttons()}
function paint(d,method){configured=d.configured===true;remoteBusy=d.busy===true;$('mongo-state').textContent=remoteBusy?'Backing up…':configured?d.error?'Needs attention':'Connected':'Disconnected';if(document.activeElement!==db&&(method==='mongo:connect'||!db.value||db.value==='my42'))db.value=d.database||'my42';status.textContent=d.error||(configured?(d.host+' · '+d.database+(d.last_sync?' · Last backup '+new Date(d.last_sync).toLocaleString()+' · '+(d.days??0)+' streak dates, '+(d.archive_days??0)+' archived dates':' · Waiting for first backup')):'Enter your Atlas URI to enable optional backup.');buttons()}
async function request(method,params={}){if(!active()||busy)return;const who=owner,id=++serial;busy=true;buttons();try{const d=await window.my42Live.request(method,params);if(id!==serial||who!==owner||!active()||d.login!==who)return;paint(d,method);if(method==='mongo:connect')uri.value=''}catch(e){if(id===serial&&active())status.textContent=e.message||'Connection unavailable.'}finally{if(id===serial){busy=false;last=Date.now();buttons()}}}
function tick(){if(!active()){if(owner!==null)reset();return}const who=api.read().account;if(owner!==who){reset();owner=who}if(!busy&&Date.now()-last>(remoteBusy?5000:30000))request('mongo:state');buttons()}
form.onsubmit=e=>{e.preventDefault();if(!confirm('Enable MongoDB backup of your recorded attendance and streak data to this Atlas database?'))return;const value=uri.value.trim();uri.value='';request('mongo:connect',{uri:value,database:db.value.trim()})};
$('mongo-sync').onclick=()=>request('mongo:sync');
$('mongo-disconnect').onclick=()=>{if(confirm('Disconnect MongoDB? Your existing remote backups will remain.'))request('mongo:disconnect')};
window.addEventListener('my42:state',tick);window.addEventListener('my42:snapshot',tick);window.addEventListener('my42:heartbeat',tick);new MutationObserver(tick).observe(main,{attributes:true,attributeFilter:['hidden','data-view']});tick();
})();
