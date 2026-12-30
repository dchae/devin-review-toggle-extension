// Chrome evaluates these RE2 filters locally. It omits query, fragment and default port.
const repo = '/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+';
const pr = repo + '/pull/[1-9][0-9]*(/.*)?';
const filters = {
  devin: ['^https://github[.]com(' + pr + '|(' + repo + ')?/pulls/?)$'],
  github: ['^https://devinreview[.]com' + pr + '$',
           '^https://app[.]devin[.]ai/review' + pr + '$']
};

async function loadIcon(destination, size) {
  const local = chrome.runtime.getURL(destination + '-' + size + '.png');
  const response = await fetch(local);
  if (!response.ok) throw Error('Missing toolbar icon');
  const bitmap = await createImageBitmap(await response.blob());
  try {
    const ctx = new OffscreenCanvas(size, size).getContext('2d');
    ctx.drawImage(bitmap, 0, 0);
    return [size, ctx.getImageData(0, 0, size, size)];
  } finally {
    bitmap.close();
  }
}

async function makeRule([destination, patterns]) {
  const api = chrome.declarativeContent;
  const images = await Promise.all([16, 24, 32, 48].map(size => loadIcon(destination, size)));
  return {
    id: 'pr-toggle-to-' + destination,
    conditions: patterns.map(originAndPathMatches =>
      new api.PageStateMatcher({ pageUrl: { originAndPathMatches } })),
    actions: [new api.SetIcon({ imageData: Object.fromEntries(images) })]
  };
}

function update(method, items) {
  return new Promise((resolve, reject) => {
    chrome.declarativeContent.onPageChanged[method](items, () => {
      if (chrome.runtime.lastError) reject(Error('Toolbar rule update failed'));
      else resolve();
    });
  });
}

export async function installIcons() {
  try {
    const rules = await Promise.all(Object.entries(filters).map(makeRule));
    await update('removeRules', rules.map(rule => rule.id));
    await update('addRules', rules);
  } catch {
    // Leave click handling independent of icon support. Never log tab details.
    console.warn('PR Toggle could not update its toolbar icons.');
  }
}
