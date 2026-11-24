(() => {
'use strict';
const $=id=>document.getElementById(id),api=window.xattendoV6,main=$('overview'),menu=$('my42-account-menu'),root=document.documentElement,toggle=$('my42-nav-toggle'),mobile=matchMedia('(max-width:850px)');
function state(){const s=api.read();toggle.setAttribute('aria-expanded',String(mobile.matches?root.classList.contains('my42-mobile-open'):!s.prefs.collapsed));if(main.hidden||s.prefs.privacy){$('my42-nav-avatar').replaceChildren(document.createTextNode('42'));delete $('my42-nav-avatar').dataset.avatarKey;menu.open=false}}
toggle.onclick=()=>{if(mobile.matches){root.classList.toggle('my42-mobile-open');state()}else $('v5-collapse').click()};
$('my42-search-button').onclick=()=>$('v5-command-trigger').click();
$('my42-menu-privacy').onclick=()=>{api.applyPreferences({privacy:!api.read().prefs.privacy});menu.open=false};
$('my42-menu-theme').onclick=()=>{const t=$('theme');t.value=root.dataset.theme==='dark'?'light':'dark';t.dispatchEvent(new Event('change',{bubbles:true}));menu.open=false};
document.addEventListener('click',e=>{if(!menu.contains(e.target))menu.open=false;if(mobile.matches&&root.classList.contains('my42-mobile-open')&&!$('sidebar').contains(e.target)&&!toggle.contains(e.target)){root.classList.remove('my42-mobile-open');state()}});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){menu.open=false;root.classList.remove('my42-mobile-open');state()}});
window.addEventListener('hashchange',()=>{menu.open=false;root.classList.remove('my42-mobile-open');state()});window.addEventListener('my42:state',state);mobile.addEventListener('change',()=>{root.classList.remove('my42-mobile-open');state()});new MutationObserver(state).observe(main,{attributes:true,attributeFilter:['hidden']});state();
})();
