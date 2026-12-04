const USERS = 'http://localhost:8001';
const TASKS = 'http://localhost:8002';
const NOTIFY = 'http://localhost:8003';

const STATUS_LABEL = { new: 'Новая', in_progress: 'В работе', on_review: 'На проверке', done: 'Готово' };
const NEXT = { new: 'in_progress', in_progress: 'on_review', on_review: 'done' };

let users = [], projects = [], tasks = [];

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"]/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'
  }[c]));
}

async function call(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) throw new Error((await res.text()) || res.status);
  return res.status === 204 ? null : res.json();
}

function fillSelect(id, items, placeholder) {
  const el = document.getElementById(id);
  const cur = el.value;
  el.innerHTML =
    (placeholder ? `<option value="">${esc(placeholder)}</option>` : '') +
    items.map(i => `<option value="${i.v}">${esc(i.t)}</option>`).join('');
  if (cur) el.value = cur;
}

async function loadAll() {
  try {
    users = await call(USERS + '/users');
    projects = await call(TASKS + '/projects');
    tasks = await call(TASKS + '/tasks');
    render();
    loadNotifications();
  } catch (e) {
    document.getElementById('tasks').innerHTML =
      '<p class="muted">Сервисы недоступны: ' + esc(e.message) + '</p>';
  }
}

function render() {
  document.getElementById('users').innerHTML = users.map(u =>
    `<li><b>#${u.id}</b> ${esc(u.name)} — ${u.role === 'manager' ? 'менеджер' : 'разработчик'}</li>`
  ).join('');

  fillSelect('t-project', projects.map(p => ({ v: p.id, t: p.name })), 'проект…');
  fillSelect('t-assignee', users.map(u => ({ v: u.id, t: u.name })), 'исполнитель…');
  fillSelect('n-user', users.map(u => ({ v: u.id, t: '#' + u.id + ' ' + u.name })), null);

  document.getElementById('projects').innerHTML = projects.map(p =>
    `<li><b>${esc(p.name)}</b> — ${esc(p.description || '')}</li>`
  ).join('');

  const box = document.getElementById('tasks');
  if (!tasks.length) {
    box.innerHTML = '<p class="muted">Задач пока нет. Создайте проект и первую задачу.</p>';
    return;
  }
  box.innerHTML = tasks.map(t => {
    const a = users.find(u => u.id === t.assignee_id);
    const atts = t.attachments || [];
    const next = NEXT[t.status];
    return `<div class="task">
      <div class="row"><b>${esc(t.title)}</b>
        <span class="badge s-${t.status}">${STATUS_LABEL[t.status]}</span></div>
      <div class="muted">Проект: ${esc((projects.find(p => p.id === t.project_id) || {}).name || '—')}
        · Исполнитель: ${a ? esc(a.name) : 'не назначен'} · Дедлайн: ${esc(t.deadline || '—')}</div>
      ${t.description ? `<div>${esc(t.description)}</div>` : ''}
      <div class="row">
        ${next ? `<button onclick="setStatus(${t.id},'${next}')">→ ${STATUS_LABEL[next]}</button>`
               : '<span class="muted">Завершена ✔</span>'}
        <label class="filelabel">📎 Прикрепить файл
          <input type="file" onchange="uploadAttachment(${t.id}, this)"/></label>
      </div>
      ${atts.length ? `<div class="files">Файлы: ${atts.map(f => esc(f.filename)).join(', ')}</div>` : ''}
    </div>`;
  }).join('');
}

async function loadNotifications() {
  const uid = document.getElementById('n-user').value;
  if (!uid) return;
  try {
    const list = await call(`${NOTIFY}/notifications/user/${uid}`);
    document.getElementById('notifications').innerHTML = list.length
      ? list.slice().reverse().map(n =>
          `<li>${esc(n.text)}<br/><span class="muted">${new Date(n.created_at).toLocaleString()}</span></li>`
        ).join('')
      : '<li class="muted">Пока пусто</li>';
  } catch (e) {
    document.getElementById('notifications').innerHTML = '<li class="muted">Сервис уведомлений недоступен</li>';
  }
}

async function createUser() {
  const name = document.getElementById('u-name').value.trim();
  if (!name) return alert('Введите имя');
  await call(USERS + '/users', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, role: document.getElementById('u-role').value })
  });
  document.getElementById('u-name').value = '';
  await loadAll();
}

async function createProject() {
  const name = document.getElementById('p-name').value.trim();
  if (!name) return alert('Введите название проекта');
  await call(TASKS + '/projects', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      name,
      description: document.getElementById('p-desc').value,
      owner_id: users[0] ? users[0].id : null
    })
  });
  document.getElementById('p-name').value = '';
  document.getElementById('p-desc').value = '';
  await loadAll();
}

async function createTask() {
  const title = document.getElementById('t-title').value.trim();
  if (!title) return alert('Введите название задачи');
  const body = {
    project_id: +document.getElementById('t-project').value,
    title,
    description: document.getElementById('t-desc').value,
    deadline: document.getElementById('t-deadline').value || null,
    assignee_id: +document.getElementById('t-assignee').value || null
  };
  if (!body.project_id) return alert('Сначала создайте проект');
  await call(TASKS + '/tasks', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });
  ['t-title', 't-desc', 't-deadline'].forEach(id => document.getElementById(id).value = '');
  await loadAll();
}

async function setStatus(taskId, next) {
  await call(`${TASKS}/tasks/${taskId}/status`, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ new_status: next })
  });
  await loadAll();
}

async function uploadAttachment(taskId, input) {
  if (!input.files.length) return;
  const fd = new FormData();
  fd.append('file', input.files[0]);
  try {
    await call(`${TASKS}/tasks/${taskId}/attachment`, { method: 'POST', body: fd });
    await loadAll();
  } catch (e) {
    alert('Ошибка загрузки файла: ' + e.message);
  }
}

loadAll();
setInterval(loadNotifications, 5000);
