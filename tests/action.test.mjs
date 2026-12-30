import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, accessSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { route } from '../routes.mjs';

const root = new URL('../', import.meta.url);
const manifest = JSON.parse(readFileSync(new URL('manifest.json', root)));
const github = 'https://github.com';
const review = 'https://devinreview.com';
const app = 'https://app.devin.ai/review';
const path = '/Org-1/repo.foo_bar/pull/42';
let click;
let calls, page, injectionError;
globalThis.chrome = {
  runtime: { onInstalled: { addListener() {} } },
  action: { onClicked: { addListener(fn) { click = fn; } } },
  tabs: { update(id, options) { calls.push([id, options]); } },
  scripting: { executeScript({ target, world, func, args }) {
    calls.push([target, world]);
    try { runInNewContext('(' + func.toString() + ')(...args)', { URL, ...page, args }); }
    catch (error) { injectionError = error; }
  } }
};
await import(new URL(manifest.background.service_worker, root));

async function press(url, overrides = {}) {
  calls = [];
  injectionError = undefined;
  await click({ id: 73, url, ...overrides });
  if (injectionError) throw injectionError;
  return calls;
}

test('manifest registers a toolbar listener with only temporary access', () => {
  assert.equal(manifest.manifest_version, 3);
  assert.equal(typeof click, 'function');
  assert.deepEqual(manifest.permissions, ['activeTab', 'scripting', 'declarativeContent']);
  for (const key of ['host_permissions', 'content_scripts', 'optional_host_permissions']) {
    assert.equal(manifest[key], undefined);
  }
  assert.equal(manifest.action.default_popup, undefined);
  for (const file of Object.values(manifest.icons)) accessSync(new URL(file, root));
});

for (const [from, to] of [[github, review], [review, github], [app, github]]) {
  test('same tab from ' + from, async () => {
    for (const suffix of ['', '/', '/files?foo=1#diff', '/commits/abc', '?x=1#thread']) {
      const url = from + path + suffix;
      const expected = { url: to + path };
      assert.deepEqual(route(url), expected);
      assert.deepEqual(await press(url), [[73, expected]]);
    }
  });
}

test('unrelated, malformed and deceptive URLs do nothing', async () => {
  for (const url of [undefined, 'bad', 'chrome://settings', github, github + '/issues',
    'https://github.com.evil.test' + path, 'http://github.com' + path,
    'https://evil@github.com' + path, github + ':444' + path,
    'blob:' + github + path, 'https://github.com@evil.test' + path,
    'https://app.devin.ai' + path, 'https://devinreview.com.example' + path,
    app + 's' + path, review + '/pulls', github + '/pulls/assigned',
    github + '/a/b/pulls/1', github + '/a%2Fb/b/pull/1',
    ...['0','-1','1x','1.5','', '01'].map(n => github + '/a/b/pull/' + n)]) {
    assert.equal(route(url), null, url);
    assert.deepEqual(await press(url), []);
  }
  for (const tab of [{ id: -1 }, { id: undefined }, { pendingUrl: github }]) {
    assert.deepEqual(await press(github + path, tab), []);
  }
});

// A minimal DOM fixture. The injected function runs without module bindings.
function fixture(href, rows, missing = false) {
  const links = [];
  const anchors = rows.map(([url, textContent, heading, hidden]) => ({
    href: new URL(url, github).href, textContent,
    closest: selector => selector.includes('h1') && heading,
    getClientRects: () => hidden ? [] : [{}],
    after(link) { link.anchor = this; links.push(link); }
  }));
  const main = { querySelectorAll: s => s === 'a[href]' ? anchors :
    links.filter(link => 'data-orion-devin' in link) };
  page = {
    location: { href },
    getComputedStyle: () => ({ visibility: 'visible' }),
    document: {
      querySelector: s => !missing && s.includes('main') && s.includes('[role="main"]') && main,
      createElement: tag => ({
        tag, style: {}, setAttribute(k, v) { this[k] = v; },
        remove() { links.splice(links.indexOf(this), 1); }
      })
    }
  };
  return { links, anchors };
}

for (const list of ['/pulls?q=review', '/Org-1/repo.foo_bar/pulls/']) {
  test('toggle, prioritize headings and deduplicate on ' + list, async () => {
    const url = github + list;
    const { links, anchors } = fixture(url, [
      [path, 'Duplicate'], [path + '?q=x', 'Fix checkout', true],
      [path.toLowerCase(), 'Duplicate again'], [path + '1', 'Fix tests']
    ]);
    assert.deepEqual(await press(url), [[{ tabId: 73 }, 'ISOLATED']]);
    assert.equal(links.length, 2);
    assert.equal(links[0].anchor, anchors[1]);
    assert.equal(links[0].href, review + path);
    assert.equal(links[1].href, review + path + '1');
    for (const link of links) {
      assert.equal(link.tag, 'a');
      assert.equal(link.target, '_self');
      assert.equal(link.rel, 'noreferrer');
      assert.equal(link.textContent, 'Devin Review ->');
      assert.equal(link['data-orion-devin'], '');
    }
    await press(url);
    assert.equal(links.length, 0);
  });
}

test('empty lists, missing main, changed page and invalid candidates', async () => {
  const url = github + '/pulls';
  for (const args of [[url, []], [url, [[path,'Title']], true],
    [github, [[path,'Title']]], [url, [
      [path, '42'], [path, ' #42 '], [path, ' '], [path, 'Hidden', false, true],
      [path + '/files', 'Files'], [review + path, 'Foreign'], ['/a/b/pull/0', 'Zero'],
      ['https://x@github.com' + path, 'Credentials'], ['/a/b/issues/1', 'Issue']
    ]]]) {
    const { links } = fixture(...args);
    await press(url);
    assert.equal(links.length, 0);
  }
});

const mixed = [
  [path, 'Same repo'],
  ['/Else/repo.foo_bar/pull/42', 'Other owner'],
  ['/Org-1/repo.foo_bar-more/pull/42', 'Other repo']
];

test('repository list matches both owner and repo case-insensitively', async () => {
  const url = github + '/org-1/REPO.foo_bar/pulls?q=open';
  const { links } = fixture(url, mixed);
  await press(url);
  assert.deepEqual(links.map(link => link.href), [review + path]);
});

test('global list includes all repositories', async () => {
  const url = github + '/pulls';
  const { links } = fixture(url, mixed);
  await press(url);
  assert.deepEqual(links.map(link => link.href), mixed.map(([pr]) => review + pr));
});

test('closed tab and revoked permission are handled', async () => {
  const fail = async () => { throw Error('Tab disappeared'); };
  chrome.tabs.update = chrome.scripting.executeScript = fail;
  await press(github + path);
  await press(github + '/pulls');
});
