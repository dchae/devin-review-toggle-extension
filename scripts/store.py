"""Manual dispatch only. Keep OAuth credentials and response bodies out of logs."""
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from package import OUTPUT, build, numbers


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, data=None, headers=None):
    req = Request(url, data=data, headers=headers or {})
    with build_opener(NoRedirect).open(req, timeout=30) as response:
        return json.load(response)


def main():
    env = os.environ
    if (env.get('GITHUB_REF') != 'refs/heads/main' or
            env.get('GITHUB_EVENT_NAME') != 'workflow_dispatch' or
            env.get('SUBMIT') not in ('true', 'false')):
        raise SystemExit('Manual dispatch on main required')
    version = build('v' + env['VERSION'])
    publisher, item = env['CWS_PUBLISHER_ID'], env['CWS_EXTENSION_ID']
    if not re.fullmatch('[A-Za-z0-9_-]+', publisher) or not re.fullmatch('[a-p]{32}', item):
        raise SystemExit('Check the publisher and extension IDs')
    form = dict(client_id=env['CWS_CLIENT_ID'], client_secret=env['CWS_CLIENT_SECRET'],
                refresh_token=env['CWS_REFRESH_TOKEN'], grant_type='refresh_token')
    if not all(form.values()):
        raise SystemExit('Missing Chrome Web Store credentials')
    token = request('https://oauth2.googleapis.com/token', urlencode(form).encode())['access_token']
    auth = {'Authorization': 'Bearer ' + token}
    host = 'https://chromewebstore.googleapis.com'
    path = f'/v2/publishers/{publisher}/items/{item}'
    status_url = host + path + ':fetchStatus'
    status = request(status_url, headers=auth)
    if status.get('lastAsyncUploadState') == 'IN_PROGRESS':
        raise SystemExit('Existing upload still processing')
    for field in ('publishedItemRevisionStatus', 'submittedItemRevisionStatus'):
        revision = status.get(field, {})
        if revision.get('state') in ('PENDING_REVIEW', 'STAGED'):
            raise SystemExit('Resolve the existing submission in the dashboard')
        for channel in revision.get('distributionChannels', []):
            if numbers(channel['crxVersion']) >= numbers(version):
                raise SystemExit('Increase the manifest version before upload')

    upload = request(host + '/upload' + path + ':upload', OUTPUT.read_bytes(),
                     {**auth, 'Content-Type': 'application/zip'})
    state = upload['uploadState']
    if 'crxVersion' in upload and upload['crxVersion'] != version:
        raise SystemExit('Returned version mismatch. Inspect dashboard.')
    for _ in range(30):
        if state != 'IN_PROGRESS':
            break
        time.sleep(5)
        state = request(status_url, headers=auth)['lastAsyncUploadState']
    if state != 'SUCCEEDED':
        raise SystemExit('Upload unconfirmed. Check dashboard before retrying.')
    print('Upload succeeded.')
    if env['SUBMIT'] == 'true':
        response = request(host + path + ':publish', b'{"publishType":"STAGED_PUBLISH"}',
                           {**auth, 'Content-Type': 'application/json'})
        if response.get('state') not in ('PENDING_REVIEW', 'STAGED'):
            raise SystemExit('Review submission unconfirmed. Check dashboard.')
        print('Submitted for staged review. Check dashboard for approval.')


if __name__ == '__main__':
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f'Store or OAuth HTTP error {error.code}. Check dashboard before retrying.') from None
    except Exception:
        raise SystemExit('Store operation unconfirmed. Check credentials and dashboard before retrying.') from None
