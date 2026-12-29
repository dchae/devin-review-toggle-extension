# Privacy Policy — PR Toggle for Devin Review

Effective December 29, 2026.

PR Toggle for Devin Review is an independent browser extension that switches between GitHub pull requests and their corresponding Devin Review pages. It is not affiliated with GitHub or Devin.

## Information the extension handles

When you click its toolbar button, the extension reads the current tab URL to determine whether it is a supported pull request, review page, or list. On a supported GitHub pull request list, it reads visible pull request links and associated title elements to identify which links to add or remove. This can include the GitHub repository owner (which may be a username), repository name, and pull request number.

The extension handles this information locally and only to provide the requested navigation and link-toggle functionality. It requests temporary `activeTab` and `scripting` permissions rather than persistent website access.

## Storage and sharing

The extension has no developer-operated backend, user accounts, analytics, advertising, tracking, or persistent storage. It does not send browsing history or pull request content to the developer. It does not retain extension-handled personal data.

When you choose to navigate to a GitHub or Devin Review page using the toolbar or an added link, the browser opens the corresponding HTTPS URL. That destination receives the repository owner, repository name, and pull request number as part of ordinary website navigation. Those services independently govern their own data handling through their privacy policies. Only use the navigation on repositories you are permitted to share with the destination.

Information handled by the extension is used solely for the described features. It is not sold, used for advertising, transferred for unrelated purposes, or used for determining creditworthiness or lending.

The extension’s use of information received from Chrome APIs complies with the [Chrome Web Store User Data Policy](https://developer.chrome.com/docs/webstore/program-policies/user-data), including the Limited Use requirements.

## Contact

For questions about this extension or its privacy policy, open an issue in the [project repository](https://github.com/dchae/devin-review-toggle-extension/issues). Do not include private pull request details or other sensitive information in public issues.
