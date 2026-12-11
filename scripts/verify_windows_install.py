"""Verify an extracted Windows release in a fresh, offline virtual environment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
import zipfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--report', type=Path, default=Path('reports/final-offline-install.json'))
    args = parser.parse_args()
    archive = args.archive.resolve()
    root = Path(__file__).resolve().parents[1]
    target = Path(tempfile.mkdtemp(prefix='statute-desk-final-offline-')).resolve()
    with zipfile.ZipFile(archive) as package:
        for info in package.infolist():
            destination = (target / info.filename).resolve()
            if target not in destination.parents:
                raise ValueError('Archive path leaves extraction directory')
            if info.filename.endswith('/config.yaml') or '/data/' in info.filename or '/.runtime/' in info.filename:
                raise ValueError('Private runtime data in release')
        package.extractall(target)
    install = target / 'statute-desk-1.0.0'
    env = os.environ.copy()
    env.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', PIP_NO_INDEX='1', PIP_DISABLE_PIP_VERSION_CHECK='1',
               PYTHONIOENCODING='utf-8', STATUTE_SETUP_PASSWORD=secrets.token_urlsafe(24))
    log = root / '.runtime/final-offline-install.log'
    started = time.monotonic()
    with log.open('w', encoding='utf-8') as output:
        result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(install/'install.ps1'), '-Username', 'release-review'],
                                cwd=install, env=env, stdout=output, stderr=subprocess.STDOUT)
    elapsed = round(time.monotonic()-started, 2)
    report = dict(archive=archive.name, archive_sha256=hashlib.file_digest(archive.open('rb'), 'sha256').hexdigest(),
        exit_code=result.returncode, elapsed_seconds=elapsed,
        environment='Fresh ZIP extraction and isolated Python venv on the same Windows machine; package/model network access disabled by offline environment settings. Not an independently provisioned PC.',
        extraction_directory=str(install), source_hashes={name:hashlib.sha256((install/name).read_bytes()).hexdigest() for name in ['app/qa.py','app/retrieval.py','app/main.py','app/workspace.py','eval/questions.json']})
    if result.returncode == 0:
        tests = root / 'reports/final-offline-tests.txt'
        with tests.open('w',encoding='utf-8') as output:
            check = subprocess.run([str(install/'.venv/Scripts/python.exe'), '-m', 'pytest', '-v'], cwd=install, env=env, stdout=output, stderr=subprocess.STDOUT)
        report['tests_exit_code'] = check.returncode
        smoke = """import os,re
from fastapi.testclient import TestClient
from app.main import app
with TestClient(app) as c:
 page=c.get('/login'); token=re.search(r'name="csrf_token" value="([^"]+)"',page.text).group(1)
 r=c.post('/login',data={'username':'release-review','password':os.environ['STATUTE_SETUP_PASSWORD'],'csrf_token':token})
 assert r.status_code==200 and 'Research, with a reference' in r.text
 assert c.get('/library').status_code==200
 assert c.get('/health').status_code==200
 print('Fresh installation: real account login, library and health passed')
"""
        check = subprocess.run([str(install/'.venv/Scripts/python.exe'), '-c', smoke], cwd=install, env=env, capture_output=True,text=True)
        report['smoke_exit_code'] = check.returncode
        report['smoke_output'] = check.stdout if check.returncode==0 else check.stderr
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(report,indent=2),encoding='utf-8')
    (root/'.runtime/final-offline-test-path.txt').write_text(str(install),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)
    raise SystemExit(result.returncode or report.get('tests_exit_code',1) or report.get('smoke_exit_code',1))


if __name__ == '__main__':
    main()
