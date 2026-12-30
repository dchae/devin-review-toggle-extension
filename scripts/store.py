"""Release tags only. Keep OAuth credentials and response bodies out of logs."""
import hashlib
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


def release_version(env):
    event = env.get('GITHUB_EVENT_NAME')
    if (env.get('GITHUB_REPOSITORY') != 'dchae/devin-review-toggle-extension' or
            env.get('GITHUB_RUN_ATTEMPT') != '1' or
            not (event == 'push' or (event == 'workflow_dispatch' and env.get('CONFIRMED') == 'true'))):
        raise SystemExit('Fresh release or confirmed tag dispatch required. Inspect dashboard first.')
    tag = env.get('GITHUB_REF', '')
    if not tag.startswith('refs/tags/v'):
        raise SystemExit('Release tag required')
    version = build(tag.removeprefix('refs/tags/'))
    if hashlib.sha256(OUTPUT.read_bytes()).hexdigest() != env.get('EXPECTED_SHA256'):
        raise SystemExit('Package differs from tested build')
    return version


def check_status(status, version, polling=False):
    if status.get('takenDown') or status.get('warned'):
        raise SystemExit('Resolve store restrictions in the dashboard')
    if not polling and status.get('lastAsyncUploadState') not in (None, 'SUCCEEDED', 'NOT_FOUND'):
        raise SystemExit('Previous upload unresolved. Inspect dashboard.')
    for field in ('publishedItemRevisionStatus', 'submittedItemRevisionStatus'):
        if field not in status:
            continue
        revision = status[field]
        allowed = (('PUBLISHED', 'PUBLISHED_TO_TESTERS') if field.startswith('published')
                   else ('CANCELLED', 'REJECTED'))
        if revision.get('state') not in allowed or not revision.get('distributionChannels'):
            raise SystemExit('Existing or unknown submission. Check dashboard before proceeding.')
        for channel in revision['distributionChannels']:
            if numbers(channel['crxVersion']) >= numbers(version):
                raise SystemExit('Store already has this version or a newer one. No upload.')


def main():
    env = os.environ
    version = release_version(env)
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


    def checked(reply):
        if reply.get('itemId') != item or reply.get('name') != path.removeprefix('/v2/'):
            raise SystemExit('Unexpected store item. Check dashboard.')
        return reply

    def status():
        return checked(request(status_url, headers=auth))

    check_status(status(), version)
    upload = checked(request(host + '/upload' + path + ':upload', OUTPUT.read_bytes(),
                             {**auth, 'Content-Type': 'application/zip'}))
    state = upload['uploadState']
    if state == 'SUCCEEDED' or 'crxVersion' in upload:
        if upload.get('crxVersion') != version:
            raise SystemExit('Upload version unconfirmed. Inspect dashboard.')
    for _ in range(30):
        if state != 'IN_PROGRESS':
            break
        time.sleep(5)
        snapshot = status()
        check_status(snapshot, version, polling=True)
        state = snapshot.get('lastAsyncUploadState')
    if state != 'SUCCEEDED':
        raise SystemExit('Upload unconfirmed. Inspect dashboard before retrying.')
    check_status(status(), version)
    response = checked(request(host + path + ':publish', b'{"publishType":"DEFAULT_PUBLISH"}',
                               {**auth, 'Content-Type': 'application/json'}))
    if response.get('state') == 'PENDING_REVIEW':
        print('Submitted for review. Publication follows approval. Availability is pending.')
    elif response.get('state') == 'PUBLISHED':
        print('Store reports publication. Verify availability on the listing.')
    else:
        raise SystemExit('Public release unconfirmed. Check dashboard before retrying.')


if __name__ == '__main__':
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f'Store or OAuth HTTP error {error.code}. Check dashboard before retrying.') from None
    except Exception:
        raise SystemExit('Store operation unconfirmed. Check credentials and dashboard before retrying.') from None
