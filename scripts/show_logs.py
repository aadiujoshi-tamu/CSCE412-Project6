"""Readable view of real JSONL events. Original JSONL remains the source of truth."""
import argparse
import json
from pathlib import Path

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('path', nargs='?')
    p.add_argument('--latest', choices=['demo','propose','apply','publish','verify','ci-build','ci-verify'])
    p.add_argument('--full', action='store_true')
    args = p.parse_args()
    files = sorted(Path('logs').glob(f'*-{args.latest or "*"}.jsonl'))
    path = Path(args.path) if args.path else (files[-1] if files else None)
    if not path: p.error('No matching logs exist; run the workflow first')
    print(f'Evidence: {path}')
    for line in path.read_text().splitlines():
        r = json.loads(line)
        print(f"\n{r['timestamp']}  {r['event']}  {r.get('role', '')}")
        if args.full: print(json.dumps(r, indent=2))
        elif r['event'] == 'agent_message': print(f"  {r['sender']} → {r['recipient']}: {r['task']['objective']}")
        elif r['event'] == 'model_response':
            print(f"  Bedrock request {r['request_id']} | tokens {r['usage']}")
            print(r['text'])
        elif r['event'] == 'agent_completed': print(f"  {r['result']['status']}: {r['result']['summary']}")
        elif r['event'] in ('git_commit','git_push','change_applied','run_failed'): print(json.dumps(r, indent=2))
    return 0

if __name__ == '__main__': raise SystemExit(main())
