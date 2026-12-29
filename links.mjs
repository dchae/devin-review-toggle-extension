// Chrome serializes this function into the tab. Keep all helpers local.
export function toggleLinks(expectedURL) {
  if (location.href !== expectedURL) return;
  const page = new URL(expectedURL);
  if (page.protocol !== 'https:' || page.origin !== 'https://github.com' ||
      page.username || page.password) return;
  const list = /^(\/[A-Za-z0-9-]+\/[A-Za-z0-9_.-]+)?\/pulls\/?$/.exec(page.pathname);
  if (!list) return;
  const repo = list[1]?.toLowerCase();

  const main = document.querySelector('main, [role="main"]');
  if (!main) return;

  const existing = main.querySelectorAll('a[data-orion-devin]');
  if (existing.length) {
    for (const link of existing) link.remove();
    return;
  }

  const titles = new Map();
  for (const anchor of main.querySelectorAll('a[href]')) {
    const label = anchor.textContent.trim();
    if (!label || /^#?\d+$/.test(label)) continue;
    const style = getComputedStyle(anchor);
    if (style.visibility !== 'visible' || !anchor.getClientRects().length ||
        anchor.closest('[hidden], [aria-hidden="true"]') ||
        (anchor.checkVisibility && !anchor.checkVisibility({ opacityProperty: true }))) continue;

    let url;
    try {
      url = new URL(anchor.href);
    } catch {
      continue;
    }
    if (url.protocol !== 'https:' || url.origin !== 'https://github.com' ||
        url.username || url.password) continue;
    const pr = /^(\/[A-Za-z0-9-]+\/[A-Za-z0-9_.-]+\/pull\/[1-9]\d*)\/?$/.exec(url.pathname);
    if (!pr) continue;
    const key = pr[1].toLowerCase();
    if (repo && !key.startsWith(repo + '/pull/')) continue;
    const heading = anchor.closest('h1,h2,h3,h4,h5,h6,[role="heading"]');
    if (!titles.has(key) || (heading && !titles.get(key).heading)) {
      titles.set(key, { anchor, heading, path: pr[1] });
    }
  }

  for (const { anchor, path } of titles.values()) {
    const link = document.createElement('a');
    link.setAttribute('data-orion-devin', '');
    link.href = 'https://devinreview.com' + path;
    link.target = '_self';
    link.rel = 'noreferrer';
    link.textContent = 'Devin Review ->';
    link.className = 'Link--secondary';
    link.style.cssText = 'margin-inline-start: .65em; font-size: 12px; font-weight: 400; white-space: nowrap;';
    anchor.after(link);
  }
}
