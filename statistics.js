'use strict';

(async () => {
  if (!['http:', 'https:'].includes(location.protocol)) return;

  const api = (path, data) => fetch(`api/${path}`, data === undefined ? { cache: 'no-store' } : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });

  let session;
  try {
    const response = await api('admin/session');
    if (!response.ok) return;
    session = await response.json();
  } catch {
    return;
  }

  const page = document.body.dataset.page === 'case'
    ? document.getElementById('case-content')?.dataset.project
    : 'home';
  if (page) {
    const track = event => api('visit', { page, event }).catch(() => {});
    track('view');
    setInterval(() => {
      if (!document.hidden) track('presence');
    }, 60_000);
    window.addEventListener('pageshow', event => {
      if (event.persisted) track('view');
    });
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) track('presence');
    });
  }

  const trigger = document.getElementById('statistics-trigger');
  if (!session.enabled || !trigger) return;

  const dialog = document.createElement('dialog');
  dialog.className = 'statistics-dialog';
  dialog.setAttribute('aria-labelledby', 'statistics-title');
  dialog.innerHTML = `
    <header class="statistics-header">
      <h2 id="statistics-title">Статистика сайту</h2>
      <button class="icon-button" id="statistics-close" type="button" aria-label="Закрити статистику">×</button>
    </header>
    <p class="statistics-message" role="status"></p>
    <form class="statistics-login" hidden>
      <label>Пароль адміністратора
        <input type="password" name="password" autocomplete="current-password" maxlength="512" required>
      </label>
      <button class="button primary" type="submit">Увійти</button>
    </form>
    <div class="statistics-dashboard" hidden>
      <div class="statistics-controls">
        <label>Період
          <select class="statistics-period">
            <option value="day">Останні 24 години</option>
            <option value="week">Останні 7 днів</option>
            <option value="all">Увесь час</option>
          </select>
        </label>
        <button class="button secondary" data-action="refresh" type="button">Оновити</button>
        <button class="button secondary" data-action="logout" type="button">Вийти</button>
      </div>
      <dl class="statistics-metrics">
        <div><dt>Активні за 5 хв</dt><dd data-value="active">—</dd></div>
        <div><dt>Унікальні браузери</dt><dd data-value="visitors">—</dd></div>
        <div><dt>Перегляди</dt><dd data-value="views">—</dd></div>
        <div><dt>Завантаження файлів</dt><dd data-value="downloads">—</dd></div>
      </dl>
      <h3>Популярні кейси</h3>
      <ol class="statistics-popular"></ol>
      <p class="statistics-empty" hidden>За цей період переглядів кейсів ще немає.</p>
    </div>`;
  document.body.append(dialog);
  const form = dialog.querySelector('form');
  const password = form.elements.password;
  const login = form.querySelector('button');
  const dashboard = dialog.querySelector('.statistics-dashboard');
  const message = dialog.querySelector('.statistics-message');
  const period = dialog.querySelector('.statistics-period');
  const refresh = dialog.querySelector('[data-action="refresh"]');
  const logout = dialog.querySelector('[data-action="logout"]');
  const number = new Intl.NumberFormat('uk-UA');
  let signedIn = session.signedIn;
  let requestId = 0;

  function promptPassword(text = '') {
    requestId++;
    signedIn = false;
    dashboard.hidden = true;
    form.hidden = false;
    message.textContent = text;
    password.focus();
  }

  async function loadStats() {
    const current = ++requestId;
    form.hidden = true;
    dashboard.hidden = false;
    dashboard.setAttribute('aria-busy', 'true');
    message.textContent = 'Оновлення статистики…';
    try {
      const response = await api(`admin/stats?period=${period.value}`);
      if (current !== requestId) return;
      if (response.status === 401) {
        promptPassword('Увійдіть, щоб переглянути статистику.');
        return;
      }
      if (!response.ok) throw new Error('Statistics unavailable');
      const data = await response.json();
      if (current !== requestId) return;
      const list = dialog.querySelector('.statistics-popular');
      list.replaceChildren();
      for (const cell of dashboard.querySelectorAll('[data-value]')) {
        cell.textContent = number.format(data[cell.dataset.value]);
      }
      for (const [slug, count] of data.popular) {
        const project = window.PROJECTS.find(item => item.slug === slug);
        if (!project) continue;
        const item = document.createElement('li');
        const link = document.createElement('a');
        link.href = `case.html?project=${encodeURIComponent(slug)}`;
        link.textContent = project.title;
        const total = document.createElement('span');
        total.textContent = number.format(count);
        item.append(link, total);
        list.append(item);
      }
      dialog.querySelector('.statistics-empty').hidden = Boolean(list.children.length);
      message.textContent = '';
    } catch {
      if (current === requestId) message.textContent = 'Не вдалося оновити статистику. Спробуйте ще раз.';
    } finally {
      if (current === requestId) dashboard.removeAttribute('aria-busy');
    }
  }

  trigger.hidden = false;
  trigger.addEventListener('click', () => {
    dialog.showModal();
    if (signedIn) loadStats();
    else promptPassword();
  });
  dialog.querySelector('#statistics-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    password.value = '';
    trigger.focus();
  });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    login.disabled = true;
    try {
      const response = await api('admin/login', { password: password.value });
      if (response.ok) {
        signedIn = true;
        password.value = '';
        if (dialog.open) {
          await loadStats();
          period.focus();
        }
      } else {
        promptPassword(response.status === 429 ? 'Забагато спроб. Зачекайте хвилину.' : 'Невірний пароль.');
        password.select();
      }
    } catch {
      message.textContent = 'Сервер недоступний. Спробуйте ще раз.';
    } finally {
      login.disabled = false;
    }
  });
  refresh.addEventListener('click', loadStats);
  period.addEventListener('change', loadStats);
  logout.addEventListener('click', async () => {
    logout.disabled = true;
    try {
      const response = await api('admin/logout', {});
      if (!response.ok) throw new Error('Logout failed');
      promptPassword('Ви вийшли.');
    } catch {
      message.textContent = 'Не вдалося вийти. Спробуйте ще раз.';
    } finally {
      logout.disabled = false;
    }
  });
})();
