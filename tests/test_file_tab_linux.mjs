// The Markdown preview on Linux reads picture sizes with image-size.py (no sips).
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import vm from 'node:vm';
import zlib from 'node:zlib';
import {spawnSync} from 'node:child_process';

const app = fileURLToPath(new URL('..', import.meta.url)).replace(/\/$/, '');
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'herdr-file-tab-linux-'));
const commands = [];
const host = {
  spaces: () => [], panes: () => [], focused: () => null, home: () => os.homedir(), shared: () => null, setShared() {},
  run() {}, openOverlay() {}, settings: () => ({}), theme: () => ({}), appHome: () => app,
  window: () => ({platform: 'linux'}),
  exec: async (command, args) => {
    commands.push(command);
    const r = spawnSync(command, args, {encoding: 'utf8'});
    return {code: r.status, stdout: r.stdout ?? '', stderr: r.stderr ?? ''};
  },
};
const element = () => new Proxy({}, {get: (_, k) => k === 'then' ? undefined : () => element()});
const ctx = vm.createContext({console, Date, JSON, Object, String, Number, Set, Map, Error, Boolean, Math, Promise});
const cache = new Map();
function synthetic(name, exports) {
  const m = new vm.SyntheticModule(Object.keys(exports), function () { for (const [k, v] of Object.entries(exports)) this.setExport(k, v); }, {context: ctx, identifier: name});
  cache.set(name, m);
}
synthetic('herdr', host);
synthetic('gpui-kit', {div: element, image: element});
synthetic('gpui-base', {v_flex: element, h_flex: element, TextView: {markdown: element}});
async function load(name) {
  if (cache.has(name)) return cache.get(name);
  const m = new vm.SourceTextModule(fs.readFileSync(name, 'utf8'), {context: ctx, identifier: name});
  cache.set(name, m);
  await m.link((spec, ref) => load(spec.startsWith('.') ? path.resolve(path.dirname(ref.identifier), spec) : spec));
  return m;
}

function png(w, h) {
  const crc = (buf) => { let c = ~0; for (const b of buf) { c ^= b; for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xEDB88320 & -(c & 1)); } return (~c) >>> 0; };
  const chunk = (kind, data) => { const len = Buffer.alloc(4); len.writeUInt32BE(data.length); const body = Buffer.concat([Buffer.from(kind), data]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(body)); return Buffer.concat([len, body, c]); };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 2;
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(Buffer.alloc(h * (w * 3 + 1)))), chunk('IEND', Buffer.alloc(0))]);
}

const mod = await load(app + '/mods/file-tab/md-preview.js');
await mod.evaluate();
let n = 0;
try {
  const picture = path.join(root, 'shot.png');
  fs.writeFileSync(picture, png(300, 150));
  const entry = await new mod.namespace.MdPreview(root, null).finish(picture);
  assert.equal(entry.w, 300); assert.equal(entry.h, 150);
  assert.ok(!commands.includes('sips'), 'sips is macOS only');
  assert.ok(commands.includes('python3'));
  console.log(`ok ${++n} - picture size comes from image-size.py on Linux`);
  const unknown = path.join(root, 'broken.png');
  fs.writeFileSync(unknown, 'nope');
  const fallback = await new mod.namespace.MdPreview(root, null).finish(unknown);
  assert.deepEqual([fallback.w, fallback.h], [16, 9]);
  console.log(`ok ${++n} - an unreadable picture keeps the 16:9 placeholder`);
  console.log(`${n} file-tab Linux tests passed`);
} finally {
  fs.rmSync(root, {recursive: true, force: true});
}
