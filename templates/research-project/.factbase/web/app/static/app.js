document.addEventListener('change', event => {
  const field = event.target;
  if (field.matches('select[data-submit]')) field.form.requestSubmit();
});

async function references(path, query) {
  const response = await fetch(`${path}?${query}`);
  if (!response.ok) throw new Error();
  return response.json();
}

function referenceLink({id, name, rev, url}) {
  const link = document.createElement('a');
  link.href = url;
  link.title = `${id}#${rev}`;
  link.textContent = name;
  return link;
}

document.querySelectorAll('details[data-references]').forEach(chapter => {
  chapter.ontoggle = async function load() {
    if (!chapter.open) return;
    const mentions = chapter.querySelectorAll('[data-crite]');
    chapter.ontoggle = null;
    if (!mentions.length) return;
    const targets = new Map();
    try {
      let offset = 0;
      while (offset !== null) {
        const page = await references(chapter.dataset.references, `limit=1000&offset=${offset}`);
        for (const item of page.items) targets.set(item.id, item);
        offset = page.next_offset;
      }
    } catch {
      chapter.ontoggle = load;
      for (const mark of mentions) mark.textContent = `${mark.dataset.crite}（加载失败，重新展开重试）`;
      return;
    }
    for (const mark of mentions) {
      const item = targets.get(mark.dataset.crite);
      if (item?.url) mark.replaceWith(referenceLink(item));
      else mark.textContent = `${mark.dataset.crite}（未解析）`;
    }
  };
});

document.querySelectorAll('button[data-references]').forEach(button => {
  button.onclick = async () => {
    button.disabled = true;
    button.textContent = '加载中…';
    try {
      const {items, next_offset} = await references(button.dataset.references, `direction=in&limit=100&offset=${button.dataset.offset}`);
      for (const item of items) button.before(referenceLink(item));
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
