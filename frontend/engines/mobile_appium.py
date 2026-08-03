# =============================================================================
# RETIRED — superseded by mobile_mobilewright.py. Not registered.
# =============================================================================
# This emitted WebdriverIO + Appium. The team standardised on Mobilewright
# (mobile-next/mobilewright, 323 stars, npm 0.0.52), which is Playwright-shaped,
# needs no Appium server, and covers iOS + Android through one API — the same
# idiom the Studio's UI engine already emits.
#
# Kept only so the Appium capability shape is recoverable if a client insists on
# it. Do not extend. See mobile_mobilewright.py.
# =============================================================================

"""
TestHub Automation Studio — Mobile Test Automation engine (Appium).

Emits a WebdriverIO + Appium spec plus its capabilities config. WebdriverIO is
the mainstream TypeScript client for Appium, which keeps the generated asset
something a mobile engineer recognises rather than a TestHub invention.

⚠ ALIGNMENT: Ashok reported (22 Jul) working on "mobile automation framework
using mobilewright with TypeScript". No such repo has been shared, so this
engine targets standard WebdriverIO/Appium. If that framework is real and lands,
this renderer should be repointed at it the same way the Salesforce engine
targets the accelerator's page objects — confirm before building further on it.
"""

from __future__ import annotations

import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from .base import Assets, Row, field, register, section

ACTIONS = {'tap', 'setValue', 'clearValue', 'swipeUp', 'swipeDown', 'hideKeyboard', 'waitForDisplayed'}
NEEDS_VALUE = {'setValue'}


def _safe(s: str) -> str:
    return ''.join(c for c in str(s or '').strip() if c.isalnum() or c in '-_') or 'asset'


def _ts(s) -> str:
    return str(s).replace('\\', '\\\\').replace("'", "\\'").replace('\n', '\\n')


class MobileAppiumEngine:
    id = 'mob'
    title = 'Mobile Test Automation'
    emits_assets = True

    @staticmethod
    def _booted_devices() -> list[str]:
        adb = Path.home() / 'Library/Android/sdk/platform-tools/adb'
        exe = str(adb) if adb.is_file() else (shutil.which('adb') or '')
        if not exe:
            return []
        try:
            out = subprocess.run([exe, 'devices'], capture_output=True, text=True, timeout=5).stdout
        except Exception:
            return []
        return [ln.split()[0] for ln in out.splitlines()[1:]
                if ln.strip() and ln.split()[-1] == 'device']

    @staticmethod
    def _appium_up(url: str = 'http://127.0.0.1:4723/status') -> bool:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                return r.status == 200
        except Exception:
            return False

    @property
    def can_execute(self) -> bool:
        # Runnable only when BOTH an Appium server and a booted device exist.
        # Appium alone is not enough — a spec cannot run without a device.
        return bool(self._booted_devices()) and self._appium_up()

    def preflight(self) -> tuple[bool, str]:
        appium = shutil.which('appium')
        have_ios = shutil.which('xcrun') is not None
        have_droid = Path.home().joinpath('Library/Android/sdk').exists()
        found = []
        if appium:
            found.append('Appium')
        if have_ios:
            found.append('Xcode/simctl')
        if have_droid:
            found.append('Android SDK')
        devices = self._booted_devices()
        server = self._appium_up()
        if devices and server:
            return True, (f"Appium server up and device connected ({', '.join(devices)}) — "
                          'specs can be generated and run.')
        if not found:
            return True, 'Appium is not installed. Specs are generated but cannot be run here.'
        missing = []
        if not devices:
            missing.append('no booted device (start an emulator or plug in a handset)')
        if not server:
            missing.append('Appium server not responding on :4723 (appium --port 4723)')
        return True, ('Toolchain present (' + ', '.join(found) + '). Specs are generated; to run them: '
                      + '; '.join(missing) + '.')

    def schema(self):
        return [
            section('App Under Test', [
                field('assetName', 'Asset Name', required=True, placeholder='wallet'),
                field('serviceName', 'Journey Name', required=True, placeholder='login'),
                field('platform', 'Platform', 'select', options=['iOS', 'Android'], default='Android'),
                field('deviceName', 'Device', required=True, placeholder='Pixel_7_API_34'),
                field('platformVersion', 'OS version', placeholder='14.0'),
                field('appPath', 'App binary (.apk / .app / .ipa)', width='full',
                      placeholder='/abs/path/to/app-debug.apk',
                      hint='Leave blank to drive an app already installed on the device — fill the two fields below instead.'),
                field('appPackage', 'App package', placeholder='com.android.settings'),
                field('appActivity', 'App activity', placeholder='.Settings'),
            ]),
            section('Steps', [
                field('steps', 'Journey steps', 'steps', width='full',
                      options=sorted(ACTIONS)),
            ], note='Selectors accept accessibility ids (~home), resource ids, XPath and predicate strings.'),
            section('Expectations', [
                field('successSelector', 'Success selector', required=True, width='full',
                      placeholder='~dashboard-title'),
                field('appiumUrl', 'Appium server', default='http://127.0.0.1:4723'),
            ]),
            section('Scenario Type', [
                field('positive', 'Positive', 'toggle', default='on'),
                field('negative', 'Negative', 'toggle', default='on'),
            ], note='Negatives blank each entered field in turn; the success selector must not appear.'),
        ]

    def build_matrix(self, cfg: dict) -> list[Row]:
        steps = [s for s in (cfg.get('steps') or []) if s.get('action')]
        if not steps:
            raise ValueError('Capture at least one step')
        for s in steps:
            if s['action'] not in ACTIONS:
                raise ValueError(f"unsupported mobile keyword: {s['action']}")
        journey = cfg.get('serviceName') or 'Journey'
        rows: list[Row] = []
        if cfg.get('positive', True) is not False:
            rows.append(Row(name=f'{journey} — happy path', kind='positive',
                            detail='All steps run; the success selector is displayed.',
                            data={'steps': steps, 'expectSuccess': True}))
        if cfg.get('negative', True) is not False:
            for i, s in enumerate(steps):
                if s['action'] not in NEEDS_VALUE:
                    continue
                label = s.get('label') or s.get('locator') or f'field {i+1}'
                blanked = [dict(x) for x in steps]
                blanked[i] = {**blanked[i], 'value': ''}
                rows.append(Row(name=f'{journey} — {label} empty', kind='negative',
                                detail=f'{label} left blank; success selector must not appear.',
                                data={'steps': blanked, 'expectSuccess': False}))
        return rows

    def render(self, cfg: dict, rows: list[Row]) -> Assets:
        asset, service = _safe(cfg.get('assetName')), _safe(cfg.get('serviceName'))
        out = Path((cfg.get('paths') or {}).get('mobile') or 'mobile')
        platform = cfg.get('platform') or 'Android'
        success = cfg.get('successSelector') or ''

        conf = []
        conf.append('/** GENERATED by TestHub Automation Studio — Appium capabilities. */')
        conf.append('export const config = {')
        conf.append(f"  hostname: process.env.APPIUM_HOST || '127.0.0.1',")
        conf.append('  port: Number(process.env.APPIUM_PORT || 4723),')
        conf.append("  path: '/',")
        conf.append(f"  specs: ['./{service}.mobile.spec.ts'],")
        conf.append('  capabilities: [{')
        conf.append(f"    platformName: '{platform}',")
        conf.append(f"    'appium:automationName': '{'XCUITest' if platform == 'iOS' else 'UiAutomator2'}',")
        conf.append(f"    'appium:deviceName': process.env.MOBILE_DEVICE || '{_ts(cfg.get('deviceName') or '')}',")
        if cfg.get('platformVersion'):
            conf.append(f"    'appium:platformVersion': '{_ts(cfg.get('platformVersion'))}',")
        app_path = (cfg.get('appPath') or '').strip()
        pkg = (cfg.get('appPackage') or '').strip()
        act = (cfg.get('appActivity') or '').strip()
        if app_path:
            conf.append(f"    'appium:app': process.env.MOBILE_APP || '{_ts(app_path)}',")
        elif pkg:
            # Driving an app already installed on the device — no binary to push.
            conf.append(f"    'appium:appPackage': process.env.MOBILE_PACKAGE || '{_ts(pkg)}',")
            if act:
                conf.append(f"    'appium:appActivity': process.env.MOBILE_ACTIVITY || '{_ts(act)}',")
            # noReset keeps installed state, but WITHOUT forceAppLaunch Appium
            # reuses whatever activity happens to be foreground — so a journey can
            # start on the wrong screen and fail on its first selector.
            conf.append("    'appium:noReset': true,")
            conf.append("    'appium:forceAppLaunch': true,")
        conf.append('    \'appium:newCommandTimeout\': 240,')
        conf.append('  }],')
        conf.append("  framework: 'mocha',")
        conf.append("  reporters: ['spec'],")
        conf.append('  mochaOpts: { ui: \'bdd\', timeout: 120000 },')
        conf.append('};')

        S = []
        S.append('/**')
        S.append(f' * {asset} — {service} · Mobile ({platform})')
        S.append(' *')
        S.append(' * GENERATED by TestHub Automation Studio.')
        S.append(' * Requires a booted device/emulator and a running Appium server.')
        S.append(' */')
        S.append("import { expect, $ } from '@wdio/globals';")
        S.append('')
        S.append(f"describe('{_ts(asset)} — {_ts(service)}', () => {{")
        for i, r in enumerate(rows, 1):
            S.append(f'  // {r.detail}')
            S.append(f"  it('@Mobile @{r.kind} [{i}] {_ts(r.name)}', async () => {{")
            for s in r.data['steps']:
                S.append('    ' + self._call(s))
            S.append('')
            if r.data['expectSuccess']:
                S.append(f"    await expect($('{_ts(success)}')).toBeDisplayed();")
            else:
                S.append(f"    await expect($('{_ts(success)}')).not.toBeDisplayed();")
            S.append('  });')
            S.append('')
        S.append('});')

        assets = Assets(rows=len(rows), sheet=f'{asset}Mobile')
        assets.add(out / f'{service}.mobile.spec.ts', '\n'.join(S) + '\n')
        assets.add(out / f'{service}.caps.ts', '\n'.join(conf) + '\n')
        return assets

    def _call(self, s: dict) -> str:
        a, loc, val = s['action'], _ts(s.get('locator') or ''), _ts(s.get('value') or '')
        if a in ('swipeUp', 'swipeDown'):
            direction = 'up' if a == 'swipeUp' else 'down'
            return f"await driver.execute('mobile: swipeGesture', {{ direction: '{direction}', percent: 0.75 }});"
        if a == 'hideKeyboard':
            return 'await driver.hideKeyboard();'
        if a == 'waitForDisplayed':
            return f"await $('{loc}').waitForDisplayed({{ timeout: 20000 }});"
        if a in NEEDS_VALUE:
            return f"await $('{loc}').setValue('{val}');"
        if a == 'clearValue':
            return f"await $('{loc}').clearValue();"
        return f"await $('{loc}').click();"


engine = register(MobileAppiumEngine())
