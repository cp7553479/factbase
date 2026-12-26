document.addEventListener('change', event => {
  const field = event.target;
  if (field.matches('select[data-submit]')) field.form.requestSubmit();
});

async function cites(path, query) {
  const response = await fetch(`${path}?${query}`);
  if (!response.ok) throw new Error();
  return response.json();
}

function citeLink({id, 'rdfs:label': name, rev, url}) {
  const link = document.createElement('a');
  link.href = url;
  link.title = `${id}#${rev}`;
  link.textContent = name;
  return link;
}

document.querySelectorAll('details[data-cite]').forEach(chapter => {
  chapter.ontoggle = async function load() {
    if (!chapter.open) return;
    const mentions = chapter.querySelectorAll('[data-cite]');
    chapter.ontoggle = null;
    if (!mentions.length) return;
    const targets = new Map();
    try {
      let offset = 0;
      while (offset !== null) {
        const page = await cites(chapter.dataset.cite, `limit=1000&offset=${offset}`);
        for (const item of page.items) targets.set(item.id, item);
        offset = page.next_offset;
      }
    } catch {
      chapter.ontoggle = load;
      for (const mark of mentions) mark.textContent = `${mark.dataset.cite}（加载失败，重新展开重试）`;
      return;
    }
    for (const mark of mentions) {
      const item = targets.get(mark.dataset.cite);
      if (item?.url) mark.replaceWith(citeLink(item));
      else mark.textContent = `${mark.dataset.cite}（未解析）`;
    }
  };
});

document.querySelectorAll('button[data-cite]').forEach(button => {
  button.onclick = async () => {
    button.disabled = true;
    button.textContent = '加载中…';
    try {
      const {items, next_offset} = await cites(button.dataset.cite, `direction=in&limit=100&offset=${button.dataset.offset}`);
      for (const item of items) button.before(citeLink(item));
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
