#!/usr/bin/env python3
"""Offline structure/provenance checks; not a ChatGPT installer or LLM evaluation."""
import hashlib
import json
from pathlib import Path
import re
import sys


def validate(root):
    root = root.resolve()
    errors = []
    def require(condition, text):
        if not condition:
            errors.append(text)
    manifest = json.loads((root/'plugin.json').read_text())
    require(manifest.get('$schema') == 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json', 'Wrong portable schema')
    allowed = {'$schema', 'name', 'version', 'description', 'author', 'homepage', 'repository', 'license', 'keywords', 'extensions'}
    require(set(manifest) <= allowed, 'Unknown root manifest field')
    require(bool(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', manifest.get('name', ''))), 'Invalid name')
    require(len(manifest.get('name', '')) <= 64, 'Name too long')
    require(bool(re.fullmatch(r'\d+\.\d+\.\d+', manifest.get('version', ''))), 'Invalid version')
    for key in ['name', 'version', 'description', 'license']:
        require(isinstance(manifest.get(key), str), f'{key} must be a string')
    for overlay in ['.codex-plugin', '.claude-plugin']:
        m = json.loads((root/overlay/'plugin.json').read_text())
        require(all(m.get(k) == manifest.get(k) for k in ['name', 'version', 'license']), 'Manifest identity drift')
    expected = {'discovery-orchestrator', 'market-scanner', 'pain-point-miner', 'opportunity-evaluator', 'product-planner', 'validation-designer', 'decision-gate'}
    actual = {p.name for p in (root/'skills').iterdir() if p.is_dir()}
    require(actual == expected, 'Expected exactly seven stage folders')
    skill_paths = list((root/'skills').glob('*/SKILL.md'))
    require(len(skill_paths) == 7, 'Expected seven SKILL.md entrypoints')
    for path in skill_paths:
        text = path.read_text()
        match = re.match(r'\A---\n(.*?)\n---\n', text, re.S)
        require(bool(match), f'Missing frontmatter: {path.name}')
        if match:
            fields = dict(line.split(': ', 1) for line in match.group(1).splitlines())
            require(fields.get('name') == path.parent.name, 'Skill name/folder mismatch')
            require(bool(fields.get('description')), 'Missing skill description')
            require(len(text.split()) < 3000, 'Skill too long')
    # Local authored markdown links must resolve inside this plugin.
    for path in root.rglob('*.md'):
        if 'upstream' in path.parts:
            continue  # Preserved upstream external URLs are optional reading, not runtime dependencies.
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text()):
            if '://' in target or target.startswith('#'):
                continue
            resolved = (path.parent/target.split('#')[0]).resolve()
            require(resolved.is_relative_to(root) and resolved.exists(), f'Broken/escaping reference: {path.relative_to(root)} -> {target}')
    lock = json.loads((root/'references/source-lock.json').read_text())
    bundled = 0
    for record in lock['sources']:
        require(bool(re.fullmatch(r'[a-f0-9]{40}', record['commit'])), 'Unpinned upstream ref')
        dest = record['bundled_path']
        if dest:
            bundled += 1
            require(record['license'] == 'MIT', 'Restricted source bundled')
            p = root/dest
            require(p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == record['sha256'], f'Upstream bytes changed: {dest}')
        elif record['license'] == 'CC-BY-NC-SA-4.0':
            require(not dest, 'Restricted text must not be redistributed')
    require(bundled == 15, 'Expected thirteen original skills and two licenses')
    for owner, copyright_name in [('forjd', 'Forjd'), ('phuryn', 'Pawel Huryn')]:
        license_text = (root/f'references/upstream/{owner}/LICENSE').read_text()
        require(copyright_name in license_text and 'Permission is hereby granted' in license_text, 'MIT attribution incomplete')
    require(not (root/'references/upstream/deanpeters').exists(), 'Restricted upstream directory found')
    for file in root.rglob('*'):
        require(not file.is_symlink(), f'Symlink not allowed: {file}')
    return {'ok': not errors, 'errors': errors, 'skill_entrypoints': len(skill_paths), 'upstream_files': bundled, 'audited_sources': len(lock['sources']), 'scope': 'offline structure/provenance validation; host install and model behavior require separate verification'}


if __name__ == '__main__':
    result = validate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result['ok'] else 1)
