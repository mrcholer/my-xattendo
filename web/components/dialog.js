(() => {
  const dialog = document.getElementById('settings');
  const opener = document.getElementById('open-settings');
  const dismiss = () => { if (dialog.open) dialog.close(); };
  document.getElementById('settings-done').addEventListener('click', dismiss);
  document.getElementById('close-settings').addEventListener('click', dismiss);
  dialog.querySelector('form').addEventListener('submit', event => {
    event.preventDefault();
    dismiss();
  });
  let outside = false;
  const isOutside = event => {
    const rect = dialog.getBoundingClientRect();
    return event.target === dialog && (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom);
  };
  dialog.addEventListener('pointerdown', event => { outside = isOutside(event); });
  dialog.addEventListener('click', event => { if (outside && isOutside(event)) dismiss(); outside = false; });
  dialog.addEventListener('cancel', event => { event.preventDefault(); dismiss(); });
  dialog.addEventListener('close', () => { if (opener.getClientRects().length) opener.focus({preventScroll: true}); });
})();
