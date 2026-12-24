"""List what people wrote on /cloud that has not been handled yet. Standard library only.

    python3 viz/read_feedback.py          # new entries, oldest first, the owner's own ones marked

The read key is a network secret on the cloud environment and is added to the request there, never stored here.
Handled entries are listed by id in data/feedback_log.json. See FEEDBACK.md.
"""
import json
import subprocess
import sys
from pathlib import Path

URL = "https://cedh-production.up.railway.app/api/cloud/feedback"
LOG = Path(__file__).resolve().parent / "data/feedback_log.json"

done = {x["id"] for x in json.loads(LOG.read_text(encoding="utf-8"))["handled"]}
got = subprocess.run(["curl", "-sS", "-m", "60", "-w", "\n%{http_code}", URL], capture_output=True, text=True)
body, _, code = got.stdout.rpartition("\n")
if code != "200":
    sys.exit(f"Could not read the feedback: HTTP {code or 'none'} {body[:200]} {got.stderr[:200]}")
new = [e for e in reversed(json.loads(body)["entries"]) if e["id"] not in done]
print(json.dumps({"new": len(new), "entries": [{**e["detail"], "id": e["id"], "from": "owner" if e["from_owner"] else "visitor", "at": e["created_at"], "kind": e["kind"]} for e in new]}, ensure_ascii=False, indent=1))
