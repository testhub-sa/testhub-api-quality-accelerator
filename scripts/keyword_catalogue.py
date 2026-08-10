#!/usr/bin/env python3
"""Emit the UI keyword catalogue, diffed against the framework accelerator.

The Studio's UI engine deliberately generates specs that call only a keyword
layer, never raw Playwright, so that the framework team's own implementation can
be swapped underneath without invalidating a single generated test. That only
holds while both sides agree on keyword NAMES — which is what this catalogue is
for. It parses the two sources rather than restating them by hand, so it cannot
drift from the code the way a wiki page would.

    python3 scripts/keyword_catalogue.py [--accelerator PATH] [--out FILE]

Without --accelerator it falls back to the committed snapshot in
references/accelerator-keywords.json, so the diff is reproducible without the
accelerator checkout present.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / 'references' / 'accelerator-keywords.json'

# Human phrasing for the keywords a non-technical user picks from. Only the
# Studio's own surface needs these; unmapped keywords fall back to their name.
PHRASES = {
    'openBrowser': 'open a browser',
    'openURL': 'open a browser at a URL',
    'goToURL': 'navigate to a URL',
    'closeBrowser': 'close the browser',
    'closeAllBrowsers': 'close every browser',
    'closeCurrentWindow': 'close the current window',
    'refreshPage': 'refresh the page',
    'getCurrentUrl': 'read the current URL',
    'getTitle': 'read the page title',
    'maximizeWindow': 'maximise the window',
    'minimizeWindow': 'minimise the window',
    'click': 'click an element',
    'doubleClick': 'double-click an element',
    'fill': 'fill a field',
    'type': 'type into a field',
    'clear': 'clear a field',
    'check': 'tick a checkbox',
    'uncheck': 'untick a checkbox',
    'selectOption': 'choose a dropdown option',
    'hover': 'hover over an element',
    'pressKey': 'press a key',
    'uploadFile': 'upload a file',
    'getText': 'read an element’s text',
    'getValue': 'read a field’s value',
    'isVisible': 'check whether an element is visible',
    'waitForVisible': 'wait until an element appears',
    'waitForHidden': 'wait until an element disappears',
    'expectVisible': 'assert an element is visible',
    'expectHidden': 'assert an element is hidden',
    'expectText': 'assert an element’s text',
    'expectValue': 'assert a field’s value',
    'expectEnabled': 'assert an element is enabled',
    'expectDisabled': 'assert an element is disabled',
    'expectTitle': 'assert the page title',
    'expectUrlContains': 'assert the URL contains text',
}

# Keywords that mean the same thing under a different name on each side. This is
# the whole point of the exercise: these are decisions someone has to make, not
# bugs. Studio name -> accelerator name.
KNOWN_ALIASES = {
    'selectOption': 'selectDropdown',
    'getValue': 'getInputValue',
    'expectVisible': 'verifyVisible',
    'expectHidden': 'verifyHidden',
    'expectText': 'verifyText',
    'expectEnabled': 'verifyEnabled',
    'expectDisabled': 'verifyDisabled',
    'expectUrlContains': 'verifyURL',
}

# Matches all three shapes in play: `export async function click(...)` in the
# Studio's element layer, `async openBrowser(...)` class methods in its browser
# layer, and bare `click(...): Promise<void>;` interface members in the
# accelerator. `function` is optional and must be consumed, or every
# `export function` keyword is silently dropped.
# ── Tier 2: the business-readable vocabulary ────────────────────────────────
# From the team's Playwright_ReusableFunctions doc, which lays out three tiers:
#
#     SF Reusable        "Click New"                     domain
#     Base Layer         "Click Button", "Input Text"    business-readable  <- the deliverable
#     SeleniumLibraries  click, fill, type               primitives
#
# The naming is Robot Framework's SeleniumLibrary vocabulary, which is the point:
# the team is coming from Robot and the keywords have to read the same. Comparing
# only the primitive tiers (which this script did first) misses the actual work —
# both implementations already agree there. Each entry maps a target keyword to
# the primitives it needs, so "what is left to build" is derived, not guessed.
TARGET_VOCABULARY = {
    # phrase                       primitives it composes from
    'Open Browser':                ['openBrowser'],
    'Open URL':                    ['openURL'],
    'Go To URL':                   ['goToURL'],
    'Close Browser':               ['closeBrowser'],
    'Close All Browsers':          ['closeAllBrowsers'],
    'Close Current Window':        ['closeCurrentWindow'],
    'Refresh Page':                ['refreshPage'],
    'Get Current URL':             ['getCurrentUrl'],
    'Get Title':                   ['getTitle'],
    'Maximize Window':             ['maximizeWindow'],
    'Minimize Window':             ['minimizeWindow'],
    'Verify the current URL':      ['verifyURL'],
    'Verify the page title':       ['getTitle'],
    'Navigate Back':               ['navigateBack'],
    'Navigate Forward':            ['navigateForward'],
    'Open a link in a new tab':    ['openNewTab'],
    'Close the current tab':       ['closeCurrentWindow'],
    'Close a selected tab':        ['closeTab'],
    'Switch Window':               ['switchWindow'],
    'Click Button':                ['click'],
    'Click Element':               ['click'],
    'Click Link':                  ['click'],
    'Click Tab':                   ['click'],
    'Click Menu':                  ['click'],
    'DoubleClick':                 ['doubleClick'],
    'RightClick':                  ['rightClick'],
    'MouseHover':                  ['hover'],
    'Input Text':                  ['fill'],
    'Clear Element Text':          ['clear'],
    'Select Checkbox':             ['check'],
    'Unselect Checkbox':           ['uncheck'],
    'Select Radio Button':         ['selectRadio'],
    'Select From List By Label':   ['selectDropdown'],
    'Select From List By Value':   ['selectDropdown'],
    'Get Text':                    ['getText'],
    'Get Value':                   ['getInputValue'],
    'Get Element Attribute':       ['verifyAttribute'],
    'Element Should Be Visible':   ['verifyVisible'],
    'Element Should Not Be Visible': ['verifyHidden'],
    'Wait Until Element Is Visible': ['waitForVisible'],
    'Wait Until Page Contains':    ['waitForPageContains'],
    'Select Frame':                ['selectFrame'],
    'Unselect Frame':              ['unselectFrame'],
    'Handle Alert':                ['handleAlert'],
    'Execute JavaScript':          ['executeJavaScript'],
    'Press Keys':                  ['pressKey'],
}

SIG = re.compile(r'^\s*(?:export\s+)?(?:public\s+|protected\s+)?(?:async\s+)?'
                 r'(?:function\s+)?([a-zA-Z][a-zA-Z0-9]*)\s*(?:<[^>]*>)?\s*\(([^)]*)\)\s*:', re.M)
# Internal helpers and control-flow keywords that are not part of the surface a
# test author picks from. `resolve` and `escapeRegExp` are implementation
# details of the element layer; without excluding them they read as keywords the
# accelerator is missing, which sends someone off to implement nothing.
SKIP = {'constructor', 'resolve', 'escapeRegExp', 'super',
        'if', 'for', 'while', 'switch', 'catch'}


def params_of(raw: str) -> list[dict]:
    """Parse a TS parameter list into {name, optional} entries."""
    out = []
    depth = 0
    current = ''
    for ch in raw:
        if ch in '<([{':
            depth += 1
        elif ch in '>)]}':
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(current)
            current = ''
        else:
            current += ch
    out.append(current)
    params = []
    for piece in out:
        piece = piece.strip()
        if not piece:
            continue
        name = piece.split(':')[0].strip()
        optional = name.endswith('?') or '=' in piece
        params.append({'name': name.rstrip('?').split('=')[0].strip(),
                       'optional': optional})
    return params


def extract(path: Path) -> dict[str, list[dict]]:
    """Keyword name -> parameters, for one TypeScript source file."""
    if not path.exists():
        return {}
    found = {}
    for name, raw in SIG.findall(path.read_text(encoding='utf-8')):
        if name in SKIP or name in found:
            continue
        found[name] = params_of(raw)
    return found


def accelerator_surface(accel: Path | None) -> dict[str, dict]:
    """The framework accelerator's keyword surface, live or from snapshot."""
    if accel:
        browser = extract(accel / 'src' / 'interfaces' / 'IBrowserActions.ts')
        element = extract(accel / 'src' / 'interfaces' / 'IBasePage.ts')
        if browser or element:
            return {'browser': browser, 'element': element}
    if SNAPSHOT.exists():
        return json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    return {'browser': {}, 'element': {}}


def build(accel: Path | None) -> dict:
    # browserExtensions.ts is merged into the browser scope rather than listed
    # separately: it is one keyword surface to a test author, and the split
    # exists only because browserActions.ts is vendored and must not be forked.
    studio = {
        'browser': {**extract(ROOT / 'src' / 'ui' / 'browserActions.ts'),
                    **extract(ROOT / 'src' / 'ui' / 'browserExtensions.ts')},
        'element': extract(ROOT / 'src' / 'ui' / 'elementActions.ts'),
    }
    other = accelerator_surface(accel)

    keywords = []
    for scope in ('browser', 'element'):
        accel_names = set(other.get(scope, {}))
        for name, params in sorted(studio[scope].items()):
            alias = KNOWN_ALIASES.get(name)
            if name in accel_names:
                status, counterpart = 'aligned', name
            elif alias and alias in accel_names:
                status, counterpart = 'name-mismatch', alias
            else:
                status, counterpart = 'studio-only', None

            # A shared name with a different required-argument count is the
            # dangerous case: it reads as agreement and only fails when the two
            # layers are actually wired together. Surface it louder than a
            # rename, which is merely a decision.
            entry = {
                'keyword': name,
                'scope': scope,
                'phrase': PHRASES.get(name, name),
                'params': params,
                'status': status,
                'acceleratorName': counterpart,
            }
            if counterpart:
                theirs = other.get(scope, {}).get(counterpart, [])
                mine_req = [p['name'] for p in params if not p['optional']]
                their_req = [p['name'] for p in theirs if not p['optional']]
                if len(mine_req) != len(their_req):
                    entry['signatureDiffers'] = {
                        'studio': mine_req, 'accelerator': their_req,
                    }
                    entry['status'] = 'signature-differs'
            keywords.append(entry)
        # Anything the accelerator implements that the Studio cannot yet emit.
        studio_mapped = set(studio[scope]) | {KNOWN_ALIASES.get(k) for k in studio[scope]}
        for name, params in sorted(other.get(scope, {}).items()):
            if name in studio_mapped:
                continue
            keywords.append({
                'keyword': name,
                'scope': scope,
                'phrase': PHRASES.get(name, name),
                'params': params,
                'status': 'accelerator-only',
                'acceleratorName': name,
            })

    tally = {}
    for entry in keywords:
        tally[entry['status']] = tally.get(entry['status'], 0) + 1

    # Tier 2. A target keyword is deliverable when every primitive it composes
    # from exists on at least one side; otherwise the missing primitives ARE the
    # build list for the week. Derived rather than asserted, so it stays true as
    # either implementation grows.
    have = set(studio['browser']) | set(studio['element'])
    have |= set(other.get('browser', {})) | set(other.get('element', {}))
    have |= {KNOWN_ALIASES[k] for k in studio['element'] if k in KNOWN_ALIASES}
    target = []
    for phrase, needs in TARGET_VOCABULARY.items():
        missing = [p for p in needs if p not in have]
        target.append({
            'keyword': phrase,
            'composesFrom': needs,
            'status': 'deliverable' if not missing else 'needs-primitive',
            'missingPrimitives': missing,
        })
    to_build = sorted({p for t in target for p in t['missingPrimitives']})

    return {
        'note': ('Generated by scripts/keyword_catalogue.py from the TypeScript sources on '
                 'both sides. name-mismatch entries are the same behaviour under two names '
                 'and need one decision each; accelerator-only entries are keywords the '
                 'Studio cannot emit yet.'),
        'sources': {
            'studio': ['src/ui/browserActions.ts', 'src/ui/elementActions.ts'],
            'accelerator': ['src/interfaces/IBrowserActions.ts', 'src/interfaces/IBasePage.ts'],
        },
        'summary': tally,
        'keywords': keywords,
        'targetVocabulary': {
            'note': ('Tier 2 — the business-readable layer from the team\'s '
                     'Playwright_ReusableFunctions doc (Robot SeleniumLibrary naming). '
                     'This is the deliverable; the primitive tiers below it already agree.'),
            'deliverable': len([t for t in target if t['status'] == 'deliverable']),
            'blocked': len([t for t in target if t['status'] == 'needs-primitive']),
            'primitivesToBuild': to_build,
            'keywords': sorted(target, key=lambda t: (t['status'] != 'needs-primitive', t['keyword'])),
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--accelerator', type=Path, default=None,
                    help='path to the framework accelerator checkout')
    ap.add_argument('--out', type=Path, default=ROOT / 'samples' / 'keyword-catalogue.json')
    ap.add_argument('--snapshot', action='store_true',
                    help='also refresh references/accelerator-keywords.json')
    args = ap.parse_args()

    if args.snapshot and args.accelerator:
        surface = accelerator_surface(args.accelerator)
        SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT.write_text(json.dumps(surface, indent=2) + '\n', encoding='utf-8')
        print(f'snapshot -> {SNAPSHOT}')

    catalogue = build(args.accelerator)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(catalogue, indent=2) + '\n', encoding='utf-8')
    print(f'{args.out}  ({len(catalogue["keywords"])} keywords: '
          + ', '.join(f'{v} {k}' for k, v in sorted(catalogue['summary'].items())) + ')')


if __name__ == '__main__':
    main()
