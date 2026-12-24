document.addEventListener('change', event => {
  const field = event.target;
  if (field.matches('select[data-submit]')) field.form.requestSubmit();
});
