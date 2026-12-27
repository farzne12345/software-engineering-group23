// آدرس API بک‌اند Flask (فرانت‌اند از همان سرور سرو می‌شود)
const API_URL = '/api/tasks';
const REQUEST_TIMEOUT_MS = 15000;

// ترجمهٔ پیام‌های خطای اعتبارسنجی سرور برای نمایش دقیق‌تر به کاربر
const SERVER_ERRORS = {
  'Title cannot be empty': 'عنوان وظیفه نمی‌تواند خالی باشد.',
  'Title must be at most 100 characters': 'عنوان وظیفه حداکثر ۱۰۰ کاراکتر می‌تواند باشد.',
  'Description must be at most 250 characters': 'توضیحات حداکثر ۲۵۰ کاراکتر می‌تواند باشد.',
  'Description must be text': 'توضیحات باید متن باشد.',
  'Invalid JSON body': 'قالب اطلاعات ارسالی نامعتبر است.',
  "'done' must be true or false": 'وضعیت وظیفه نامعتبر است.',
  'Title contains invalid characters': 'عنوان وظیفه شامل نویسه‌های نامعتبر است.',
  'Description contains invalid characters': 'توضیحات شامل نویسه‌های نامعتبر است.',
  'Request body too large': 'حجم اطلاعات ارسالی بیش از حد مجاز است.'
};

document.addEventListener('DOMContentLoaded', () => {
  const $ = id => document.getElementById(id);
  const form = $('taskForm'), title = $('taskTitle'), description = $('taskDesc');
  const submit = form.querySelector('button[type="submit"]');
  const feed = $('tasksContainer');
  let tasks = [], loaded = false, fetching = false, saving = false, toastTimer, editingKey = null;
  const digits = value => String(value).replace(/\d/g, d => '۰۱۲۳۴۵۶۷۸۹'[d]);

  function notify(message, error = false) {
    clearTimeout(toastTimer);
    $('toastMsg').textContent = message;
    $('toast').style.maxWidth = 'calc(100vw - 2rem)';
    $('toastIcon').textContent = error ? '!' : '✓';
    $('toastIcon').className = 'w-5 h-5 rounded-full flex items-center justify-center shrink-0 ' + (error ? 'bg-rose-500/20 text-rose-300' : 'bg-emerald-500/20 text-emerald-300');
    $('toast').classList.remove('opacity-0', '-translate-y-24');
    toastTimer = setTimeout(() => $('toast').classList.add('opacity-0', '-translate-y-24'), 5500);
  }

  function validate() {
    const valid = title.value.trim().length > 0;
    $('titleError').classList.toggle('hidden', valid);
    $('titleError').classList.toggle('flex', !valid);
    title.setAttribute('aria-invalid', String(!valid));
    title.style.borderColor = valid ? '' : '#f43f5e';
    return valid;
  }
  title.addEventListener('input', validate);
  title.addEventListener('blur', validate);
  description.addEventListener('input', () => {
    $('charCount').textContent = digits(description.value.length) + ' / ۲۵۰';
  });

  // Keep the timeout active while reading the response body as well.
  async function request(options = {}, path = '') {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
    try {
      const response = await fetch(API_URL + path, {
        ...options, headers: { Accept: 'application/json', ...options.headers },
        signal: controller.signal, cache: 'no-store'
      });
      if (!response.ok) {
        let serverMessage = '';
        try { serverMessage = (await response.json()).error || ''; } catch (e) { /* بدنهٔ خطا JSON نیست */ }
        let failure;
        if (response.status === 404) failure = new Error('این وظیفه دیگر وجود ندارد. فهرست به‌روزرسانی می‌شود.');
        else if (response.status === 400 || response.status === 413) failure = new Error(SERVER_ERRORS[serverMessage] || 'اطلاعات واردشده نامعتبر است.');
        else failure = new Error('پاسخ ناموفق سرور (' + response.status + ').');
        failure.status = response.status;
        throw failure;
      }
      if (options.method === 'POST' && ![200, 201].includes(response.status)) {
        throw new Error('پاسخ ثبت وظیفه معتبر نیست.');
      }
      if (response.status === 204) return null;
      try { return await response.json(); }
      catch (error) {
        if (error.name === 'AbortError') throw error;
        throw new Error('پاسخ سرور باید JSON معتبر باشد.');
      }
    } catch (error) {
      if (error.name === 'AbortError') {
        const timeout = new Error('مهلت اتصال تمام شد. فهرست برای اطمینان از وضعیت واقعی به‌روزرسانی می‌شود.');
        timeout.timeout = true;
        throw timeout;
      }
      if (error instanceof TypeError) throw new Error('ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.');
      throw error;
    } finally { clearTimeout(timer); }
  }

  function validTask(task) {
    return task && typeof task === 'object' &&
      ((typeof task.id === 'number' && Number.isFinite(task.id)) || (typeof task.id === 'string' && task.id.trim())) &&
      typeof task.title === 'string' && task.title.trim() &&
      (task.done == null || typeof task.done === 'boolean') &&
      (task.description == null || typeof task.description === 'string') &&
      typeof task.created_at === 'string' && task.created_at.trim();
  }
  function dateLabel(value) {
    // Persian formatted backend timestamps are already display-ready.
    if (!/^\d{4}-\d{2}-\d{2}T/.test(value)) return value;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat('fa-IR', {
      year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
    }).format(date);
  }
  function element(tag, className, value) {
    const node = document.createElement(tag);
    node.className = className;
    if (value !== undefined) node.textContent = value;
    return node;
  }
  const ICONS = {
    edit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17 3a2.83 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"/></svg>',
    check: '<svg class="icon-draw" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 13l4 4L19 7"/></svg>',
    close: '<svg class="icon-draw" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6M14 11v6"/></svg>'
  };
  const pending = new Set();
  const confirmTimers = new WeakMap();
  const cardOf = id => [...feed.children].find(el => el.dataset.id === String(id));

  function paint(article, task) {
    const done = !!task.done;
    const busy = pending.has(String(task.id));
    article.classList.toggle('is-done', done);
    article.setAttribute('aria-busy', String(busy));
    const status = article.querySelector('[data-role="status"]');
    status.textContent = done ? 'انجام‌شده' : 'انجام‌نشده';
    status.className = 'inline-flex items-center text-xs font-semibold border rounded-full px-3 py-1 transition-colors ' +
      (done ? 'text-emerald-800 bg-emerald-50 border-emerald-200' : 'text-amber-800 bg-amber-50 border-amber-200');
    const toggle = article.querySelector('[data-role="toggle"]');
    const label = done ? 'بازگرداندن به حالت انجام‌نشده' : 'علامت‌گذاری به‌عنوان انجام‌شده';
    toggle.className = 'task-btn ' + (done ? 'task-btn--undo' : 'task-btn--done');
    toggle.innerHTML = done ? ICONS.close : ICONS.check;
    toggle.setAttribute('aria-label', label);
    toggle.title = label;
    article.querySelectorAll('.task-btn').forEach(button => { button.disabled = busy; });
  }
  function syncCard(task) {
    const article = cardOf(task.id);
    if (article) paint(article, task);
  }
  function card(task) {
    const article = element('article', 'task-card glass-card rounded-3xl p-5 sm:p-6 shadow-glass hover:shadow-glass-hover transition-shadow flex items-center gap-3 sm:gap-4');
    article.dataset.id = String(task.id);
    const body = element('div', 'flex-1 min-w-0');
    const top = element('div', 'task-top flex flex-wrap items-center justify-between gap-3 mb-4');
    const id = element('span', 'text-xs font-semibold tracking-wide text-indigo-600 bg-indigo-50 border border-indigo-100 rounded-lg px-2.5 py-1', '#TSK-' + task.id);
    id.dir = 'ltr';
    const status = element('span', '');
    status.dataset.role = 'status';
    top.append(id, status);
    const heading = element('h3', 'task-title text-base font-bold text-slate-900 leading-relaxed', task.title);
    heading.dir = 'auto';
    const desc = element('p', 'text-sm leading-7 mt-2 whitespace-pre-wrap ' + (task.description?.trim() ? 'text-slate-600' : 'text-slate-400'), task.description?.trim() || 'بدون توضیحات');
    desc.dir = 'auto';
    const time = element('time', 'block text-xs text-slate-500');
    time.textContent = dateLabel(task.created_at);
    if (/^\d{4}-\d{2}-\d{2}T/.test(task.created_at) && !Number.isNaN(Date.parse(task.created_at))) time.dateTime = task.created_at;
    const bottom = element('div', 'mt-5 pt-3 border-t border-slate-100 flex flex-wrap gap-2 items-center');
    bottom.append(element('span', 'text-xs text-slate-400', 'تاریخ ثبت'), time);
    const collapse = element('div', 'task-collapse');
    const inner = document.createElement('div');
    inner.append(desc, bottom);
    collapse.append(inner);
    body.append(top, heading, collapse);

    const actions = element('div', 'flex items-center gap-2 shrink-0');
    const del = element('button', 'task-btn task-btn--delete');
    del.type = 'button';
    del.dataset.role = 'delete';
    del.innerHTML = ICONS.trash;
    del.setAttribute('aria-label', 'حذف وظیفه');
    del.title = 'حذف وظیفه';
    const toggle = element('button', 'task-btn');
    toggle.type = 'button';
    toggle.dataset.role = 'toggle';
    const edit = element('button', 'task-btn task-btn--edit');
    edit.type = 'button';
    edit.dataset.role = 'edit';
    edit.innerHTML = ICONS.edit;
    edit.setAttribute('aria-label', 'ویرایش وظیفه');
    edit.title = 'ویرایش وظیفه';
    actions.append(del, edit, toggle);

    article.append(body, actions);
    paint(article, task);
    return article;
  }
  function render() {
    editingKey = null; // رندر کل فهرست فرم ویرایش باز را حذف می‌کند
    feed.replaceChildren(...tasks.map(card));
    updateStats();
  }
  function updateStats() {
    $('statTotalBadge').textContent = loaded ? digits(tasks.length) : '—';
    $('emptyState').classList.toggle('hidden', !loaded || tasks.length > 0);
  }
  function controls() { submit.disabled = saving || fetching || !loaded; }
  async function load() {
    if (fetching || saving) return;
    fetching = true;
    controls();
    $('loadingState').hidden = false;
    $('fetchError').hidden = true;
    feed.setAttribute('aria-busy', 'true');
    try {
      const data = await request();
      if (!Array.isArray(data) || !data.every(validTask) || new Set(data.map(t => String(t.id))).size !== data.length) {
        throw new Error('ساختار فهرست دریافتی از سرور معتبر نیست.');
      }
      tasks = data;
      loaded = true;
      render();
    } catch (error) {
      $('fetchError').hidden = false;
      notify(error.message, true);
    } finally {
      fetching = false;
      $('loadingState').hidden = true;
      feed.setAttribute('aria-busy', 'false');
      controls();
    }
  }
  async function toggleTask(task) {
    const key = String(task.id);
    if (pending.has(key)) return;
    const next = !task.done;
    pending.add(key);
    syncCard(task);
    let ok = false;
    try {
      const updated = await request({ method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ done: next }) }, '/' + encodeURIComponent(key));
      if (!validTask(updated) || String(updated.id) !== key || updated.done !== next) {
        throw new Error('پاسخ به‌روزرسانی وظیفه معتبر نیست.');
      }
      const current = tasks.find(item => String(item.id) === key);
      if (current) current.done = !!updated.done;
      ok = true;
      notify(updated.done ? 'وظیفه به‌عنوان انجام‌شده ثبت شد.' : 'وظیفه به حالت انجام‌نشده برگشت.');
    } catch (error) {
      notify(error.message, true);
      if (error.status === 404 || error.timeout) setTimeout(load, 0);
    }
    finally {
      pending.delete(key);
      const current = tasks.find(item => String(item.id) === key);
      if (current) syncCard(current);
    }
    if (ok) {
      const button = cardOf(key)?.querySelector('[data-role="toggle"]');
      if (button) {
        button.classList.add('btn-pop');
        setTimeout(() => button.classList.remove('btn-pop'), 450);
      }
    }
  }

  function resetDelete(button) {
    clearTimeout(confirmTimers.get(button));
    confirmTimers.delete(button);
    button.className = 'task-btn task-btn--delete';
    button.innerHTML = ICONS.trash;
    button.setAttribute('aria-label', 'حذف وظیفه');
  }
  function removeCard(article) {
    return new Promise(resolve => {
      article.style.height = article.offsetHeight + 'px';
      article.style.overflow = 'hidden';
      void article.offsetHeight;
      article.classList.add('is-removing');
      article.style.height = '0px';
      article.style.paddingTop = article.style.paddingBottom = '0px';
      if (article.previousElementSibling) article.style.marginTop = '0px';
      else article.style.marginBottom = '-0.875rem';
      setTimeout(() => { article.remove(); resolve(); }, 380);
    });
  }
  async function deleteTask(task, button) {
    const key = String(task.id);
    if (pending.has(key)) return;
    if (!confirmTimers.has(button)) {
      button.className = 'task-btn task-btn--confirm';
      button.textContent = 'حذف شود؟';
      button.setAttribute('aria-label', 'تأیید حذف وظیفه');
      confirmTimers.set(button, setTimeout(() => resetDelete(button), 3500));
      return;
    }
    resetDelete(button);
    pending.add(key);
    syncCard(task);
    try {
      await request({ method: 'DELETE' }, '/' + encodeURIComponent(key));
      tasks = tasks.filter(item => String(item.id) !== key);
      pending.delete(key);
      const article = cardOf(key);
      if (article) await removeCard(article);
      updateStats();
      notify('وظیفه حذف شد.');
    } catch (error) {
      pending.delete(key);
      syncCard(task);
      notify(error.message, true);
      if (error.status === 404 || error.timeout) setTimeout(load, 0);
    }
  }

  // ---------- ویرایش وظیفه (اسپرینت ۲) ----------
  const FIELD_CLASS = 'w-full px-4 py-2.5 rounded-2xl bg-slate-50/70 border border-slate-200 text-sm focus:outline-none focus:bg-white focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 transition-all placeholder:text-slate-400';
  function leaveEdit(key) {
    editingKey = null;
    const article = cardOf(key);
    const task = tasks.find(item => String(item.id) === String(key));
    if (!article) return;
    const fresh = card(task);
    article.replaceWith(fresh);
    fresh.querySelector('[data-role="edit"]')?.focus();
  }
  function startEdit(task, article) {
    const key = String(task.id);
    if (pending.has(key)) return;
    if (editingKey) { notify('ابتدا ویرایش جاری را ذخیره یا لغو کنید.', true); return; }
    editingKey = key;

    const form = element('form', 'flex-1 min-w-0 space-y-3');
    form.noValidate = true;
    form.setAttribute('aria-label', 'ویرایش وظیفه');

    const titleLabel = element('label', 'block text-xs font-bold text-slate-700 mb-1.5', 'عنوان وظیفه ');
    titleLabel.append(element('span', 'text-rose-500', '*'));
    const titleInput = element('input', FIELD_CLASS);
    titleInput.type = 'text';
    titleInput.maxLength = 100;
    titleInput.value = task.title;
    titleInput.autocomplete = 'off';
    titleInput.dir = 'auto';
    titleInput.id = 'editTitle-' + key;
    titleInput.setAttribute('aria-invalid', 'false');
    titleInput.setAttribute('aria-describedby', 'editError-' + key);
    titleLabel.htmlFor = titleInput.id;
    const errBox = element('div', 'text-xs text-rose-500 font-medium mt-2 bg-rose-50/70 border border-rose-100 p-2.5 rounded-xl', 'عنوان وظیفه نمی‌تواند خالی باشد.');
    errBox.id = 'editError-' + key;
    errBox.setAttribute('role', 'alert');
    errBox.hidden = true;
    const titleWrap = element('div', '');
    titleWrap.append(titleLabel, titleInput, errBox);

    const descLabel = element('label', 'block text-xs font-bold text-slate-700 mb-1.5', 'توضیحات تکمیلی (اختیاری)');
    const descInput = element('textarea', FIELD_CLASS + ' resize-none');
    descInput.rows = 3;
    descInput.maxLength = 250;
    descInput.value = task.description || '';
    descInput.dir = 'auto';
    descInput.id = 'editDesc-' + key;
    descLabel.htmlFor = descInput.id;
    const descWrap = element('div', '');
    descWrap.append(descLabel, descInput);

    const row = element('div', 'flex items-center justify-end gap-2 pt-1');
    const cancel = element('button', 'px-4 py-2 rounded-xl bg-slate-100 text-slate-600 text-sm font-bold hover:bg-slate-200 transition-colors cursor-pointer', 'انصراف');
    cancel.type = 'button';
    const save = element('button', 'px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-bold hover:bg-brand-700 transition-colors cursor-pointer', 'ذخیره تغییرات');
    save.type = 'submit';
    row.append(cancel, save);
    form.append(titleWrap, descWrap, row);

    let busy = false;
    titleInput.addEventListener('input', () => {
      const ok = titleInput.value.trim().length > 0;
      errBox.hidden = ok;
      titleInput.setAttribute('aria-invalid', String(!ok));
    });
    form.addEventListener('keydown', event => { if (event.key === 'Escape' && !busy) leaveEdit(key); });
    cancel.addEventListener('click', () => { if (!busy) leaveEdit(key); });
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (busy) return;
      const newTitle = titleInput.value.trim();
      if (!newTitle) {
        errBox.hidden = false;
        titleInput.setAttribute('aria-invalid', 'true');
        titleInput.focus();
        return;
      }
      busy = true;
      save.disabled = cancel.disabled = true;
      titleInput.readOnly = descInput.readOnly = true;
      save.textContent = 'در حال ذخیره…';
      try {
        const updated = await request({ method: 'PUT', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title: newTitle, description: descInput.value.trim() }) }, '/' + encodeURIComponent(key));
        if (!validTask(updated) || String(updated.id) !== key) throw new Error('پاسخ ویرایش وظیفه معتبر نیست.');
        tasks = tasks.map(item => String(item.id) === key ? updated : item);
        leaveEdit(key);
        notify('وظیفه با موفقیت ویرایش شد.');
      } catch (error) {
        notify(error.message, true);
        busy = false;
        save.disabled = cancel.disabled = false;
        titleInput.readOnly = descInput.readOnly = false;
        save.textContent = 'ذخیره تغییرات';
        if (error.status === 404) setTimeout(load, 0);
      }
    });

    article.classList.remove('is-done');
    article.classList.add('is-editing');
    article.replaceChildren(form);
    titleInput.focus();
    titleInput.setSelectionRange(titleInput.value.length, titleInput.value.length);
  }
  feed.addEventListener('click', event => {
    const button = event.target.closest('button[data-role]');
    if (!button || button.disabled) return;
    const article = button.closest('.task-card');
    const task = article && tasks.find(item => String(item.id) === article.dataset.id);
    if (!task) return;
    if (button.dataset.role === 'toggle') toggleTask(task);
    else if (button.dataset.role === 'edit') startEdit(task, article);
    else if (button.dataset.role === 'delete') deleteTask(task, button);
  });
  $('retryBtn').addEventListener('click', load);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (!validate()) { title.focus(); return; }
    if (saving || fetching || !loaded) return;
    if (editingKey) { notify('ابتدا ویرایش جاری را ذخیره یا لغو کنید.', true); return; }
    saving = true;
    controls();
    form.setAttribute('aria-busy', 'true');
    title.readOnly = description.readOnly = true;
    const label = submit.querySelector('span');
    label.textContent = 'در حال ثبت…';
    try {
      const task = await request({ method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: title.value.trim(), description: description.value.trim() }) });
      if (!validTask(task)) throw new Error('پاسخ ثبت کامل نیست. پیش از ارسال دوباره، فهرست را بازخوانی کنید.');
      tasks = [task, ...tasks.filter(item => String(item.id) !== String(task.id))];
      render();
      form.reset();
      $('charCount').textContent = '۰ / ۲۵۰';
      title.setAttribute('aria-invalid', 'false');
      notify('وظیفه جدید با موفقیت ثبت شد.');
      title.focus();
    } catch (error) {
      notify(error.message, true);
      // اگر پاسخ نرسید، ممکن است وظیفه ثبت شده باشد؛ فهرست را بازخوانی می‌کنیم تا ثبت تکراری پیش نیاید
      if (error.timeout) setTimeout(load, 0);
    }
    finally {
      saving = false;
      controls();
      title.readOnly = description.readOnly = false;
      form.setAttribute('aria-busy', 'false');
      label.textContent = 'ثبت وظیفه جدید';
    }
  });
  load();
});
