"""Summarize the audited manifest and record the precise paths of proof inputs."""
import json
from certify import HERE, TRIM, digest


def main():
    groups = json.loads((HERE/'manifest.json').read_text())
    assert set(groups) == {'c11', 'b0', 'b2', 'b4', 'b6', 'b8'}
    known = {}
    files = [TRIM, TRIM.parent/'certify_strata.py', TRIM.parent/'drat-trim-src'/'drat-trim.c',
             HERE/'manifest.json', HERE/'README.md', HERE/'pilot.log', *HERE.glob('*.py'),
             *HERE.glob('b0_replay.*'),
             *(HERE/'proofs').glob('*.tree'), *(HERE/'covers').glob('*.*')]
    print('Group,leaves,solve_seconds,check_seconds,proof_bytes')
    for label, rows in groups.items():
        assert rows
        print(label, len(rows), round(sum(r['solve_s'] for r in rows),3),
              round(sum(r['verify_s'] for r in rows),3),
              sum(r['drat_bytes'] for r in rows), sep=',')
        for r in rows:
            old = label == 'b0'
            prefix = (TRIM.parent if old else HERE) / 'proofs' / r['case']
            for ext in ('cnf','drat'):
                f = prefix.with_suffix('.'+ext)
                assert f not in known
                known[f] = r[ext+'_sha256']
            files.append(prefix.with_suffix('.verify.log' if old else '.log'))
            if not old:
                files.append(prefix.with_suffix('.json'))
    import os
    hashes = {**known, **{file:digest(file) for file in files}}
    with (HERE/'checksums.sha256').open('w') as dest:
        for path, sha in sorted(hashes.items()):
            print(sha, os.path.relpath(path,HERE),sep='  ',file=dest)


if __name__ == '__main__':
    main()
