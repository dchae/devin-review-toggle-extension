import { installIcons } from './toolbar.mjs';
import { route } from './routes.mjs';
import { toggleLinks } from './links.mjs';

chrome.runtime.onInstalled.addListener(installIcons);

chrome.action.onClicked.addListener(async tab => {
  if (!Number.isInteger(tab.id) || tab.id < 0 || tab.pendingUrl) return;
  const action = route(tab.url);
  if (!action) return;
  try {
    if (action.url) {
      await chrome.tabs.update(tab.id, { url: action.url });
    } else {
      await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        world: 'ISOLATED',
        func: toggleLinks,
        args: [action.list]
      });
    }
  } catch {
    // The tab may close or lose activeTab access. Never log private URLs.
  }
});
