# PR Toggle for Devin Review

Independent Chrome extension. No affiliation with GitHub or Devin.

![Default, Devin and GitHub toolbar states on light and dark backgrounds](art/toolbar-preview.png)

The arrows are the extension’s own icon. A GitHub PR or pull list shows the Devin symbol. A supported Devin review shows a Git branch for the trip back to GitHub. Chrome selects these icons using local `declarativeContent` URL rules. Matching does not inject page scripts or report browsing activity. Only a click navigates or toggles links.

## Install

1. Extract the ZIP into a permanent folder. No build or package installation is needed.
2. Open `chrome://extensions` and enable **Developer mode**.
3. Choose **Load unpacked** and select the folder containing `manifest.json`.
4. Pin **PR Toggle for Devin Review** from Chrome's Extensions menu.

## Use the toolbar button

- On a GitHub PR, including Files changed or a commit subpage, open the same PR on devinreview.com in this tab.
- From devinreview.com/OWNER/REPO/pull/NUMBER or app.devin.ai/review/OWNER/REPO/pull/NUMBER, return to the main GitHub PR. Subpaths, query strings and fragments are dropped in both directions.
- On github.com/pulls or a repository's /pulls page, show **Devin Review ->** next to each detected PR title. Click the toolbar button again to remove those links. A normal link click opens the review in the same tab.
- Other pages do nothing. Only HTTPS on the listed origins and canonical positive decimal PR numbers are supported.

Links are a snapshot of visible title candidates in the main area. GitHub layout changes can affect detection. After filtering, sorting or loading more rows, toggle the links off and on again if needed.

## Privacy

Read the [Privacy Policy](PRIVACY.md).

The toolbar gesture grants temporary access via `activeTab`. The extension uses `scripting` only on supported lists. It has no persistent site permissions, content scripts, storage, analytics, remote code or background requests. List links are ordinary anchors visible to the page. The extension sends the owner, repository and PR number to Devin only when you deliberately navigate there with the button or a link. For a private PR, confirm that sharing these identifiers is permitted. Access to the review depends on your account and repository permissions.

## Verify

Run `node --test` here with Node 22 or newer. No npm dependencies. The suite loads the manifest's worker, invokes its registered click callback with mocked Chrome APIs, and runs the serialized injected function in a fresh VM with DOM fixtures. It does not verify Chrome's actual permission prompts, live GitHub markup, sign-in or redirects.

For a browser smoke test, use a public PR you are comfortable sharing. Start on its files tab, click the button, and click again from review to check the main PR opens without creating a tab. On a pull list, check that two presses show and then remove the links. On an issues page the button should leave the page unchanged.

`routes.mjs` handles URL matching, `links.mjs` handles list markup, and `worker.mjs` wires the toolbar action. The PNGs are bundled. Rebuilding them is optional and uses `python3 tests/icons.py` with Pillow 13.0.0 and Inter Regular/Bold fonts available as Inter_400Regular.ttf and Inter_700Bold.ttf. The [Devin brand kit](https://devin.ai/brand) supplies the [original symbol](https://devin.ai/assets/brand/logos/devin/Devin_Symbol.png) used only to identify the destination. Devin branding belongs to Cognition. The branch and arrows are original designs.

To check icon behavior, pin the extension and switch among a GitHub PR, a review and an unrelated tab. Check that the matching icon follows the active tab and the default returns after leaving a supported URL. Automated tests simulate rule registration and URL matching, not Chrome’s rendering.

## Build and CI

From the repository root, use Node 24 and Python 3.10+ with the standard library.

```sh
node --test
python3 scripts/package.py
python3 -m zipfile -l dist/devin-review-toggle-store-upload.zip
```

The script checks manifest settings and version, writes a fixed-order ZIP with fixed metadata, reads it back and prints SHA-256. It includes only manifest.json, worker.mjs, routes.mjs, links.mjs, toolbar.mjs and 13 PNGs at the root. Use this ZIP for the store. To test the packaged build locally, extract it before choosing **Load unpacked**.

**Test and package** runs for pull requests, pushes to main and v-prefixed tags. Download the store ZIP from the successful run's Artifacts section. Tags must equal v followed by the exact manifest version. Tag builds produce release artifacts with GitHub's configured retention. They never contact the store. Check Actions for the actual result. Account billing or Actions budget limits can prevent a run from starting.

For a release, increase the manifest version above every previous store upload, merge the reviewed change, and check CI. From an up-to-date clean main checkout, run the following commands with the intended version in place of 1.1.1.

```sh
python3 scripts/package.py v1.1.1
git tag -a v1.1.1 -m "Release 1.1.1"
git push origin refs/tags/v1.1.1
```

Check the tag run and smoke-test its artifact before a store update.

## Optional Chrome Web Store updates

1. Enable Google 2-Step Verification and register as a developer. Create the first item manually in the [developer dashboard](https://chrome.google.com/webstore/devconsole). Upload the initial store ZIP and complete the listing, privacy disclosures and distribution settings. Use the workflow only for later versions.
2. Follow Google's [OAuth guide](https://developer.chrome.com/docs/webstore/using-api) to enable the Chrome Web Store API, configure the OAuth client and grant offline access with `https://www.googleapis.com/auth/chromewebstore` using an authorized publisher account. Keep the refresh token private.
3. Create a GitHub environment named `chrome-web-store`. Restrict deployments to main and require reviewer approval where supported. Protect main and release tags. Set environment variables `CWS_PUBLISHER_ID` (Publisher > Settings) and `CWS_EXTENSION_ID` (the dashboard item's 32-letter ID). Store `CWS_CLIENT_ID`, `CWS_CLIENT_SECRET` and `CWS_REFRESH_TOKEN` as environment secrets. Never commit them.
4. Choose **Actions → Chrome Web Store → Run workflow** on main. Enter the manifest version without v. The matching release tag must point to that exact main commit. The job reruns tests, checks the tag and checks existing store revisions before uploading. Avoid concurrent dashboard edits.
5. Leave **Submit for review** unchecked to upload a draft only. Inspect it and submit manually from the dashboard. Alternatively, select the option on the initial run to upload and request staged review together. After approval, release manually in the dashboard. Do not rerun an upload just to submit an existing draft.
6. If the operation times out or fails, check dashboard status before retrying. The API can report an asynchronous upload. The job polls for completion and stops on unknown results. A successful upload does not imply approval.

See the official v2 [upload](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/media/upload), [status](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/publishers.items/fetchStatus) and [publish](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/publishers.items/publish) references.
