(() => {
'use strict';
function render(container, login) {
  if (!container || typeof login !== 'string' || !login) return;
  const initials = login.slice(0, 2).toUpperCase();
  if (container.dataset.avatarLogin === login && container.querySelector('img')) return;
  container.dataset.avatarLogin = login;
  container.textContent = initials;
  const image = document.createElement('img');
  image.alt = '42 profile avatar';
  image.decoding = 'async';
  image.referrerPolicy = 'no-referrer';
  image.hidden = true;
  image.addEventListener('load', () => {
    if (image.parentNode !== container || container.dataset.avatarLogin !== login) return;
    container.replaceChildren(image);
    image.hidden = false;
  }, {once:true});
  image.addEventListener('error', () => {
    if (image.parentNode === container && container.dataset.avatarLogin === login)
      container.textContent = initials;
  }, {once:true});
  container.append(image);
  image.src = '/api/intra/avatar?login=' + encodeURIComponent(login);
}
window.my42Avatar = Object.freeze({render});
})();
