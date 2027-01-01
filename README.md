# PR Toggle for Devin Review

Independent, open-source Chrome extension. No affiliation with GitHub or Devin. The original extension code is licensed under the [MIT License](LICENSE).

![Default, Devin and GitHub toolbar states on light and dark backgrounds](art/toolbar-preview.png)

The split chevrons are the extension’s own icon. A GitHub PR or pull list shows the Devin symbol. A supported Devin review shows a Git branch for the trip back to GitHub. Chrome selects these icons using local `declarativeContent` URL rules. Matching does not inject page scripts or report browsing activity. Only a click navigates or toggles links.

## Install

[Install from the Chrome Web Store](https://chromewebstore.google.com/detail/pr-toggle-for-devin-revie/dpocbfdcnnfpanpbdkgifbjodobfmfle).

For local development or an unpacked installation:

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

`routes.mjs` handles URL matching, `links.mjs` handles list markup, and `worker.mjs` wires the toolbar action. The PNGs are bundled. Rebuilding them is optional and uses `python3 tests/icons.py` with Pillow 13.0.0 and Inter Regular/Bold fonts available as Inter_400Regular.ttf and Inter_700Bold.ttf. The [Devin brand kit](https://devin.ai/brand) supplies the [original symbol](https://devin.ai/assets/brand/logos/devin/Devin_Symbol.png) used only to identify the destination. Devin branding belongs to Cognition. The branch and split chevrons are original designs. The transparent monochrome icons use #808080. The branch uses native-size artwork from art/branch-masks.png.

To check icon behavior, pin the extension and switch among a GitHub PR, a review and an unrelated tab. Check that the matching icon follows the active tab and the default returns after leaving a supported URL. Automated tests simulate rule registration and URL matching, not Chrome’s rendering.

## Build and CI

From the repository root, use Node 24 and Python 3.10+ with the standard library.

```sh
node --test
python3 -m unittest discover -s tests
python3 scripts/package.py
python3 -m zipfile -l dist/devin-review-toggle-store-upload.zip
```

The script checks manifest settings and version, writes a fixed-order ZIP with fixed metadata, reads it back and prints SHA-256. It includes only manifest.json, worker.mjs, routes.mjs, links.mjs, toolbar.mjs and 13 PNGs at the root. Use this ZIP for the store. To test the packaged build locally, extract it before choosing **Load unpacked**.

**Test and package** runs on pull requests, main pushes and v-prefixed tags. The artifact is the installable ZIP. Check the actual run before release. Account billing or Actions limits can prevent runs from starting.

## Automatic Chrome Web Store releases

**A push to main that advances the manifest version triggers production submission.** Chrome version segments are compared numerically with missing segments padded with zeros. Unchanged versions, downgrades, pull requests and tags do not deploy. Google reviews the package and publishes it automatically upon approval under the existing listing’s distribution settings. Review and propagation may delay availability.

1. Enable Google 2-Step Verification and register as a developer. Create the first item manually in the [developer dashboard](https://chrome.google.com/webstore/devconsole). Upload the initial store ZIP and complete the listing, privacy disclosures and distribution settings. Use the workflow only for later versions.
2. Follow Google's [OAuth guide](https://developer.chrome.com/docs/webstore/using-api) to enable the Chrome Web Store API, configure the OAuth client and grant offline access with `https://www.googleapis.com/auth/chromewebstore` using an authorized publisher account. Keep the refresh token private.
3. Protect main and limit the `chrome-web-store` GitHub environment to the main branch only. Keep any required reviewers. Configure environment variables `CWS_PUBLISHER_ID` (Publisher > Settings) and `CWS_EXTENSION_ID` (32-letter item ID). Add environment secrets `CWS_CLIENT_ID`, `CWS_CLIENT_SECRET` and `CWS_REFRESH_TOKEN`. Missing configuration stops the job before any Google request.
4. Before merging a version increase, check the dashboard for pending submissions and uploaded drafts. Verify CI and smoke-test the package. Merge to main only when ready for release. The workflow checks the live main tip before tests and deployment, reads the previous push revision, runs both test suites and checks the package digest before uploading. It requests `DEFAULT_PUBLISH` and never skips review. Store warnings block submission. No tag is required. The client accepts only extension ID dpocbfdcnnfpanpbdkgifbjodobfmfle. After a single publication request it reads status up to six times to confirm the exact submitted or published version. Missing or conflicting results require dashboard inspection. It never repeats that publication request.
5. Check Actions and the dashboard. Automatic reruns are blocked. The status API does not expose every unsubmitted draft. If a draft exists, finish it in the dashboard. For initial setup or recovery, only after confirming there was no upload or submission, run **Actions → Chrome Web Store → Run workflow** on main. Enter the exact current manifest version without a v prefix and confirm the dashboard check. The same package and store safeguards still apply.

See the official v2 [upload](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/media/upload), [status](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/publishers.items/fetchStatus) and [publish](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/publishers.items/publish) references.

## License

The original extension source code, associated documentation, and original artwork are available under the [MIT License](LICENSE). Third-party trademarks and artwork are excluded from this license. In particular, `art/Devin_Symbol.png`, `devin-16.png`, `devin-24.png`, `devin-32.png`, `devin-48.png`, and `art/toolbar-preview.png` are excluded because they contain the Devin symbol, which belongs to Cognition. GitHub and Devin trademarks remain the property of their respective owners. This project does not grant permission to use third-party marks or branding.
