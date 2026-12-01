(() => {
'use strict';
const $=id=>document.getElementById(id),api=window.xattendoV6,main=$('overview'),menu=$('my42-account-menu'),root=document.documentElement,toggle=$('my42-nav-toggle'),sidebar=$('sidebar'),collapse=$('v5-collapse'),mobile=matchMedia('(max-width:850px)'),scrim=$('my42-sidebar-scrim');
const open=()=>root.classList.contains('my42-mobile-open');
function state(){
 const s=api.read(),drawer=mobile.matches&&open()&&!main.hidden,expanded=mobile.matches?drawer:!s.prefs.collapsed;
 sidebar.inert=main.hidden||(mobile.matches&&!drawer);scrim.inert=!drawer;main.inert=drawer;$('my42-skip').inert=drawer;root.classList.toggle('ui-drawer-scroll-lock',drawer);
 for(const b of [toggle,collapse]){b.setAttribute('aria-expanded',String(expanded));b.setAttribute('aria-label',expanded?(mobile.matches?'Close navigation':'Collapse sidebar'):(mobile.matches?'Open navigation':'Expand sidebar'));b.title=b.getAttribute('aria-label')}
 if(main.hidden||s.prefs.privacy){$('my42-nav-avatar').replaceChildren(document.createTextNode('42'));delete $('my42-nav-avatar').dataset.avatarKey;menu.open=false}
}
function closeDrawer(restore=false){if(!open())return;root.classList.remove('my42-mobile-open');state();if(restore&&!main.hidden)toggle.focus({preventScroll:true})}
function toggleDrawer(){if(open()){closeDrawer(true);return}root.classList.add('my42-mobile-open');state();collapse.focus({preventScroll:true})}
toggle.onclick=()=>{if(mobile.matches)toggleDrawer()};
collapse.addEventListener('click',e=>{if(mobile.matches){e.preventDefault();e.stopImmediatePropagation();closeDrawer(true)}},true);
scrim.onclick=()=>closeDrawer(true);
$('my42-search-button').onclick=()=>$('v5-command-trigger').click();
$('v5-command-trigger').addEventListener('click',()=>{if(mobile.matches)closeDrawer()});
$('my42-menu-privacy').onclick=()=>{api.applyPreferences({privacy:!api.read().prefs.privacy});menu.open=false};
$('my42-menu-theme').onclick=()=>{const t=$('theme');t.value=root.dataset.theme==='dark'?'light':'dark';t.dispatchEvent(new Event('change',{bubbles:true}));menu.open=false};
sidebar.addEventListener('click',e=>{if(mobile.matches&&e.target.closest('a[href^="#/"]'))closeDrawer(true)});
document.addEventListener('click',e=>{if(!menu.contains(e.target))menu.open=false});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){if(menu.open){menu.open=false;menu.querySelector('summary').focus()}closeDrawer(true)}
 if(e.key==='Tab'&&mobile.matches&&open()){const items=[...sidebar.querySelectorAll('a[href],button:not([disabled]),[tabindex="0"]')].filter(x=>x.getClientRects().length);if(!items.length)return;const first=items[0],last=items[items.length-1];if(e.shiftKey&&(document.activeElement===first||!sidebar.contains(document.activeElement))){e.preventDefault();last.focus()}else if(!e.shiftKey&&(document.activeElement===last||!sidebar.contains(document.activeElement))){e.preventDefault();first.focus()}}});
window.addEventListener('hashchange',()=>{menu.open=false;closeDrawer()});window.addEventListener('my42:state',state);mobile.addEventListener('change',()=>{closeDrawer();state()});new MutationObserver(()=>{if(main.hidden)closeDrawer();state()}).observe(main,{attributes:true,attributeFilter:['hidden']});state();
})();
