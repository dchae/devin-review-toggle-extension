const github = 'https://github.com';
const review = 'https://devinreview.com';
const app = 'https://app.devin.ai';
const pull = /^(\/[A-Za-z0-9-]+\/[A-Za-z0-9_.-]+\/pull\/[1-9]\d*)(?:\/.*)?$/;
const list = /^\/(?:[A-Za-z0-9-]+\/[A-Za-z0-9_.-]+\/)?pulls\/?$/;

export function route(raw) {
  let url;
  try {
    url = new URL(raw);
  } catch {
    return null;
  }
  const { origin, pathname } = url;
  if (url.protocol !== 'https:' || url.username || url.password) return null;
  if (origin === github && list.test(pathname)) return { list: url.href };

  let path = pathname;
  if (origin === app && path.startsWith('/review/')) {
    path = path.slice('/review'.length);
  } else if (origin !== github && origin !== review) {
    return null;
  }
  const match = pull.exec(path);
  return match ? { url: (origin === github ? review : github) + match[1] } : null;
}
