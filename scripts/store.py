"""Protected main deployments only. Keep OAuth credentials and response bodies out of logs."""
import hashlib
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from package import OUTPUT, build, numbers
from release import eligible

EXTENSION_ID = 'dpocbfdcnnfpanpbdkgifbjodobfmfle'
STATUS_READS = 6


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, data=None, headers=None):
    req = Request(url, data=data, headers=headers or {})
    with build_opener(NoRedirect).open(req, timeout=30) as response:
        return json.load(response)


def release_version(env):
    expected = env.get('VERIFIED_VERSION', '')
    if not eligible(env, expected):
        raise SystemExit('Release version did not advance')
    version = build('v' + expected)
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


def confirm_submission(status, version, initial):
    """Only repeat GET requests. An older live release may remain during review."""
    if initial not in ('PENDING_REVIEW', 'PUBLISHED'):
        raise SystemExit('Unexpected submission response. Inspect dashboard.')
    for attempt in range(STATUS_READS):
        if attempt:
            time.sleep(5)
        snapshot = status()
        if (snapshot.get('warned') or snapshot.get('takenDown') or
                snapshot.get('lastAsyncUploadState') not in (None, 'NOT_FOUND', 'SUCCEEDED')):
            raise SystemExit('Unexpected store status. Inspect dashboard.')
        confirmed = []
        for field, state in [('publishedItemRevisionStatus', 'PUBLISHED'),
                             ('submittedItemRevisionStatus', 'PENDING_REVIEW')]:
            if field not in snapshot:
                continue
            revision = snapshot[field]
            channels = revision.get('distributionChannels')
            if revision.get('state') != state or not isinstance(channels, list) or not channels:
                raise SystemExit('Unexpected revision or missing channels. Inspect dashboard.')
            versions = {entry.get('crxVersion') for entry in channels}
            if versions == {version}:
                confirmed.append(state)
            elif (state != 'PUBLISHED' or len(versions) != 1 or None in versions or
                  numbers(next(iter(versions))) >= numbers(version)):
                raise SystemExit('Store version mismatch. Inspect dashboard.')
        if len(confirmed) > 1 or (initial == 'PUBLISHED' and confirmed == ['PENDING_REVIEW']):
            raise SystemExit('Conflicting submission states. Inspect dashboard.')
        if confirmed:
            return confirmed[0]
    raise SystemExit('Store version not confirmed. Inspect dashboard before any further action.')


def main():
    env = os.environ
    version = release_version(env)
    if not all(env.get(key, '').strip() for key in (
            'CWS_PUBLISHER_ID', 'CWS_EXTENSION_ID', 'CWS_CLIENT_ID',
            'CWS_CLIENT_SECRET', 'CWS_REFRESH_TOKEN')):
        raise SystemExit('Missing chrome-web-store variables or secrets. No upload attempted.')
    publisher, item = env['CWS_PUBLISHER_ID'], env['CWS_EXTENSION_ID']
    if not re.fullmatch('[A-Za-z0-9_-]+', publisher) or item != EXTENSION_ID:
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
    payload = json.dumps(dict(publishType='DEFAULT_PUBLISH', skipReview=False,
                              blockOnWarnings=True)).encode()
    response = checked(request(host + path + ':publish', payload,
                               {**auth, 'Content-Type': 'application/json'}))
    state = confirm_submission(status, version, response.get('state'))
    if state == 'PENDING_REVIEW':
        print('Version', version, 'is pending review. Availability is not confirmed.')
    else:
        print('Store reports version', version, 'published. Verify listing availability.')


if __name__ == '__main__':
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f'Store or OAuth HTTP error {error.code}. Check dashboard before retrying.') from None
    except Exception:
        raise SystemExit('Store operation unconfirmed. Check credentials and dashboard before retrying.') from None
