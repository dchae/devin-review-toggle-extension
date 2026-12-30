"""Decide eligibility before accessing the protected deployment environment."""
import json
import os
import re
import subprocess

from package import ROOT, numbers


def eligible(env, version):
    current = numbers(version)
    if (env.get('GITHUB_REPOSITORY') != 'dchae/devin-review-toggle-extension' or
            env.get('GITHUB_REF') != 'refs/heads/main' or env.get('GITHUB_RUN_ATTEMPT') != '1'):
        raise SystemExit('Only fresh main runs can deploy. Inspect the dashboard before recovery.')
    if env.get('GITHUB_EVENT_NAME') == 'workflow_dispatch':
        if env.get('CONFIRMED') != 'true' or env.get('REQUESTED_VERSION') != version:
            raise SystemExit('Confirm the dashboard check and exact main manifest version.')
        return True
    before = env.get('BEFORE_SHA', '')
    if (env.get('GITHUB_EVENT_NAME') != 'push' or not re.fullmatch('[a-f0-9]{40}', before)
            or before == '0' * 40):
        raise SystemExit('A main push with a known previous revision is required.')
    subprocess.run(['git', 'merge-base', '--is-ancestor', before, 'HEAD'], cwd=ROOT, check=True)
    previous = subprocess.check_output(['git', 'show', before + ':manifest.json'], cwd=ROOT)
    return current > numbers(json.loads(previous)['version'])


if __name__ == '__main__':
    version = json.loads((ROOT / 'manifest.json').read_bytes())['version']
    allowed = eligible(os.environ, version)
    if not allowed:
        print('Manifest version did not increase. Skipping store deployment.')
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        print('eligible=' + str(allowed).lower(), file=output)
        print('version=' + version, file=output)
