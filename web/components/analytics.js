(() => {
  const $ = id => document.getElementById(id);
  const main = $('overview'), page = $('analytics-page');
  const periodButtons = [...page.querySelectorAll('[data-period]')];
  const preview = page.hasAttribute('data-preview');
  const dateFmt = new Intl.DateTimeFormat('en-US', {month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
  const shortFmt = new Intl.DateTimeFormat('en-US', {month:'short',day:'numeric',timeZone:'UTC'});
  const weekFmt = new Intl.DateTimeFormat('en-US', {weekday:'short',timeZone:'UTC'});
  const date = str => new Date(str.slice(0,10) + 'T12:00:00Z');
  const number = v => typeof v === 'number' && Number.isFinite(v) && v >= 0;
  const validDate = v => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}/.test(v) && Number.isFinite(date(v).getTime());
  const fmt = h => { if (!number(h)) return '—'; const m = Math.round(h * 60); return `${Math.floor(m/60)}h${m%60 ? ` ${String(m%60).padStart(2,'0')}m` : ''}`; };
  const set = (id, text) => { $(id).textContent = text; };
  const node = (tag, cls, text) => { const el = document.createElement(tag); if (cls) el.className = cls; if (text !== undefined) el.textContent = text; return el; };
  let selectedPeriod = 'Current period', snapshot = null, rows = [], current = null, selectedDate = null, request = null, active = false;
  function loading(on) {
    $('analytics-loading').hidden = !on;
    $('analytics-refresh').disabled = on;
    $('analytics-refresh').textContent = on ? 'Refreshing…' : 'Refresh data';
    page.setAttribute('aria-busy', String(on));
    $('analytics-export').disabled = on || !current || !rows.length;
    if (on) { $('analytics-content').hidden = true; $('analytics-empty').hidden = true; }
  }
  function empty(title, message) {
    current = null; rows = [];
    $('analytics-content').hidden = true;
    $('analytics-empty').hidden = false;
    $('analytics-export').disabled = true;
    set('analytics-empty-title', title); set('analytics-empty-message', message);
  }
  function chooseDay(row) {
    selectedDate = row?.date || null;
    set('analytics-selected-date', row ? dateFmt.format(date(row.date)) : '—');
    set('analytics-selected-hours', row ? fmt(row.hours) : '—');
    set('analytics-selected-status', row ? row.counted ? 'Counted' : 'Not counted' : '—');
    for (const button of $('analytics-chart').querySelectorAll('button')) button.setAttribute('aria-pressed', String(button.dataset.date === selectedDate));
  }
  function drawChart(guide) {
    const chart = $('analytics-chart'); chart.replaceChildren();
    $('analytics-guide-legend').hidden = !number(guide) || guide <= 0;
    if (!rows.length) { chart.style.setProperty('--chart-min','0px'); chart.append(node('p','analytics-no-days','No daily records for this period.')); chooseDay(null); return; }
    const highest = Math.max(0, ...rows.map(r=>r.hours), number(guide)?guide:0);
    const step = Math.max(1, Math.ceil(highest/3)); const max = step*3;
    chart.style.setProperty('--chart-min',`${Math.max(300, rows.length*43+45)}px`);
    const axis = node('div','analytics-axis'); axis.setAttribute('aria-hidden','true');
    const plot = node('div','analytics-plot'), grid = node('div','analytics-gridlines'), columns = node('div','analytics-columns');
    columns.style.setProperty('--columns', rows.length); grid.setAttribute('aria-hidden','true');
    for(let i=0;i<4;i++) {const label=node('span','',`${max-i*step}h`),line=node('span'); label.style.top=line.style.top=`${i*100/3}%`; axis.append(label); grid.append(line);}
    if (number(guide) && guide>0) {const line=node('span','target'); line.style.top=`${100-guide/max*100}%`; grid.append(line);}
    for (const row of rows) {
      const button=node('button',`analytics-day${row.counted?'':' uncounted'}`); button.type='button'; button.dataset.date=row.date; button.setAttribute('aria-label',`${dateFmt.format(date(row.date))}, ${fmt(row.hours)}, ${row.counted?'counted':'not counted'}`);
      const track=node('span','analytics-bar-track'),bar=node('span','analytics-bar'),label=node('span','analytics-day-label',weekFmt.format(date(row.date))),tip=node('span','analytics-tooltip',fmt(row.hours));
      tip.setAttribute('aria-hidden','true'); bar.style.setProperty('--bar',`${row.hours/max*100}%`); button.style.setProperty('--bar-px',`${row.hours/max*210}px`); track.append(bar); label.append(node('small','',shortFmt.format(date(row.date)))); button.append(track,label,tip);
      button.addEventListener('click',()=>chooseDay(row)); columns.append(button);
    }
    plot.append(grid,columns); chart.append(axis,plot);
    chooseDay(rows.find(r=>r.date===selectedDate) || [...rows].reverse().find(r=>r.counted) || rows[0]);
  }
  function render() {
    if (!snapshot) return;
    for (const b of periodButtons) b.setAttribute('aria-pressed', String(b.dataset.period===selectedPeriod));
    const report=snapshot.report;
    current=(Array.isArray(report?.attendance_periods)?report.attendance_periods:[]).find(p=>p.label===selectedPeriod);
    if (!current || !number(current.total) || !validDate(current.start) || !validDate(current.end)) { empty('No period available', `Attendo has not returned the ${selectedPeriod.toLowerCase()}. Try the other period or refresh.`); return; }
    rows=(Array.isArray(current.days)?current.days:[]).filter(r=>validDate(r.date)&&number(r.hours)&&typeof r.counted==='boolean').map(r=>({...r,date:r.date.slice(0,10)})).sort((a,b)=>a.date.localeCompare(b.date));
    const counted=rows.filter(r=>r.counted), total=current.total;
    const target=number(report.attendance_goal?.target_seconds)&&report.attendance_goal.target_seconds>0?report.attendance_goal.target_seconds/3600:null;
    const percent=target===null?null:Math.round(total/target*100), reached=target!==null&&total>=target;
    const remaining=target===null?null:Math.max(0,target-total), average=counted.length?counted.reduce((sum,r)=>sum+r.hours,0)/counted.length:null;
    const guide=selectedPeriod==='Current period'&&number(report.attendance_goal?.daily_seconds)?report.attendance_goal.daily_seconds/3600:null;
    set('analytics-total',fmt(total));set('analytics-remaining',fmt(remaining));set('analytics-average',fmt(average));set('analytics-percent',percent===null?'—':`${percent}%`);set('analytics-count',`${counted.length} / 7 days counted`);
    set('analytics-range',dateFmt.formatRange(date(current.start),date(current.end)));
    set('analytics-goal-total',`${fmt(total)}${target!==null?` / ${fmt(target)}`:''}`);set('analytics-goal-percent',percent===null?'—':`${percent}%`);
    set('analytics-goal-badge',target===null?'Target unavailable':reached?'Target reached':selectedPeriod==='Previous period'?'Previous period':'In progress');
    $('analytics-goal-badge').classList.toggle('target-reached',reached);
    set('analytics-goal-message',target===null?'Attendo did not return a target.':reached?'Configured target reached.':`${fmt(remaining)} ${selectedPeriod==='Previous period'?'below the configured target.':'remaining to reach your target.'}`);
    const progress=$('analytics-progress');progress.classList.toggle('reached',reached);progress.firstElementChild.style.width=`${Math.min(100,percent??0)}%`;
    if(percent===null)progress.removeAttribute('aria-valuenow');else progress.setAttribute('aria-valuenow',String(Math.min(100,percent)));
    progress.setAttribute('aria-valuetext',percent===null?'Target unavailable':`${percent}% of target`);
    drawChart(guide);
    const tbody=$('analytics-rows');tbody.replaceChildren();
    for(const row of rows){const tr=node('tr'),status=node('td'),badge=node('span',`day-count-status${row.counted?' counted':''}`,row.counted?'Counted':'Not counted');status.append(badge);tr.append(node('td','',dateFmt.format(date(row.date))),node('td','',fmt(row.hours)),status);tbody.append(tr);}
    if(!rows.length){const tr=node('tr'),td=node('td','empty','No daily records available.');td.colSpan=3;tr.append(td);tbody.append(tr);}
    $('analytics-empty').hidden=true;$('analytics-content').hidden=false;$('analytics-export').disabled=!rows.length;
  }
  async function load(force=false) {
    if (!active || request) return;
    const controller=new AbortController();request=controller;loading(true);set('analytics-status','Loading attendance records…');
    try {
      let data;
      if(preview){await new Promise(resolve=>setTimeout(resolve,750));data=JSON.parse($('analytics-demo-data').textContent);}
      else {
        const parts=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'Africa/Casablanca',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).map(p=>[p.type,p.value]));
        const day=`${parts.year}-${parts.month}-${parts.day}`;
        const response=await fetch(`/api/dashboard?date=${encodeURIComponent(day)}${force?'&refresh=1':''}`,{cache:'no-store',signal:controller.signal});
        data=await response.json();if(!response.ok)throw new Error(data.error||'Unable to load attendance.');
      }
      if(request!==controller||!active)return;
      if(!data.report)throw new Error(data.errors?.[0]||'Attendo did not return a report.');
      snapshot=data;render();window.dispatchEvent(new CustomEvent('xattendo:analytics-data',{detail:data}));
      const warnings=[...(Array.isArray(data.errors)?data.errors:[]),...(data.report.warnings||[]).filter(w=>/stale/i.test(w))];
      set('analytics-status',preview?'Design preview · Sample data only':warnings.length?`Attendo records · ${warnings.join(' ')}`:'Source: Attendo recorded attendance · Daily averages use counted days only.');
    }catch(error){if(request!==controller||!active)return;snapshot=null;empty('Unable to load analytics',error.message);set('analytics-status','Use Refresh data to try again.');}
    finally{if(request===controller){request=null;loading(false);}}
  }
  function route(){
    const next=!main.hidden&&main.dataset.view==='analytics';page.hidden=main.dataset.view!=='analytics';
    if(next===active)return;active=next;
    if(!active){request?.abort();request=null;loading(false);snapshot=null;current=null;rows=[];$('analytics-content').hidden=true;$('analytics-empty').hidden=true;return;}
    load();
  }
  window.addEventListener('my42:live-report',e=>{if(!active||preview||request||!e.detail?.report)return;snapshot=e.detail;render();window.dispatchEvent(new CustomEvent('xattendo:analytics-data',{detail:snapshot}));set('analytics-status',snapshot.errors?.length?'Live · '+snapshot.errors.join(' '):'Live · Attendo recorded attendance');});
  periodButtons.forEach(b=>b.addEventListener('click',()=>{selectedPeriod=b.dataset.period;selectedDate=null;for(const btn of periodButtons)btn.setAttribute('aria-pressed',String(btn===b));if(!request)render();}));
  $('analytics-refresh').addEventListener('click',()=>load(true));
  $('analytics-export').addEventListener('click',()=>{
    if(!current||!rows.length)return;
    const csv=['Date,Recorded hours,Counted',...rows.map(r=>`${r.date},${r.hours},${r.counted?'Yes':'No'}`)].join('\r\n');
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));const a=node('a');a.href=url;a.download=`xattendo-${current.start.slice(0,10)}.csv`;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  new MutationObserver(route).observe(main,{attributes:true,attributeFilter:['data-view','hidden']});route();
})();
