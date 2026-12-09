"""Persistent circuit breaker using prior GitHub Actions runs (read only)."""
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from engine import utc, within_window

def blocked(runs, current_id, start):
    # Any prior non-success conclusion in this activation window requires review.
    return any(str(r['id']) != current_id and utc(r['created_at']) >= start and
               r['status'] == 'completed' and r.get('conclusion') not in ('success','skipped')
               for r in runs)

def main():
    start = utc(os.environ['OCI_WINDOW_START'])
    if not within_window(start, datetime.now(timezone.utc)):
        print('WINDOW_CLOSED'); return 3
    repo = os.environ['GITHUB_REPOSITORY']
    workflow = os.environ['OCI_WORKFLOW_FILE']
    api = os.environ['GITHUB_API_URL']
    page = 1
    while True:
        q = urllib.parse.urlencode({'per_page':100,'page':page,'created':'>='+start.isoformat()})
        url = f'{api}/repos/{repo}/actions/workflows/{workflow}/runs?{q}'
        req = urllib.request.Request(url, headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'], 'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
        with urllib.request.urlopen(req, timeout=20) as r:
            rows = json.load(r)['workflow_runs']
        if blocked(rows,os.environ['GITHUB_RUN_ID'],start):
            print('CIRCUIT_OPEN: prior failed/cancelled run; inspect and explicitly reauthorize'); return 1
        if len(rows) < 100: break
        page += 1
        if page > 10: print('HISTORY_INCOMPLETE'); return 1
    print('HISTORY_PASS'); return 0

if __name__=='__main__': sys.exit(main())
