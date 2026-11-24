(() => {
'use strict';
const hosts = new Set(['cdn.intra.42.fr','cdn.42.fr','images.42network.org','cdn.42network.org','profile.intra.42.fr']);
function allowed(value) {
  try {
    const u = new URL(value);
    return u.protocol === 'https:' && hosts.has(u.hostname) && (!u.port || u.port === '443') && !u.username && !u.password && !u.hash;
  } catch (_) { return false; }
}
function render(container, login, sources = [], local = null) {
  if (!container || typeof login !== 'string' || !login) return;
  const initials = login.slice(0, 2).toUpperCase();
  const direct = Array.isArray(sources) ? sources.filter(allowed) : [];
  const endpoint = '/api/intra/avatar?login=' + encodeURIComponent(login);
  const urls = local?.uploaded || local?.cached ? [endpoint,...new Set(direct)] : [endpoint,...new Set(direct)];
  const key = JSON.stringify([login,urls]);
  if (container.dataset.avatarKey === key && container.querySelector('img')) return;
  container.dataset.avatarKey = key;
  container.textContent = initials;
  container.dataset.avatarState = 'loading';
  const image = document.createElement('img');
  image.alt = '42 profile avatar';
  image.decoding = 'async';
  image.referrerPolicy = 'no-referrer';
  image.hidden = true;
  let index = 0, timer;
  function current() { return image.parentNode === container && container.dataset.avatarKey === key; }
  function next() {
    clearTimeout(timer);
    if (!current()) return;
    if (index >= urls.length) {
      container.textContent = initials;
      container.dataset.avatarState = 'unavailable';
      container.title = 'Profile image unavailable. Save your own profile photo in Settings.';
      return;
    }
    image.src = urls[index++];
    timer = setTimeout(next, 12000);
  }
  image.addEventListener('load', () => {
    if (!current() || !image.naturalWidth) return;
    clearTimeout(timer);
    container.replaceChildren(image);
    image.hidden = false;
    container.dataset.avatarState = 'loaded';
    container.title = '42 Intra profile picture';
  });
  image.addEventListener('error', next);
  container.append(image);
  next();
}
window.my42Avatar = Object.freeze({render});
})();
