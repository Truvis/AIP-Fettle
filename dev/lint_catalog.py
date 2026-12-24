#!/usr/bin/env python3
"""Static checks for the catalog embedded in Fettle.ps1. Stdlib only.

    python3 -I dev/lint_catalog.py [Fettle.ps1 | catalog.json]

With a .ps1 (the default is ../Fettle.ps1) the catalog and the test corpus are read from its embedded
JSON. With a .json the catalog comes from that file and the corpus from the default Fettle.ps1, which
is how the mutation tests feed in a broken catalog.

Exit code 0 = clean, 1 = errors. Also replays the shared corpus against the
reference guardrails in fettle_ref.py, then checks that every catalog file action passes
those guardrails (a catalog action that the engine would refuse is a catalog bug).
"""
import base64
import json
import os
import re
import sys
from collections import Counter
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fettle_ref as ref  # noqa: E402
import embed  # noqa: E402

ENUMS = {
    'kind': {'clean', 'privacy', 'reset', 'repair', 'remove', 'configure', 'optimize', 'wipe', 'report'},
    'risk': {'safe', 'low', 'moderate', 'high'},
    'perf': {'space', 'none', 'slower-short', 'may-improve', 'reduces-background'},
    'evidence': {'verified', 'inference', 'community'},
    'flags': {'privacy', 'forensic', 'irreversible', 'dataloss', 'reboot', 'slow', 'explorer', 'signout',
              'security-control', 'policy', 'per-user', 'all-users', 'network-drop'},
    'action': {'files', 'regkey', 'regvalue', 'command', 'cleanmgr', 'service', 'task', 'appx', 'appxreset',
               'capability', 'feature', 'win32', 'handler', 'process', 'inisection', 'xmlnode', 'jsonkey', 'apphive'},
    'detect': {'path', 'regkey', 'regvalue', 'appx', 'capability', 'feature', 'win32', 'service', 'command', 'bitlocker'},
    'regkind': {'DWord', 'QWord', 'String', 'ExpandString', 'MultiString', 'Binary', 'Delete'},
    'regmode': {'delete', 'clear', 'values', 'subkeys'},
    'editions': {'Enterprise', 'Education', 'IoTEnterprise', 'Professional', 'Core'},
}
# 1.10.1: items and known issues cite official pages only (REFERENCE.md 9.19): Microsoft's, the maker's of the app or
# device they are about, or MITRE ATT&CK. Microsoft Q&A answers and Tech Community discussions are forums, though
# Microsoft hosts them; Tech Community blog articles are Microsoft's own. A new maker's site is added here, by hand,
# once its page is checked. An item that no official page documents has no source; its evidence says what it rests on.
MICROSOFT_SOURCE_HOSTS = {'devblogs.microsoft.com', 'learn.microsoft.com', 'msrc.microsoft.com', 'support.microsoft.com',
                          'techcommunity.microsoft.com', 'www.microsoft.com'}
MAKER_SOURCE_HOSTS = {
    'blog.chromium.org', 'chromeenterprise.google', 'chromium.googlesource.com', 'docs.gimp.org', 'docs.npmjs.com', 'download.lenovo.com',
    'firefox-admin-docs.mozilla.org', 'ftp.hp.com', 'handbrake.fr', 'help.dropbox.com', 'help.libreoffice.org', 'help.opera.com', 'help.vivaldi.com',
    'manual.audacityteam.org', 'news.samsung.com', 'npp-user-manual.org', 'pip.pypa.io', 'pkg.go.dev',
    'support.audacityteam.org', 'support.brave.app', 'support.google.com', 'support.hp.com', 'support.lenovo.com',
    'support.mozilla.org', 'support.norton.com', 'support.wildtangent.com', 'the.earth.li', 'us.msi.com',
    'wiki.filezilla-project.org', 'wiki.videolan.org', 'winscp.net', 'www.acer.com', 'www.adobe.com',
    'www.amd.com', 'www.asus.com', 'www.audacityteam.org', 'www.dell.com', 'www.expressvpn.com', 'www.ghisler.ch', 'www.hp.com',
    'www.intel.com', 'www.irfanview.com', 'www.irfanview.net', 'www.jetbrains.com', 'www.lg.com', 'www.mcafee.com',
    'www.nvidia.com', 'www.rarlab.com', 'www.samsung.com', 'www.voidtools.com', 'www.xnview.com'
}


def official_source(url):
    """True when a source URL is an official page: Microsoft's (not its forums), a listed maker's, or ATT&CK."""
    p = urlparse(url)
    host, path = p.netloc.lower(), p.path.lower()
    if host in MICROSOFT_SOURCE_HOSTS:
        if '/answers/' in path:
            return False
        if host == 'techcommunity.microsoft.com':
            return '/blog/' in path or '/ba-p/' in path
        return True
    return host == 'attack.mitre.org' or host in MAKER_SOURCE_HOSTS


ITEM_KEYS = {'id', 'category', 'group', 'name', 'description', 'kind', 'risk', 'default', 'admin', 'perf', 'flags',
             'attack', 'os', 'editions', 'closeApps', 'services', 'detect', 'actions', 'sources', 'evidence', 'notes'}
# 1.7.0: keys an item may leave out. closePolicy 'skip' means Fettle never closes the item's closeApps programs.
OPTIONAL_ITEM_KEYS = {'closePolicy', 'textBelow'}
# 1.14.2: textBelow gives an item other texts on a Windows below a build (Set-FettleItemText). The build is 22000:
# what Windows 11 shows stays the item's own text. A text equal to the item's own says nothing and is an error.
TEXT_BELOW_BUILDS = {22000}
# 1.7.0: app history items clear an app's own history lists. They are the items with closePolicy skip; those with
# files or registry actions have fixtures in the corpus (appHistoryCases). Each sits in Applications, in a group named
# after its app, which starts the item's name.
# 1.8.0: in-place edits of an app's settings file. The keys each action type has, exactly, and the keys of an edit.
APP_FILE_KEYS = {'inisection': {'type', 'path', 'edits', 'refuseKeys'}, 'xmlnode': {'type', 'path', 'root', 'edits'},
                 'jsonkey': {'type', 'path', 'op', 'keys'}, 'apphive': {'type', 'path', 'key', 'mode', 'names'}}
INI_MODES = {'clearSection', 'removeSection', 'removeKeys'}
XML_OPS = {'removeElement', 'clearAttribute'}
XML_NAME = re.compile(r'(?:[A-Za-z_][A-Za-z0-9._-]*:)?[A-Za-z_][A-Za-z0-9._-]*\Z')
HANDLERS = {'DeliveryOptimizationCache', 'RecycleBin', 'WindowsUpdateReset', 'EventLogs', 'Clipboard', 'Credentials',
            'Chromium', 'Firefox', 'OneDriveReset', 'DnsCache', 'HostsReset', 'PagefileAuto', 'LocalGpoReset',
            'WmiSalvage', 'DriverStoreOld', 'GhostDevices', 'ShadowCopies', 'OptimizeDrives', 'WipeFreeSpace',
            'BitLockerWipeFreeSpace', 'ReregisterApps', 'OneDriveUninstall', 'DiskScan', 'BrokenShortcuts'}
SYSTEM_TOOLS = {'certutil.exe', 'dism.exe', 'netsh.exe', 'nbtstat.exe', 'netcfg.exe', 'powercfg.exe', 'compact.exe',
                'sfc.exe', 'lodctr.exe', 'wsreset.exe', 'klist.exe'}
# 1.9.0: categories Fettle.ps1 adds at run time, which the catalog's sections may list, and the text in Fettle.ps1 that
# adds each (so a rename there fails the lint).
WINAPP2_CATEGORIES = ('winapp2: Web browsers', 'winapp2: Applications', 'winapp2: Internet', 'winapp2: Multimedia',
                      'winapp2: Utilities', 'winapp2: Games', 'winapp2: Windows', 'winapp2: Other')
RUNTIME_CATEGORIES = {'Startup apps': "$Catalog.Categories.Add('Startup apps')",
                      **{c: "$script:Winapp2Categories = @(" + ', '.join(f"'{x}'" for x in WINAPP2_CATEGORIES) + ")"
                         for c in WINAPP2_CATEGORIES}}
# Mirror of $script:FettleSystemValueAllow: the only values allowed under a RegDeny root (with allowSystemKey).
SYSTEM_VALUE_ALLOW = {('hklm\\system\\currentcontrolset\\control\\session manager\\memory management', 'clearpagefileatshutdown')}
# Only SYSTEM and Administrators can write these per-user policy trees.
HKCU_POLICY_ROOTS = ('HKCU\\Software\\Policies', 'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies')
HIVES = ('HKCU\\', 'HKLM\\', 'HKU\\', 'HKCR\\')
# Mirror of $script:FettleEnvValueAllow: the only variables a catalog item may write under HKCU\Environment.
ENV_VALUE_ALLOW = {'POWERSHELL_TELEMETRY_OPTOUT', 'DOTNET_CLI_TELEMETRY_OPTOUT'}
# Chromium-based browser policy roots: any value here makes the browser "managed" and turns off automatic Secure DNS.
BROWSER_POLICY_ROOTS = ('HKLM\\SOFTWARE\\Policies\\Microsoft\\Edge', 'HKLM\\SOFTWARE\\Policies\\Google\\Chrome',
                        'HKLM\\SOFTWARE\\Policies\\BraveSoftware\\Brave')
# Oldest build Fettle runs on: Windows 7 SP1. An os.max below it hides the item everywhere.
MIN_SUPPORTED_BUILD = 7601
# What the engine can run on each build, per action. An item's os.min must be at or above the highest floor
# among its actions, so a catalog edit cannot offer an item on a Windows version its mechanism lacks.
# Sources are in REFERENCE.md (Windows 7 SP1 and 8.1 section).
HANDLER_FLOORS = {'DeliveryOptimizationCache': 18362, 'GhostDevices': 19041, 'DriverStoreOld': 14393, 'OptimizeDrives': 9200,
                  'DiskScan': 9200, 'BitLockerWipeFreeSpace': 9200, 'ReregisterApps': 10240}
COMMAND_FLOORS = [  # (file, argument substring or None, build, why)
    ('dism.exe', '/startcomponentcleanup', 9600, 'DISM /StartComponentCleanup is documented from Windows 8.1'),
    ('dism.exe', '/analyzecomponentstore', 9600, 'DISM /AnalyzeComponentStore is not recognized on Windows 8 and earlier'),
    ('dism.exe', '/restorehealth', 9200, 'DISM /RestoreHealth arrived with Windows 8 (Windows 7 used CheckSUR)'),
    ('dism.exe', '/set-reservedstoragestate', 19041, 'DISM /Set-ReservedStorageState is documented from Windows 10 2004 '
     '(reserved storage itself arrived in 1903, without the command)'),
    ('compact.exe', '/compactos', 10240, 'Compact OS is Windows 10 and later'),
    ('powercfg.exe', '/type reduced', 10240, 'a reduced hibernation file is Windows 10 and later'),
    ('wsreset.exe', None, 9200, 'the Store arrived with Windows 8'),
    ('netcfg.exe', None, 10240, 'Network reset is a Windows 10 feature; netcfg -d is not offered earlier'),
]
# Store app removal and reset stay Windows 10 and later in the catalog: their package names and notes are
# Windows 10 and 11's. Windows 8.1 apps are offered by the runtime provider instead.
ACTION_FLOORS = {'appx': (10240, 'catalog Store app items are Windows 10 and later'),
                 'appxreset': (10240, 'Reset-AppxPackage is Windows 10 and later'),
                 'capability': (10240, 'Features on Demand are Windows 10 and later')}


def engine_floor(item):
    """Highest build any of the item's actions needs, with the reason."""
    best = (MIN_SUPPORTED_BUILD, None)
    for a in item.get('actions', []):
        t = a.get('type')
        cand = (MIN_SUPPORTED_BUILD, None)
        if t in ACTION_FLOORS:
            cand = ACTION_FLOORS[t]
        elif t == 'feature' and a.get('remove'):
            cand = (9200, 'feature payload removal (/Remove) is Windows 8 and later')
        elif t == 'files' and '\\packages\\' in a.get('path', '').lower():
            cand = (9200, 'Store app data folders are Windows 8 and later')
        elif t == 'handler' and a.get('name') in HANDLER_FLOORS:
            cand = (HANDLER_FLOORS[a['name']], f'handler {a["name"]}')
        elif t == 'command':
            f, args = a.get('file', '').lower(), a.get('args', '').lower()
            for cf, sub, b, why in COMMAND_FLOORS:
                if f == cf and (sub is None or sub in args) and b > cand[0]:
                    cand = (b, why)
        if cand[0] > best[0]:
            best = cand
    return best


def ps_map(ps1_text, var, key_re):
    """Reads a PowerShell hashtable literal ($script:var = @{ k = 'v'; ... }) into a dict."""
    m = re.search(r'\$script:' + var + r' = @\{(.*?)\r?\n\}', ps1_text, re.S)
    if not m:
        return None
    return {k: v for k, v in re.findall(r"(" + key_re + r") = '([^']*)'", m.group(1))}
ATTACK_RE = re.compile(r'^T\d{4}(\.\d{3})?$')
ID_RE = re.compile(r'^[a-z0-9][a-z0-9._-]*$')
DASHES = {'\u2014': 'em dash', '\u2013': 'en dash'}
# Pre-checked items must be safe to run blind.
DEFAULT_FORBIDDEN_FLAGS = {'irreversible', 'dataloss', 'signout', 'forensic', 'security-control', 'network-drop', 'reboot'}

errors, warnings = [], []


def ps_list(ps_text, var):
    """The single-quoted strings of a one-per-line PowerShell array: $script:<var> = @( ... ) or @('a', 'b')."""
    m = re.search(r'(?m)^\$script:' + var + r' = @\((.*?)\)\s*$', ps_text, re.S)
    if not m:
        return None
    return [x.replace("''", "'") for x in re.findall(r"'((?:[^']|'')*)'", m.group(1))]


def ps_deny_table(ps_text):
    """$script:FettleRegValueDeny as (id, key, subtree, names or None, mode) tuples."""
    m = re.search(r'(?m)^\$script:FettleRegValueDeny = @\(\r?\n(.*?)\r?\n\)', ps_text, re.S)
    if not m:
        return None
    out = []
    for line in m.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        e = re.fullmatch(r"@\{ Id = '([^']+)'; Key = '([^']+)'; Sub = \$(true|false); Names = (\$null|@\(([^)]*)\)); Mode = '(\w+)' \}", line)
        if not e:
            return None
        names = None if e.group(4) == '$null' else tuple(re.findall(r"'([^']*)'", e.group(5)))
        out.append((e.group(1), e.group(2), e.group(3) == 'true', names, e.group(6)))
    return out


def err(msg):
    """Records an error: the lint fails."""
    errors.append(msg)


def warn(msg):
    """Records a warning: printed, but the lint still passes."""
    warnings.append(msg)


def walk_strings(obj, path=''):
    """Every string in a JSON value with its path (.key and [index]), for the house-style checks on
    all text."""
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_strings(v, f'{path}.{k}')
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, f'{path}[{i}]')


def check_action(item, a, ctx):
    """Checks one action of one item against the schema and the engine's rules (type, required
    fields, allowlists, guardrails through the Python reference); every problem goes to err()."""
    iid = item['id']
    t = a.get('type')
    if t not in ENUMS['action']:
        err(f'{iid}: unknown action type {t!r}')
        return
    if t == 'files':
        for k in ('path', 'patterns', 'recurse', 'removeDirs', 'removeSelf', 'age', 'keep', 'exclude', 'allUsers',
                  'allowProtectedRoot', 'allowSystemPath'):
            if k not in a:
                err(f'{iid}: files action missing {k}')
        age = a.get('age')
        if not (age is None or age == 'option' or isinstance(age, int)):
            err(f'{iid}: bad age {age!r}')
        # guardrail replay with a synthetic context; mid-path wildcards are replaced by a sample segment
        sample = a['path'].replace('\\*\\', '\\X\\')
        if sample.endswith('\\*'):
            sample = sample[:-2] + '\\X'
        exp = ref.expand(ctx, sample, ctx.profiles[0])
        if exp is None:
            err(f'{iid}: unknown token in {a["path"]!r}')
            return
        for root in exp:
            r = ref.check_root(ctx, root, a['recurse'], a['patterns'], 'catalog', a['allowProtectedRoot'],
                               a['allowSystemPath'])
            if r:
                err(f'{iid}: guardrails would refuse {root!r} ({r})')
        if a['allowProtectedRoot'] and a['recurse']:
            err(f'{iid}: allowProtectedRoot with recurse is meaningless (always refused)')
    elif t in ('regkey', 'regvalue'):
        p = a.get('path', '')
        if not p.startswith(HIVES):
            err(f'{iid}: registry path must start with a short hive name: {p!r}')
        if t == 'regkey' and a.get('mode') not in ENUMS['regmode']:
            err(f'{iid}: bad regkey mode {a.get("mode")!r}')
        if t == 'regkey' and a.get('mode') == 'values' and not a.get('names'):
            err(f'{iid}: regkey values mode needs names')
        if t == 'regkey':
            # replay through the engine's registry guard: values mode only checks RegDeny, the rest the full check
            if a.get('mode') == 'values':
                if any(ref._reg_under(ref.reg_norm(p) or p, z) for z in ref.REG_DENY):
                    err(f'{iid}: guardrails would refuse {p!r} (registry-system-key)')
            else:
                why = ref.check_regkey(p)
                if why:
                    err(f'{iid}: guardrails would refuse {p!r} ({why})')
        if t == 'regvalue':
            if a.get('kind') not in ENUMS['regkind']:
                err(f'{iid}: bad regvalue kind {a.get("kind")!r}')
            if a.get('kind') == 'DWord' and not isinstance(a.get('value'), int):
                err(f'{iid}: DWord value must be int')
            if 'stricter' in a and (a.get('kind') != 'DWord' or not isinstance(a['stricter'], list) or not a['stricter']
                                    or not all(isinstance(v, int) for v in a['stricter']) or a.get('value') in a['stricter']):
                err(f'{iid}: stricter lists the DWord values that are stricter than the one the item sets')
            if a.get('defaultUser') and not p.startswith('HKCU\\'):
                err(f'{iid}: defaultUser only applies to HKCU paths')
            if p.startswith('HKLM\\') and not item['admin']:
                err(f'{iid}: HKLM write without admin=true')
            if any(ref._reg_under(p, r) for r in HKCU_POLICY_ROOTS) and not item['admin']:
                err(f'{iid}: HKCU policy keys are writable only by administrators; set admin=true')
            denied = any(ref._reg_under(ref.reg_norm(p) or p, z) for z in ref.REG_DENY)
            allowed = (p.lower(), str(a.get('name', '')).lower()) in SYSTEM_VALUE_ALLOW
            if a.get('allowSystemKey'):
                if not allowed:
                    err(f'{iid}: allowSystemKey on {p}\\{a.get("name")} which is not in the system value allowlist')
                elif not denied:
                    err(f'{iid}: allowSystemKey is unnecessary outside a RegDeny root')
            elif denied:
                err(f'{iid}: guardrails would refuse {p!r} (registry-system-key)')
            deny = ref.reg_value_denied(p, a.get('name'), a.get('kind'), a.get('value'))
            if deny:
                err(f'{iid}: writes {p}\\{a.get("name")}, which the registry deny list refuses ({deny})')
            if p.lower() == 'hkcu\\environment':
                if a.get('name') not in ENV_VALUE_ALLOW:
                    err(f'{iid}: HKCU\\Environment value {a.get("name")!r} is not in the environment allowlist')
                if a.get('kind') != 'String':
                    err(f'{iid}: HKCU\\Environment values must be String')
                if 'signout' not in item['flags']:
                    err(f'{iid}: an HKCU\\Environment change reaches new programs only after sign-in: flag signout')
    elif t == 'command':
        if a.get('file', '').lower() not in SYSTEM_TOOLS:
            err(f'{iid}: command {a.get("file")!r} is not in the System32 allowlist')
        if not a.get('okCodes'):
            err(f'{iid}: command without okCodes')
    elif t == 'handler':
        if a.get('name') not in HANDLERS:
            err(f'{iid}: unknown handler {a.get("name")!r}')
    elif t in ('appx', 'capability', 'feature'):
        if not a.get('name'):
            err(f'{iid}: {t} action without name')
    elif t == 'appxreset':
        if not a.get('name') or any(ch in a['name'] for ch in '*?'):
            err(f'{iid}: appxreset needs an exact package name')
        if item['kind'] != 'reset' or 'dataloss' not in item['flags']:
            err(f'{iid}: appxreset deletes app data: kind must be reset and flags must include dataloss')
    elif t == 'win32':
        try:
            re.compile(a.get('match', ''))
        except re.error as e:
            err(f'{iid}: bad win32 regex: {e}')
        try:
            re.compile(a.get('publisher', ''))
        except re.error as e:
            err(f'{iid}: bad win32 publisher regex: {e}')
    elif t == 'cleanmgr':
        if not a.get('handler'):
            err(f'{iid}: cleanmgr without handler')
        if not item['admin']:
            err(f'{iid}: cleanmgr needs admin')
    elif t == 'service':
        if a.get('startup') not in ('Disabled', 'Manual', 'Automatic'):
            err(f'{iid}: bad service startup {a.get("startup")!r}')
        if not item['admin']:
            err(f'{iid}: service config needs admin')
    elif t == 'task':
        if not a.get('path', '').startswith('\\') or not a.get('path', '').endswith('\\'):
            err(f'{iid}: task path must start and end with a backslash')
    elif t in APP_FILE_KEYS:
        check_app_file_action(item, a)


def check_app_file_action(item, a):
    """1.8.0: an in-place edit names one file in the account's own profile, belongs to an item that never runs
    while its app does, and has exactly the fields its type reads, each inside the grammar the engine accepts."""
    iid, t = item['id'], a['type']
    if set(a) != APP_FILE_KEYS[t]:
        err(f'{iid}: {t} action has keys {sorted(a)}, expected {sorted(APP_FILE_KEYS[t])}')
        return
    p = a['path']
    if not re.match(r'%(APPDATA|LOCALAPPDATA)%\\[^%]+\Z', p):
        err(f'{iid}: {t} edits one file under %APPDATA% or %LOCALAPPDATA%: {p!r}')
    if any(ch in p for ch in '*?') or any(s in ('', '.', '..') for s in p.split('\\')[1:]):
        err(f'{iid}: {t} path must name one file, without wildcards or empty, . or .. segments: {p!r}')
    if item.get('closePolicy') != 'skip' or not item['closeApps']:
        err(f'{iid}: an in-place edit needs its app in closeApps with closePolicy skip, so it never runs while the app does')
    if item['admin']:
        err(f'{iid}: an in-place edit is per user; admin must be false')
    if t == 'inisection':
        if not a['edits']:
            err(f'{iid}: inisection without edits')
        for e in a['edits']:
            if set(e) != {'section', 'mode', 'keys'} or not isinstance(e['section'], str):
                err(f'{iid}: inisection edit {e!r} needs exactly section, mode and keys')
                continue
            if e['mode'] not in INI_MODES:
                err(f'{iid}: bad inisection mode {e["mode"]!r}')
            if (e['mode'] == 'removeKeys') != bool(e['keys']):
                err(f'{iid}: inisection keys are for removeKeys only, which needs them ({e["section"]!r})')
            if '*' in e['section'][:-1] or e['section'] == '*' or any(c in e['section'] for c in '[]\r\n'):
                err(f'{iid}: inisection section {e["section"]!r}: a * only ends a prefix, and brackets are not allowed')
        if not all(isinstance(k, str) and k for k in a['refuseKeys']):
            err(f'{iid}: inisection refuseKeys must be names')
    elif t == 'xmlnode':
        root = a['root']
        if not isinstance(root, str) or not XML_NAME.match(root):
            err(f'{iid}: xmlnode root {root!r} is not an element name')
        if not a['edits']:
            err(f'{iid}: xmlnode without edits')
        for e in a['edits']:
            if not {'select', 'op'} <= set(e) <= {'select', 'op', 'attribute', 'keepIf', 'keepNote'}:
                err(f'{iid}: xmlnode edit {e!r} has unknown or missing keys')
                continue
            sel = e['select']
            why = ref.xml_select_problem(sel)
            if why:
                err(f'{iid}: xmlnode select {sel!r} is outside the select grammar ({why})')
            elif not sel.startswith('/' + root + '/'):
                err(f'{iid}: xmlnode select {sel!r} must start at the root element {root!r}')
            if e['op'] not in XML_OPS:
                err(f'{iid}: bad xmlnode op {e["op"]!r}')
            if (e['op'] == 'clearAttribute') != ('attribute' in e) or ('attribute' in e and not XML_NAME.match(e['attribute'])):
                err(f'{iid}: xmlnode attribute is for clearAttribute only, which needs an attribute name')
            if ('keepIf' in e) != ('keepNote' in e) or ('keepNote' in e and not e['keepNote']):
                err(f'{iid}: xmlnode keepIf needs a keepNote that tells the user what to do instead')
            if 'keepIf' in e and ref.xml_select_problem(e['keepIf'], True):
                err(f'{iid}: xmlnode keepIf {e["keepIf"]!r} is outside the select grammar')
    elif t == 'jsonkey':
        if a['op'] != 'emptyString':
            err(f'{iid}: jsonkey op must be emptyString')
        if not a['keys'] or not all(isinstance(k, str) and k for k in a['keys']):
            err(f'{iid}: jsonkey needs key names')
    elif t == 'apphive':
        if not re.match(r'%LOCALAPPDATA%\\Packages\\[^\\]+\\Settings\\settings\.dat\Z', p):
            err(f'{iid}: apphive edits a packaged app\'s %LOCALAPPDATA%\\Packages\\<family>\\Settings\\settings.dat: {p!r}')
        k = a['key']
        if not isinstance(k, str) or not k or k.startswith('\\') or k.endswith('\\') or '\\\\' in k:
            err(f'{iid}: apphive key {k!r} must be a relative key path')
        if a['mode'] not in ('values', 'delete'):
            err(f'{iid}: bad apphive mode {a["mode"]!r}')
        if (a['mode'] == 'values') != bool(a['names']):
            err(f'{iid}: apphive names are for mode values only, which needs them')


def _segs_match(pattern_segs, segs):
    """Folder segments against pattern segments, each matched as a case-insensitive wildcard."""
    return len(pattern_segs) == len(segs) and all(ref.fnmatchcase(s.lower(), p.lower()) for p, s in zip(pattern_segs, segs))


def history_hit(item, e):
    """Whether an app history fixture entry would be removed by the item's actions. Mirrors Invoke-FettleRegKey
    (delete: the key and everything under it; subkeys: everything strictly under it; clear: the key's own values;
    values: the named values) and Invoke-FettleFiles for plain catalog files actions (tokens compared as written,
    wildcard folder segments, file patterns; keep and exclude lists are not modelled, so they must be empty)."""
    if 'file' in e:
        d, _, name = e['file'].rpartition('\\')
        dsegs = d.split('\\')
        for a in item['actions']:
            if a['type'] != 'files':
                continue
            if a['keep'] or a['exclude']:
                err(f'{item["id"]}: the app history fixture check does not model keep or exclude lists')
                continue
            psegs = a['path'].rstrip('\\').split('\\')
            here = _segs_match(psegs, dsegs) or (a['recurse'] and len(dsegs) > len(psegs) and _segs_match(psegs, dsegs[:len(psegs)]))
            pats = ['*' if p == '*.*' else p for p in a['patterns']] or ['*']
            if here and any(ref.fnmatchcase(name.lower(), p.lower()) for p in pats):
                return True
        return False
    key, value = e['reg'], e.get('value')
    for a in item['actions']:
        if a['type'] != 'regkey':
            continue
        same = key.lower() == a['path'].lower()
        below = ref._reg_under(key, a['path']) and not same
        if a['mode'] == 'delete' and (same or below):
            return True
        if a['mode'] == 'subkeys' and below:
            return True
        if a['mode'] == 'clear' and same and value:
            return True
        if a['mode'] == 'values' and same and value and value.lower() in {n.lower() for n in a['names']}:
            return True
    return False


def counted_twice(items):
    """Pairs of catalog items that empty the same Recycle Bin. Files that two items reach need no list: a dry run
    remembers which item counted each one."""
    bins = [it['id'] for it in items for a in it['actions'] if a['type'] == 'handler' and a.get('name') == 'RecycleBin']
    return {frozenset((a, b)) for a in bins for b in bins if a != b}


def check_readme(ps1, items, cats, issues, n_cases):
    """The numbers README.md gives, held against the catalog, the known issues and the corpus.

    Finding (1.14.1): the README's category table said 57 items where the catalog had 69, and its counts of evidence,
    corpus cases and planted bugs were those of 1.11, because nothing compared them.
    Decision: only a README beside the checked Fettle.ps1 is read, so the copies mutation_lint makes stay without one.
    A sentence that is gone is an error too: whoever rewrites it updates the pattern here, or the number goes unwatched.
    """
    path = os.path.join(os.path.dirname(os.path.abspath(ps1)), 'README.md')
    if not os.path.isfile(path):
        return
    with open(path, encoding='utf-8') as fh:
        raw = fh.read()
    text = ' '.join(raw.split())
    with open(ps1, encoding='utf-8-sig') as fh:
        version = re.search(r"\$script:FettleVersion = '([^']+)'", fh.read()).group(1)
    ev = Counter(i['evidence'] for i in items)
    n = len(items)
    for what, pattern, want in (
            ('the version', r'Version (\S+) \xb7 Windows PowerShell', (version,)),
            ('the version of the results', r'\| Result for (\S+) \|', (version,)),
            ('items and categories', r'embedded in `Fettle\.ps1`: (\d+) items in (\d+) categories', (n, len(cats))),
            ('items per Windows', r'How many of the (\d+) items', (n,)),
            ('evidence', r'\((\d+) verified, (\d+) community, (\d+) inference\)', (ev['verified'], ev['community'], ev['inference'])),
            ('items without an official page', r'The (\d+) items that no official page documents', (sum(1 for i in items if not i['sources']),)),
            ('ATT&CK', r'(\d+) items are mapped to MITRE ATT&CK', (sum(1 for i in items if i['attack']),)),
            ('known issues', r'\*\* (\d+) known issues', (len(issues),)),
            ('corpus cases', r'a shared corpus of (\d+) test cases', (n_cases,)),
            ('the chart', r'stacked bar chart of the (\d+) catalog items', (n,))):
        m = re.search(pattern, text)
        if not m:
            err(f'README.md: the sentence with {what} is not found; update it or the pattern in check_readme')
        elif m.groups() != tuple(str(w) for w in want):
            err(f'README.md: {what} says {", ".join(m.groups())}, but it is {", ".join(str(w) for w in want)}')
    # Every row of the two tables by category: "| name | items | what |" and "| name | safe | low | moderate | high | total |".
    for cat in [c['name'] if isinstance(c, dict) else c for c in cats]:
        risks = Counter(i['risk'] for i in items if i['category'] == cat)
        total = sum(risks.values())
        for what, pattern, want in (
                ('What it does', r'^\| %s \| (\d+) \| [^|]+\|$', (total,)),
                ('the chart as a table', r'^\| %s \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|$',
                 (risks['safe'], risks['low'], risks['moderate'], risks['high'], total))):
            m = re.search(pattern % re.escape(cat), raw, re.M)
            if not m or m.groups() != tuple(str(w) for w in want):
                err(f'README.md: {what}: the row of {cat} should say {", ".join(str(w) for w in want)}')
    # Items per Windows release and edition, counted as the engine does before it looks at what is installed.
    for label, builds in (('Windows 11 24H2, 25H2 and 26H2', (26100, 26200, 26300)), ('Windows 11 23H2', (22631,)),
                          ('Windows 10 22H2', (19045,)), ('Windows 8.1', (9600,)), ('Windows 7 SP1', (7601,))):
        for build in builds:
            want = tuple(str(sum(1 for i in items if ref.applicability(i, {
                'build': build, 'edition': e, 'appxAvailable': build >= 9200, 'resetAvailable': build >= 22000})[0]))
                for e in ('Core', 'Professional', 'Enterprise'))
            m = re.search(r'^\| %s \| (\d+) \| (\d+) \| (\d+) \|$' % re.escape(label), raw, re.M)
            if not m or m.groups() != want:
                err(f'README.md: the row of {label} should say {", ".join(want)} (build {build})')


def main():
    """Loads the catalog and the corpus, runs every check (schema, item rules, guardrails, the shared corpus
    through the reference, the engine lists that must match it), prints a summary and returns 1 on any
    error."""
    path = sys.argv[1] if len(sys.argv) > 1 else embed.DEFAULT_PS1
    ps1 = path if path.lower().endswith('.ps1') else embed.DEFAULT_PS1
    if path.lower().endswith('.ps1'):
        doc = embed.load('catalog', ps1)
    else:
        with open(path, encoding='utf-8') as fh:
            doc = json.load(fh)

    # 1. guardrail corpus against the reference implementation
    corpus = embed.load('corpus', ps1)
    hist_case_ids = {c['id'] for c in corpus.get('appHistoryCases', [])}
    c = corpus['context']
    cctx = ref.Context(c['windir'], c['systemdrive'], c['programfiles'], c['programfilesx86'], c['programdata'],
                       c['usersroot'], c['profiles'], c['fixedDrives'], c['oneDriveDirs'], c['appDataDirs'])
    passed = 0
    for case in corpus['cases']:
        got = ref.check_root(cctx, case['root'], case['recurse'], case['patterns'], case['origin'],
                             case.get('allowProtectedRoot', False), case.get('allowSystemPath', False))
        if got != case['expect']:
            err(f'guardrail corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    for case in corpus.get('normCases', []):
        got = ref.norm(case['in'])
        if got != case['out']:
            err(f'norm corpus {case["in"]!r}: expected {case["out"]!r}, got {got!r}')
        else:
            passed += 1
    for case in corpus.get('registryCases', []):
        got = ref.check_regkey(case['path'])
        if got != case['expect']:
            err(f'registry corpus {case["path"]!r}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    sc = corpus.get('shortcutContext', {})
    for case in corpus.get('shortcutCases', []):
        got = ref.missing_shortcut_target(case['target'], sc['fixedRoots'], sc['windir'], sc['programfiles'],
                                          sc['programfilesx86'])
        if got != case['expect']:
            err(f'shortcut corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    n_cases = (len(corpus['cases']) + len(corpus.get('normCases', [])) + len(corpus.get('registryCases', []))
               + len(corpus.get('shortcutCases', [])))

    # 1b. relevance corpus
    rctx = corpus.get('relevanceContexts', {})
    for case in corpus.get('applicabilityCases', []):
        ok, code, why = ref.applicability(case['item'], rctx[case['ctx']])
        got = {'applicable': ok, 'code': code}
        if 'why' in case['expect']:
            got['why'] = why
        if got != case['expect']:
            err(f'applicability corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    for case in corpus.get('implicitPlanCases', []):
        plan = ref.implicit_plan(case['item'])
        got = [a['type'] for a in plan] if plan else None
        if got != case['expect']:
            err(f'implicit plan corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    for case in corpus.get('probeCombineCases', []):
        got = ref.resolve_probe_states(case['results'])
        if got != case['expect']:
            err(f'probe combine corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    for case in corpus.get('hideCases', []):
        got = {'code': ref.hide_code(case['item']), 'text': ref.hide_text(case['item'])}
        if got != case['expect']:
            err(f'hide corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    for case in corpus.get('summaryCases', []):
        got = ref.format_relevance_summary(ref.relevance_summary(case['items']), case['showAll'])
        if got != case['expect']:
            err(f'summary corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    for case in corpus.get('regValueSameCases', []):
        got = ref.reg_value_same(case['existed'], case['prevKind'], case['prev'], case['kind'], case['value'])
        if got != case['expect']:
            err(f'regvalue corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    import tempfile
    for case in corpus.get('filesProbeCases', []):
        with tempfile.TemporaryDirectory() as root:
            for d in case['tree']['dirs']:
                os.makedirs(os.path.join(root, *d.split('\\')), exist_ok=True)
            for f in case['tree']['files']:
                fp = os.path.join(root, *f.split('\\'))
                os.makedirs(os.path.dirname(fp), exist_ok=True)
                open(fp, 'w').close()
            got = ref.files_probe_fs(root, case['action'])['state']
        if got != case['expect']:
            err(f'files probe corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    n_cases += sum(len(corpus.get(k, [])) for k in ('applicabilityCases', 'implicitPlanCases', 'probeCombineCases', 'hideCases',
                                                     'summaryCases', 'regValueSameCases', 'filesProbeCases'))

    # 1c. known-issues table, fix hints and bug-report redaction
    try:
        issues_doc = embed.load('issues', ps1)
    except Exception as e:  # noqa: BLE001
        issues_doc = {'issues': []}
        err(f'known-issues table: {e}')
    issues = issues_doc.get('issues', [])
    if issues_doc.get('schema') != 'fettle.issues/1':
        err('known-issues table: schema must be fettle.issues/1')
    seen_ids = set()
    for iss in issues:
        iid = iss.get('id', '?')
        if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', iid):
            err(f'issue {iid}: id must be kebab-case')
        if iid in seen_ids:
            err(f'issue {iid}: duplicate id')
        seen_ids.add(iid)
        for f in ('title', 'fix'):
            v = iss.get(f) or ''
            if not v.strip():
                err(f'issue {iid}: no {f}')
        if len(iss.get('title') or '') > 90:
            err(f'issue {iid}: title is longer than 90 characters')
        if len(iss.get('fix') or '') > 400:
            err(f'issue {iid}: fix is longer than 400 characters')
        for f in ('title', 'fix', 'note'):
            v = iss.get(f) or ''
            if any(ord(ch) > 127 for ch in v):
                err(f'issue {iid}: {f} is not ASCII (it is printed to consoles)')
            if '\u2014' in v or '\u2013' in v:
                err(f'issue {iid}: {f} contains an em or en dash')
        if iss.get('phase') not in ('launch', 'startup', 'run', 'doctor', 'fallback'):
            err(f'issue {iid}: unknown phase {iss.get("phase")!r}')
        if iss.get('evidence') not in ('verified', 'inference', 'fettle'):
            err(f'issue {iid}: unknown evidence {iss.get("evidence")!r}')
        if iss.get('evidence') != 'fettle' and not iss.get('sources'):
            err(f'issue {iid}: {iss.get("evidence")} evidence needs at least one source')
        for s in iss.get('sources') or []:
            if not s.startswith('https://'):
                err(f'issue {iid}: source is not an https URL: {s}')
            elif not official_source(s):
                err(f'issue {iid}: source is not an official page (Microsoft, the maker, or MITRE ATT&CK): {s}')
        m = iss.get('match') or {}
        rules = len(m.get('codes') or []) + len(m.get('text') or []) + len(m.get('counters') or [])
        if iss.get('phase') in ('launch', 'startup', 'run') and rules == 0:
            err(f'issue {iid}: phase {iss.get("phase")} needs at least one match rule')
        for c in m.get('codes') or []:
            tool, _, raw = c.rpartition(':') if ':' in c else ('', '', c)
            v = ref.code_value(raw)
            if v is None:
                err(f'issue {iid}: code {c!r} is neither 0x... nor a decimal')
            elif v < 0x10000 and not tool:
                err(f'issue {iid}: small code {c} must name its tool (tool.exe:{raw}); small numbers mean different things per tool')
        for p_ in m.get('text') or []:
            try:
                re.compile(p_)
            except re.error as e:
                err(f'issue {iid}: text pattern {p_!r} does not compile: {e}')
            if '(?P' in p_:
                err(f'issue {iid}: text pattern {p_!r} uses Python-only syntax; .NET must run it too')
        for k in m.get('counters') or []:
            if k not in ('locked', 'denied', 'refused'):
                err(f'issue {iid}: unknown counter {k!r}')
    for case in corpus.get('fixHintCases', []):
        i = case['input']
        unknown = case['expect'] is not None and case['expect'] not in seen_ids
        try:
            got = ref.fix_hint(issues, i.get('text'), i.get('exitCode'), i.get('tool'), i.get('counters'))
        except re.error as e:
            err(f'fix hint corpus {case["id"]}: the issues table has a pattern that does not compile ({e})')
            continue
        if unknown:
            err(f'fix hint corpus {case["id"]}: expects unknown issue {case["expect"]}')
        elif got != case['expect']:
            err(f'fix hint corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    rfacts = corpus.get('redactionFacts', {})
    for case in corpus.get('redactionCases', []):
        rules = ref.redaction_rules(rfacts[case['facts']])
        got = (ref.redact_json if case['json'] else ref.redact)(case['input'], rules)
        if got != case['expect']:
            err(f'redaction corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
        else:
            passed += 1
    n_cases += len(corpus.get('fixHintCases', [])) + len(corpus.get('redactionCases', []))

    # 1d. 1.4: final paths, permissions, undo journal entries, .reg backups, the registry deny list, backup paths
    sections = (
        ('finalPathCases', 'final path', lambda k: ref.final_is_under(k['path'], k['root'], k['allowEqual'])),
        ('aclCases', 'acl', lambda k: ref.acl_writers(k['owner'], k['rules'], k['mask'])),
        ('journalCases', 'journal entry', lambda k: ref.journal_entry_problem(k['entry'], k['windir'], k['requireHash'],
                                                                              k.get('appFiles'))),
        ('regExportCases', 'reg export', lambda k: ref.reg_export_problem(k['text'], k['key'])),
        ('regDenyCases', 'registry deny', lambda k: ref.reg_value_denied(k['path'], k['name'], k['kind'], k['value'])),
        ('runFileCases', 'run file', lambda k: ref.resolve_run_file(k['recorded'], k['folder'])),
    )
    for key, label, fn in sections:
        cases = corpus.get(key)
        if not cases:
            err(f'corpus has no {key}')
            continue
        for case in cases:
            got = fn(case)
            if got != case['expect']:
                err(f'{label} corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
            else:
                passed += 1
        n_cases += len(cases)

    # 1d, continued. 1.8.0: the pure parts of the in-place edits
    def codec_case(k):
        text, enc, refuse = ref.text_decode(base64.b64decode(k['bytes']))
        got = {'text': text, 'encoding': enc, 'refuse': refuse}
        if not refuse and base64.b64encode(ref.text_encode(text, enc)).decode('ascii') != k['bytes']:
            got['roundTrip'] = False
        return got
    sections = (
        ('textCodecCases', 'text codec', codec_case),
        ('iniEditCases', 'ini edit', lambda k: ref.ini_edit(k['text'], k['edits'], k['refuseKeys'])),
        ('jsonKeyCases', 'json edit', lambda k: ref.json_empty_strings(k['text'], k['keys'])),
        ('xmlSelectCases', 'xml select', lambda k: ref.xml_select_problem(k['select'], k['relative'])),
    )
    for key, label, fn in sections:
        cases = corpus.get(key)
        if not cases:
            err(f'corpus has no {key}')
            continue
        for case in cases:
            got = fn(case)
            if got != case['expect']:
                err(f'{label} corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
            else:
                passed += 1
        n_cases += len(cases)

    # 1e. 1.5: files in use (which holders may be asked to close, their names, the restart-delete gate, result lines)
    sections = (
        ('holderVerdictCases', 'holder verdict', lambda k: ref.holder_verdict(k['holder'], k['facts'])),
        ('holderNameCases', 'holder name', lambda k: ref.holder_name(k['holder'])),
        ('holderListCases', 'holder list', lambda k: ref.holder_list(k['holders'], k['max'])),
        ('writableChainCases', 'writable chain', lambda k: ref.user_writable_path(k['path'], k['usersRoot'], k['acls'])),
        ('resultLineCases', 'result line', lambda k: ref.result_line(k['result'])),
    )
    for key, label, fn in sections:
        cases = corpus.get(key)
        if not cases:
            err(f'corpus has no {key}')
            continue
        for case in cases:
            got = fn(case)
            if got != case['expect']:
                err(f'{label} corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
            else:
                passed += 1
        n_cases += len(cases)

    # 1f. 1.5.1: command-line selectors (how -Include, -Exclude and -Category split; unmatched patterns)
    sel_items = corpus.get('selectorItems') or []
    if not sel_items:
        err('corpus has no selectorItems')
    sections = (
        ('cliListCases', 'cli list', lambda k: ref.split_cli_list(k['values'], k['category'])),
        ('selectorCases', 'selector', lambda k: ref.unmatched_selectors(sel_items, k['category'], k['include'], k['exclude'])),
    )
    for key, label, fn in sections:
        cases = corpus.get(key)
        if not cases:
            err(f'corpus has no {key}')
            continue
        for case in cases:
            got = fn(case)
            if got != case['expect']:
                err(f'{label} corpus {case["id"]}: expected {case["expect"]!r}, got {got!r}')
            else:
                passed += 1
        n_cases += len(cases)
    # Category names the selectors must keep whole: a comma followed by anything but whitespace would split one.
    for cat in doc.get('categories', []):
        if re.search(r',(?!\s)', cat):
            err(f'category name {cat!r} has a comma without a space after it; -Category would split it')

    # 2. catalog structure
    if doc.get('schema') != 'fettle.catalog/1':
        err('schema must be fettle.catalog/1')
    cats = doc['categories']
    items = doc['items']
    ids = Counter(i['id'] for i in items)
    for k, n in ids.items():
        if n > 1:
            err(f'duplicate id {k}')
    lctx = ref.Context()
    for it in items:
        iid = it.get('id', '?')
        missing = ITEM_KEYS - set(it)
        extra = set(it) - ITEM_KEYS - OPTIONAL_ITEM_KEYS
        if missing:
            err(f'{iid}: missing keys {sorted(missing)}')
            continue
        if extra:
            err(f'{iid}: unknown keys {sorted(extra)}')
        if not ID_RE.match(iid):
            err(f'{iid}: id must be lowercase [a-z0-9._-]')
        if it['category'] not in cats:
            err(f'{iid}: category {it["category"]!r} not in categories list')
        for f in ('kind', 'risk', 'perf', 'evidence'):
            if it[f] not in ENUMS[f]:
                err(f'{iid}: bad {f} {it[f]!r}')
        for fl in it['flags']:
            if fl not in ENUMS['flags']:
                err(f'{iid}: unknown flag {fl!r}')
        if 'textBelow' in it:
            tb = it['textBelow']
            texts = set(tb) - {'build'} if isinstance(tb, dict) else set()
            if not isinstance(tb, dict) or tb.get('build') not in TEXT_BELOW_BUILDS:
                err(f'{iid}: textBelow needs a build, one of {sorted(TEXT_BELOW_BUILDS)}')
            elif not texts or texts - set(ref.TEXT_FIELDS):
                err(f'{iid}: textBelow takes name, description and notes, at least one')
            elif any(not isinstance(tb[f], str) or not tb[f].strip() or tb[f] == it[f] for f in texts):
                err(f'{iid}: a text in textBelow must be a text other than the item\'s own')
            elif (it['os']['min'] or 0) >= tb['build'] or ref.item_text(it, tb['build']) != {f: it[f] for f in ref.TEXT_FIELDS}:
                err(f'{iid}: textBelow is never shown, or changes the text from build {tb["build"]} on')
        for t in it['attack']:
            if not ATTACK_RE.match(t):
                err(f'{iid}: bad ATT&CK id {t!r}')
        if 'forensic' in it['flags'] and not it['attack']:
            warn(f'{iid}: forensic item without ATT&CK mapping')
        if it['editions']:
            for e in it['editions']:
                if e not in ENUMS['editions']:
                    err(f'{iid}: unknown edition {e!r}')
        mn, mx = it['os']['min'], it['os']['max']
        if mn is None:
            err(f'{iid}: no os.min; every catalog item names the oldest build it was checked for')
        if mn is not None and mx is not None and mn > mx:
            err(f'{iid}: os.min > os.max')
        if mx is not None and mx < MIN_SUPPORTED_BUILD:
            err(f'{iid}: os.max {mx} is below Windows 7 SP1 ({MIN_SUPPORTED_BUILD}), so the item is hidden on every supported PC')
        for b in (mn, mx):
            if b is not None and b not in ref.BUILD_NAMES:
                err(f'{iid}: build {b} has no display name in BUILD_NAMES / $script:FettleBuildNames')
        need, why = engine_floor(it)
        if mn is not None and mn < need:
            err(f'{iid}: os.min {mn} is below what its actions need ({need}: {why})')
        writes_browser_policy = any(a['type'] == 'regvalue' and any(ref._reg_under(a.get('path', ''), r) for r in BROWSER_POLICY_ROOTS)
                                    for a in it['actions'])
        if writes_browser_policy and 'Secure DNS' not in ' '.join((it['name'], it['description'], it['notes'] or '')):
            err(f'{iid}: browser policy items must say that a policy turns off the browser\'s automatic Secure DNS')
        if writes_browser_policy and 'policy' not in it['flags']:
            err(f'{iid}: browser policy item without the policy flag')
        for s in it['sources']:
            if not s.startswith('https://'):
                err(f'{iid}: non-https source {s}')
            elif not official_source(s):
                err(f'{iid}: source is not an official page (Microsoft, the maker of the app or device, or MITRE ATT&CK): {s}')
        if len(set(it['sources'])) != len(it['sources']):
            err(f'{iid}: a source is listed twice')
        if not it['actions']:
            err(f'{iid}: no actions')
        if 'closePolicy' in it:
            if it['closePolicy'] != 'skip':
                err(f'{iid}: closePolicy must be skip (leave it out for the default)')
            if not it['closeApps']:
                err(f'{iid}: closePolicy without closeApps has nothing to apply to')
        if it.get('closePolicy') == 'skip' or iid in hist_case_ids:
            if it['category'] != 'Applications' or not it['name'].startswith(it['group'] + ' '):
                err(f'{iid}: app history items sit in Applications, in a group named after their app that starts the item name')
            if it.get('closePolicy') != 'skip' or not it['closeApps']:
                err(f'{iid}: app history items list their apps in closeApps with closePolicy skip (never closed)')
            if it['default'] or it['kind'] != 'privacy' or 'privacy' not in it['flags']:
                err(f'{iid}: app history items are privacy items, off by default')
        for a in it['actions']:
            check_action(it, a, lctx)
        for d in (it['detect'] or []):
            if d.get('type') not in ENUMS['detect']:
                err(f'{iid}: bad detect type {d.get("type")!r}')
        if it['default']:
            bad = DEFAULT_FORBIDDEN_FLAGS & set(it['flags'])
            if it['risk'] not in ('safe', 'low'):
                err(f'{iid}: default=true but risk={it["risk"]}')
            if bad:
                err(f'{iid}: default=true with flags {sorted(bad)}')
            if it['kind'] in ('wipe', 'reset', 'repair'):
                err(f'{iid}: default=true for kind {it["kind"]}')
        if it['risk'] == 'safe' and set(it['flags']) & {'dataloss', 'irreversible', 'forensic'}:
            err(f'{iid}: risk=safe contradicts flags {it["flags"]}')
        if any(a['type'] == 'handler' and a['name'] == 'ShadowCopies' for a in it['actions']) and 'T1490' not in it['attack']:
            err(f'{iid}: shadow copy deletion must map T1490')
        for p, s in walk_strings(it):
            for ch, name in DASHES.items():
                if ch in s:
                    err(f'{iid}{p}: contains an {name} (house style)')

    # 3a. sections (1.9.0): the window's top level. Every category, and every category Fettle adds at run time, sits
    #     in exactly one section; a section lists only those.
    secs = doc.get('sections')
    if not isinstance(secs, list) or not secs:
        err('sections must be a non-empty list')
        secs = []
    src = embed.read_text(ps1)
    for c, needle in RUNTIME_CATEGORIES.items():
        if needle not in src:
            err(f'run-time category {c!r}: Fettle.ps1 no longer adds it with {needle!r}')
    in_section = {}
    for s in secs:
        name = s.get('name') if isinstance(s, dict) else None
        if (not isinstance(s, dict) or not name or set(s) != {'name', 'description', 'categories'}
                or not isinstance(s['description'], str) or not s['description']
                or not isinstance(s['categories'], list) or not s['categories']):
            err(f'section {name!r}: needs exactly a name, a description and a non-empty categories list')
            continue
        for ch, what in (('\u2014', 'em dash'), ('\u2013', 'en dash')):
            if ch in name + s['description']:
                err(f'section {name!r}: contains an {what} (house style)')
        for c in s['categories']:
            if c not in cats and c not in RUNTIME_CATEGORIES:
                err(f'section {name!r} lists unknown category {c!r}')
            elif c in in_section:
                err(f'category {c!r} is in two sections, {in_section[c]!r} and {name!r}')
            else:
                in_section[c] = name
    for c in list(cats) + list(RUNTIME_CATEGORIES):
        if c not in in_section:
            err(f'category {c!r} is in no section')

    # 3. presets and protected list
    idset = set(ids)
    for pr in doc['presets']:
        for i in pr.get('ids', []) + pr.get('add', []):
            if i not in idset:
                err(f'preset {pr["id"]}: unknown item {i}')
        # An item a preset adds is ticked without a word, so none may cost data or a way back (1.14.1: 'deep' added
        # sto.cleanmgr.upgradediscarded, whose files Windows itself says can be personal).
        for i in pr.get('add', []):
            bad = sorted({'dataloss', 'irreversible'} & set(next((x['flags'] for x in items if x['id'] == i), [])))
            if bad:
                err(f'preset {pr["id"]} adds {i}, which is {" and ".join(bad)}')
        for cat in pr.get('categories', []):
            if cat not in cats:
                err(f'preset {pr["id"]}: unknown category {cat}')
    by_id = {i['id']: i for i in items}
    for pr in doc['presets']:
        if pr['id'] not in ('safe', 'deep'):
            continue
        chosen = set(pr.get('ids', []) + pr.get('add', []))
        if pr.get('rule') == 'default':
            chosen |= {i['id'] for i in items if i['default'] and (not pr.get('categories') or i['category'] in pr['categories'])}
        for i in sorted(chosen):
            it = by_id.get(i)
            if it and it['kind'] in ('remove', 'configure', 'reset', 'wipe'):
                err(f'cleanup preset {pr["id"]} selects {i} (kind {it["kind"]})')
    prot = doc['protectedAppx']
    for it in items:
        for a in it['actions']:
            if a['type'] == 'appx':
                for pat in prot:
                    if ref.fnmatchcase(a['name'].lower(), pat.lower()):
                        err(f'{it["id"]}: removes protected package {a["name"]} (matches {pat})')

    # 3b. relevance: expected contexts per item, then the per-context matrix
    by_id = {i['id']: i for i in items}
    for exp in corpus.get('catalogRelevance', []):
        it = by_id.get(exp['id'])
        if not it:
            err(f'catalogRelevance: unknown item {exp["id"]}')
            continue
        want = set(rctx) if exp['applies'] == 'all' else set(exp['applies'])
        got = {name for name, cx in rctx.items() if ref.applicability(it, cx)[0]}
        if got != want:
            err(f'catalogRelevance {exp["id"]}: applies to {sorted(got)}, expected {sorted(want)}')
    implicit = [i for i in items if ref.implicit_plan(i)]

    # 3c. the engine's display names must match the Python mirror (one source of truth per language)
    with open(ps1, encoding='utf-8-sig') as fh:
        ps_text = fh.read()
    ps_builds = ps_map(ps_text, 'FettleBuildNames', r'\d+')
    ps_eds = ps_map(ps_text, 'FettleEditionNames', r"'\w+'")
    if ps_builds is None or ps_eds is None:
        err('could not read $script:FettleBuildNames or $script:FettleEditionNames from the .ps1')
    else:
        if {int(k): v for k, v in ps_builds.items()} != ref.BUILD_NAMES:
            err('$script:FettleBuildNames and fettle_ref.BUILD_NAMES differ')
        if {k.strip("'").lower(): v for k, v in ps_eds.items()} != ref.EDITION_NAMES:
            err('$script:FettleEditionNames and fettle_ref.EDITION_NAMES differ')

    # 3d. 1.4: the engine's allowlists and deny list match the Python mirror and the catalog
    cmd_allow = ps_list(ps_text, 'FettleCommandAllow')
    if cmd_allow is None:
        err('could not read $script:FettleCommandAllow from the .ps1')
    else:
        allowed_cmds = {c.lower() for c in cmd_allow}
        used = set()
        for it in items:
            for a in it['actions']:
                if a['type'] == 'command':
                    key = f'{a.get("file", "")}|{a.get("args", "")}'.lower()
                    used.add(key)
                    if key not in allowed_cmds:
                        err(f'{it["id"]}: the engine refuses {a.get("file")} {a.get("args")}: add it to $script:FettleCommandAllow')
        for c in sorted(allowed_cmds - used):
            err(f'$script:FettleCommandAllow allows {c!r}, which no catalog item runs; remove it')
        for c in cmd_allow:
            if c.split('|', 1)[0].lower() not in SYSTEM_TOOLS:
                err(f'$script:FettleCommandAllow names {c.split("|", 1)[0]!r}, which is not in SYSTEM_TOOLS')
    # 1.13.0: the services and features an item may switch off, and the places allowSystemPath reaches
    for var, kind in (('FettleServiceAllow', 'service'), ('FettleFeatureAllow', 'feature')):
        listed = ps_list(ps_text, var)
        used = {a.get('name') for it in items for a in it['actions'] if a['type'] == kind}
        if listed is None or set(listed) != used:
            err(f'$script:{var} must list the {kind}s the catalog names, and no other: '
                f'{sorted(used ^ set(listed or []))}')
    places = ps_list(ps_text, 'FettleSystemPathAllow')
    if places is None or {tuple(x.split('|')) for x in places} != set(ref.SYSTEM_PATH_ALLOW):
        err('$script:FettleSystemPathAllow and fettle_ref.SYSTEM_PATH_ALLOW differ')
    for tail, pat in ref.SYSTEM_PATH_ALLOW:
        if not any(a.get('allowSystemPath') and a['path'].lower() == ('%windir%' + tail).lower()
                   for it in items for a in it['actions'] if a['type'] == 'files'):
            err(f'fettle_ref.SYSTEM_PATH_ALLOW has {tail}, which no catalog item cleans; remove it')
    # 1.13.1: items whose space another counts too, where a dry run cannot see it from the files
    parts = ps_list(ps_text, 'FettleSizePartOf')
    parts = None if parts is None else {frozenset(x.split('|')) for x in parts}
    found = counted_twice(items)
    if parts != found:
        err('$script:FettleSizePartOf must list the items that empty the same Recycle Bin, and no other: '
            f'{sorted("|".join(sorted(p)) for p in found ^ (parts or set()))}')
    sys_allow = ps_list(ps_text, 'FettleSystemValueAllow')
    if sys_allow is None or {tuple(v.lower().split('|', 1)) for v in sys_allow} != SYSTEM_VALUE_ALLOW:
        err('$script:FettleSystemValueAllow and SYSTEM_VALUE_ALLOW differ')
    else:
        # The restore list is the allowlist plus its own entries: PagingFiles, and WDigest for journals from 1.4 to 1.5.3.
        restore_extra = ps_list(ps_text, 'FettleSystemValueRestore')
        if not re.search(r'(?m)^\$script:FettleSystemValueRestore = @\(\$script:FettleSystemValueAllow\) \+ @\(', ps_text) \
                or restore_extra is None \
                or {tuple(v.lower().split('|', 1)) for v in sys_allow + restore_extra} != ref.SYSTEM_VALUE_RESTORE:
            err('$script:FettleSystemValueRestore (the allowlist plus its own entries) and fettle_ref.SYSTEM_VALUE_RESTORE differ')
    kinds = ps_list(ps_text, 'FettleRegKinds')
    if kinds is None or tuple(kinds) != ref.REG_KINDS:
        err('$script:FettleRegKinds and fettle_ref.REG_KINDS differ')
    roots = ps_list(ps_text, 'FettleRegDenyRoots')
    if roots is None or tuple(roots) != ref.REG_DENY:
        err('$script:FettleRegDenyRoots and fettle_ref.REG_DENY differ')
    deny = ps_deny_table(ps_text)
    if deny is None:
        err('could not read $script:FettleRegValueDeny from the .ps1')
    elif deny != [(r[0], r[1], r[2], tuple(r[3]) if r[3] is not None else None, r[4]) for r in ref.REG_VALUE_DENY]:
        theirs = [(r[0], r[1], r[2], tuple(r[3]) if r[3] is not None else None, r[4]) for r in ref.REG_VALUE_DENY]
        diff = next((i for i, (x, y) in enumerate(zip(deny, theirs)) if x != y), min(len(deny), len(theirs)))
        err(f'$script:FettleRegValueDeny and fettle_ref.REG_VALUE_DENY differ at entry {diff + 1} '
            f'({len(deny)} and {len(theirs)} entries)')

    # 3e. 1.5: the programs Fettle never asks to close match the Python mirror and keep the ones that matter most
    never = ps_list(ps_text, 'FettleNeverClose')
    if never is None:
        err('could not read $script:FettleNeverClose from the .ps1')
    else:
        if tuple(never) != ref.NEVER_CLOSE:
            err('$script:FettleNeverClose and fettle_ref.NEVER_CLOSE differ')
        if any(n != n.lower() for n in never):
            err('$script:FettleNeverClose must be lower case (image names are compared lower-cased)')
        for must in ('explorer.exe', 'csrss.exe', 'lsass.exe', 'winlogon.exe', 'svchost.exe', 'dwm.exe', 'msmpeng.exe',
                     'powershell.exe', 'pwsh.exe', 'windowsterminal.exe', 'conhost.exe'):
            if must not in never:
                err(f'$script:FettleNeverClose must list {must}')

    # 1.14.3: the types of event log the EventLogs handler never clears are names of .NET's EventLogType, and the
    # handler compares a log's type, as text, with that list and no other. Until 1.14.2 it had 'Analytic' for
    # Analytical, which no log's type equals.
    kept = ps_list(ps_text, 'FettleEventLogTypesKept')
    if kept is None:
        err('could not read $script:FettleEventLogTypesKept from the .ps1')
    else:
        for k in kept:
            if k not in ref.EVENT_LOG_TYPES:
                err(f"$script:FettleEventLogTypesKept: '{k}' is no name of .NET's EventLogType "
                    f"({', '.join(ref.EVENT_LOG_TYPES)})")
        if tuple(kept) != ref.EVENT_LOG_TYPES_KEPT:
            err('$script:FettleEventLogTypesKept and fettle_ref.EVENT_LOG_TYPES_KEPT differ')
    if '$script:FettleEventLogTypesKept -notcontains [string]$_.LogType' not in ps_text:
        err("the EventLogs handler must compare a log's type, as text, with $script:FettleEventLogTypesKept")

    # 3f. 1.7.0: app history fixtures. Each entry must be removed (gone) or left (kept) by the item's actions, as the
    # self-test checks on Windows; this replays the same expectations against the catalog.
    hist_items = {i['id']: i for i in items if i['id'] in hist_case_ids
                  or (i.get('closePolicy') == 'skip' and any(a['type'] in ('files', 'regkey') for a in i['actions']))}
    hist_cases = corpus.get('appHistoryCases', [])
    for case in hist_cases:
        it = hist_items.get(case['id'])
        if not it:
            err(f'appHistoryCases: {case["id"]} is not an app history item')
            continue
        expects = Counter(e['expect'] for e in case['entries'])
        if not expects['gone'] or not expects['kept']:
            err(f'appHistoryCases {case["id"]}: needs at least one gone and one kept entry')
        for e in case['entries']:
            got = 'gone' if history_hit(it, e) else 'kept'
            if got == e['expect']:
                passed += 1
            else:
                err(f'appHistoryCases {case["id"]}: {e.get("file") or e["reg"] + "|" + str(e.get("value"))} is {got}, expected {e["expect"]}')
    for iid in sorted(set(hist_items) - {c['id'] for c in hist_cases}):
        err(f'{iid}: app history item without fixtures in appHistoryCases')
    n_cases += sum(len(c['entries']) for c in hist_cases)

    # 3g. 1.8.0: in-place edit fixtures. Every item with an in-place edit has at least one; each file names one of the
    # item's edit actions. INI and JSON fixtures replay through the Python mirrors (the encoding round trip
    # included); XML and app hive fixtures run in the self-test only, which also checks every one of them.
    edit_items = {i['id']: i for i in items if any(a['type'] in APP_FILE_KEYS for a in i['actions'])}
    file_cases = corpus.get('appFileCases', [])
    for case in file_cases:
        it = edit_items.get(case['id'])
        if not it:
            err(f'appFileCases: {case["id"]} has no in-place edit')
            continue
        for f in case['files']:
            acts = [a for a in it['actions'] if a['type'] in APP_FILE_KEYS and a['path'].lower() == f['path'].lower()]
            if not acts:
                err(f'appFileCases {case["id"]}: {f["path"]} is not a file the item edits')
                continue
            a = acts[0]
            if 'hive' in f:
                h = f['hive']
                if a['type'] != 'apphive' or h['key'].lower() != a['key'].lower():
                    err(f'appFileCases {case["id"]}: the hive fixture does not match an apphive action on {a["key"]!r}')
                elif not f['gone'] or not f['kept'] or not set(f['gone']) | set(f['kept']) <= set(h['values']):
                    err(f'appFileCases {case["id"]}: a hive fixture needs gone and kept names among its values')
                elif {n.lower() for n in f['gone']} != {n.lower() for n in a['names']} & {n.lower() for n in h['values']} \
                        or {n.lower() for n in f['kept']} & {n.lower() for n in a['names']}:
                    err(f'appFileCases {case["id"]}: gone must be exactly the values the action names')
                else:
                    passed += 1
                n_cases += 1
                continue
            if f['encoding'] not in ('utf8', 'utf8bom', 'utf16le'):
                err(f'appFileCases {case["id"]}: unknown encoding {f["encoding"]!r}')
                continue
            text, enc, refuse = ref.text_decode(ref.text_encode(f['before'], f['encoding']))
            if refuse or text != f['before'] or enc != f['encoding']:
                err(f'appFileCases {case["id"]}: {f["path"]} does not decode as {f["encoding"]} ({refuse})')
                continue
            n_cases += 1
            if a['type'] == 'inisection':
                got = ref.ini_edit(text, a['edits'], a['refuseKeys'])
            elif a['type'] == 'jsonkey':
                got = ref.json_empty_strings(text, a['keys'])
            else:
                passed += 1
                continue
            if got['refuse'] or got['text'] != f['after']:
                err(f'appFileCases {case["id"]}: {f["path"]} does not end as after ({got["refuse"]}, {got["count"]} removed)')
            else:
                passed += 1
    for iid in sorted(set(edit_items) - {c['id'] for c in file_cases}):
        err(f'{iid}: in-place edit without fixtures in appFileCases')

    # 4. report
    by_cat = Counter(i['category'] for i in items)
    if path.lower().endswith('.ps1'):
        check_readme(ps1, items, cats, issues, n_cases)
    print(f'catalog: {len(items)} items in {len(cats)} categories; {len(issues)} known issues; reference corpus {passed}/{n_cases} pass')
    for cat in cats:
        sub = [i for i in items if i['category'] == cat]
        risks = Counter(i['risk'] for i in sub)
        print(f'  {by_cat[cat]:4d}  {cat:32s} ' + ' '.join(f'{r}={risks[r]}' for r in ('safe', 'low', 'moderate', 'high') if risks[r]))
    ev = Counter(i['evidence'] for i in items)
    print('evidence: ' + ', '.join(f'{k}={v}' for k, v in sorted(ev.items())))
    print('items with no official page: %d' % sum(1 for i in items if not i['sources']))
    print('default-on items: %d' % sum(1 for i in items if i['default']))
    print('ATT&CK-mapped items: %d' % sum(1 for i in items if i['attack']))
    floors = Counter(i['os']['min'] for i in items)
    print('oldest build per item: ' + ', '.join(f'{ref.format_build(b) if b is not None else "none"}={n}'
                                                for b, n in sorted(floors.items(), key=lambda x: x[0] or 0)))
    print('relevance: %d items limited to some editions, %d with an os.max, %d with explicit detection, %d checked implicitly, %d always shown'
          % (sum(1 for i in items if i['editions']), sum(1 for i in items if i['os']['max'] is not None), sum(1 for i in items if i['detect']),
             len(implicit), sum(1 for i in items if not i['detect'] and not ref.implicit_plan(i))))
    print('applicable catalog items per context (before detection):')
    for name, cx in rctx.items():
        n = sum(1 for i in items if ref.applicability(i, cx)[0])
        print(f'  {n:4d}  {name} (build {cx["build"]}, {cx["edition"]}{", no Appx" if not cx["appxAvailable"] else ""})')
    for w in warnings:
        print('WARN ', w)
    for e in errors:
        print('ERROR', e)
    print(f'{len(errors)} error(s), {len(warnings)} warning(s)')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
