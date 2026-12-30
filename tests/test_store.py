"""Offline release checks. All HTTP calls are replaced with fixtures."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import store
import release

VERSION = json.loads((ROOT / 'manifest.json').read_text())['version']
ITEM = 'dpocbfdcnnfpanpbdkgifbjodobfmfle'
IDENTITY = dict(itemId=ITEM, name='publishers/demo/items/' + ITEM)
UPLOAD = dict(IDENTITY, uploadState='SUCCEEDED', crxVersion=VERSION)
TOKEN = dict(access_token='fixture')


def revision(state, *versions):
    return dict(state=state, distributionChannels=[dict(crxVersion=v) for v in versions])


PENDING = dict(IDENTITY, submittedItemRevisionStatus=revision('PENDING_REVIEW', VERSION))
LIVE = dict(IDENTITY, publishedItemRevisionStatus=revision('PUBLISHED', VERSION))


class MainCheckTest(unittest.TestCase):
    def test_stale_checkout_detected_after_remote_advances(self):
        with tempfile.TemporaryDirectory() as tmp:
            origin = Path(tmp) / 'origin'
            clone = Path(tmp) / 'clone'

            def git(*args):
                return subprocess.check_output(['git', *args], text=True).strip()

            def commit():
                git('-C', origin, '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
                    'commit', '--allow-empty', '-m', 'test')

            git('init', '-q', '-b', 'main', origin)
            commit()
            git('clone', '-q', origin, clone)
            env = dict(os.environ, GITHUB_REF='refs/heads/main', GITHUB_SHA=git('-C', clone, 'rev-parse', 'HEAD'))
            cmd = ['bash', ROOT / 'scripts/check-main.sh']
            subprocess.run(cmd, cwd=clone, env=env, check=True)
            commit()
            result = subprocess.run(cmd, cwd=clone, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('stale', result.stderr)


class StoreTest(unittest.TestCase):
    def setUp(self):
        env = dict(GITHUB_REPOSITORY='dchae/devin-review-toggle-extension',
                   GITHUB_REF='refs/heads/main', VERIFIED_VERSION=VERSION, BEFORE_SHA='a' * 40, GITHUB_EVENT_NAME='push',
                   GITHUB_RUN_ATTEMPT='1', CWS_PUBLISHER_ID='demo', CWS_EXTENSION_ID=ITEM,
                   CWS_CLIENT_ID='fixture', CWS_CLIENT_SECRET='fixture', CWS_REFRESH_TOKEN='fixture',
                   EXPECTED_SHA256=hashlib.sha256(b'fixture').hexdigest())
        for replacement in (patch.dict(os.environ, env, clear=True),
                            patch.object(release.subprocess, 'run'),
                            patch.object(release.subprocess, 'check_output',
                                         return_value=b'{"version":"0.0.1"}'),
                            patch.object(store, 'build', return_value=VERSION),
                            patch.object(store, 'OUTPUT', Mock(read_bytes=lambda: b'fixture')),
                            patch.object(store.time, 'sleep')):
            replacement.start()
            self.addCleanup(replacement.stop)

    def test_push_or_confirmed_main_dispatch_only(self):
        with patch.object(store, 'request') as api:
            for bad in [dict(GITHUB_EVENT_NAME='pull_request'), dict(GITHUB_REF='refs/tags/v1.1.1'), dict(GITHUB_REF='refs/heads/dev'),
                        dict(GITHUB_REPOSITORY='other/fork'), dict(GITHUB_RUN_ATTEMPT='2'),
                        dict(GITHUB_EVENT_NAME='workflow_dispatch'), dict(EXPECTED_SHA256='bad'),
                        dict(GITHUB_EVENT_NAME='workflow_dispatch', CONFIRMED='true',
                             REQUESTED_VERSION=VERSION + '.0'), dict(BEFORE_SHA='0' * 40)]:
                with patch.dict(os.environ, bad), self.assertRaises(SystemExit):
                    store.main()
            api.assert_not_called()
        with patch.dict(os.environ, GITHUB_EVENT_NAME='workflow_dispatch', CONFIRMED='true', REQUESTED_VERSION=VERSION):
            self.assertEqual(store.release_version(os.environ), VERSION)
            store.build.assert_called_with('v' + VERSION)

    def test_numeric_version_progression_from_exact_before_commit(self):
        for before, after, allowed in [('1.9', '1.10', True), ('1.2.0.0', '1.2', False),
                                       ('1.10.0', '1.9.9', False), ('1.2', '1.2.0.1', True)]:
            release.subprocess.check_output.return_value = json.dumps({'version': before})
            self.assertEqual(release.eligible(os.environ, after), allowed)
            release.subprocess.check_output.assert_called_with(
                ['git', 'show', 'a' * 40 + ':manifest.json'], cwd=ROOT)

    def test_missing_configuration_never_contacts_google(self):
        for key in ['CWS_PUBLISHER_ID', 'CWS_EXTENSION_ID', 'CWS_CLIENT_ID',
                    'CWS_CLIENT_SECRET', 'CWS_REFRESH_TOKEN']:
            with patch.dict(os.environ, {key: ''}), patch.object(store, 'request') as api:
                with self.assertRaisesRegex(SystemExit, 'No upload attempted'):
                    store.main()
                api.assert_not_called()

    def test_main_push_submits_for_normal_publication(self):
        for state in ['PENDING_REVIEW', 'PUBLISHED']:
            replies = [TOKEN, IDENTITY, UPLOAD, IDENTITY, dict(IDENTITY, state=state),
                       PENDING if state == 'PENDING_REVIEW' else LIVE]
            with patch.object(store, 'request', side_effect=replies) as api:
                store.main()
                self.assertTrue(api.call_args_list[2].args[0].endswith('/upload/v2/' + IDENTITY['name'] + ':upload'))
                self.assertEqual(api.call_args_list[2].args[1], b'fixture')
                self.assertTrue(api.call_args_list[4].args[0].endswith(':publish'))
                self.assertTrue(api.call_args.args[0].endswith(':fetchStatus'))
                self.assertEqual(json.loads(api.call_args_list[4].args[1]),
                                 dict(publishType='DEFAULT_PUBLISH', skipReview=False, blockOnWarnings=True))

    def test_async_wait(self):
        replies = [TOKEN, IDENTITY, dict(IDENTITY, uploadState='IN_PROGRESS'),
                   dict(IDENTITY, lastAsyncUploadState='IN_PROGRESS'),
                   dict(IDENTITY, lastAsyncUploadState='SUCCEEDED'), IDENTITY,
                   dict(IDENTITY, state='PENDING_REVIEW'), PENDING]
        with patch.object(store, 'request', side_effect=replies) as api:
            store.main()
            self.assertEqual(api.call_count, 8)

    def test_preflight_blocks_duplicate_or_unclear_revisions(self):
        for status in [{}, dict(IDENTITY, lastAsyncUploadState='IN_PROGRESS'),
                       dict(IDENTITY, takenDown=True), dict(IDENTITY, itemId='wrong'),
                       *[dict(IDENTITY, submittedItemRevisionStatus=dict(state=s))
                         for s in ['PENDING_REVIEW', 'STAGED', 'UNKNOWN']],
                       *[dict(IDENTITY, publishedItemRevisionStatus=dict(
                           state='PUBLISHED', distributionChannels=[dict(crxVersion=v)]))
                         for v in [VERSION, '65535.65535.65535.65535']]]:
            with patch.object(store, 'request', side_effect=[TOKEN, status]) as api:
                with self.assertRaises(SystemExit):
                    store.main()
                self.assertEqual(api.call_count, 2)

    def test_ambiguous_uploads_never_publish(self):
        for tail in [[dict(UPLOAD, crxVersion='0.1')], [dict(IDENTITY, uploadState='SUCCEEDED')],
                     [dict(IDENTITY, uploadState='FAILED')],
                     [dict(IDENTITY, uploadState='IN_PROGRESS'), IDENTITY],
                     [UPLOAD, dict(IDENTITY, submittedItemRevisionStatus=dict(state='STAGED'))]]:
            with patch.object(store, 'request', side_effect=[TOKEN, IDENTITY] + tail) as api:
                with self.assertRaises(SystemExit):
                    store.main()
                self.assertFalse(any(c.args[0].endswith(':publish') for c in api.call_args_list))

    def test_uncertain_submission_never_retries(self):
        with patch.object(store, 'request', side_effect=[TOKEN, IDENTITY, UPLOAD, IDENTITY, TimeoutError]) as api:
            with self.assertRaises(TimeoutError):
                store.main()
            self.assertEqual(api.call_count, 5)

    def test_different_valid_id_stops_before_oauth(self):
        with patch.dict(os.environ, CWS_EXTENSION_ID='a' * 32), patch.object(store, 'request') as api:
            with self.assertRaises(SystemExit):
                store.main()
            api.assert_not_called()

    def test_post_publish_ambiguity_never_resubmits(self):
        for snapshot in [dict(PENDING, itemId='wrong'),
                         dict(PENDING, submittedItemRevisionStatus=revision('PENDING_REVIEW', '0.1')),
                         dict(PENDING, submittedItemRevisionStatus=revision('STAGED', VERSION)),
                         dict(PENDING, submittedItemRevisionStatus=revision('PENDING_REVIEW')),
                         dict(PENDING, submittedItemRevisionStatus=revision('PENDING_REVIEW', VERSION, '0.1')),
                         dict(PENDING, publishedItemRevisionStatus=revision('PUBLISHED', VERSION)),
                         dict(PENDING, publishedItemRevisionStatus=revision('PUBLISHED', '65535'))]:
            replies = [TOKEN, IDENTITY, UPLOAD, IDENTITY, dict(IDENTITY, state='PENDING_REVIEW'), snapshot]
            with patch.object(store, 'request', side_effect=replies) as api:
                with self.assertRaises(SystemExit):
                    store.main()
                self.assertEqual(sum(c.args[0].endswith(':publish') for c in api.call_args_list), 1)
                self.assertEqual(api.call_count, 6)

    def test_bounded_reads_never_repeat_publish(self):
        previous = dict(IDENTITY, publishedItemRevisionStatus=revision('PUBLISHED', '0.1'))
        for stale in [IDENTITY, previous]:
            replies = [TOKEN, IDENTITY, UPLOAD, IDENTITY, dict(IDENTITY, state='PENDING_REVIEW')]
            with patch.object(store, 'request', side_effect=replies + [stale] * 6) as api:
                with self.assertRaisesRegex(SystemExit, 'not confirmed'):
                    store.main()
                self.assertEqual(api.call_count, 11)
                self.assertTrue(all(c.args[0].endswith(':fetchStatus') and len(c.args) == 1
                                    for c in api.call_args_list[5:]))

    def test_previous_live_release_during_review_and_fast_approval(self):
        previous = dict(IDENTITY, publishedItemRevisionStatus=revision('PUBLISHED', '0.1'))
        pending = dict(previous, submittedItemRevisionStatus=revision('PENDING_REVIEW', VERSION))
        for final, state in [(pending, 'PENDING_REVIEW'), (LIVE, 'PUBLISHED')]:
            fetch = Mock(side_effect=[previous, final])
            self.assertEqual(store.confirm_submission(fetch, VERSION, 'PENDING_REVIEW'), state)
            self.assertEqual(fetch.call_count, 2)
