(() => {
  const settings = document.getElementById('settings');
  settings.querySelector('form').addEventListener('submit',event=>event.preventDefault());
  const loading=document.querySelector('.loading-dashboard');
  const line=(width,kind='')=>{const e=document.createElement('span');e.className='skeleton'+(kind?' skeleton-'+kind:'');if(width)e.style.setProperty('--w',width);return e};
  for(const [kind,widths] of [['hero',['35%','48%','62%','100%','42%']],['metric',['65%','50%','80%']],['metric',['65%','50%','80%']],['period',['45%','64%',null,'37%','55%']],['history',['35%']],['history',['35%']]]){
    const card=document.createElement('div');card.className='card skeleton-card skeleton-'+kind;
    widths.forEach((w,i)=>card.append(line(w,w===null?'ring':i===1&&['hero','metric'].includes(kind)?'value':'')));
    if(kind==='history')for(let i=0;i<3;i++){const row=document.createElement('div');row.className='skeleton-row';row.append(line('45%'),line('25%'));card.append(row)}
    loading.append(card);
  }
})();
