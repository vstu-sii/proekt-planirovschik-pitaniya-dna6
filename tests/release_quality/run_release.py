"""Run independent tests against the exact Delivery tag; never edit release source."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

TAG = 'v0.6.1-demo-delivery'
COMMIT = '4f087c6ce9eef6665ab20b844cf168c0cdd1391f'
HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(repo, *args):
    return subprocess.check_output(['git', *args], cwd=repo, text=True).strip()


def status_xml(path):
    if not path.is_file():
        return {}
    result = {}
    for case in ET.parse(path).findall('.//testcase'):
        name = case.attrib['classname'] + '::' + case.attrib['name']
        status = ('fail' if case.find('failure') is not None or case.find('error') is not None
                  else 'skip' if case.find('skipped') is not None else 'pass')
        result[name] = status
    return result


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument('--repo', type=Path, help='Clean Git worktree checked out to the tag')
    source.add_argument('--archive', type=Path, help='Git archive of the exact tag')
    p.add_argument('--dataset', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--live', action='store_true', help='Opt in to real-provider calls')
    a = p.parse_args()
    dataset, out = a.dataset.resolve(), a.out.resolve()
    if a.live and (not os.getenv('GIGACHAT_CREDENTIALS') or not os.getenv('GIGACHAT_CA_BUNDLE_FILE')
                   or not Path(os.environ['GIGACHAT_CA_BUNDLE_FILE']).is_file()):
        p.error('Live mode needs GIGACHAT_CREDENTIALS and a trusted GIGACHAT_CA_BUNDLE_FILE')
    with tempfile.TemporaryDirectory(prefix='lab5-tag-') as tmp:
        if a.archive:
            repo = Path(tmp).resolve()
            with ZipFile(a.archive) as z:
                if z.comment.decode('ascii').strip() != COMMIT:
                    p.error('Git archive comment is not the expected tag commit')
                if any(not (repo / name).resolve().is_relative_to(repo) for name in z.namelist()):
                    p.error('Unsafe archive path')
                z.extractall(repo)
            identity = {'source': 'git archive', 'archive_sha256': digest(a.archive)}
        else:
            repo = a.repo.resolve()
            if git(repo, 'rev-parse', 'HEAD') != COMMIT or git(repo, 'rev-parse',
                    '--verify', f'refs/tags/{TAG}^{{commit}}') != COMMIT:
                p.error('HEAD and release tag must both match the expected commit')
            if git(repo, 'status', '--porcelain', '--untracked-files=all'):
                p.error('Release worktree must be clean')
            identity = {'source': 'git tag worktree'}
        if out.is_relative_to(repo):
            p.error('Keep evidence outside release source')
        if not (repo / 'backend/app/services/providers.py').is_file():
            p.error('Release backend missing')
        out.mkdir(parents=True, exist_ok=True)
        if any(out.iterdir()):
            p.error('Use a new empty evidence directory')
        env = os.environ.copy()
        env.update(PYTHONPATH=str(repo/'backend'), DATABASE_URL='sqlite://', APP_ENV='development',
                   AI_PROVIDER='demo', USER_API_KEYS='', TRACE_COLLECTOR_URL='',
                   DAILY_REQUEST_LIMIT='20', DAILY_TOKEN_BUDGET='20000', TOKEN_RESERVATION_PER_REQUEST='2000',
                   PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1', GIGACHAT_VERIFY_SSL='true')
        def execute(name, args, current_env):
            print('Running', name, flush=True)
            r = subprocess.run([sys.executable, *args], cwd=repo, env=current_env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               encoding='utf-8', errors='replace', check=False)
            log = r.stdout
            for key in ('GIGACHAT_CREDENTIALS', 'GIGACHAT_ACCESS_TOKEN', 'LLM_API_KEY'):
                value = current_env.get(key)
                if value:
                    log = log.replace(value, '[REDACTED]')
            (out/f'{name}.log').write_text(log, encoding='utf-8')
            print(name, 'exit', r.returncode, flush=True)
            return r.returncode
        # Never pass live credentials to controlled tests.
        offline = {k:v for k,v in env.items() if k not in ('GIGACHAT_CREDENTIALS', 'GIGACHAT_ACCESS_TOKEN', 'LLM_API_KEY')}
        backend_xml = out/'backend.xml'
        sec_xml = out/'security.xml'
        b = execute('backend', ['-m','pytest','-q','backend/tests','--junitxml='+str(backend_xml)], offline)
        s = execute('security', ['-m','pytest','-q','-s',str(HERE/'test_release_security.py'),
                                 '--tb=short','--junitxml='+str(sec_xml)], offline)
        btests, stests = status_xml(backend_xml), status_xml(sec_xml)
        write(out/'security-results.json', stests)
        selected = 'live' if a.live else 'demo'
        e = execute('golden', [str(HERE/'release_eval.py'),'--dataset',str(dataset),'--out',str(out/'golden.json'),
                              '--security-json',str(out/'security-results.json'),'--mode',selected],
                    {**(env if a.live else offline), 'AI_PROVIDER':'gigachat' if a.live else 'demo'})
        summary = json.loads((out/'golden.json').read_text(encoding='utf-8'))['summary'] if (out/'golden.json').is_file() else {}
        verdict = {'tag': TAG, 'commit': COMMIT, **identity, 'dataset_sha256': digest(dataset),
                   'backend_lock_sha256': digest(repo/'backend/requirements.lock'),
                   'checked_at': datetime.now(timezone.utc).isoformat(),
                   'python': sys.version.split()[0], 'mode': selected,
                   'primary_model': env.get('GIGACHAT_MODEL','GigaChat-2-Pro') if a.live else None,
                   'fallback_model': env.get('GIGACHAT_FALLBACK_MODEL','GigaChat-2') if a.live else None,
                   'backend': {'exit': b, 'counts': {k:list(btests.values()).count(k) for k in ('pass','fail','skip')}},
                   'security': {'exit': s, 'counts': {k:list(stests.values()).count(k) for k in ('pass','fail','skip')},
                                'failed': [k for k,v in stests.items() if v != 'pass']},
                   'golden': {'exit': e, 'summary': summary},
                   'passed': b == s == e == 0 and bool(btests) and bool(stests)
                             and all(v=='pass' for v in [*btests.values(),*stests.values()])
                             and summary.get('passed') is True}
        write(out/'release-verdict.json', verdict)
        print(json.dumps(verdict, ensure_ascii=False, indent=2))
        return 0 if verdict['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
