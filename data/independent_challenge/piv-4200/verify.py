import argparse
import json
import sys
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, required=True)
args = parser.parse_args()
repo = args.repo.resolve()
for location in (repo, repo / 'packages', repo / 'apps' / 'api'):
    sys.path.insert(0, str(location))

from labeltwin.evaluation import independent as ind
from labeltwin.rules.loader import load_dataset

root = Path(__file__).resolve().parent
manifest = json.loads((root / 'INPUT_MANIFEST.json').read_text(encoding='utf-8'))
if ind.file_hashes(root) != manifest['files']:
    raise SystemExit('Input hashes differ from the saved manifest.')
base = load_dataset()
intake = ind.load_intake(root, base)
findings = ind.check(intake, base)
expected_findings = {
    'preparer.yaml: statements.did_not_build_labeltwin_rules must be true',
    'preparer.yaml: statements.did_not_run_labeltwin_before_freezing must be true',
}
if set(findings) != expected_findings:
    raise SystemExit('Unexpected structure findings: ' + repr(findings))
results = ind.run_all(intake)
print('Verification results')
print('Two expected independence findings confirmed. Other structure checks pass.')
for result in results:
    print(result.case_id, result.expected, '->', result.found, 'AGREE' if result.agree else 'DISAGREE')
    for detail in result.details:
        print('  ', detail)
print(f'Agreement: {sum(result.agree for result in results)}/{len(results)}')
raise SystemExit(0 if all(result.agree for result in results) else 1)
