#!/usr/bin/env python3
"""Check the preserved release and its documented README correction."""
import ast
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    record = json.loads((ROOT / 'docs/MIGRATION.json').read_text(encoding='utf-8'))
    errors = []
    try:
        receipt_path = ROOT / 'docs/MAINTENANCE_2026-12-20.json'
        if receipt_path.is_symlink():
            raise ValueError('receipt must not be a symlink')
        receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
        baseline = [entry['sha256'] for entry in record['preserved_files']
                    if entry['path'] == 'README.md']
        if (type(receipt['schema_version']) is not int or receipt['schema_version'] != 1
                or type(receipt['repository_id']) is not int or receipt['repository_id'] != 1412933432
                or receipt['base_commit'] != '894070f98af2572b21f4c875b5a862ee5a4f9f06'
                or receipt['path'] != 'README.md' or baseline != [receipt['original_sha256']]
                or not re.fullmatch(r'[0-9a-f]{64}', receipt['current_sha256'])
                or receipt['current_sha256'] == receipt['original_sha256']
                or not isinstance(receipt['reason'], str) or not receipt['reason'].strip()):
            raise ValueError('invalid maintenance receipt')
    except (OSError, ValueError, TypeError, KeyError):
        print(json.dumps({'tool': record['slug'], 'valid': False,
                          'errors': ['invalid README maintenance receipt']}))
        return 1
    for entry in record['preserved_files']:
        path = ROOT / entry['path']
        expected = receipt['current_sha256'] if entry['path'] == 'README.md' else entry['sha256']
        if not path.is_file() or path.is_symlink():
            errors.append('missing or symlink: ' + entry['path'])
        elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            errors.append('changed preserved file: ' + entry['path'])
    for path in ROOT.rglob('*'):
        if '.git' in path.parts or '__pycache__' in path.parts or not path.is_file():
            continue
        if path.suffix == '.py':
            text = path.read_text(encoding='utf-8')
            ast.parse(text, filename=str(path))
            if ('mytest' + '.app') in text:
                errors.append('executable promotion: ' + str(path.relative_to(ROOT)))
        if path.name.upper() in ('AGENTS.MD', 'AGENTS.OVERRIDE.MD'):
            errors.append('unexpected agent instruction: ' + str(path.relative_to(ROOT)))
        if path.suffix == '.md':
            for target in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
                if target.startswith(('https://', 'http://', '#', 'mailto:')):
                    continue
                local = target.split('#', 1)[0]
                if local and not (path.parent / local).exists():
                    errors.append('broken local link: ' + str(path.relative_to(ROOT)) + ' -> ' + target)
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    if readme.count('<!-- OPTIONAL_MYTEST_START -->') != 1:
        errors.append('README invitation count changed')
    if (ROOT / 'OPTIONAL_MYTEST.md').is_file() != (record['guidance_group'] in ('strong', 'maximal')):
        errors.append('guide/group mismatch')
    print(json.dumps({'tool': record['slug'], 'valid': not errors, 'errors': errors}, indent=2))
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
