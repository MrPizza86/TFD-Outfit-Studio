// Settings: used by the window and by the first start.
const el = (t, p = {}, ...k) => { const e = Object.assign(document.createElement(t), p); e.append(...k); return e; };
const LOADER = { installed: 'Installed', old: 'Update available', missing: 'Not installed', unknown: 'Not supported', none: '' };
/** fills a box with the rows. post(path, body), say(text), changed(settings): folders were changed */
export function rows(box, s, { post, say, changed, only }) {
  const again = async (b, p, body) => { b.disabled = true; say(''); try { const n = await post(p, body); rows(box, n, { post, say, changed, only }); if (changed) changed(n); } catch (e) { say(e.message, 1); b.disabled = false; } };
  const row = (name, value, ...b) => el('div', { className: 'set' }, el('b', { textContent: name }), el('span', { textContent: value || 'Not found', title: value || '', className: value ? '' : 'none' }), ...b);
  const pick = what => { const b = el('button', { className: 'b', textContent: 'Browse' }); b.onclick = () => again(b, '/browse', { what }); return b; };
  const L = [row('Game', s.game, pick('game'))];
  if (!only) {
    L.push(row('TFD Offline', s.tfd, pick('tfd')));
    if (s.loader !== 'none') { const on = s.loader === 'missing' || s.loader === 'old', b = el('button', { className: 'b' + (on ? ' on' : ''), textContent: s.loader === 'old' ? 'Update' : on ? 'Install' : 'Remove', disabled: s.loader === 'unknown' }); b.onclick = () => again(b, '/loader', { on }); L.push(row('Mod loader', LOADER[s.loader], b)); }
    L.push(row('Blender', s.blender, pick('blender')));
  }
  box.replaceChildren(...L);
}
