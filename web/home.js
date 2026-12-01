(() => {
'use strict';
const $=id=>document.getElementById(id),main=$('overview'),home=$('my42-home'),api=window.xattendoV6;
if(!home||!api)return;
const valid=n=>typeof n==='number'&&Number.isFinite(n)&&n>=0;
const fmt=n=>valid(n)?Math.floor(n/3600)+'h '+String(Math.floor(n%3600/60)).padStart(2,'0')+'m':'—';
const set=(id,v)=>{$(id).textContent=v};
function clock(n){if(!valid(n))return '—';const t=Math.floor(n);return [Math.floor(t/3600),Math.floor(t%3600/60),t%60].map(x=>String(x).padStart(2,'0')).join(':')}
const progress=(value,target)=>valid(value)&&valid(target)&&target>0?Math.min(100,100*value/target):null;
function progressARIA(id,p){const e=$(id);if(p===null){e.removeAttribute('aria-valuenow');e.setAttribute('aria-valuetext','Unavailable')}else{e.setAttribute('aria-valuenow',String(Math.round(p)));e.setAttribute('aria-valuetext',Math.round(p)+'% completed')}}
const dayBar=$('my42-day-bar');
if(!dayBar.children.length){const fragment=document.createDocumentFragment();for(let i=0;i<36;i++){const segment=document.createElement('span');segment.setAttribute('aria-hidden','true');segment.append(document.createElement('i'));fragment.append(segment)}dayBar.append(fragment)}
const segments=[...dayBar.children];
function dailyProgress(p){set('my42-day-percent',p===null?'—':Math.round(p)+'%');progressARIA('my42-day-bar',p);for(let i=0;i<segments.length;i++)segments[i].firstElementChild.style.width=(p===null?0:Math.min(100,Math.max(0,p*segments.length-i*100)))+'%'}
function periodProgress(p){$('my42-period-bar').style.width=(p??0)+'%';progressARIA('my42-period-progress',p)}
function attendanceStatus(s=api.read()){const badge=$('my42-attendance-connection'),d=s.reportData,r=d?.report,t=window.my42Live?.timerFor(r,d?.date);let label='Waiting for data',state='waiting';if(!s.prefs.privacy&&r){if(d.date!==s.today){label='Historical';state='history'}else if(t?.state==='running'){label='Live estimate';state='live'}else if(t?.state==='locked'){label='Locked · paused';state='stale'}else if(t?.state==='unverified'){label='Waiting for Intra totals';state='stale'}else if(t?.state==='lock-unavailable'){label='Lock state unavailable';state='stale'}else{label='Last snapshot';state='stale'}}badge.dataset.state=state;badge.textContent=label}
function paintTimer(s=api.read(),keep=false){const d=s.reportData,r=d?.report;if(!r||s.prefs.privacy)return;const t=d.date===s.today?window.my42Live?.timerFor(r,d.date):null;if(keep&&!t)return;const advancing=t&&(t.state==='running'||t.state==='locked'),logged=advancing?t.logged_seconds:r.logged_seconds,location=advancing?t.location_seconds:r.attendo_source==='42_intra_locations'?r.attendo_seconds:null,locked=advancing?t.locked_seconds:d?.locks?.locked_seconds??r.locked_seconds;
const goal=valid(s.prefs.goal)&&s.prefs.goal>0?s.prefs.goal*3600:r.attendance_goal?.daily_seconds;
set('my42-net',clock(logged));set('my42-intra-total',fmt(location));set('my42-locks',fmt(locked));const remaining=valid(goal)&&valid(logged)?Math.max(0,goal-logged):null;set('my42-remaining',remaining===0?'Goal reached':clock(remaining));set('my42-remaining-label',remaining===0?'':d.date===s.today?'remaining today':'remaining for selected day');dailyProgress(progress(logged,goal));}
function resetAttendance(){for(const id of ['my42-net','my42-period','my42-locks','my42-recorded','my42-intra-total','my42-remaining'])set(id,'—');set('my42-day','Selected day');set('my42-day-goal','Target unavailable');set('my42-target',' / —');set('my42-period-label','Current period');set('my42-remaining-label','remaining');dailyProgress(null);periodProgress(null);const badge=$('my42-attendance-connection');badge.dataset.state='waiting';badge.textContent='Waiting for data'}

const el=(tag,text='',cls='')=>{const n=document.createElement(tag);n.textContent=text;n.className=cls;return n};
let account=null,active=false,profile=null,course=null,catalog=null,request=null,catalogRequest=null,signature='',lastFetch=0;
const select=$('my42-cursus');
function pill(id,label,state=''){set(id,label);$(id).dataset.state=state}
function row(name,value,state=''){const n=el('div','','my42-row'),p=el('span',value,'my42-pill');p.dataset.state=state;n.append(el('span',name),p);return n}
function blank(id,message,retry){window.xattendoUI.showState($(id),{message,kind:retry?'error':'empty',title:retry?'Unable to load':'',retry})}
function skeleton(id){$(id).setAttribute('aria-busy','true');const n=el('div','','my42-loading');n.setAttribute('aria-hidden','true');for(let i=0;i<3;i++){const l=el('span','','skeleton');l.style.setProperty('--w',(90-i*15)+'%');n.append(l)}$(id).replaceChildren(n)}
function abort(){request?.abort();catalogRequest?.abort();request=catalogRequest=null}
function clear(){resetAttendance();window.my42Projects.clear();abort();profile=catalog=course=null;lastFetch=0;signature='';select.replaceChildren(new Option('Select cursus',''));select.disabled=true;for(const id of ['my42-level','my42-wallet','my42-points','my42-validated','my42-net','my42-period','my42-locks'])set(id,'—');for(const id of ['my42-level-bar','my42-period-bar'])$(id).style.width='0%';for(const id of ['my42-project-list','my42-open-list','my42-results','my42-chart','my42-updates']){$(id).replaceChildren();$(id).removeAttribute('aria-busy')}set('my42-name','Your 42 profile');set('my42-login','Campus identity unavailable');set('my42-avatar','42');set('my42-profile-status','');set('my42-sync-user','Campus account');set('my42-sync-note','Waiting for attendance data.');set('my42-target',' / —');set('my42-python-note','Registration availability unknown.');$('my42-python-details').replaceChildren();$('my42-python-details').hidden=true;pill('my42-python-state','Unknown');pill('my42-sync-state','Checking');$('my42-intra-link').href='https://profile.intra.42.fr/'}
function isCurrent(){return !main.hidden&&main.dataset.view==='overview'&&!api.read().prefs.privacy}
function projectRows(){
 for(const id of ['my42-project-list','my42-results'])$(id).removeAttribute('aria-busy');
 const p=profile?.profile;
 const list=(p?.projects||[]).filter(x=>course&&x.cursus_ids?.includes(course.id));
 const current=list.filter(x=>x.validated!==true&&x.status!=='finished');
 const finished=list.filter(x=>x.validated===true||x.status==='finished');
 set('my42-level',valid(course?.level)?course.level.toFixed(2):'—');
 $('my42-level-bar').style.width=(valid(course?.level)?Math.round((course.level%1)*100):0)+'%';
 set('my42-wallet',valid(p?.wallet)?String(p.wallet):'—');set('my42-points',valid(p?.correction_points)?String(p.correction_points):'—');set('my42-validated',p?.projects_available&&course?String(list.filter(x=>x.validated===true).length):'—');
 window.my42Projects.render(profile,course,catalog);
 const results=$('my42-results');results.replaceChildren();for(const x of finished.slice(0,5))results.append(row(x.name,valid(x.mark)?String(x.mark)+'/100':x.validated===true?'Validated':'Finished',x.validated===true?'ok':''));
 if(!results.children.length)blank('my42-results','No completed projects available for this cursus.');
}
function catalogRows(){
 $('my42-open-list').removeAttribute('aria-busy');
 window.my42Projects.render(profile,course,catalog);
 const p=profile?.profile,registered=(p?.projects||[]).filter(x=>x.cursus_ids?.includes(course?.id));
 const ids=new Set(registered.map(x=>x.project_id).filter(Number.isInteger)),slugs=new Set(registered.map(x=>x.slug).filter(Boolean));
 const all=catalog?.projects||[],unregistered=all.filter(x=>!ids.has(x.id)&&!slugs.has(x.slug));
 const opened=unregistered.filter(x=>x.availability==='open'&&!/python/i.test(x.name+' '+(x.slug||'')));
 const target=$('my42-open-list');target.replaceChildren();for(const x of opened.slice(0,5))target.append(row(x.name,'Check eligibility',''));if(!opened.length)blank('my42-open-list',catalog?'No matching registration windows.':'Registration catalog unavailable.');
 const python=all.filter(x=>/python/i.test(x.name+' '+(x.slug||'')));
 const personal=registered.filter(x=>/python/i.test(x.name+' '+(x.slug||'')));
 const enrolled=personal.length>0,validated=personal.filter(x=>x.validated===true).length;
 const running=personal.some(x=>x.validated!==true&&x.status==='in_progress');
 const finished=enrolled&&personal.every(x=>x.validated===true||x.status==='finished');
 const entries=python.filter(x=>x.python_entry===true),available=entries.filter(x=>x.availability==='open'&&!ids.has(x.id)&&!slugs.has(x.slug));
 const state=running?'In progress':finished?'Results':enrolled?'Registered':available.length?'Session window':catalog?.complete&&entries.length&&entries.every(x=>x.availability==='closed')?'Not open':'Not confirmed open';
 pill('my42-python-state',state,state==='Session window'||finished?'ok':state==='Not open'?'closed':enrolled?'active':'');
 set('my42-python-note',running?'Your registered Python projects are in progress.':finished?'Results for your registered Python projects.':enrolled?'Your registered Python projects.':state==='Session window'?'A matching dated session is enabled. Confirm actual registration eligibility in Intra.':state==='Not open'?'No matching Python project session is open.':'No verified Python Piscine registration opening. Check Intra for eligibility.');
 const details=$('my42-python-details');details.replaceChildren();
 if(enrolled){details.append(el('div',validated+' / '+personal.length+' registered Python projects validated','my42-python-summary'));const track=el('div','','my42-progress'),bar=el('i');bar.style.width=(100*validated/personal.length)+'%';track.append(bar);details.append(track);for(const x of personal.slice(0,4))details.append(row(x.name,x.validated===true?'Validated':x.status==='finished'?'Finished':(x.status||'Registered').replace(/_/g,' '),x.validated===true?'ok':'active'));if(personal.length>4)details.append(el('p','+'+(personal.length-4)+' more in Projects','my42-note'))}
 else if(available.length){details.append(el('div',available.length+' matching session window(s)'+(catalog?.complete?'':' (partial catalog)'),'my42-python-summary'));for(const x of available.slice(0,4))details.append(row(x.name,'Check Intra',''));if(available.length>4)details.append(el('p','+'+(available.length-4)+' more in Projects','my42-note'))}
 details.hidden=!details.children.length;
}
async function loadCatalog(){
 catalogRequest?.abort();catalog=null;projectRows();if(!course){catalogRows();return}
 skeleton('my42-open-list');$('my42-python-details').replaceChildren();$('my42-python-details').hidden=true;pill('my42-python-state','Checking');set('my42-python-note','Checking registration availability…');
 const ctrl=new AbortController();catalogRequest=ctrl;
 try{const data=await window.my42Live.request('catalog',{cursus:course.id},ctrl.signal);if(ctrl.signal.aborted||catalogRequest!==ctrl||!isCurrent()||data.login!==profile?.login)return;catalog=data;catalogRows()}
 catch(e){if(!ctrl.signal.aborted&&catalogRequest===ctrl&&isCurrent()){catalogRows();blank('my42-open-list','The project catalog could not be loaded.',loadCatalog);pill('my42-python-state','Unavailable');set('my42-python-note','Registration availability could not be checked. Retry the catalog request.')}}
 finally{if(catalogRequest===ctrl)catalogRequest=null}
}
function renderProfile(data){
 profile=data;const p=data.profile;set('my42-name',p?.name||data.login||'Your 42 profile');set('my42-login',data.login?'@'+data.login+(p?.campuses?.length?' · '+p.campuses.join(', '):''):'Campus identity unavailable');
 set('my42-profile-status',data.message||data.project_message||'');
 if(data.login){$('my42-intra-link').href='https://profile.intra.42.fr/users/'+encodeURIComponent(data.login)}
 if(data.login){const sources=data.avatar_urls||p?.avatar_urls||[p?.avatar];window.my42Avatar.render($('my42-avatar'),data.login,sources,data.avatar_local);window.my42Avatar.render($('my42-nav-avatar'),data.login,sources,data.avatar_local)}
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
 try{const data=await window.my42Live.request('profile',{refresh:false},ctrl.signal);if(ctrl.signal.aborted||request!==ctrl||!isCurrent())return;if(account&&data.login&&account!==data.login){set('my42-profile-status','Campus identity changed. Refresh attendance first.');for(const id of ['my42-project-list','my42-results','my42-open-list'])blank(id,'Refresh to verify your campus identity.',()=>api.refresh(true));return}renderProfile(data)}
 catch(e){if(!ctrl.signal.aborted&&request===ctrl&&isCurrent()){window.my42Projects.clear();set('my42-profile-status','Unable to load your 42 profile.');for(const id of ['my42-project-list','my42-results','my42-open-list'])blank(id,'Campus data could not be loaded.',loadProfile)}}
 finally{if(request===ctrl){request=null;lastFetch=Date.now();for(const id of ['my42-project-list','my42-results'])$(id).removeAttribute('aria-busy');if(!catalogRequest)$('my42-open-list').removeAttribute('aria-busy')}}
}
function attendance(s){
 const d=s.reportData,r=d?.report,period=(r?.attendance_periods||[]).find(x=>x.label==='Current period'), chartPeriod=period||(r?.attendance_periods||[]).find(x=>x.label==='Previous period');
 const target=r?.attendance_goal?.target_seconds,total=valid(period?.total)?period.total*3600:null;
 const sig=JSON.stringify([r,d?.locks?.locked_seconds,d?.errors,s.prefs.goal,$('attendo-state').dataset.state,$('refresh').disabled]);if(sig===signature)return;signature=sig;
 const session=$('attendo-state').dataset.state;
 pill('my42-sync-state',session==='signed-in'?'Signed in':session==='signed-out'?'Sign in required':'Checking',session==='signed-in'?'ok':'');
 set('my42-sync-user',r?.username?'Connected as '+r.username:'Campus account');set('my42-sync-note',r?.attendo_fetched_at?'Last fetch: '+new Date(r.attendo_fetched_at).toLocaleString('en-GB',{timeZone:'Africa/Casablanca',day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}):'Attendance refresh uses the existing local server.');
 const isToday=d?.date===s.today;
 set('my42-day',isToday?'Today':d?.date||'Selected day');
 set('my42-net',clock(r?.logged_seconds));
 set('my42-period-label',period?'Current period':'Period not opened');
 set('my42-period',fmt(total));
 set('my42-target',valid(target)?' / '+fmt(target):' / —');
 periodProgress(progress(total,target));
 set('my42-locks',fmt(d?.locks?.locked_seconds??r?.locked_seconds));
 const dailyTarget=valid(s.prefs.goal)&&s.prefs.goal>0?s.prefs.goal*3600:r?.attendance_goal?.daily_seconds;
 set('my42-recorded',fmt(r?.attendo_recorded_seconds));
 set('my42-intra-total',r?.attendo_source==='42_intra_locations'?fmt(r.attendo_seconds):'—');
 const remaining=valid(dailyTarget)&&valid(r?.logged_seconds)?Math.max(0,dailyTarget-r.logged_seconds):null;
 set('my42-remaining',remaining===0?'Goal reached':fmt(remaining));
 set('my42-remaining-label',remaining===0?'':isToday?'remaining today':'remaining for selected day');
 set('my42-day-goal',valid(dailyTarget)?fmt(dailyTarget):'Target unavailable');
 dailyProgress(progress(r?.logged_seconds,dailyTarget));
 set('my42-chart-note',period?'Current period · recorded hours':chartPeriod?'Previous completed period · recorded hours':'No period data available');const chart=$('my42-chart');chart.replaceChildren();const days=(chartPeriod?.days||[]).slice().sort((a,b)=>String(a.date).localeCompare(String(b.date)));const ceiling=Math.max(8,...days.map(x=>valid(x.hours)?x.hours:0));
 for(const day of days){const item=el('div','','my42-chart-item'),track=el('div','','my42-chart-track'),bar=el('i');const known=day.counted===true&&valid(day.hours);track.append(el('span',known?day.hours.toFixed(1)+'h':'—'));bar.style.height=(known?Math.min(85,day.hours/ceiling*85):3)+'px';bar.dataset.unknown=String(!known);track.append(bar);item.append(track,el('small',String(day.date||'').slice(5)));item.title=String(day.date||'')+' · '+(known?fmt(day.hours*3600):'Not counted / unavailable');chart.append(item)}
 if(!days.length)blank('my42-chart','No recorded period data yet.');
 const updates=$('my42-updates');updates.replaceChildren();if(r?.attendo_fetched_at)updates.append(row('Attendance fetched',new Date(r.attendo_fetched_at).toLocaleTimeString('en-GB',{timeZone:'Africa/Casablanca',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}),'ok'));for(const warning of [...(d?.errors||[]),...(r?.warnings||[])].slice(0,4)){const n=el('p',String(warning),'my42-note');updates.append(n)}if(!updates.children.length)blank('my42-updates','No recent synchronization messages.');
 $('my42-refresh').disabled=$('refresh').disabled;
}
select.onchange=()=>{course=profile?.profile?.cursus?.find(x=>String(x.id)===select.value)||null;loadCatalog()};
$('my42-refresh').onclick=()=>{api.refresh(true);if(!request)loadProfile()};
function tick(){
 const s=api.read(),visible=!main.hidden&&main.dataset.view==='overview';
 home.hidden=!visible;
 if(!visible||s.prefs.privacy){if(active){clear();active=false}home.hidden=true;return}
 if(account!==s.account){clear();account=s.account;active=false}
 if(!active){active=true;loadProfile()}
 attendance(s);paintTimer(s);attendanceStatus(s);
}
new MutationObserver(tick).observe(main,{attributes:true,attributeFilter:['data-view','hidden']});
window.addEventListener('my42:state',tick);
window.addEventListener('my42:snapshot',()=>{tick();if(active&&!request&&Date.now()-lastFetch>300000)loadProfile()});
const liveBadge=$('my42-live-state');if(liveBadge)new MutationObserver(()=>{if(isCurrent())attendanceStatus()}).observe(liveBadge,{attributes:true,attributeFilter:['data-state'],childList:true,characterData:true,subtree:true});
window.addEventListener('my42:timer',()=>{if(isCurrent()){paintTimer(api.read(),true);attendanceStatus()}});
window.addEventListener('my42:heartbeat',()=>{if(isCurrent())attendanceStatus()});
new MutationObserver(tick).observe(document.documentElement,{attributes:true,attributeFilter:['class']});tick();
})();
