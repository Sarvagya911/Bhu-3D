document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('input[type="password"]').forEach(input => {
    if (input.closest('.password-visibility')) return;
    const wrapper = document.createElement('span');
    wrapper.className = 'password-visibility';
    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(input);
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'password-visibility__toggle';
    button.setAttribute('aria-controls', input.id);
    button.setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-label', 'Show ' + (input.labels?.[0]?.textContent.trim() || 'password'));
    button.innerHTML = '<i class="fa-regular fa-eye" aria-hidden="true"></i>';
    button.addEventListener('click', () => {
      const visible = input.type === 'password';
      input.type = visible ? 'text' : 'password';
      button.setAttribute('aria-pressed', String(visible));
      button.setAttribute('aria-label', (visible ? 'Hide ' : 'Show ') + (input.labels?.[0]?.textContent.trim() || 'password'));
      button.innerHTML = visible
        ? '<i class="fa-regular fa-eye-slash" aria-hidden="true"></i>'
        : '<i class="fa-regular fa-eye" aria-hidden="true"></i>';
      input.focus({ preventScroll: true });
    });
    wrapper.appendChild(button);
  });
});
