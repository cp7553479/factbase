document.addEventListener('change', event => {
  const field = event.target;
  if (field.matches('select[data-submit]')) field.form.requestSubmit();
});

document.querySelectorAll('button[data-references]').forEach(button => {
  button.onclick = async () => {
    button.disabled = true;
    button.textContent = '加载中…';
    try {
      const response = await fetch(`${button.dataset.references}?direction=in&limit=100&offset=${button.dataset.offset}`);
      if (!response.ok) throw new Error();
      const {items, next_offset} = await response.json();
      for (const {id, name, rev, url} of items) {
        const link = document.createElement('a');
        link.href = url;
        link.title = `${id}#${rev}`;
        link.textContent = name;
        button.before(link);
      }
      if (next_offset === null) button.remove();
      else {
        button.dataset.offset = next_offset;
        button.textContent = '加载更多被引用';
      }
    } catch {
      button.textContent = '加载失败，重试';
    }
    button.disabled = false;
  };
});
