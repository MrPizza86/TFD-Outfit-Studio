// Keyboard, close to Blender's. One table: the window reacts to it and shows it in the key list.
/** do: {name: function(event)} from main.js. Each entry: [group, what it does, key as written for the user, action name, ...more keys] */
export const KEYS = [
  ['Move pieces', 'Move', 'G', 'grab'], ['Move pieces', 'Turn', 'R', 'turn'], ['Move pieces', 'Resize', 'S', 'size'],
  ['Move pieces', 'Only this direction', 'X  Y  Z', null], ['Move pieces', 'Not this direction', 'Shift+X  Y  Z', null], ['Move pieces', 'Exact value', 'number', null], ['Move pieces', 'Done / cancel', 'click, Enter / right click, Esc', null], ['Move pieces', 'Even steps / slow', 'hold Ctrl / Shift', null],
  ['Tools', 'Select', 'W', 'tool:select'], ['Tools', 'Mask', 'M', 'tool:mask'], ['Tools', 'Grab brush', 'Shift+G', 'tool:move'], ['Tools', 'Inflate brush', 'I', 'tool:inflate'], ['Tools', 'Deflate brush', 'Shift+I', 'tool:deflate'], ['Tools', 'Smooth brush', 'Shift+S', 'tool:smooth'], ['Tools', 'Handles', 'T', 'tool:handles'], ['Tools', 'Weight paint', 'Shift+W', 'tool:weights'], ['Tools', 'Chain', 'C', 'tool:chain'],
  ['Tools', 'Brush size', 'F', 'brushSize'], ['Tools', 'Brush strength', 'Shift+F', 'brushPower'], ['Tools', 'Brush smaller / bigger', '[  ]', 'brushStep', '[', ']'],
  ['Pieces', 'Select all / none', 'A / Alt+A', 'all', 'a', 'alt+a'], ['Pieces', 'Delete', 'X or Del', 'del', 'x', 'delete'], ['Pieces', 'Duplicate and move', 'Shift+D', 'copy'], ['Pieces', 'Merge', 'Ctrl+J', 'join'], ['Pieces', 'Flip to her other side', 'Ctrl+M', 'flip'], ['Pieces', 'Split off masked', 'P', 'separate'], ['Pieces', 'Rename', 'F2', 'rename'],
  ['Pieces', 'Hide / show all', 'H / Alt+H', 'hide', 'h', 'alt+h'], ['Pieces', 'Hide everything else', 'Shift+H or /', 'only', 'shift+h', '/', 'numpaddivide'],
  ['Mask', 'Mask / unmask part under mouse', 'L / Shift+L', 'linked', 'l', 'shift+l'], ['Mask', 'Invert', 'Ctrl+I', 'maskInvert'], ['Mask', 'Clear', 'Alt+M', 'maskClear'], ['Mask', 'Grow / shrink', 'Ctrl++ / Ctrl+-', 'maskGrow', 'ctrl++', 'ctrl+=', 'ctrl+-', 'ctrl+numpadadd', 'ctrl+numpadsubtract', 'ctrl+shift++'],
  ['View', 'Front / back', '1 / Ctrl+1', 'view1', '1', 'ctrl+1', 'numpad1', 'ctrl+numpad1'], ['View', 'Right / left', '3 / Ctrl+3', 'view3', '3', 'ctrl+3', 'numpad3', 'ctrl+numpad3'], ['View', 'From above', '7', 'view7', '7', 'numpad7'], ['View', 'Zoom to the piece', '. (numpad or main)', 'focus', '.', 'numpaddecimal'], ['View', 'Whole outfit', 'Home', 'whole'],
  ['View', 'Textured on / off', 'Z', 'textured'], ['View', 'Wireframe on / off', 'Shift+Z', 'wire'], ['View', 'Turn / pan / zoom', 'middle mouse, + Shift, + Ctrl', null], ['View', 'Right panel', 'N', 'panel'], ['View', 'Walking on / off', 'Space', 'play', ' '],
  ['Other', 'Undo / redo', 'Ctrl+Z / Ctrl+Shift+Z', 'history', 'ctrl+z', 'ctrl+shift+z', 'ctrl+y'], ['Other', 'Save now', 'Ctrl+S', 'save'], ['Other', 'This list', 'F1', 'help']];
const names = k => k.length > 4 ? k.slice(4) : [k[2].toLowerCase()];
export function press(e) { const k = e.key.toLowerCase(), c = e.code.toLowerCase(), pad = c.startsWith('numpad'), m = (e.ctrlKey || e.metaKey ? 'ctrl+' : '') + (e.altKey ? 'alt+' : '') + (e.shiftKey ? 'shift+' : ''); return pad ? [m + c, m + k] : [m + k]; }
const TABLE = new Map; for (const k of KEYS) if (k[3]) for (const n of names(k)) TABLE.set(n, k[3]);
/** action for a key press, or undefined */
export const action = e => { for (const p of press(e)) if (TABLE.has(p)) return TABLE.get(p); };
/** the key list as a page */
export function listing(el) { const G = new Map; for (const k of KEYS) { if (!G.has(k[0])) G.set(k[0], []); G.get(k[0]).push(k); } return [...G].map(([g, l]) => el('section', {}, el('h2', { textContent: g }), ...l.map(k => el('div', { className: 'key' }, el('span', { textContent: k[1] }), el('kbd', { textContent: k[2] }))))); }
