(() => {
  const main = document.getElementById('overview');
  const links = [...document.querySelectorAll('#sidebar .my42-side-link[data-view]')];
  const pages = {
 profile:["Projects","Your academic progress, registrations and Piscines.","Projects"],
 sessions:["Session activity","Review location intervals and screen locks.","Daily timeline"],
    calendar: ["Calendar", "Browse recorded attendance by date.", "Calendar"],
    reports: ["Reports", "Monthly summaries and exportable records.", "Reports"],
    insights: ["Insights", "Forecasts and attendance patterns.", "Insights"],
    notifications: ["Notifications", "Your local dashboard alerts.", "Notifications"],
    customize: ["Customize", "Make your dashboard your own.", "Customize"],
    system: ["System status", "Connection checks and local diagnostics.", "System status"],
    focus: ["Focus mode", "A distraction-free attendance display.", "Focus mode"],

    settings: ['Settings', 'Manage your dashboard preferences.', 'Preferences'],
    overview: ['Overview', 'Monitor campus attendance and daily goals.', 'Attendance summary'],
    analytics: ['Analytics', 'Track recorded attendance, daily activity and period goals.', 'Attendance analytics'],
    history: ['Lock history', 'Review screen-lock periods and total locked time.', 'Screen-lock activity'],
    attendance: ['Attendance', 'Explore recorded attendance by period and day.', 'Attendance records']
  };
  const heading = document.getElementById('my42-page-heading');
  const skip = document.getElementById('my42-skip');
  function syncSkip(){skip.hidden=main.hidden}
  skip.addEventListener('click',event=>{event.preventDefault();heading.focus();heading.scrollIntoView({block:'start'})});
  new MutationObserver(syncSkip).observe(main,{attributes:true,attributeFilter:['hidden']});syncSkip();
  let current;
  function render() {
    const requested = location.hash.replace(/^#\/?/, '');
    const view = Object.prototype.hasOwnProperty.call(pages, requested) ? requested : 'overview';
    if (current === view) return;
    const previous = current;
    current = view;
    main.dataset.view = view;
    const [title, description, section] = pages[view];
    main.querySelector('.page-heading h1').textContent = title;
    main.querySelector('.page-heading p').textContent = description;
    main.querySelector('.breadcrumb strong').textContent = title;
    main.querySelector('.section-kicker').textContent = section;
    document.title = title + ' · My 42';
    const subnav=document.getElementById('my42-subnav');
    const groups=[['attendance','analytics','calendar','reports','insights','focus'],['sessions','history'],['settings','notifications','customize','system']];
    const group=groups.find(g=>g.includes(view));
    subnav.replaceChildren();subnav.hidden=!group;
    if(group)for(const id of group){const a=document.createElement('a');a.href='#/'+id;a.textContent=({attendance:'Daily attendance',focus:'Focus',analytics:'Analytics',calendar:'Calendar',reports:'Reports',insights:'Forecast',sessions:'Sessions',history:'Lock history',settings:'Preferences',notifications:'Notifications',customize:'Appearance',system:'Diagnostics'})[id];if(id===view)a.setAttribute('aria-current','page');subnav.append(a)}
    for (const link of links) {
      const groups={history:'sessions',calendar:'analytics',reports:'analytics',insights:'analytics',notifications:'settings',customize:'settings',system:'settings',focus:'attendance'};
      const exact = links.some(item=>item.dataset.view===view);
      const active = link.dataset.view === (exact?view:(groups[view]||view));
      link.classList.toggle('active', active);
      if (link.dataset.view === view) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
    if (previous !== undefined) {
      main.classList.remove('view-enter');
      void main.offsetWidth;
      main.classList.add('view-enter');
      window.scrollTo({top: 0, behavior: 'instant'});
      if (!main.hidden) heading.focus({preventScroll:true});
    }
  }
  window.addEventListener('hashchange', render);
  render();
})();
