import { createHash } from 'node:crypto';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, mkdtempSync, cpSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { route } from '../routes.mjs';

const root = new URL('../', import.meta.url);
const read = name => readFileSync(new URL(name, root));
const manifest = JSON.parse(read('manifest.json'));
let install, click, rules, removed;
class Options { constructor(options) { Object.assign(this, options); } }
globalThis.chrome = {
  runtime: {
    getURL: name => 'chrome-extension://fixture/' + name,
    onInstalled: { addListener(fn) { install = fn; } }
  },
  action: { onClicked: { addListener(fn) { click = fn; } } },
  declarativeContent: {
    PageStateMatcher: Options, SetIcon: Options,
    onPageChanged: {
      removeRules(ids, done) { removed = ids; done(); },
      addRules(newRules, done) { rules = newRules; done(); }
    }
  }
};
globalThis.fetch = async url => {
  assert.match(url, /^chrome-extension:\/\/fixture\/(devin|github)-(16|24|32|48)\.png$/);
  return { ok: true, blob: () => read(new URL(url).pathname.slice(1)) };
};
globalThis.createImageBitmap = async bytes => ({ bytes, close() {} });
globalThis.OffscreenCanvas = class {
  getContext() { return this; }
  drawImage(bitmap) { this.bytes = bitmap.bytes; }
  getImageData() { return this.bytes; }
};
await import(new URL(manifest.background.service_worker, root));
await install();

test('worker installs two persistent rules with the right local bitmaps', () => {
  assert.equal(typeof click, 'function');
  assert.deepEqual(removed, ['pr-toggle-to-devin', 'pr-toggle-to-github']);
  assert.deepEqual(rules.map(r => r.id), removed);
  for (const rule of rules) {
    const [action] = rule.actions;
    assert.deepEqual(Object.keys(action.imageData), ['16', '24', '32', '48']);
    for (const [size, bytes] of Object.entries(action.imageData)) {
      assert.deepEqual(bytes, read(rule.id.slice(13) + '-' + size + '.png'));
    }
  }
});

test('navigation matches click routing and reverts to default elsewhere', () => {
  const path = '/a-b/Repo.git_2/pull/98';
  const git = 'https://github.com';
  const app = 'https://app.devin.ai';
  for (const raw of [git + path, git + '/issues', git + '/pulls?q=x#top',
    git + '/a/b/pulls/', git + ':443' + path + '/files?x#y',
    'https://devinreview.com' + path + '/commits/abc', app + '/review' + path,
    app + '/review' + path + '/?q=x#frag', app + path, app + '/review/pulls',
    git + ':8443' + path, 'https://devinreview.com:8443' + path,
    'https://github.com.example.org' + path, 'https://github.com@evil.example' + path,
    'http://github.com' + path, git + '/a/b/pull/01', git + '/a/b/pull/0',
    'https://devinreview.com/pulls', git + '/pulls/assigned', git + '/a/b/pull/3x']) {
    const url = new URL(raw);
    const result = rules.filter(rule => rule.conditions.some(({ pageUrl }) =>
      new RegExp(pageUrl.originAndPathMatches).test(url.origin + url.pathname)));
    const expected = route(raw) ? [url.origin === git ? removed[0] : removed[1]] : [];
    assert.deepEqual(result.map(rule => rule.id), expected, raw);
  }
});

test('all PNG sizes and store icon agree with manifest', () => {
  for (const prefix of ['', 'devin-', 'github-']) {
    for (const size of prefix ? [16,24,32,48] : [16,24,32,48,128]) {
      const bytes = read(prefix + size + '.png');
      assert.equal(bytes.subarray(1,4).toString(), 'PNG');
      assert.equal(bytes.readUInt32BE(16), size);
      assert.equal(bytes.readUInt32BE(20), size);
    }
  }
  assert.deepEqual(read('128.png'), read('store-assets/store-icon-128x128.png'));
});

test('isolated package builds are identical and contain the exact runtime files', t => {
  const cwd = mkdtempSync(join(tmpdir(), 'pr-toggle-'));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const files = ['manifest.json','links.mjs','worker.mjs','routes.mjs','toolbar.mjs','128.png'];
  for (const prefix of ['', 'devin-', 'github-']) {
    for (const size of [16,24,32,48]) files.push(prefix + size + '.png');
  }
  for (const item of [...files,'scripts/package.py']) cpSync(new URL(item, root), join(cwd,item));
  const output = 'dist/devin-review-toggle-store-upload.zip';
  const build = () => {
    execFileSync('python3', ['scripts/package.py','v' + manifest.version], { cwd });
    return readFileSync(join(cwd, output));
  };
  assert.deepEqual(build(), build());
  const names = execFileSync('python3', ['-c',
    'import sys,json,zipfile; print(json.dumps(zipfile.ZipFile(sys.argv[1]).namelist()))',
    output], { cwd });
  assert.deepEqual(JSON.parse(names).sort(), files.sort());
});

test('failed rule removal does not add conflicting rules', async () => {
  chrome.runtime.lastError = { message: 'fixture' };
  const previous = rules;
  await install();
  assert.equal(rules, previous);
});

test('approved monochrome toolbar and store PNGs match the release artwork', () => {
  const digest = createHash('sha256');
  for (const prefix of ['', 'devin-', 'github-']) {
    for (const n of prefix ? [16,24,32,48] : [16,24,32,48,128]) {
      digest.update(read(prefix + n + '.png'));
    }
  }
  assert.equal(digest.digest('hex'), '3b3494e201b537c92f654aa40b12b9277820058b0f2536aa07a25a6c0c7b1a9a');
});
