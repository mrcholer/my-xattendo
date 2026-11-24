(() => {
'use strict';
const $=id=>document.getElementById(id),main=$('overview'),home=$('my42-home'),api=window.xattendoV6;
if(!home||!api)return;
const valid=n=>typeof n==='number'&&Number.isFinite(n)&&n>=0;
const fmt=n=>valid(n)?Math.floor(n/3600)+'h '+String(Math.floor(n%3600/60)).padStart(2,'0')+'m':'—';
const set=(id,v)=>{$(id).textContent=v};
const el=(tag,text='',cls='')=>{const n=document.createElement(tag);n.textContent=text;n.className=cls;return n};
let account=null,active=false,profile=null,course=null,catalog=null,request=null,catalogRequest=null,signature='',lastFetch=0;
const select=$('my42-cursus');
function pill(id,label,state=''){set(id,label);$(id).dataset.state=state}
function row(name,value,state=''){const n=el('div','','my42-row'),p=el('span',value,'my42-pill');p.dataset.state=state;n.append(el('span',name),p);return n}
function blank(id,message){$(id).replaceChildren(el('p',message,'my42-note'))}
function skeleton(id){const n=el('div','','my42-loading');n.setAttribute('aria-hidden','true');for(let i=0;i<3;i++){const l=el('span','','skeleton');l.style.setProperty('--w',(90-i*15)+'%');n.append(l)}$(id).replaceChildren(n)}
function abort(){request?.abort();catalogRequest?.abort();request=catalogRequest=null}
function clear(){abort();profile=catalog=course=null;lastFetch=0;signature='';select.replaceChildren(new Option('Select cursus',''));select.disabled=true;for(const id of ['my42-level','my42-wallet','my42-points','my42-validated','my42-net','my42-period','my42-locks'])set(id,'—');for(const id of ['my42-level-bar','my42-period-bar'])$(id).style.width='0%';for(const id of ['my42-project-list','my42-open-list','my42-results','my42-chart','my42-updates'])$(id).replaceChildren();set('my42-name','Your 42 profile');set('my42-login','Campus identity unavailable');set('my42-avatar','42');set('my42-profile-status','');set('my42-sync-user','Campus account');set('my42-sync-note','Waiting for attendance data.');set('my42-target','Target unavailable');set('my42-python-note','Registration availability unknown.');pill('my42-python-state','Unknown');pill('my42-sync-state','Checking');$('my42-intra-link').href='https://profile.intra.42.fr/'}
function isCurrent(){return !main.hidden&&main.dataset.view==='overview'&&!api.read().prefs.privacy}
function projectRows(){
 const p=profile?.profile;
 const list=(p?.projects||[]).filter(x=>course&&x.cursus_ids?.includes(course.id));
 const current=list.filter(x=>x.validated!==true&&x.status!=='finished');
 const finished=list.filter(x=>x.validated===true||x.status==='finished');
 set('my42-level',valid(course?.level)?course.level.toFixed(2):'—');
 $('my42-level-bar').style.width=(valid(course?.level)?Math.round((course.level%1)*100):0)+'%';
 set('my42-wallet',valid(p?.wallet)?String(p.wallet):'—');set('my42-points',valid(p?.correction_points)?String(p.correction_points):'—');set('my42-validated',p?.projects_available&&course?String(list.filter(x=>x.validated===true).length):'—');
 const target=$('my42-project-list');target.replaceChildren();for(const x of [...current,...finished].slice(0,6))target.append(row(x.name,x.validated===true?'Validated':x.status?.replace(/_/g,' ')||'Registered',x.validated===true?'ok':'active'));
 if(!target.children.length)blank('my42-project-list',p?.projects_available?'No registrations for this cursus.':'Connect 42 API to view projects.');
 const results=$('my42-results');results.replaceChildren();for(const x of finished.slice(0,5))results.append(row(x.name,valid(x.mark)?String(x.mark)+'/100':x.validated===true?'Validated':'Finished',x.validated===true?'ok':''));
 if(!results.children.length)blank('my42-results','No completed projects available for this cursus.');
}
function catalogRows(){
 const p=profile?.profile,registered=(p?.projects||[]).filter(x=>x.cursus_ids?.includes(course?.id));
 const ids=new Set(registered.map(x=>x.project_id).filter(Number.isInteger)),slugs=new Set(registered.map(x=>x.slug).filter(Boolean));
 const all=catalog?.projects||[],unregistered=all.filter(x=>!ids.has(x.id)&&!slugs.has(x.slug));
 const opened=unregistered.filter(x=>x.availability==='open'&&!/python/i.test(x.name+' '+(x.slug||'')));
 const target=$('my42-open-list');target.replaceChildren();for(const x of opened.slice(0,5))target.append(row(x.name,'Open','ok'));if(!opened.length)blank('my42-open-list',catalog?'No confirmed open registrations.':'Registration catalog unavailable.');
 const python=all.filter(x=>/python/i.test(x.name+' '+(x.slug||'')));
 const enrolled=registered.some(x=>/python/i.test(x.name+' '+(x.slug||'')));
 const state=enrolled?'Registered':python.some(x=>x.availability==='open')?'Open':python.length&&python.every(x=>x.availability==='closed')?'Not open':'Unknown';
 pill('my42-python-state',state,state==='Open'?'ok':state==='Not open'?'closed':enrolled?'active':'');
 set('my42-python-note',enrolled?'You have Python project registrations.':state==='Open'?'A matching project session is open. Personal prerequisites may apply.':state==='Not open'?'No matching Python project session is open.':'Opening status is not confirmed by the API.');
}
async function loadCatalog(){
 catalogRequest?.abort();catalog=null;projectRows();if(!course){catalogRows();return}
 skeleton('my42-open-list');pill('my42-python-state','Checking');set('my42-python-note','Checking registration availability…');
 const ctrl=new AbortController();catalogRequest=ctrl;
 try{const res=await fetch('/api/intra/catalog?cursus='+encodeURIComponent(course.id),{cache:'no-store',signal:ctrl.signal});const data=await res.json();if(!res.ok)throw Error(data.error||'Catalog unavailable');if(ctrl.signal.aborted||catalogRequest!==ctrl||!isCurrent()||data.login!==profile?.login)return;catalog=data;catalogRows()}
 catch(e){if(!ctrl.signal.aborted&&catalogRequest===ctrl&&isCurrent()){catalogRows();blank('my42-open-list',e.message)}}
 finally{if(catalogRequest===ctrl)catalogRequest=null}
}
function renderProfile(data){
 profile=data;const p=data.profile;set('my42-name',p?.name||data.login||'Your 42 profile');set('my42-login',data.login?'@'+data.login+(p?.campuses?.length?' · '+p.campuses.join(', '):''):'Campus identity unavailable');
 set('my42-profile-status',data.message||data.project_message||'');
 if(data.login){$('my42-intra-link').href='https://profile.intra.42.fr/users/'+encodeURIComponent(data.login);set('my42-avatar',data.login.slice(0,2).toUpperCase())}
 try{const url=new URL(p?.avatar);if(url.protocol==='https:'&&(url.hostname==='42.fr'||url.hostname.endsWith('.42.fr')||url.hostname==='cdn.intra.42.fr'||url.hostname==='cdn.42.fr'||url.hostname==='images.42network.org'||url.hostname==='cdn.42network.org')){const img=el('img');img.alt='Campus profile avatar';img.referrerPolicy='no-referrer';img.src=url.href;img.onerror=()=>{if(img.parentNode)set('my42-avatar',data.login?.slice(0,2).toUpperCase()||'42')};$('my42-avatar').replaceChildren(img)}}catch{}
 const courses=(p?.cursus||[]).filter(x=>Number.isInteger(x.id));const previous=course?.id;
 select.replaceChildren(...courses.map(x=>new Option((x.grade?x.grade+' at ':'')+(x.name||'Cursus'),String(x.id))));
 course=courses.find(x=>x.id===previous)||courses.find(x=>/42cursus/i.test(x.name||''))||courses.find(x=>!x.end_at)||courses[0]||null;
 if(course)select.value=String(course.id);else select.append(new Option('No cursus available',''));select.disabled=!course;
 loadCatalog();
}
async function loadProfile(){
 if(request||!isCurrent())return;
 skeleton('my42-project-list');skeleton('my42-results');skeleton('my42-open-list');set('my42-profile-status','Loading 42 profile…');
 const ctrl=new AbortController();request=ctrl;
 try{const res=await fetch('/api/intra/profile',{cache:'no-store',signal:ctrl.signal});const data=await res.json();if(!res.ok)throw Error(data.error||'Profile unavailable');if(ctrl.signal.aborted||request!==ctrl||!isCurrent())return;if(account&&data.login&&account!==data.login){set('my42-profile-status','Campus identity changed. Refresh attendance first.');return}renderProfile(data)}
 catch(e){if(!ctrl.signal.aborted&&request===ctrl&&isCurrent()){set('my42-profile-status',e.message);for(const id of ['my42-project-list','my42-results','my42-open-list'])blank(id,'Data unavailable.')}}
 finally{if(request===ctrl){request=null;lastFetch=Date.now()}}
}
function attendance(s){
 const d=s.reportData,r=d?.report,period=(r?.attendance_periods||[]).find(x=>x.label==='Current period'), chartPeriod=period||(r?.attendance_periods||[]).find(x=>x.label==='Previous period');
 const target=r?.attendance_goal?.target_seconds,total=valid(period?.total)?period.total*3600:null;
 const sig=JSON.stringify([r,d?.locks?.locked_seconds,d?.errors,$('attendo-state').dataset.state,$('refresh').disabled]);if(sig===signature)return;signature=sig;
 const session=$('attendo-state').dataset.state;
 pill('my42-sync-state',session==='signed-in'?'Signed in':session==='signed-out'?'Sign in required':'Checking',session==='signed-in'?'ok':'');
 set('my42-sync-user',r?.username?'Connected as '+r.username:'Campus account');set('my42-sync-note',r?.attendo_fetched_at?'Last fetch: '+new Date(r.attendo_fetched_at).toLocaleString():'Attendance refresh uses the existing local server.');
 set('my42-day',d?.date===s.today?'Today':d?.date||'Selected day');set('my42-net',fmt(r?.logged_seconds));set('my42-period-label',period?'Current period':'Current period · not opened');set('my42-period',fmt(total));set('my42-target',valid(target)?'Target '+fmt(target):'Target unavailable');$('my42-period-bar').style.width=(valid(total)&&valid(target)&&target>0?Math.min(100,total/target*100):0)+'%';set('my42-locks',fmt(d?.locks?.locked_seconds??r?.locked_seconds));
 const dailyTarget=valid(s.prefs.goal)&&s.prefs.goal>0?s.prefs.goal*3600:r?.attendance_goal?.daily_seconds;set('my42-recorded',fmt(r?.attendo_recorded_seconds));set('my42-intra-total',r?.attendo_source==='42_intra_locations'?fmt(r.attendo_seconds):'—');set('my42-remaining',valid(dailyTarget)&&valid(r?.logged_seconds)?fmt(Math.max(0,dailyTarget-r.logged_seconds)):'—');set('my42-day-goal',valid(dailyTarget)?'Goal '+fmt(dailyTarget):'Daily target unavailable');$('my42-day-bar').style.width=(valid(dailyTarget)&&dailyTarget>0&&valid(r?.logged_seconds)?Math.min(100,100*r.logged_seconds/dailyTarget):0)+'%';set('my42-chart-note',period?'Current period · recorded hours':chartPeriod?'Previous completed period · recorded hours':'No period data available');const chart=$('my42-chart');chart.replaceChildren();const days=(chartPeriod?.days||[]).slice().sort((a,b)=>String(a.date).localeCompare(String(b.date)));const ceiling=Math.max(8,...days.map(x=>valid(x.hours)?x.hours:0));
 for(const day of days){const item=el('div','','my42-chart-item'),track=el('div','','my42-chart-track'),bar=el('i');const known=day.counted===true&&valid(day.hours);track.append(el('span',known?day.hours.toFixed(1)+'h':'—'));bar.style.height=(known?Math.min(85,day.hours/ceiling*85):3)+'px';bar.dataset.unknown=String(!known);track.append(bar);item.append(track,el('small',String(day.date||'').slice(5)));item.title=String(day.date||'')+' · '+(known?fmt(day.hours*3600):'Not counted / unavailable');chart.append(item)}
 if(!days.length)blank('my42-chart','No recorded period data yet.');
 const updates=$('my42-updates');updates.replaceChildren();if(r?.attendo_fetched_at)updates.append(row('Attendance fetched',new Date(r.attendo_fetched_at).toLocaleTimeString(),'ok'));for(const warning of [...(d?.errors||[]),...(r?.warnings||[])].slice(0,4)){const n=el('p',String(warning),'my42-note');updates.append(n)}if(!updates.children.length)blank('my42-updates','No recent synchronization messages.');
 $('my42-refresh').disabled=$('refresh').disabled;
}
select.onchange=()=>{course=profile?.profile?.cursus?.find(x=>String(x.id)===select.value)||null;loadCatalog()};
$('my42-refresh').onclick=()=>{api.refresh(true);if(!request)loadProfile()};
function tick(){
 const s=api.read(),visible=!main.hidden&&main.dataset.view==='overview';
 home.hidden=!visible;
 if(!visible||s.prefs.privacy){if(active){clear();active=false}home.hidden=true;return}
 if(account!==s.account){clear();account=s.account;active=false}
 if(!active){active=true;loadProfile()}else if(!request&&Date.now()-lastFetch>300000)loadProfile();
 attendance(s);
}
new MutationObserver(tick).observe(main,{attributes:true,attributeFilter:['data-view','hidden']});
setInterval(tick,1500);tick();
})();
