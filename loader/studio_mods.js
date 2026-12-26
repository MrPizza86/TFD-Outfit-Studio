'use strict';
// Mounts Outfit Studio mods with the game's own Mount(), right after it mounted its own files.
// Only files listed in cfg.mods are exempted from the signature check; every other file is checked as usual.
(function () {
  const cfg = __STUDIO_CONFIG__;
  const base = cfg.stub ? null : Process.mainModule.base, at = {};
  for (const n of ['Mount', 'PakConstructor', 'MountAllPaks', 'IoStoreMount', 'TocRead', 'TocSignatureGate']) {
    const f = cfg.functions[n]; if (!f) { send({ event: 'studio_mods_error', description: 'no address: ' + n }); return; }
    const p = at[n] = cfg.stub ? ptr(cfg.stub[n]) : base.add(f.rva);
    if (!cfg.stub) {
      const got = Array.from(new Uint8Array(p.readByteArray(16))).map(b => ('0' + b.toString(16)).slice(-2)).join('');
      if (got !== f.bytes) { send({ event: 'studio_mods_error', description: 'code mismatch: ' + n }); return; }
    }
  }
  const norm = s => s === null ? '' : s.replace(/\\/g, '/').toLowerCase().replace(/\.[^./]*$/, '');
  const ours = new Set(cfg.mods.map(norm)), isOurs = p => { try { return !p.isNull() && ours.has(norm(p.readUtf16String())); } catch (e) { return false; } };
  const reading = new Set(), seen = [];
  Interceptor.attach(at.PakConstructor, { onEnter(a) { if (isOurs(a[2])) { a[3] = ptr(0); seen.push('pak'); } } });
  Interceptor.attach(at.TocRead, {
    onEnter(a) { this.mine = isOurs(a[1]); if (this.mine) reading.add(this.threadId); },
    onLeave() { if (this.mine) reading.delete(this.threadId); } });
  Interceptor.attach(at.TocSignatureGate, function () { if (reading.has(this.threadId)) { this.context.rax = this.context.rax.and(ptr('0xff').not()); seen.push('toc'); } });
  // The game builds its list of content files (text tables, ...) from the FIRST pak in load order, so a mod's .pak must stay last (order 0, no _P name).
  // The container half has its own order; it gets a high one so the mod's assets win.
  Interceptor.attach(at.IoStoreMount, { onEnter(a) { if (isOurs(a[2])) { a[3] = ptr(100000); seen.push('order'); } } });
  // Third order: the list of which packages each package needs (package store). Without it the game loads our file with the ORIGINAL file's
  // list: materials stay empty or the game crashes as soon as the two lists differ. r13d holds the order right before the list is stored.
  let mounting = 0;
  const spot = Memory.scanSync(at.Mount, cfg.stub ? 0x100 : 0x1500, '4d 8b b6 ?? ?? 00 00 4c 8b 3e 49 8d 4e 08 ff 15');
  if (spot.length === 1) Interceptor.attach(spot[0].address, function () { if (mounting === this.threadId) { this.context.r13 = ptr(100000); seen.push('list'); } });
  else if (!cfg.stub) { send({ event: 'studio_mods_error', description: 'package list order not found (' + spot.length + '); mods not loaded' }); return; }
  const mount = new NativeFunction(at.Mount, 'bool', ['pointer', 'pointer', 'uint32', 'pointer', 'bool', 'pointer']);
  let done = false;
  // replace() and not attach(): hooks do not fire for calls made from inside an attach() callback, and the exemption above must fire here.
  const mountAll = new NativeFunction(at.MountAllPaks, 'int', ['pointer', 'pointer', 'pointer', 'pointer']);
  Interceptor.replace(at.MountAllPaks, new NativeCallback((self, a, b, c) => {
    let n = mountAll(self, a, b, c);
    if (done || n <= 0) return n;
    done = true;
    for (const m of cfg.mods) {
      seen.length = 0;
      try { const s = Memory.allocUtf16String(m), ok = (mounting = Process.getCurrentThreadId(), mount(self, s, 0, ptr(0), 1, ptr(0))); mounting = 0; if (ok) n++; send({ event: 'studio_mod_mounted', mod: m.split('/').pop(), ok: !!ok, checks: seen.slice() }); }
      catch (e) { mounting = 0; send({ event: 'studio_mods_error', description: String(e), mod: m.split('/').pop() }); }
    }
    return n;
  }, 'int', ['pointer', 'pointer', 'pointer', 'pointer']));
  Interceptor.flush();
  setTimeout(() => { if (!done) send({ event: 'studio_mods_error', description: 'too late: the game had already opened its files; mods not loaded' }); }, 20000);
  send({ event: 'studio_mods_ready', count: cfg.mods.length });
})();
