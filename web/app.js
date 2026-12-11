'use strict';
const $ = id => document.getElementById(id);
const state = { csrf: '', entries: [], initialized: false, current: null, editing: null, deleting: null };
let revealTimer, idleTimer, toastTimer, lastTouch = 0, workspaceVersion = 0;
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const pointerLighting = matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)');
const copyFeedbackTimers = new Map();
const clickFeedback = matchMedia('(prefers-reduced-motion: no-preference) and (forced-colors: none)');

function playMotion(element, frames, duration) {
  for (const animation of element.getAnimations()) {
    if (animation.id === 'interface-motion') animation.cancel();
  }
  if (reducedMotion.matches) return;
  const animation = element.animate(frames, { duration, easing: 'cubic-bezier(.2,.7,.2,1)' });
  animation.id = 'interface-motion';
  return animation;
}

reducedMotion.addEventListener('change', event => {
  if (!event.matches) return;
  for (const animation of document.getAnimations()) {
    if (animation.id === 'interface-motion') animation.cancel();
  }
});

function addPointerLighting(surface) {
  let frame = 0;
  let clientX, clientY;
  function reset() {
    cancelAnimationFrame(frame);
    frame = 0;
    surface.removeAttribute('data-lit');
  }
  surface.addEventListener('pointermove', event => {
    if (!pointerLighting.matches || event.pointerType !== 'mouse') return;
    ({ clientX, clientY } = event);
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      const bounds = surface.getBoundingClientRect();
      if (!bounds.width || !bounds.height) return;
      surface.style.setProperty('--light-x', (clientX - bounds.left) + 'px');
      surface.style.setProperty('--light-y', (clientY - bounds.top) + 'px');
      surface.setAttribute('data-lit', '');
    });
  }, { passive: true });
  surface.addEventListener('pointerleave', reset);
  surface.addEventListener('pointercancel', reset);
  pointerLighting.addEventListener('change', reset);
  document.addEventListener('visibilitychange', () => { if (document.hidden) reset(); });
}
for (const surface of document.querySelectorAll('.safe-face, .directory, .identity')) addPointerLighting(surface);

document.addEventListener('pointerdown', event => {
  if (!clickFeedback.matches || event.pointerType !== 'mouse' || event.button !== 0 ||
      event.target.closest(':disabled')) return;

  const dialog = event.target.closest('dialog[open]');
  let x = event.clientX, y = event.clientY;
  if (dialog) {
    const bounds = dialog.getBoundingClientRect();
    if (x < bounds.left || x > bounds.right || y < bounds.top || y > bounds.bottom) return;
    x += dialog.scrollLeft - bounds.left - dialog.clientLeft;
    y += dialog.scrollTop - bounds.top - dialog.clientTop;
  }

  document.querySelector('.click-ripple')?.remove();
  const ripple = el('span', 'click-ripple');
  ripple.setAttribute('aria-hidden', 'true');
  ripple.style.left = x + 'px';
  ripple.style.top = y + 'px';
  (dialog || document.body).append(ripple);
  const animation = playMotion(ripple, [
    { scale: '.16', opacity: 1 },
    { scale: '.62', opacity: .8, offset: .32 },
    { scale: '1', opacity: 0 }
  ], 275);
  if (animation) animation.finished.then(() => ripple.remove(), () => ripple.remove());
  else ripple.remove();
}, { passive: true });

function resetCopyFeedback(button) {
  clearTimeout(copyFeedbackTimers.get(button));
  copyFeedbackTimers.delete(button);
  button.classList.remove('is-copied');
  button.querySelector('use').setAttribute('href', '#i-copy');
}

function el(tag, className, text) { const node = document.createElement(tag); if (className) node.className = className; if (text !== undefined) node.textContent = text; return node; }
function notify(message, error = false) {
  const host = Array.from(document.querySelectorAll('dialog[open]')).pop() || document.body;
  host.append($('toast'));
  clearTimeout(toastTimer); $('toast').textContent = message; $('toast').classList.toggle('error', error); $('toast').hidden = false;
  toastTimer = setTimeout(() => { $('toast').hidden = true; }, 4000);
}
async function api(path, body) {
  let response;
  try { response = await fetch('/api/' + path, { cache: 'no-store', ...(body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': state.csrf }, body: JSON.stringify(body) }) }); }
  catch { throw new Error('无法连接本地服务，请检查启动窗口是否仍在运行。'); }
  const data = await response.json();
  if (!response.ok) {
    if (response.status === 401 && !$('workspace').hidden) { clearWorkspace(); await connect(); }
    throw new Error(data.error || '操作未完成，请重试。');
  }
  return data;
}
async function busy(button, work, errorField) {
  if (button.disabled) return; button.disabled = true;
  try { if (errorField) errorField.textContent = ''; await work(); }
  catch (error) { if (errorField) errorField.textContent = error.message; else notify(error.message, true); }
  finally { button.disabled = false; }
}
function clearWorkspace() {
  workspaceVersion++;
  clearTimeout(idleTimer);
  for (const button of copyFeedbackTimers.keys()) resetCopyFeedback(button);
  $('toast').hidden = true;
  hidePassword();
  for (const dialog of document.querySelectorAll('dialog[open]')) dialog.close();
  $('entry-form').reset();
  $('auth-form').reset();
  $('search').value = '';
  state.entries = [];
  state.current = state.editing = state.deleting = null;
  $('records-body').replaceChildren();
  for (const id of ['detail-username', 'detail-note', 'detail-title', 'detail-icon', 'delete-description']) {
    $(id).textContent = '';
  }
  $('details').hidden = true;
  $('workspace').dataset.screen = 'list';
  $('workspace').hidden = true;
  $('lock-button').hidden = true;
  $('gate').hidden = false;
}
async function connect() {
  try {
    const status = await api('status'); state.csrf = status.csrf; state.initialized = status.initialized;
    $('auth-title').textContent = status.initialized ? '解锁密码库' : '创建密码库';
    $('auth-description').textContent = status.initialized ? '' : '主密码至少 15 个字符，遗失后无法找回。';
    $('auth-submit').textContent = status.initialized ? '解锁密码库' : '创建密码库';
    $('master').autocomplete = status.initialized ? 'current-password' : 'new-password';
    $('master').placeholder = status.initialized ? '输入主密码' : '设置主密码';
    $('master').type = 'password';
    $('toggle-master').setAttribute('aria-pressed', 'false');
    $('toggle-master').setAttribute('aria-label', '显示主密码');
    $('toggle-master').title = '显示主密码';
    $('setup-extra').hidden = status.initialized; $('confirm-master').required = !status.initialized;
    $('auth-form').hidden = false; $('auth-error').textContent = ''; $('master-strength').replaceChildren();
    if (status.unlocked) await showWorkspace();
  } catch (error) { $('auth-title').textContent = '连接遇到问题'; $('auth-description').textContent = error.message; }
}
async function showWorkspace(animateUnlock = false) {
  $('auth-form').reset(); $('auth-error').textContent = '';
  const version = workspaceVersion;
  if (!await refresh()) return;
  if (animateUnlock && !$('gate').hidden) {
    const turn = playMotion(document.querySelector('.safe-face .dial-face'), [
      { transform: 'rotate(0deg)' }, { transform: 'rotate(18deg)' }
    ], 170);
    if (turn) await turn.finished.catch(() => {});
  }
  if (version !== workspaceVersion) return;
  $('gate').hidden = true;
  $('workspace').hidden = false;
  $('lock-button').hidden = false;
  if (animateUnlock) playMotion($('workspace'), [{ opacity: .68 }, { opacity: 1 }], 160);
  scheduleIdle();
}
async function refresh(preferred = state.current) {
  const version = workspaceVersion;
  const { entries } = await api('entries');
  if (version !== workspaceVersion) return false;
  state.entries = entries;
  render(preferred);
  return true;
}
function scheduleIdle() {
  clearTimeout(idleTimer);
  if (!$('workspace').hidden) {
    idleTimer = setTimeout(() => lock(true), 600000);
    // 仅真实交互续期，后台状态轮询不会阻止自动锁定。
    if (Date.now() - lastTouch > 30000) { lastTouch = Date.now(); api('touch', {}).catch(() => {}); }
  }
}
async function lock(automatic = false) {
  clearWorkspace();
  $('gate').inert = true;
  playMotion(document.querySelector('.safe-face .dial-face'), [
    { transform: 'rotate(12deg)' }, { transform: 'rotate(0deg)' }
  ], 160);
  try {
    await api('lock', {});
    await connect();
    if (automatic) notify('已自动锁定密码库，请重新解锁。');
  } catch (error) {
    notify(error.message, true);
  } finally {
    $('gate').inert = false;
  }
}
$('auth-form').addEventListener('submit', event => { event.preventDefault(); busy($('auth-submit'), async () => {
  await api(state.initialized ? 'login' : 'initialize', { password: $('master').value, confirm: $('confirm-master').value }); await showWorkspace(true);
}, $('auth-error')); });
$('lock-button').addEventListener('click', () => busy($('lock-button'), () => lock()));
for (const event of ['pointerdown', 'keydown']) document.addEventListener(event, scheduleIdle, { passive: true });
function toggle(inputId, buttonId, label) {
  const input = $(inputId), button = $(buttonId), show = input.type === 'password';
  input.type = show ? 'text' : 'password'; button.setAttribute('aria-pressed', String(show)); button.setAttribute('aria-label', (show ? '隐藏' : '显示') + label);
  button.title = button.getAttribute('aria-label');
}
$('toggle-master').addEventListener('click', () => toggle('master', 'toggle-master', '主密码'));
$('toggle-entry').addEventListener('click', () => toggle('entry-password', 'toggle-entry', '账户密码'));

const mobileLayout = matchMedia('(max-width: 740px)');

function sameEntry(left, right) {
  return Boolean(left && right && left.website === right.website && left.username === right.username);
}

function avatar(record, index) {
  const node = el('span', 'avatar', Array.from(record.website.trim())[0]?.toUpperCase() || '·');
  node.dataset.tone = String(index % 4);
  node.setAttribute('aria-hidden', 'true');
  return node;
}

function backToList() {
  hidePassword();
  const returning = $('workspace').dataset.screen === 'detail';
  $('workspace').dataset.screen = 'list';
  if (returning && mobileLayout.matches) {
    playMotion(document.querySelector('.directory'), [
      { opacity: .65, transform: 'translateX(-12px)' }, { opacity: 1, transform: 'none' }
    ], 190);
  }
  const selected = $('records-body').querySelector('[aria-current="true"]');
  (selected || $('search')).focus();
}

function selectEntry(record, navigate = false) {
  hidePassword();
  const changed = !sameEntry(state.current, record);
  if (changed) {
    for (const button of copyFeedbackTimers.keys()) resetCopyFeedback(button);
  }
  state.current = record;
  $('details').hidden = !record;
  $('no-selection').hidden = Boolean(record);
  for (const button of $('records-body').querySelectorAll('button')) {
    if (record && state.entries[Number(button.dataset.index)] === record) {
      button.setAttribute('aria-current', 'true');
    } else {
      button.removeAttribute('aria-current');
    }
  }
  if (!record) {
    $('workspace').dataset.screen = 'list';
    return;
  }

  const graphic = avatar(record, state.entries.indexOf(record));
  graphic.id = 'detail-icon';
  graphic.classList.add('large');
  $('detail-icon').replaceWith(graphic);
  $('detail-title').textContent = record.website;
  $('detail-username').textContent = record.username;
  $('detail-note').textContent = record.note;
  $('note-row').hidden = !record.note;
  $('detail-warning').hidden = record.score >= 70;
  if (navigate && mobileLayout.matches) {
    const entering = $('workspace').dataset.screen !== 'detail';
    $('workspace').dataset.screen = 'detail';
    if (entering) {
      playMotion(document.querySelector('.inspector'), [
        { opacity: .65, transform: 'translateX(12px)' }, { opacity: 1, transform: 'none' }
      ], 190);
    }
    $('back-to-list').focus();
    window.scrollTo(0, 0);
  } else if (navigate && changed) {
    playMotion($('details'), [{ opacity: .76, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }], 145);
  }
}

function render(preferred = state.current) {
  const query = $('search').value.trim().toLocaleLowerCase();
  const list = document.createDocumentFragment();
  const matches = [];
  state.entries.forEach((record, index) => {
    if (![record.website, record.username].some(value => value.toLocaleLowerCase().includes(query))) return;
    matches.push(record);
    const button = el('button', 'record');
    button.type = 'button';
    button.dataset.index = String(index);
    const text = el('span', 'record-text');
    text.append(el('span', 'record-name', record.website), el('span', 'record-user', record.username));
    button.append(avatar(record, index), text);
    if (record.score < 70) button.append(el('span', 'record-weak', '密码偏弱'));
    button.addEventListener('click', () => selectEntry(record, true));
    const item = el('li');
    item.append(button);
    list.append(item);
  });
  $('records-body').replaceChildren(list);
  $('result-count').textContent = query ? matches.length + ' / ' + state.entries.length : String(matches.length);
  $('result-count').setAttribute('aria-label', '共 ' + state.entries.length + ' 条，显示 ' + matches.length + ' 条');
  $('empty').hidden = Boolean(matches.length);
  $('empty').textContent = query ? '没有匹配的账号' : '还没有账号记录';
  $('no-selection-text').textContent = query ? '没有匹配的记录' : '暂无记录';
  selectEntry(matches.find(record => sameEntry(record, preferred)) || matches[0] || null);
}

$('back-to-list').addEventListener('click', backToList);
$('search').addEventListener('input', () => render());
document.addEventListener('keydown', event => {
  if ($('workspace').hidden || document.querySelector('dialog[open]')) return;
  if (event.key === 'Escape' && mobileLayout.matches && $('workspace').dataset.screen === 'detail') backToList();
  if (event.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) {
    event.preventDefault();
    $('workspace').dataset.screen = 'list';
    $('search').focus();
  }
});

function watchPassword(inputId, hintId, isMaster = false) {
  const input = $(inputId);
  const hint = $(hintId);
  let timer;
  input.addEventListener('input', () => {
    clearTimeout(timer);
    hint.textContent = '';
    const password = input.value;
    if (!password || (isMaster && state.initialized)) return;
    timer = setTimeout(async () => {
      try {
        const { score } = await api('check', { password });
        if (input.value !== password) return;
        if (isMaster) {
          hint.textContent = password.length < 15 ? '主密码至少需要 15 个字符。' : score < 70 ? '主密码强度不足，请换一个。' : '';
        } else if (score < 70) {
          hint.textContent = '密码偏弱';
        }
      } catch {
        // 评分仅供提示；保存时由服务端校验记录字段。
      }
    }, 180);
  });
}
watchPassword('entry-password', 'entry-strength');
watchPassword('master', 'master-strength', true);

async function openEditor(record = null) {
  let password = '';
  if (record) password = (await api('reveal', { website: record.website, username: record.username })).password;
  if ($('workspace').hidden || (record && record !== state.current)) return;
  hidePassword(); state.editing = record; $('entry-form').reset(); $('entry-password').type = 'password';
  $('toggle-entry').setAttribute('aria-pressed', 'false'); $('toggle-entry').setAttribute('aria-label', '显示账户密码'); $('toggle-entry').title = '显示账户密码';
  $('editor-title').textContent = record ? '编辑记录' : '新增记录'; $('save-entry').textContent = record ? '保存修改' : '保存记录';
  $('entry-website').value = record?.website || ''; $('entry-username').value = record?.username || ''; $('entry-password').value = password; $('entry-note').value = record?.note || '';
  $('entry-strength').textContent = record && record.score < 70 ? '密码偏弱' : ''; $('editor-error').textContent = '';
  $('editor').showModal();
}
$('add-button').addEventListener('click', () => openEditor());
for (const id of ['close-editor', 'cancel-editor']) $(id).addEventListener('click', () => $('editor').close());
$('editor').addEventListener('close', () => { $('entry-form').reset(); state.editing = null; });
$('entry-form').addEventListener('submit', event => { event.preventDefault(); busy($('save-entry'), async () => {
  const entry = { website: $('entry-website').value.trim(), username: $('entry-username').value.trim(), password: $('entry-password').value, note: $('entry-note').value };
  const target = state.editing ? { website: state.editing.website, username: state.editing.username } : null;
  const version = workspaceVersion;
  await api(target ? 'update' : 'add', { entry, target });
  if (version !== workspaceVersion) return;
  $('editor').close();
  $('search').value = '';
  if (!await refresh(entry)) return;
  if (mobileLayout.matches && state.current) selectEntry(state.current, true);
  const savedSurface = mobileLayout.matches ? document.querySelector('.identity') :
    $('records-body').querySelector('[aria-current="true"]');
  if (savedSurface && sameEntry(state.current, entry)) {
    playMotion(savedSurface, [
      { boxShadow: 'inset 0 0 0 1px var(--amber)' }, { boxShadow: 'inset 0 0 0 1px transparent' }
    ], 480);
  }
  notify(target ? '修改已保存' : '记录已保存');
}, $('editor-error')); });

function hidePassword() { clearTimeout(revealTimer); $('detail-password').textContent = '••••••••••••'; $('reveal-password').setAttribute('aria-pressed', 'false'); $('reveal-password').setAttribute('aria-label', '显示密码'); $('reveal-password').title = '显示密码'; }
$('reveal-password').addEventListener('click', () => busy($('reveal-password'), async () => {
  if ($('reveal-password').getAttribute('aria-pressed') === 'true') { hidePassword(); return; }
  const record = state.current; const data = await api('reveal', { website: record.website, username: record.username });
  if ($('workspace').hidden || $('details').hidden || state.current !== record || document.hidden || (mobileLayout.matches && $('workspace').dataset.screen !== 'detail')) return;
  $('detail-password').textContent = data.password; $('reveal-password').setAttribute('aria-pressed', 'true'); $('reveal-password').setAttribute('aria-label', '隐藏密码'); $('reveal-password').title = '隐藏密码'; revealTimer = setTimeout(hidePassword, 20000);
}));
async function copyText(text, label, button, record) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    if (!$('workspace').hidden) notify('浏览器未允许复制，请手动选择并复制。', true);
    return;
  }
  if (state.current !== record || $('workspace').hidden) return;
  resetCopyFeedback(button);
  button.classList.add('is-copied');
  button.querySelector('use').setAttribute('href', '#i-check');
  playMotion(button.querySelector('svg'), [{ opacity: .55, scale: '.86' }, { opacity: 1, scale: '1' }], 140);
  copyFeedbackTimers.set(button, setTimeout(() => resetCopyFeedback(button), 1300));
  notify(label + '已复制');
}
async function copyPassword(record) {
  const data = await api('reveal', { website: record.website, username: record.username });
  if (state.current === record && !$('workspace').hidden) await copyText(data.password, '密码', $('copy-password'), record);
}
$('copy-username').addEventListener('click', event => copyText(state.current.username, '用户名', event.currentTarget, state.current));
$('copy-password').addEventListener('click', () => busy($('copy-password'), () => copyPassword(state.current)));
$('detail-edit').addEventListener('click', () => busy($('detail-edit'), () => openEditor(state.current)));
$('detail-delete').addEventListener('click', () => { hidePassword(); state.deleting = state.current; $('delete-description').textContent = state.current.website + ' · ' + state.current.username; $('delete-error').textContent = ''; $('delete-dialog').showModal(); });
$('cancel-delete').addEventListener('click', () => $('delete-dialog').close());
$('confirm-delete').addEventListener('click', () => busy($('confirm-delete'), async () => {
  const record = state.deleting;
  const version = workspaceVersion;
  await api('delete', { target: { website: record.website, username: record.username } });
  if (version !== workspaceVersion) return;
  $('delete-dialog').close();
  state.current = state.deleting = null;
  if (!await refresh()) return;
  if (mobileLayout.matches) backToList();
  notify('记录已删除');
}, $('delete-error')));
document.addEventListener('visibilitychange', () => { if (document.hidden) hidePassword(); });
setInterval(async () => { if (!$('workspace').hidden && !document.hidden) { try { const status = await api('status'); if (!status.unlocked) { clearWorkspace(); await connect(); notify('密码库已锁定，请重新解锁。'); } } catch { /* 用户操作时会给出连接提示。 */ } } }, 15000);
connect();
