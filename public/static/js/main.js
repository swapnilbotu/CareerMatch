document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('form').forEach(form => {
    form.addEventListener('submit', event => {
      if (!form.checkValidity()) {
        event.preventDefault();
        event.stopPropagation();
      }
      form.classList.add('was-validated');
    });
  });
  document.querySelectorAll('input[name="zip_code"]').forEach(input => {
    input.addEventListener('input', () => {
      input.value = input.value.replace(/[^0-9]/g, '').slice(0, 5);
    });
  });
  const chatForm = document.getElementById('chatForm');
  if (chatForm) chatForm.addEventListener('submit', () => {
    if (!chatForm.checkValidity()) return;
    const button = chatForm.querySelector('button[type="submit"]');
    button.disabled = true;
    button.textContent = 'Sending…';
  });
});
