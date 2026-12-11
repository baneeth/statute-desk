"""Audit a built release for private state and verify its fresh seed database."""
import argparse,hashlib,json,sqlite3,tempfile,zipfile
from pathlib import Path

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);a=p.parse_args()
 private=Path('.runtime/browser-login.json');secrets=[]
 if private.exists():secrets.append(json.loads(private.read_text())['password'])
 secret=Path('data/.session-secret')
 if secret.exists():secrets.append(secret.read_text().strip())
 with zipfile.ZipFile(a.archive) as z:
  names=z.namelist()
  banned=[n for n in names if any(x in n.split('/') for x in ['data','.runtime','.venv','__pycache__']) or n.endswith('/config.yaml')]
  if banned:raise ValueError('Private paths in release: '+str(banned))
  for n in names:
   if Path(n).suffix in ['.py','.md','.txt','.json','.yaml','.html','.ps1']:
    text=z.read(n).decode('utf-8',errors='replace')
    if any(s and s in text for s in secrets):raise ValueError('Private secret found in '+n)
  required=['AGENTS.md','agent.md','docs/PROJECT_GUIDE.md','docs/INTERVIEW_GUIDE.md','docs/OPERATIONS.md','docs/DECISIONS.md','reports/evaluation-results.json','reports/calibration-review.md','reports/manual-source-review.md']
  assert all('statute-desk-1.0.0/'+n in names for n in required)
  f=tempfile.NamedTemporaryFile(suffix='.db',delete=False);f.write(z.read('statute-desk-1.0.0/seed/legal.db'));f.close()
  c=sqlite3.connect(f.name);counts={t:c.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ['users','answers','threads','thread_entries','pins','answer_owners','usage_events','evaluation_runs']};assert not any(counts.values())
  assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
  sections=c.execute('SELECT COUNT(*) FROM sections').fetchone()[0];c.close();Path(f.name).unlink()
  results=json.loads(z.read('statute-desk-1.0.0/reports/evaluation-results.json'));assert results['status']=='completed' and len(results['results'])==40
 report=dict(archive=a.archive.name,sha256=hashlib.file_digest(a.archive.open('rb'),'sha256').hexdigest(),files=len(names),private_rows=counts,corpus_sections=sections,private_secret_scan='passed',documentation='present',evaluation='40 completed')
 destination=a.archive.with_suffix('.audit.json');destination.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
