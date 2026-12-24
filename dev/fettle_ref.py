"""Reference implementation of Fettle's path guardrails and token expansion.

The PowerShell engine (Fettle.ps1, Test-FettleRootAllowed) must give the
same answer as check_root() for every case in the test corpus embedded in Fettle.ps1. This file is
the executable spec; Fettle.ps1 -SelfTest replays the same corpus against the engine.
Stdlib only, no I/O beyond what the caller passes in.
"""
import json
import ntpath
import os
import re
from fnmatch import fnmatchcase

BROAD_RE = re.compile(r'^[*?.]*$')


def norm(p):
    """Mirror of ConvertTo-FettleNormPath: absolute drive paths only (UNC, device and ADS paths -> None),
    backslashes, collapse . and .., strip trailing dots/spaces per segment like Win32, upper-case drive,
    no trailing slash except at the drive root."""
    if p is None or not p.strip():
        return None
    p = p.strip().replace('/', '\\')
    if not re.match(r'^[A-Za-z]:(\\|$)', p):
        return None
    if ':' in p[2:]:
        return None
    drive = p[:2].upper()
    segs = []
    for seg in p[2:].split('\\'):
        if seg in ('', '.'):
            continue
        if seg == '..':
            if segs:
                segs.pop()
            continue
        t = seg.rstrip('. ')
        if t:
            segs.append(t)
    return drive + '\\' + '\\'.join(segs) if segs else drive + '\\'


def _key(p):
    """Comparison key for a path: norm(), then lower case."""
    return norm(p).lower()


def is_under(path, root):
    """True if path equals root or is a descendant of it (case-insensitive)."""
    a, b = _key(path), _key(root)
    if a == b:
        return True
    if not b.endswith('\\'):
        b += '\\'
    return a.startswith(b)


def is_strict_ancestor(path, other):
    """True when other lies below path; path itself does not count."""
    return _key(path) != _key(other) and is_under(other, path)


# Mirror of $script:FettleSystemPathAllow: (folder below the Windows folder, file pattern).
SYSTEM_PATH_ALLOW = (
    ('\\System32', 'FNTCACHE.DAT'),
    ('\\System32\\config\\systemprofile\\AppData\\LocalLow\\Microsoft\\CryptnetUrlCache', '*'),
    ('\\System32\\spool\\PRINTERS', '*'),
)


class Context:
    """Paths the guardrails depend on. Mirrors Get-FettleContext in the engine."""

    def __init__(self, windir='C:\\Windows', systemdrive='C:', programfiles='C:\\Program Files',
                 programfilesx86='C:\\Program Files (x86)', programdata='C:\\ProgramData',
                 usersroot='C:\\Users', profiles=('C:\\Users\\bob',), fixed_drives=('C:\\',),
                 onedrive_dirs=(), appdata_dirs=()):
        """The defaults describe a typical PC (Windows on C:, one profile C:\\Users\\bob). Every path is
        normalized here, once."""
        self.windir = norm(windir)
        self.systemdrive = systemdrive.rstrip('\\')
        self.programfiles = norm(programfiles)
        self.programfilesx86 = norm(programfilesx86)
        self.programdata = norm(programdata)
        self.usersroot = norm(usersroot)
        self.profiles = [norm(p) for p in profiles]
        self.fixed_drives = [norm(d) for d in fixed_drives]
        self.onedrive_dirs = [norm(d) for d in onedrive_dirs]
        # AppData folders moved out of the profile by policy (1.14.1).
        self.appdata_dirs = [d for d in map(norm, appdata_dirs) if not any(is_under(d, p) for p in self.profiles)]

    # --- zones -------------------------------------------------------------
    def deny_zones(self):
        """Folders nothing may delete in: Windows' own, and the keys and sign-ins in each profile."""
        return (self.machine_deny_zones() + [norm(p + x) for p in self.profiles for x in self.USER_SECRETS]
                + [norm(a + '\\Microsoft\\' + x) for a in self.appdata_dirs for x in self.SECRET_DIRS])

    SECRET_DIRS = ('Protect', 'Crypto', 'Credentials', 'Vault', 'SystemCertificates')

    def machine_deny_zones(self):
        """The deny zones outside the profiles, which are protected roots as well (see system_roots)."""
        w, sd, pd = self.windir, self.systemdrive, self.programdata
        return [norm(x) for x in (
            w + '\\System32', w + '\\SysWOW64', w + '\\WinSxS', w + '\\Installer', w + '\\servicing',
            w + '\\SystemApps', w + '\\Boot', w + '\\assembly',
            pd + '\\Microsoft\\Windows Defender', pd + '\\Microsoft\\Crypto',
            sd + '\\System Volume Information', sd + '\\Recovery', sd + '\\Boot',
        )]

    # Keys, credentials and certificates in a profile (New-FettleGuard, 1.14.1).
    USER_SECRETS = ('\\AppData\\Roaming\\Microsoft\\Protect', '\\AppData\\Roaming\\Microsoft\\Crypto',
                    '\\AppData\\Roaming\\Microsoft\\Credentials', '\\AppData\\Roaming\\Microsoft\\Vault',
                    '\\AppData\\Roaming\\Microsoft\\SystemCertificates', '\\AppData\\Local\\Microsoft\\Credentials',
                    '\\AppData\\Local\\Microsoft\\Vault', '\\.ssh')

    def system_path_listed(self, root, patterns):
        """Mirror of Test-FettleSystemPathListed: whether an item with allowSystemPath may work here."""
        for tail, pat in SYSTEM_PATH_ALLOW:
            p = norm(self.windir + tail)
            if pat == '*':
                if is_under(root, p):
                    return True
            elif _key(root) == _key(p) and patterns and all(x.lower() == pat.lower() for x in patterns):
                return True
        return False

    def winapp2_exception_zones(self):
        """The SYSTEM profile's AppData folders (System32 and SysWOW64 views): the only
        places inside the deny zones that a winapp2 rule may clean."""
        w = self.windir
        return [norm(w + '\\System32\\config\\systemprofile\\AppData'),
                norm(w + '\\SysWOW64\\config\\systemprofile\\AppData')]

    APPDATA_SUBDIRS = ('', '\\AppData', '\\AppData\\Local', '\\AppData\\Roaming', '\\AppData\\LocalLow')

    def service_profiles(self):
        """The profile folders of SYSTEM (both views), LocalService and NetworkService."""
        w = self.windir
        return [norm(w + '\\System32\\config\\systemprofile'), norm(w + '\\SysWOW64\\config\\systemprofile'),
                norm(w + '\\ServiceProfiles\\LocalService'), norm(w + '\\ServiceProfiles\\NetworkService')]

    def system_roots(self):
        """Protected roots that belong to Windows: the fixed drive roots; the Windows, Program Files,
        ProgramData and Users folders; the Public and Default profiles; ServiceProfiles; each
        service profile with its AppData folders; and the deny zones."""
        roots = list(self.fixed_drives) + [self.windir, self.programfiles, self.programfilesx86,
                                           self.programdata, self.usersroot,
                                           norm(self.usersroot + '\\Public'), norm(self.usersroot + '\\Default'),
                                           norm(self.windir + '\\ServiceProfiles')]
        for sp in self.service_profiles():
            roots += [norm(sp + s) for s in self.APPDATA_SUBDIRS]
        return roots + self.machine_deny_zones()

    # user-data roots: documents the person created. winapp2 may never touch files directly in them.
    USER_DATA_SUBDIRS = ('Documents', 'Desktop', 'Pictures', 'Music', 'Videos', 'Downloads', 'Favorites',
                         'Contacts', 'Saved Games', 'Links', 'Searches')
    # app-data roots: protected from recursion and broad patterns, but specific files may be targeted.
    APPDATA_ROOTS = ('AppData', 'AppData\\Local', 'AppData\\Roaming', 'AppData\\LocalLow')
    PUBLIC_SUBDIRS = ('Documents', 'Desktop', 'Pictures', 'Music', 'Videos', 'Downloads')

    def user_data_roots(self):
        """Folders of the user's own files: each profile with its Documents, Desktop, Pictures and
        the like, the Public folders and the OneDrive folders. A winapp2 rule may not target
        even a named file directly in one of these."""
        out = []
        for p in self.profiles:
            out.append(p)
            out += [norm(p + '\\' + s) for s in self.USER_DATA_SUBDIRS]
        out += [norm(self.usersroot + '\\Public\\' + s) for s in self.PUBLIC_SUBDIRS]
        return out + list(self.onedrive_dirs)

    def user_roots(self):
        """user_data_roots() plus each profile's AppData folders, which are protected from recursion
        and broad patterns but may be targeted for named files."""
        out = self.user_data_roots()
        for p in self.profiles:
            out += [norm(p + '\\' + s) for s in self.APPDATA_ROOTS]
        return out + self.appdata_dirs

    def is_user_root(self, path):
        """True for user-data roots (profile root, Documents, Desktop, ..., OneDrive*, Public folders)."""
        k = _key(path)
        if any(k == _key(r) for r in self.user_data_roots()):
            return True
        # any direct child of a profile whose name starts with OneDrive (OneDrive, OneDrive - Contoso)
        for p in self.profiles:
            parent, leaf = ntpath.split(norm(path))
            if _key(parent) == _key(p) and leaf.lower().startswith('onedrive'):
                return True
        return False

    def protected_roots(self):
        """Every root check_root protects: system_roots() and user_roots()."""
        return self.system_roots() + self.user_roots()


def pattern_is_broad(pattern):
    """True for a pattern made only of *, ? and dots (such as * or *.*): it matches nearly anything."""
    return bool(BROAD_RE.match(pattern))


def check_root(ctx, root, recurse, patterns, origin='catalog', allow_protected_root=False,
               allow_system_path=False):
    """Return None if the action root is allowed, else a reason code string."""
    r = norm(root)
    if r is None:
        return 'bad-path'
    # 1. deny zones (system internals)
    if any(is_under(r, z) for z in ctx.deny_zones()):
        if origin == 'winapp2':
            if not any(is_under(r, z) for z in ctx.winapp2_exception_zones()):
                return 'system-path'
        elif not (allow_system_path and ctx.system_path_listed(r, patterns)):
            return 'system-path'
    # 2. protected roots and their ancestors
    protected = [p for p in ctx.protected_roots()]
    hit = len(r) == 3 or any(_key(r) == _key(p) for p in protected) or ctx.is_user_root(r) \
        or any(is_strict_ancestor(r, p) for p in protected)
    if hit:
        # a deny zone that the action was explicitly allowed into is still a protected root
        if recurse:
            return 'protected-root-recursive'
        if not patterns or any(pattern_is_broad(p) for p in patterns):
            return 'protected-root-broad-pattern'
        if origin == 'winapp2':
            # non-recursive: only files directly in r are touched, so only r itself matters
            if ctx.is_user_root(r):
                return 'user-data-root'
        elif not allow_protected_root:
            return 'protected-root-not-allowed'
    return None


# --- token expansion -------------------------------------------------------
def token_map(ctx, profile):
    """Tokens Fettle understands, expanded for one profile (current user or allUsers iteration)."""
    w, sd = ctx.windir, ctx.systemdrive
    return {
        'TEMP': profile + '\\AppData\\Local\\Temp', 'TMP': profile + '\\AppData\\Local\\Temp',
        'LOCALAPPDATA': profile + '\\AppData\\Local', 'APPDATA': profile + '\\AppData\\Roaming',
        'LOCALLOWAPPDATA': profile + '\\AppData\\LocalLow', 'USERPROFILE': profile,
        'DOCUMENTS': profile + '\\Documents', 'USERNAME': ntpath.basename(profile),
        'WINDIR': w, 'SYSTEMROOT': w, 'SYSTEMDRIVE': sd,
        'PROGRAMDATA': ctx.programdata, 'ALLUSERSPROFILE': ctx.programdata,
        'PROGRAMFILES': ctx.programfiles, 'PROGRAMFILES(X86)': ctx.programfilesx86,
        'COMMONPROGRAMFILES': ctx.programfiles + '\\Common Files',
        'COMMONPROGRAMFILES(X86)': ctx.programfilesx86 + '\\Common Files',
        'PUBLIC': ctx.usersroot + '\\Public',
    }


TOKEN_RE = re.compile(r'%([A-Za-z0-9_()]+)%')


def expand(ctx, path, profile, dual_programfiles=False):
    """Expand tokens. Returns a list (dual %ProgramFiles% expansion for winapp2) or None on unknown token."""
    tm = token_map(ctx, profile)
    toks = [t.upper() for t in TOKEN_RE.findall(path)]
    for t in toks:
        if t not in tm:
            return None
    variants = [path]
    if dual_programfiles:
        out = []
        for v in variants:
            if re.search(r'%ProgramFiles%', v, re.I):
                out.append(re.sub(r'%ProgramFiles%', lambda m: '%ProgramFiles%', v, flags=re.I))
                out.append(re.sub(r'%ProgramFiles%', lambda m: '%ProgramFiles(x86)%', v, flags=re.I))
            elif re.search(r'%CommonProgramFiles%', v, re.I):
                out.append(v)
                out.append(re.sub(r'%CommonProgramFiles%', lambda m: '%CommonProgramFiles(x86)%', v, flags=re.I))
            else:
                out.append(v)
        variants = out
    res = []
    for v in variants:
        res.append(norm(TOKEN_RE.sub(lambda m: tm[m.group(1).upper()], v)))
    return res


# --- registry guardrail (mirror of Test-FettleRegKeyAllowed / ConvertTo-FettleRegPath) ---------------
REG_DENY = ('HKLM\\SYSTEM', 'HKLM\\SECURITY', 'HKLM\\SAM', 'HKLM\\HARDWARE', 'HKLM\\BCD00000000',
            'HKLM\\COMPONENTS', 'HKLM\\DRIVERS')
REG_PROTECTED = (
    'HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion', 'HKLM\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion',
    'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion', 'HKLM\\SOFTWARE\\Classes', 'HKCU\\Software\\Classes',
    'HKLM\\SOFTWARE\\Policies', 'HKCU\\Software\\Policies', 'HKLM\\SOFTWARE\\WOW6432Node', 'HKU\\.DEFAULT\\Software',
    'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer', 'HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer',
    'HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall', 'HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Installer',
    'HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run', 'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run',
    'HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\RunOnce', 'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\RunOnce')
HIVES = {'HKEY_CURRENT_USER': 'HKCU', 'HKEY_LOCAL_MACHINE': 'HKLM', 'HKEY_USERS': 'HKU', 'HKEY_CLASSES_ROOT': 'HKCR',
         'HKCU': 'HKCU', 'HKLM': 'HKLM', 'HKU': 'HKU', 'HKCR': 'HKCR'}


def reg_norm(path):
    """Mirror of ConvertTo-FettleRegPath: the path with a short hive name (HKLM, HKCU, HKU, HKCR) and no
    trailing or doubled backslash; None for an empty path, an unknown hive, a control character or a . or ..
    segment."""
    if not path or re.search(r'[\x00-\x1f]', path):
        return None
    p = re.sub(r'\\{2,}', r'\\', path.strip()).rstrip('\\')
    head, sep, rest = p.partition('\\')
    h = HIVES.get(head.upper())
    if h is None:
        return None
    if re.search(r'(^|\\)\.\.?(\\|$)', rest):
        return None
    return h + ('\\' + rest if rest else '')


def _reg_under(path, root):
    """Plain case-insensitive string containment, like Test-FettleUnder (no filesystem normalization)."""
    a, b = path.lower(), root.lower()
    return a == b or a.startswith(b if b.endswith('\\') else b + '\\')


def check_regkey(path):
    """Mirror of Test-FettleRegKeyAllowed: None when a key may be deleted or emptied, else the reason:
    bad-key; registry-system-key (under SYSTEM, SECURITY, SAM, HARDWARE or the BCD);
    registry-protected-key (a protected key, or one above it, under any of its names); registry-too-shallow
    (fewer than three levels); registry-value-denied (the key of a value no item may delete). Corpus
    registryCases."""
    p = reg_norm(path)
    if not p:
        return 'bad-key'
    if any(_reg_under(p, z) for z in REG_DENY):
        return 'registry-system-key'
    for k in REG_PROTECTED:
        if p.lower() == k.lower() or _reg_under(k, p):
            return 'registry-protected-key'
    if len(p.split('\\')) < 3:
        return 'registry-too-shallow'
    k = reg_rule_key(p).lower()
    for q in REG_PROTECTED:
        rk = reg_rule_key(q).lower()
        if k == rk or rk.startswith(k + '\\'):
            return 'registry-protected-key'
    if p.lower().startswith('hku\\') and '\\' not in k:
        return 'registry-too-shallow'
    for _rid, key, subtree, _names, mode in REG_VALUE_DENY:
        rk = key.lower()
        if mode in ('all', 'weaken', 'off') and (k == rk or rk.startswith(k + '\\') or (subtree and k.startswith(rk + '\\'))):
            return 'registry-value-denied'
    return None


def missing_shortcut_target(target, fixed_roots, windir, pf, pfx86, exists=lambda p: False):
    """Mirror of Get-FettleMissingShortcutTarget. The corpus has no %VAR% tokens, so expansion is skipped;
    `exists` stands in for File.Exists/Directory.Exists (nothing exists in the reference)."""
    if not target or not target.strip():
        return None
    t = target.strip().strip('"')
    if not re.match(r'^[A-Za-z]:\\', t):
        return None
    if t[:3].upper() not in {r.upper() for r in fixed_roots}:
        return None
    if windir and t.lower().startswith((windir + '\\Installer\\').lower()):
        return None
    if exists(t):
        return None
    for frm, to in ((pf, pfx86), (pfx86, pf)):
        if frm and to and t.lower().startswith((frm + '\\').lower()) and exists(to + t[len(frm):]):
            return None
    return t


# ---------------------------------------------------------------------------------------------------------
# Relevance: mirrors of Update-FettleApplicability, Get-FettleImplicitPlan, Resolve-FettleProbeStates,
# Get-FettleHideCode/Text, Get-FettleRelevanceSummary, Format-FettleRelevanceSummary, Test-FettleRegValueSame
# and Test-FettleFilesProbe (Fettle.ps1). Shared cases live in the corpus embedded in Fettle.ps1.
# ---------------------------------------------------------------------------------------------------------
PROBE_TYPES = ('files', 'regkey', 'regvalue', 'task')
HIDE_TEXT = {  # insertion order is the summary order
    'os': 'not for this Windows version', 'edition': 'not for this edition', 'host': 'not available in this PowerShell host',
    'not-installed': 'not installed', 'nothing-to-clean': 'nothing to clean', 'already-set': 'already set',
}


EDITION_NAMES = {
    'core': 'Home', 'coren': 'Home N', 'coresinglelanguage': 'Home Single Language', 'corecountryspecific': 'Home China',
    'professional': 'Pro', 'professionaln': 'Pro N', 'professionaleducation': 'Pro Education', 'professionalworkstation': 'Pro for Workstations',
    'enterprise': 'Enterprise', 'enterprisen': 'Enterprise N', 'enterprises': 'Enterprise LTSC',
    'education': 'Education', 'educationn': 'Education N', 'iotenterprise': 'IoT Enterprise', 'iotenterprises': 'IoT Enterprise LTSC',
    'serverrdsh': 'Enterprise multi-session',
    'starter': 'Starter', 'homebasic': 'Home Basic', 'homepremium': 'Home Premium', 'homepremiumn': 'Home Premium N',
    'ultimate': 'Ultimate', 'ultimaten': 'Ultimate N', 'professionalwmc': 'Pro with Media Center', 'coreconnected': 'Windows 8.1 with Bing',
}
BUILD_NAMES = {
    7601: 'Windows 7 SP1', 9200: 'Windows 8', 9600: 'Windows 8.1', 10240: 'Windows 10 1507', 10586: 'Windows 10 1511', 14393: 'Windows 10 1607',
    15063: 'Windows 10 1703', 16299: 'Windows 10 1709', 17134: 'Windows 10 1803', 17763: 'Windows 10 1809', 18362: 'Windows 10 1903',
    18363: 'Windows 10 1909', 19041: 'Windows 10 2004', 19042: 'Windows 10 20H2', 19043: 'Windows 10 21H1', 19044: 'Windows 10 21H2', 19045: 'Windows 10 22H2', 22000: 'Windows 11 21H2', 22621: 'Windows 11 22H2',
    22631: 'Windows 11 23H2', 26100: 'Windows 11 24H2', 26200: 'Windows 11 25H2',
    26300: 'Windows 11 26H2', 28000: 'Windows 11 26H1',
}


def edition_name(e):
    """Mirror of Get-FettleEditionName: the display name of an EditionID, or the ID itself."""
    return EDITION_NAMES.get((e or '').lower(), e)


def format_build(b):
    """Mirror of Format-FettleBuild: 'Windows 10 22H2 (build 19045)', or 'build N' for a build without
    a name."""
    b = int(b)
    return f'{BUILD_NAMES[b]} (build {b})' if b in BUILD_NAMES else f'build {b}'


def _ver(s):
    """A dotted version as a tuple of numbers ('6.3' gives (6, 3)), for winapp2 DetectOS comparisons."""
    return tuple(int(x) for x in str(s).split('.'))


def os_version(build):
    """Mirror of Get-FettleOsVersion: major.minor as winapp2's DetectOS compares it."""
    b = int(build)
    if b >= 10240:
        return (10, 0)
    if b >= 9600:
        return (6, 3)
    if b >= 9200:
        return (6, 2)
    if b >= 7600:
        return (6, 1)
    return (6, 0)


def os_family(build):
    """Mirror of Get-FettleOsFamily."""
    b = int(build)
    if b >= 10240:
        return 'Windows 10/11'
    if b >= 9600:
        return 'Windows 8.1'
    if b >= 9200:
        return 'Windows 8'
    return 'Windows 7'


TEXT_FIELDS = ('name', 'description', 'notes')


def item_text(item, build):
    """Mirror of Set-FettleItemText (1.14.2): the name, description and notes an item shows on a build. textBelow
    gives other texts for a Windows below its build; a build of 0, one that could not be read, gets the item's own."""
    tb = item.get('textBelow') or {}
    older = 0 < build < int(tb.get('build', 0))
    return {f: tb[f] if older and tb.get(f) is not None else item.get(f) for f in TEXT_FIELDS}


def applicability(item, ctx):
    """ctx: {'build': int, 'edition': str, 'appxAvailable': bool, 'resetAvailable': bool}. Returns (applicable, code, why)."""
    os_ = item.get('os') or {}
    why = code = None
    if os_.get('min') is not None and ctx['build'] < int(os_['min']):
        why, code = f"needs {format_build(os_['min'])} or later", 'os'
    elif os_.get('max') is not None and ctx['build'] > int(os_['max']):
        why, code = f"only up to {format_build(os_['max'])}", 'os'
    if not why and item.get('editions'):
        # PowerShell -like "$e*": case-insensitive prefix match
        # Enterprise multi-session is Enterprise under a server's EditionID.
        have = 'enterprise' if ctx['edition'].lower() == 'serverrdsh' else ctx['edition'].lower()
        if not any(have.startswith(e.lower()) for e in item['editions']):
            need = ', '.join(edition_name(e) for e in item['editions'])
            why, code = f"not for {edition_name(ctx['edition'])} edition (needs {need})", 'edition'
    rng = item.get('osVersionRange')
    if not why and rng:
        v = os_version(ctx['build'])
        excl = f"winapp2 DetectOS excludes {os_family(ctx['build'])}"
        if rng.get('min') and v < _ver(rng['min']):
            why, code = excl, 'os'
        if rng.get('max') and v > _ver(rng['max']):
            why, code = excl, 'os'
    acts = item.get('actions') or []
    if not why and not ctx.get('appxAvailable', True):
        if any(a['type'] in ('appx', 'appxreset') or (a['type'] == 'handler' and a.get('name') == 'ReregisterApps') for a in acts):
            # Windows 7 has no Store apps at all; elsewhere it is the host that lacks the module.
            if int(ctx['build']) < 9200:
                why, code = 'Store apps need Windows 8 or later', 'os'
            else:
                why, code = 'the Appx module does not load in this PowerShell host', 'host'
    if not why and any(a['type'] == 'appxreset' for a in acts) and not ctx.get('resetAvailable', True):
        why, code = 'Reset-AppxPackage is not available on this Windows build', 'os'
    return (why is None, code, why)


def implicit_plan(item):
    """Actions to probe, or None when the item is not eligible for implicit detection."""
    if item.get('origin') == 'provider':
        return None
    if [d for d in (item.get('detect') or []) if d]:
        return None
    plan = []
    for a in item.get('actions') or []:
        if a['type'] == 'process':
            continue
        if a['type'] not in PROBE_TYPES:
            return None
        if a['type'] == 'regvalue' and a.get('defaultUser') and str(a.get('path', '')).lower().startswith('hkcu\\'):
            return None
        plan.append(a)
    return plan or None


def needs_full_view(item):
    """Mirror of Test-FettleNeedsFullView: an admin item, or one with a files action over every
    profile, can be proved absent only by an elevated probe."""
    return bool(item.get('admin')) or any(a['type'] == 'files' and a.get('allUsers') for a in item.get('actions') or [])


def resolve_probe_states(results):
    """Mirror of Resolve-FettleProbeStates: any present wins; then any unknown; otherwise
    absent, with the reason by priority nothing-to-clean, already-set, not-installed.
    Corpus probeCombineCases."""
    reasons, unknown = [], False
    for r in results:
        if not r:
            continue
        if r['state'] == 'present':
            return {'state': 'present', 'reason': None}
        if r['state'] == 'unknown':
            unknown = True
        elif r.get('reason'):
            reasons.append(r['reason'])
    if unknown:
        return {'state': 'unknown', 'reason': None}
    for code in ('nothing-to-clean', 'already-set', 'not-installed'):
        if code in reasons:
            return {'state': 'absent', 'reason': code}
    return {'state': 'absent', 'reason': 'nothing-to-clean'}


def detection_state(item, probe_result, is_admin):
    """Final state for an implicitly detected item: Update-FettleDetection's non-admin downgrade."""
    st = probe_result['state']
    if st == 'absent' and not is_admin and needs_full_view(item):
        return 'unknown'
    return st


def hide_code(item):
    """Mirror of Get-FettleHideCode: why an item is hidden (its whyCode, or 'os', when it does not
    apply; its detectWhy, or 'not-installed', when detected absent), or None. Corpus hideCases."""
    if not item.get('applicable', True):
        return item.get('whyCode') or 'os'
    if item.get('detected') == 'absent':
        return item.get('detectWhy') or 'not-installed'
    return None


def hide_text(item):
    """Mirror of Get-FettleHideText: the item's own reason when it does not apply, else the text for its
    hide code in HIDE_TEXT, else the code itself."""
    code = hide_code(item)
    if not code:
        return None
    if not item.get('applicable', True) and item.get('why'):
        return item['why']
    return HIDE_TEXT.get(code, code)


def relevance_summary(items):
    """Mirror of Get-FettleRelevanceSummary: totals, and counts per hide code in HIDE_TEXT order."""
    counts = {k: 0 for k in HIDE_TEXT}
    total = relevant = 0
    for it in items:
        total += 1
        c = hide_code(it)
        if c is None:
            relevant += 1
        else:
            counts[c] = counts.get(c, 0) + 1
    return {'total': total, 'relevant': relevant, 'hidden': total - relevant, 'counts': counts}


def format_relevance_summary(s, show_all):
    """Mirror of Format-FettleRelevanceSummary. Corpus summaryCases."""
    parts = [f'{n} {HIDE_TEXT.get(k, k)}' for k, n in s['counts'].items() if n > 0]
    if s['hidden'] == 0:
        return f"All {s['total']} items apply to this PC."
    if show_all:
        return f"Showing all {s['total']} items, including {s['hidden']} that do not apply here ({', '.join(parts)})."
    return f"{s['relevant']} of {s['total']} items apply to this PC; {s['hidden']} hidden ({', '.join(parts)})."


def _reg_data(kind, value):
    """ConvertTo-FettleRegData, rendered the way PowerShell stringifies it for the comparison."""
    if kind == 'DWord':
        v = int(value) & 0xFFFFFFFF
        return str(v - (1 << 32) if v >= (1 << 31) else v)
    if kind == 'QWord':
        return str(int(value))
    if kind == 'MultiString':
        return '\0'.join(str(x) for x in (value if isinstance(value, list) else [value]))
    if kind == 'Binary':
        import base64
        b = base64.b64decode(value) if isinstance(value, str) else bytes(value)
        return '\0'.join(str(x) for x in b)
    return '' if value is None else str(value)


def reg_value_same(existed, prev_kind, prev, kind, value):
    """Test-FettleRegValueSame. prev is given as the registry would return it (int, str, list or base64 bytes)."""
    if kind == 'Delete':
        return not existed
    if not existed or prev_kind != kind:
        return False
    if isinstance(prev, list) or kind == 'Binary':
        if kind == 'Binary':
            import base64
            pb = base64.b64decode(prev) if isinstance(prev, str) else bytes(prev)
            left = '\0'.join(str(x) for x in pb)
        else:
            left = '\0'.join(str(x) for x in prev)
        return left == _reg_data(kind, value)
    return str(prev) == _reg_data(kind, value)


# --- files probe against a real directory tree, with Windows (case-insensitive) name semantics ----------
def _ci_child(base, name, want_dir=None):
    """Case-insensitive child lookup, like NTFS. Returns the real path or None."""
    try:
        for e in os.listdir(base):
            if e.lower() == name.lower():
                p = os.path.join(base, e)
                if want_dir is None or os.path.isdir(p) == want_dir:
                    return p
    except OSError:
        return None
    return None


def _wild(pattern):
    """New-FettleWildcard: only * and ? are wildcards; case-insensitive; brackets literal."""
    rx = ''.join('.*' if ch == '*' else '.' if ch == '?' else re.escape(ch) for ch in pattern)
    return re.compile('^' + rx + '$', re.IGNORECASE | re.DOTALL)


def resolve_dirs_fs(root, rel):
    """Resolve-FettleDirs over a real tree: rel uses backslashes and may contain * and ? per segment."""
    cur = [root]
    for seg in [s for s in rel.split('\\') if s]:
        nxt = []
        for base in cur:
            if any(ch in seg for ch in '*?'):
                w = _wild(seg)
                try:
                    names = sorted(os.listdir(base))
                except OSError:
                    names = []
                for e in names:
                    p = os.path.join(base, e)
                    if os.path.isdir(p) and not os.path.islink(p) and w.match(e):
                        nxt.append(p)
            else:
                p = _ci_child(base, seg, want_dir=True)
                if p and not os.path.islink(p):
                    nxt.append(p)
        cur = nxt
        if not cur:
            return []
    return cur


def files_probe_fs(root, action):
    """Test-FettleFilesProbe for one expanded spec relative to root. Returns {'state', 'reason'}."""
    patterns = ['*' if p == '*.*' else p for p in (action.get('patterns') or []) if p] or ['*']
    for d in resolve_dirs_fs(root, action['path']):
        if action.get('removeSelf'):
            return {'state': 'present', 'reason': None}
        if action.get('recurse'):
            if os.listdir(d):
                return {'state': 'present', 'reason': None}
            continue
        for pat in patterns:
            if not any(ch in pat for ch in '*?'):
                p = _ci_child(d, pat, want_dir=False)
                if p:
                    return {'state': 'present', 'reason': None}
            else:
                w = _wild(pat)
                if any(w.match(e) and os.path.isfile(os.path.join(d, e)) for e in os.listdir(d)):
                    return {'state': 'present', 'reason': None}
    return {'state': 'absent', 'reason': 'nothing-to-clean'}


# --- known issues: fix hints ---------------------------------------------------------------------------
# Mirror of Get-FettleFixHint. Codes in the table are '0x...' HRESULTs, decimal Win32 codes, or
# 'tool.exe:N' for small codes that mean something only for one tool. Text patterns are
# case-insensitive regexes; counters name result counters (locked, denied, refused). First match wins.

_HEX_RE = re.compile(r'(?i)\b0x([0-9a-f]{1,8})\b')
_KW_CODE_RE = re.compile(r'(?i)\b(?:exited with|exit code|exit|code|error)\s*:?\s*(-?[0-9]{1,10})\b')
_NEG_HRESULT_RE = re.compile(r'(?<![\w.])-([0-9]{10})\b')


def code_value(s):
    """'0x800F0806', '-2146498554' or '1058' -> int in 0..0xFFFFFFFF, else None."""
    if s is None:
        return None
    s = str(s).strip()
    m = re.fullmatch(r'0[xX]([0-9a-fA-F]{1,8})', s)
    if m:
        return int(m.group(1), 16)
    if re.fullmatch(r'-?[0-9]{1,10}', s):
        n = int(s)
        if n < 0:
            n += 1 << 32
        if 0 <= n <= 0xFFFFFFFF:
            return n
    return None


def codes_in_text(text):
    """Mirror of Get-FettleCodesInText: the codes a text mentions (0x... values, numbers after
    words such as exit, code or error, and negative ten-digit HRESULTs)."""
    out = set()
    for m in _HEX_RE.finditer(text):
        out.add(int(m.group(1), 16))
    for m in _KW_CODE_RE.finditer(text):
        v = code_value(m.group(1))
        if v is not None:
            out.add(v)
    for m in _NEG_HRESULT_RE.finditer(text):
        v = code_value('-' + m.group(1))
        if v is not None:
            out.add(v)
    return out


def _code_matches(spec, codes, text, tool):
    """True when a table code (N, or 'tool.exe:N' for that tool only) is among codes, and its tool,
    if it names one, appears in the text or is the tool given."""
    tool_name, _, raw = spec.rpartition(':') if ':' in spec else ('', '', spec)
    v = code_value(raw)
    if v is None or v not in codes:
        return False
    if not tool_name:
        return True
    return tool_name.lower() in text.lower() or (tool or '').lower() == tool_name.lower()


def fix_hint(issues, text, exit_code=None, tool=None, counters=None):
    """Returns the id of the first known issue that matches, or None."""
    text = text or ''
    codes = codes_in_text(text)
    v = code_value(exit_code) if exit_code is not None else None
    if v is not None:
        codes.add(v)
    counters = counters or {}
    for iss in issues:
        m = iss.get('match') or {}
        if any(_code_matches(c, codes, text, tool) for c in m.get('codes') or []):
            return iss['id']
        if any(re.search(p, text, re.I) for p in m.get('text') or []):
            return iss['id']
        if any((counters.get(k) or 0) > 0 for k in m.get('counters') or []):
            return iss['id']
    return None


# --- bug report redaction ----------------------------------------------------------------------------
# Mirror of New-FettleRedactionRules / ConvertTo-FettleRedacted / ConvertTo-FettleRedactedJson.
# Order: email addresses, then literal needles longest first (index breaks ties), then SIDs (the RID
# is kept), then any other profile folder under a users root. Literals shorter than 2 characters are
# ignored, and so are repeats (case-insensitive; the first token wins). Needles that contain a backslash
# are also matched with doubled backslashes, the way they appear inside JSON text.

EMAIL_PATTERN = r"[\w.%+-]+(?:'[\w.%+-]+)*(?:@|%40)[\w-]+(?:\.[\w-]+)*\.[^\W\d_]{2,}"
PATH_END = r'''(?=[\\/:*?"<>|\s'),;\]]|\.(?![\w-])|$)'''
# A whole word, where an underscore ends one: programs name their tasks Tool_<account>.
WORD_START = r'(?<![^\W_]|-)'
WORD_END = r'(?![^\W_]|-)'
# For an account a hyphen ends the word too: pytest-of-<account> (1.14.1).
ACCOUNT_START = r'(?<![^\W_])'
ACCOUNT_END = r'(?![^\W_])'
SID_PATTERNS = [r'(?<=S-1-5-21-)\d+-\d+-\d+', r'(?<=S-1-12-1-)\d+-\d+-\d+-\d+']
USERS_KEEP = r'''(?!(?:Public|Default|Default User|All Users)(?:[\\/"'\s]|$))'''
USER_NAME = r'''[^\\/:*?"<>|\s),;\]]+'''
# Account names that identify nobody; redacting them would replace ordinary words such as 'system' in every log line.
GENERIC_ACCOUNTS = frozenset({'administrator', 'admin', 'user', 'owner', 'guest', 'test', 'default', 'defaultaccount',
                              'system', 'local service', 'network service'})


def redaction_rules(facts):
    """Mirror of New-FettleRedactionRules: [(compiled regex, token)] in the order they must run:
    email addresses; literal needles, longest first (profile and OneDrive folders, account,
    computer and domain names; a path also with doubled backslashes or forward slashes); the variable parts of
    SIDs; any other folder under a users root. Corpus redactionCases with redactionFacts."""
    lits = []
    seen = set()

    def add(needle, token, kind):
        """Adds one literal needle (trimmed; a path without its trailing separator), unless it is
        shorter than 2 characters or already added in any case."""
        if needle is None:
            return
        n = str(needle).strip()
        if kind == 'path':
            n = n.rstrip('\\/')
        if len(n) < 2 or n.lower() in seen:
            return
        seen.add(n.lower())
        lits.append((n, token, kind, len(lits)))
        if '\\' in n:
            forms = [n.replace('\\', '\\\\')]
            if kind == 'path':
                forms += [n.replace('\\', '/'), n.replace('\\', '/').replace(' ', '%20')]
            for d in forms:
                if d.lower() not in seen:
                    seen.add(d.lower())
                    lits.append((d, token, kind, len(lits)))

    for d in facts.get('oneDrive') or []:
        add(d, '<ONEDRIVE>', 'path')
    others = 0
    for p in facts.get('profiles') or []:
        if p is None:
            continue
        if p.get('current'):
            tok = '<USERPROFILE>'
        else:
            others += 1
            tok = '<PROFILE%d>' % others
        add(p.get('path'), tok, 'path')
        add(p.get('short'), tok, 'path')
    for i, a in enumerate(facts.get('accounts') or []):
        tok = '<ACCOUNT>' if i == 0 else '<ACCOUNT%d>' % (i + 1)
        add(a, tok, 'account')
        if a is not None:
            bare = str(a).strip()
            bare = bare[bare.rfind('\\') + 1:]
            if bare.lower() not in GENERIC_ACCOUNTS:
                add(bare, tok, 'account')
    others = 0
    for p in facts.get('profiles') or []:
        if p is None or p.get('current'):
            continue
        others += 1
        bare = leaf_name(p.get('path') or '')
        if bare and len(bare) >= 3 and bare.lower() not in GENERIC_ACCOUNTS:
            add(bare, '<PROFILE%d>' % others, 'account')
    for c in facts.get('computers') or []:
        add(c, '<COMPUTER>', 'word')
    for d in facts.get('domains') or []:
        add(d, '<DOMAIN>', 'word')

    rules = [(re.compile(EMAIL_PATTERN, re.I), '<EMAIL>')]
    for n, tok, kind, _ in sorted(lits, key=lambda x: (-len(x[0]), x[3])):
        esc = re.escape(n)
        pat = (esc + PATH_END if kind == 'path' else ACCOUNT_START + esc + ACCOUNT_END if kind == 'account'
               else WORD_START + esc + WORD_END)
        rules.append((re.compile(pat, re.I), tok))
    for p in SID_PATTERNS:
        rules.append((re.compile(p, re.I), '<ID>'))
    roots = ['\\Users\\']
    ur = (facts.get('usersRoot') or '').strip().rstrip('\\/')
    if len(ur) >= 2 and not ur.lower().endswith('\\users'):
        roots.append(ur + '\\')
    for r in [f for r in roots for f in (r, r.replace('\\', '\\\\'), r.replace('\\', '/'))]:
        rules.append((re.compile('(?<=' + re.escape(r) + ')' + USERS_KEEP + USER_NAME, re.I), '<USER>'))
    return rules


def redact(text, rules):
    """Mirror of ConvertTo-FettleRedacted: applies the rules in order. The replacement is a function, so a
    token is never read as a regex replacement template."""
    if not text:
        return text
    for rx, tok in rules:
        text = rx.sub(lambda m, t=tok: t, text)
    return text


_JSON_STRING = re.compile(r'"(?:[^"\\]|\\.)*"')
_JSON_ESC = {'"': '"', '\\': '\\', '/': '/', 'b': '\b', 'f': '\f', 'n': '\n', 'r': '\r', 't': '\t'}


def json_unescape(s):
    """Mirror of ConvertFrom-FettleJsonString: decodes the inside of a JSON string literal; an
    unknown escape is kept as written."""
    if '\\' not in s:
        return s
    out, i, n = [], 0, len(s)
    while i < n:
        ch = s[i]
        if ch == '\\' and i + 1 < n:
            nx = s[i + 1]
            if nx == 'u' and i + 6 <= n and re.fullmatch(r'[0-9A-Fa-f]{4}', s[i + 2:i + 6]):
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
                continue
            if nx in _JSON_ESC:
                out.append(_JSON_ESC[nx])
                i += 2
                continue
        out.append(ch)
        i += 1
    return ''.join(out)


def json_escape(s):
    """Mirror of ConvertTo-FettleJsonString: encodes text as the inside of a JSON string literal."""
    out = []
    for ch in s:
        o = ord(ch)
        if ch == '\\':
            out.append('\\\\')
        elif ch == '"':
            out.append('\\"')
        elif ch == '\n':
            out.append('\\n')
        elif ch == '\r':
            out.append('\\r')
        elif ch == '\t':
            out.append('\\t')
        elif ch == '\b':
            out.append('\\b')
        elif ch == '\f':
            out.append('\\f')
        elif o < 0x20:
            out.append('\\u%04x' % o)
        else:
            out.append(ch)
    return ''.join(out)


def redact_json(text, rules):
    """Redacts the decoded value of every JSON string literal; literals that do not change stay verbatim."""
    if not text:
        return text

    def one(m):
        """Redacts one string literal; a literal that does not change is kept byte for byte."""
        raw = m.group(0)
        dec = json_unescape(raw[1:-1])
        red = redact(dec, rules)
        return raw if red == dec else '"' + json_escape(red) + '"'
    return _JSON_STRING.sub(one, text)


# --- 1.4: where a handle really points (mirror of Fettle.SafeFs.NormalizeFinal / IsUnder) -----------------
def final_normalize(path):
    """A final path as GetFinalPathNameByHandle returns it, without the \\\\?\\ prefix and without a trailing
    backslash (except the drive root), or None for UNC, volume GUID and device paths."""
    if path is None:
        return None
    p = path
    if p.startswith('\\\\?\\'):
        p = p[4:]
    if len(p) < 3 or p[1] != ':' or p[2] != '\\':
        return None
    d = p[0]
    if not ('A' <= d <= 'Z' or 'a' <= d <= 'z'):
        return None
    if ':' in p[2:]:
        return None
    t = p.rstrip('\\')
    return t + '\\' if len(t) == 2 else t


def final_is_under(path, root, allow_equal):
    """Mirror of Fettle.SafeFs.IsUnder: True when a final path is root itself (only with
    allow_equal) or below it, after final_normalize. Corpus finalPathCases."""
    p, r = final_normalize(path), final_normalize(root)
    if p is None or r is None:
        return False
    if p.lower() == r.lower():
        return allow_equal
    prefix = r if r.endswith('\\') else r + '\\'
    return p.lower().startswith(prefix.lower())


# --- 1.4: who can write an object (mirror of Get-FettleAclWriters) ----------------------------------------
SID_SYSTEM = 'S-1-5-18'
SID_ADMINS = 'S-1-5-32-544'
SID_TRUSTED_INSTALLER = 'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464'
SID_OWNER_RIGHTS = 'S-1-3-4'
TRUSTED_SIDS = (SID_SYSTEM, SID_ADMINS, SID_TRUSTED_INSTALLER)
PLACEHOLDER_SIDS = ('S-1-3-0', 'S-1-3-1')   # CREATOR OWNER and CREATOR GROUP only matter for inheritance
# File and folder rights that let someone change an object or what it holds: write data / add file 0x2,
# append data / add subfolder 0x4, delete child 0x40, DELETE, WRITE_DAC, WRITE_OWNER, GENERIC_ALL, GENERIC_WRITE.
WRITE_MASK = 0x500D0046
# A folder further up the path: deleting or renaming it, deleting its children, or changing its permissions.
ANCESTOR_MASK = 0x100D0040
# The drive root cannot be deleted: deleting its children or changing its permissions.
ROOT_MASK = 0x100C0040
# Registry keys: KEY_SET_VALUE, KEY_CREATE_SUB_KEY, KEY_CREATE_LINK, DELETE, WRITE_DAC, WRITE_OWNER, GENERIC_*.
REG_WRITE_MASK = 0x500D0026


def acl_writers(owner, rules, mask):
    """Accounts other than SYSTEM, Administrators and TrustedInstaller holding any right in mask. Deny entries
    are ignored (errs towards writable); an untrusted owner can always change the permissions unless an
    OWNER RIGHTS entry replaces that implicit right."""
    out = []
    owner_trusted = owner in TRUSTED_SIDS
    owner_tag = 'owner:' + (owner or '')
    owner_rights_ace = False
    for r in rules or []:
        if not r or r.get('inheritOnly') or not r.get('allow'):
            continue
        sid = str(r.get('sid'))
        if sid == SID_OWNER_RIGHTS:
            owner_rights_ace = True
        if sid in PLACEHOLDER_SIDS:
            continue
        if (int(r.get('rights') or 0) & 0xFFFFFFFF & mask) == 0:
            continue
        if sid == SID_OWNER_RIGHTS:
            if not owner_trusted and owner_tag not in out:
                out.append(owner_tag)
            continue
        if sid in TRUSTED_SIDS:
            continue
        if sid not in out:
            out.append(sid)
    if not owner_trusted and not owner_rights_ace and owner_tag not in out:
        out.append(owner_tag)
    return out


# --- 1.4: undo journal entries an undo may replay (mirror of Test-FettleJournalEntry) ---------------------
REG_KINDS = ('String', 'ExpandString', 'Binary', 'DWord', 'MultiString', 'QWord')
# Values under a RegDeny root that a journal may put back: the allowlisted ones; PagingFiles, which the page
# file handler records before switching to automatic management; and WDigest's UseLogonCredential, which the
# hardening item of Fettle 1.4 to 1.5.3 removed, so those journals can still be undone.
SYSTEM_VALUE_RESTORE = {
    ('hklm\\system\\currentcontrolset\\control\\session manager\\memory management', 'clearpagefileatshutdown'),
    ('hklm\\system\\currentcontrolset\\control\\session manager\\memory management', 'pagingfiles'),
    ('hklm\\system\\currentcontrolset\\control\\securityproviders\\wdigest', 'uselogoncredential'),
}
_HEX64 = re.compile(r'^[0-9a-fA-F]{64}$')
_SERVICE_NAME = re.compile(r'^[A-Za-z0-9_.-]{1,80}$')
_RENAME_SUFFIX = re.compile(r'^\.fettle-\d{8}-\d{6}$')


def _int_value(v):
    """True for an int that is not a bool (Python counts True as 1; JSON true must not pass)."""
    return isinstance(v, int) and not isinstance(v, bool)


def rel_path_ok(rel):
    """A relative path inside a backup folder: no drive, no leading separator, no empty, . or .. segment."""
    if not isinstance(rel, str) or not rel or rel[0] in '\\/' or ':' in rel:
        return False
    return all(seg not in ('', '.', '..') for seg in rel.replace('/', '\\').split('\\'))


def journal_entry_problem(e, windir, require_hash=False, app_files=None):
    """None when an undo may replay the entry, otherwise a short reason code. app_files: item id -> the files
    that item's in-place edits write (Get-FettleAppFileAllowList), for appfile entries."""
    if not isinstance(e, dict):
        return 'not-an-entry'
    w = norm(windir) if windir else None

    def hash_ok(v):
        """A hash field is fine when it is 64 hex digits, or missing or empty while
        require_hash is off."""
        if v is None:
            return not require_hash
        if not isinstance(v, str):
            return False
        if v == '':
            return not require_hash
        return bool(_HEX64.match(v))

    def same(a, b):
        """Case-insensitive equality; False when either side is None."""
        return a is not None and b is not None and a.lower() == b.lower()

    t = e.get('type')
    if t == 'regimport':
        k = reg_norm(str(e.get('key') or ''))
        if not k:
            return 'bad-key'
        if any(_reg_under(k, z) for z in REG_DENY):
            return 'system-key'
        f = e.get('file')
        if not isinstance(f, str) or not f.lower().endswith('.reg'):
            return 'bad-file'
        return None if hash_ok(e.get('sha256')) else 'bad-hash'
    if t == 'regvalue':
        hive, sub, name = e.get('hive'), e.get('sub'), e.get('name')
        if not isinstance(hive, str) or hive.lower() not in ('hkcu', 'hklm', 'defaultuser'):
            return 'bad-hive'
        if not isinstance(sub, str) or not sub:
            return 'bad-sub'
        if hive.lower() == 'defaultuser' and not sub.lower().startswith('fettledefaultuser\\'):
            return 'bad-sub'
        full = reg_norm(('HKU' if hive.lower() == 'defaultuser' else hive) + '\\' + sub)
        if not full or '\\' not in full:
            return 'bad-sub'
        if not isinstance(name, str) or not name:
            return 'bad-name'
        if any(_reg_under(full, z) for z in REG_DENY) and (full.lower(), name.lower()) not in SYSTEM_VALUE_RESTORE:
            return 'system-value'
        if not isinstance(e.get('existed'), bool):
            return 'bad-existed'
        if e['existed'] and e.get('kind') not in REG_KINDS:
            return 'bad-kind'
        return None
    if t == 'service':
        if not isinstance(e.get('name'), str) or not _SERVICE_NAME.match(e['name']):
            return 'bad-name'
        s = e.get('start')
        if not _int_value(s) or s not in (2, 3, 4):
            return 'bad-start'
        d = e.get('delayed')
        if d is not None and (not _int_value(d) or d not in (0, 1)):
            return 'bad-start'
        return None
    if t == 'task':
        p, n = e.get('path'), e.get('name')
        if not isinstance(p, str) or not p.startswith('\\') or not p.endswith('\\') or re.search(r'(^|\\)\.\.?(\\|$)', p):
            return 'bad-path'
        if not isinstance(n, str) or not n or '\\' in n:
            return 'bad-name'
        return None
    if t == 'move':
        fr = norm(e.get('from')) if isinstance(e.get('from'), str) else None
        to = norm(e.get('to')) if isinstance(e.get('to'), str) else None
        allowed = [norm(w + s) for s in ('\\SoftwareDistribution\\DataStore', '\\SoftwareDistribution\\Download',
                                         '\\System32\\catroot2')] if w else []
        if not fr or not any(same(fr, a) for a in allowed):
            return 'not-allowed-path'
        if not to or not to.lower().startswith(fr.lower()) or not _RENAME_SUFFIX.match(to[len(fr):]):
            return 'bad-path'
        return None
    if t == 'file':
        o = norm(e.get('original')) if isinstance(e.get('original'), str) else None
        if not o:
            return 'bad-path'
        hosts = norm(w + '\\System32\\drivers\\etc\\hosts') if w else None
        if not same(o, hosts) and not o.lower().endswith('.lnk'):
            return 'not-allowed-path'
        if not isinstance(e.get('backup'), str) or not e['backup']:
            return 'bad-file'
        return None if hash_ok(e.get('sha256')) else 'bad-hash'
    if t == 'copyback':
        o = norm(e.get('original')) if isinstance(e.get('original'), str) else None
        allowed = [norm(w + s) for s in ('\\System32\\GroupPolicy', '\\System32\\GroupPolicyUsers')] if w else []
        if not o or not any(same(o, a) for a in allowed):
            return 'not-allowed-path'
        if not isinstance(e.get('backup'), str) or not e['backup']:
            return 'bad-file'
        files = e.get('files')
        if files is None:
            return 'bad-manifest' if require_hash else None
        if not isinstance(files, list):
            return 'bad-manifest'
        for f in files:
            if not isinstance(f, dict) or not rel_path_ok(f.get('path')) or not hash_ok(f.get('sha256')):
                return 'bad-manifest'
        dirs = e.get('dirs')
        if dirs is not None and (not isinstance(dirs, list) or not all(rel_path_ok(d) for d in dirs)):
            return 'bad-manifest'
        return None
    if t == 'appfile':
        i = e.get('item')
        if not isinstance(i, str) or not re.fullmatch(r'[a-z0-9][a-z0-9._-]{0,99}', i):
            return 'bad-item'
        o = norm(e.get('original')) if isinstance(e.get('original'), str) else None
        if not o:
            return 'bad-path'
        if not any(same(o, norm(p)) for p in (app_files or {}).get(i, [])):
            return 'not-allowed-path'
        if not isinstance(e.get('backup'), str) or not e['backup']:
            return 'bad-file'
        return None if hash_ok(e.get('sha256')) else 'bad-hash'
    if t == 'pagefile':
        return None if isinstance(e.get('auto'), bool) else 'bad-value'
    return 'unknown-type'


# --- 1.4: what a .reg backup would write (mirror of Test-FettleRegExportHeaders) -------------------------
def reg_export_problem(text, key):
    """None when every key the export writes or deletes is key or below it, otherwise a reason code."""
    want = reg_norm(key)
    if not want:
        return 'bad-key'
    lines = re.split(r'\r\n|\n|\r', text or '')
    first = lines[0].strip().lstrip('\ufeff') if lines else ''
    if first not in ('Windows Registry Editor Version 5.00', 'REGEDIT4'):
        return 'not-a-reg-export'
    seen = False
    for raw in lines[1:]:
        line = raw.strip()
        if not line.startswith('['):
            continue
        if not line.endswith(']'):
            return 'bad-header'
        name = line[1:-1]
        if name.startswith('-'):
            name = name[1:]
        ctl = re.search(r'[\x01-\x1f]', name)
        if ctl:
            cut = name.rfind('\\', 0, ctl.start() + 1)
            above = reg_norm(name[:cut]) if cut > 0 else None
            if not above or not _reg_under(above, want):
                return 'outside-key'
            name = re.sub(r'[\x01-\x1f]', '_', name)
        p = reg_norm(name)
        if not p or not _reg_under(p, want):
            return 'outside-key'
        seen = True
    return None if seen else 'no-keys'


# --- 1.4: registry values no catalog item may write (mirror of $script:FettleRegValueDeny) ---------------
# (rule, key below the hive with WOW6432Node removed, subtree, value names or None for all, mode)
# Modes: all = any write or delete; write = any write, deletes allowed; nonzero = writing anything but 0;
# off = writing 0 or deleting; weaken = writing anything but the DWord 1, or deleting.
REG_VALUE_DENY = [
    ('ifeo', 'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Image File Execution Options', True, None, 'all'),
    ('silent-process-exit', 'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\SilentProcessExit', True, None, 'all'),
    ('winlogon', 'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Winlogon', True, None, 'all'),
    ('appinit', 'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Windows', False,
     ['AppInit_DLLs', 'LoadAppInit_DLLs', 'RequireSignedAppInit_DLLs', 'Load', 'Run'], 'all'),
    ('aedebug', 'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\AeDebug', True, None, 'write'),
    ('run-key', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run', True, None, 'write'),
    ('run-key', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\RunOnce', True, None, 'write'),
    ('run-key', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\RunOnceEx', True, None, 'write'),
    ('run-key', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\RunServices', True, None, 'write'),
    ('run-key', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\RunServicesOnce', True, None, 'write'),
    ('run-key', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer\\Run', True, None, 'write'),
    ('command-processor', 'SOFTWARE\\Microsoft\\Command Processor', False, ['AutoRun'], 'write'),
    ('classes', 'SOFTWARE\\Classes', True, None, 'write'),
    ('shell-folders', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Shell Folders', False, None, 'write'),
    ('shell-folders', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer\\User Shell Folders', False, None, 'write'),
    ('shell-extension', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Browser Helper Objects', True, None, 'write'),
    ('shell-extension', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer\\ShellExecuteHooks', True, None, 'write'),
    ('shell-extension', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer\\SharedTaskScheduler', True, None, 'write'),
    ('shell-extension', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer\\ShellServiceObjects', True, None, 'write'),
    ('shell-extension', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\ShellServiceObjectDelayLoad', True, None, 'write'),
    ('active-setup', 'SOFTWARE\\Microsoft\\Active Setup\\Installed Components', True, None, 'write'),
    ('uninstall-entry', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall', True, None, 'write'),
    ('scheduled-task', 'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Schedule', True, None, 'all'),
    ('service-group', 'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Svchost', True, None, 'all'),
    ('user-profiles', 'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\ProfileList', True, None, 'all'),
    ('servicing', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Component Based Servicing', True, None, 'all'),
    ('certificates', 'SOFTWARE\\Microsoft\\SystemCertificates', True, None, 'all'),
    ('certificates', 'SOFTWARE\\Policies\\Microsoft\\SystemCertificates', True, None, 'all'),
    ('certificates', 'SOFTWARE\\Microsoft\\EnterpriseCertificates', True, None, 'all'),
    ('cryptography', 'SOFTWARE\\Microsoft\\Cryptography', True, None, 'all'),
    ('fettle-journal', 'SOFTWARE\\Fettle', True, None, 'all'),
    ('app-paths', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths', True, None, 'write'),
    ('gp-scripts', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Group Policy\\Scripts', True, None, 'write'),
    ('gp-scripts', 'SOFTWARE\\Policies\\Microsoft\\Windows\\System\\Scripts', True, None, 'write'),
    ('netsh-helper', 'SOFTWARE\\Microsoft\\NetSh', True, None, 'write'),
    ('credential-provider', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Authentication\\Credential Providers', True, None, 'write'),
    ('wer-debugger', 'SOFTWARE\\Microsoft\\Windows\\Windows Error Reporting\\Hangs', True, None, 'write'),
    ('uac', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\System', False,
     ['EnableLUA', 'ConsentPromptBehaviorAdmin', 'ConsentPromptBehaviorUser', 'PromptOnSecureDesktop', 'FilterAdministratorToken',
      'LocalAccountTokenFilterPolicy', 'EnableInstallerDetection', 'EnableSecureUIAPaths', 'EnableVirtualization',
      'TypeOfAdminApprovalMode'], 'write'),
    ('user-shell', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\System', False, ['Shell'], 'write'),
    ('screen-saver', 'Control Panel\\Desktop', False, ['SCRNSAVE.EXE'], 'write'),
    ('office-test', 'SOFTWARE\\Microsoft\\Office test\\Special\\Perf', True, None, 'write'),
    ('defender-disable', 'SOFTWARE\\Policies\\Microsoft\\Windows Defender', True, ['Disable*'], 'nonzero'),
    ('defender-exclusions', 'SOFTWARE\\Policies\\Microsoft\\Windows Defender\\Exclusions', True, None, 'write'),
    ('asr-off', 'SOFTWARE\\Policies\\Microsoft\\Windows Defender\\Windows Defender Exploit Guard\\ASR\\Rules', False, None, 'off'),
    ('asr-off', 'SOFTWARE\\Policies\\Microsoft\\Windows Defender\\Windows Defender Exploit Guard\\ASR', False,
     ['ExploitGuard_ASR_Rules'], 'off'),
    ('defender-settings', 'SOFTWARE\\Microsoft\\Windows Defender', True, None, 'all'),
    ('always-install-elevated', 'SOFTWARE\\Policies\\Microsoft\\Windows\\Installer', False, ['AlwaysInstallElevated'], 'nonzero'),
    ('powershell-logging', 'SOFTWARE\\Policies\\Microsoft\\Windows\\PowerShell\\ScriptBlockLogging', False, ['EnableScriptBlockLogging'], 'weaken'),
    ('powershell-logging', 'SOFTWARE\\Policies\\Microsoft\\Windows\\PowerShell\\ModuleLogging', False, ['EnableModuleLogging'], 'weaken'),
    ('powershell-logging', 'SOFTWARE\\Policies\\Microsoft\\Windows\\PowerShell\\Transcription', False, ['EnableTranscripting'], 'weaken'),
    ('powershell-logging', 'SOFTWARE\\Policies\\Microsoft\\PowerShellCore\\ScriptBlockLogging', False, ['EnableScriptBlockLogging'], 'weaken'),
    ('powershell-logging', 'SOFTWARE\\Policies\\Microsoft\\PowerShellCore\\ModuleLogging', False, ['EnableModuleLogging'], 'weaken'),
    ('powershell-logging', 'SOFTWARE\\Policies\\Microsoft\\PowerShellCore\\Transcription', False, ['EnableTranscripting'], 'weaken'),
    ('cmdline-audit', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\System\\Audit', False,
     ['ProcessCreationIncludeCmdLine_Enabled'], 'weaken'),
    ('amsi-provider', 'SOFTWARE\\Microsoft\\AMSI', True, None, 'all'),
    ('firewall-policy', 'SOFTWARE\\Policies\\Microsoft\\WindowsFirewall', True, None, 'all'),
    ('smartscreen-policy', 'SOFTWARE\\Policies\\Microsoft\\Windows\\System', False, ['EnableSmartScreen'], 'weaken'),
    ('defender-cloud', 'SOFTWARE\\Policies\\Microsoft\\Windows Defender\\Spynet', False, ['SpynetReporting'], 'off'),
    ('exploit-guard-off', 'SOFTWARE\\Policies\\Microsoft\\Windows Defender\\Windows Defender Exploit Guard\\Network Protection', False,
     ['EnableNetworkProtection'], 'off'),
    ('exploit-guard-off', 'SOFTWARE\\Policies\\Microsoft\\Windows Defender\\Windows Defender Exploit Guard\\Controlled Folder Access', False,
     ['EnableControlledFolderAccess'], 'off'),
    ('defender-exclusions', 'SOFTWARE\\Policies\\Microsoft\\Windows Defender\\Windows Defender Exploit Guard\\ASR\\ASROnlyExclusions', True,
     None, 'write'),
    ('virtualization-security', 'SOFTWARE\\Policies\\Microsoft\\Windows\\DeviceGuard', False,
     ['EnableVirtualizationBasedSecurity', 'LsaCfgFlags', 'HypervisorEnforcedCodeIntegrity'], 'off'),
    ('update-server', 'SOFTWARE\\Policies\\Microsoft\\Windows\\WindowsUpdate', True,
     ['WUServer', 'WUStatusServer', 'UpdateServiceUrlAlternate', 'UseWUServer', 'AcceptTrustedPublisherCerts', 'NoAutoUpdate'], 'write'),
    ('browser-extension', 'SOFTWARE\\Policies\\Microsoft\\Edge\\ExtensionInstallForcelist', False, None, 'write'),
    ('browser-extension', 'SOFTWARE\\Policies\\Google\\Chrome\\ExtensionInstallForcelist', False, None, 'write'),
    ('app-shim', 'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\AppCompatFlags\\InstalledSDB', True, None, 'write'),
    ('app-shim', 'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\AppCompatFlags\\Custom', True, None, 'write'),
    ('event-channel', 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\WINEVT', True, None, 'all'),
]


def reg_rule_key(full):
    """The key below the hive that the deny rules compare: HKU drops the user, HKCR is SOFTWARE\\Classes,
    and a WOW6432Node segment right after SOFTWARE goes."""
    p = reg_norm(full)
    if not p:
        return None
    head, _, rest = p.partition('\\')
    if head == 'HKU':
        user, _, rest = rest.partition('\\')
        if user.lower().endswith('_classes'):
            rest = 'SOFTWARE\\Classes' + ('\\' + rest if rest else '')
    elif head == 'HKCR':
        rest = 'SOFTWARE\\Classes' + ('\\' + rest if rest else '')
    low = rest.lower()
    if low.startswith('software\\wow6432node\\'):
        rest = 'SOFTWARE\\' + rest[len('software\\wow6432node\\'):]
    elif low == 'software\\wow6432node':
        rest = 'SOFTWARE'
    return rest


def ps_string(v):
    """[string]$v as PowerShell writes it, for the values a catalog can hold."""
    if v is None:
        return ''
    if v is True:
        return 'True'
    if v is False:
        return 'False'
    if isinstance(v, list):
        return ' '.join(ps_string(x) for x in v)
    return str(v)


def reg_number(kind, value):
    """The number ConvertTo-FettleRegData would store for this value, or None when it could not convert it."""
    try:
        if value is None or isinstance(value, (bool, int)):
            n = int(value or 0)
        elif isinstance(value, float):
            n = round(value)
        else:
            s = ps_string(value).strip()
            n = 0 if not s else int(s, 16) if s.lower().startswith('0x') else round(float(s))
    except (ValueError, OverflowError):
        return None
    return n & 0xFFFFFFFF if kind.lower() == 'dword' else n


def reg_value_denied(full, name, kind, value):
    """The deny rule a regvalue action breaks, or None."""
    k = reg_rule_key(full)
    if k is None:
        return None
    kl = k.lower()
    delete = (kind or '').lower() == 'delete'
    if (kind or '').lower() in ('dword', 'qword'):
        zero = reg_number(kind, value) in (None, 0)
    else:
        zero = (not delete) and re.fullmatch(r'(?:[+-]?0+|0x0+)?', ps_string(value).strip()) is not None
    one = (kind or '').lower() == 'dword' and reg_number(kind, value) == 1
    for rid, key, subtree, names, mode in REG_VALUE_DENY:
        kk = key.lower()
        if not (kl == kk or (subtree and kl.startswith(kk + '\\'))):
            continue
        if names is not None and not any(fnmatchcase((name or '').lower(), n.lower()) for n in names):
            continue
        if (mode == 'all' or (mode == 'write' and not delete) or (mode == 'nonzero' and not delete and not zero)
                or (mode == 'off' and (delete or zero)) or (mode == 'weaken' and not one)):
            return rid
    return None


def resolve_run_file(recorded, run_folder):
    """Mirror of Resolve-FettleRunFile: a journal backup path moved into the run folder being undone."""
    n, rf = norm(recorded), norm(run_folder)
    if not n or not rf:
        return None
    if is_strict_ancestor(rf, n):
        return n
    marker = '\\' + rf.rstrip('\\').rsplit('\\', 1)[-1] + '\\'
    i = n.lower().find(marker.lower())
    if i < 0:
        return None
    out = norm(rf + '\\' + n[i + len(marker):])
    return out if out and is_strict_ancestor(rf, out) else None


# --- 1.14.3: event logs -------------------------------------------------------------------------------------
# The names of .NET's System.Diagnostics.Eventing.Reader.EventLogType, in the order of their values 0 to 3
# (https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.eventing.reader.eventlogtype). A log's LogType,
# as Get-WinEvent -ListLog gives it, is one of them. "Analytic" is the word for such a log, not the name.
EVENT_LOG_TYPES = ('Administrative', 'Operational', 'Analytical', 'Debug')
# The types Invoke-FettleHandler_EventLogs never clears (mirror of $script:FettleEventLogTypesKept).
EVENT_LOG_TYPES_KEPT = ('Analytical', 'Debug')


# --- 1.5: files in use (mirrors of the pure functions in the engine's "Files in use" region) -----------------
# Lower-case image names Fettle never asks to close (mirror of $script:FettleNeverClose).
NEVER_CLOSE = (
    'applicationframehost.exe', 'audiodg.exe', 'cmd.exe', 'conhost.exe', 'csrss.exe', 'ctfmon.exe', 'dllhost.exe', 'dwm.exe',
    'explorer.exe', 'fontdrvhost.exe', 'lockapp.exe', 'logonui.exe', 'lsass.exe', 'msmpeng.exe', 'mssense.exe', 'nissrv.exe',
    'openconsole.exe', 'powershell.exe', 'powershell_ise.exe', 'pwsh.exe', 'runtimebroker.exe', 'searchapp.exe', 'searchhost.exe',
    'searchui.exe', 'securityhealthservice.exe', 'securityhealthsystray.exe', 'services.exe', 'shellexperiencehost.exe', 'sihost.exe',
    'smartscreen.exe', 'smss.exe', 'startmenuexperiencehost.exe', 'svchost.exe', 'taskhostw.exe', 'textinputhost.exe', 'userinit.exe',
    'wininit.exe', 'winlogon.exe', 'windowsterminal.exe', 'wudfhost.exe')
# Restart Manager application types (RM_APP_TYPE) Fettle may ask to close: a program with a main window, or with
# other windows. Services (3), Explorer (4), console programs (5), critical processes (1000) and unknown ones (0,
# which can only be forced) never.
CLOSABLE_TYPES = (1, 2)


def leaf_name(path):
    """Mirror of Get-FettleLeafName."""
    if not path:
        return None
    t = path.rstrip('\\')
    return t[t.rfind('\\') + 1:]


def holder_verdict(holder, facts):
    """Mirror of Get-FettleHolderVerdict: None when Fettle may ask the program to close, else the reason code.
    The order of the checks decides the code when several apply."""
    t = int(holder.get('appType') or 0)
    if t == 3:
        return 'service'
    if t == 4:
        return 'explorer'
    if t == 1000:
        return 'critical'
    if t == 5:
        return 'console'
    if t not in CLOSABLE_TYPES:
        return 'unknown-type'
    if int(holder.get('sessionId') or 0) != int(facts.get('sessionId') or 0):
        return 'other-session'
    if int(holder.get('processId') or 0) in [int(x) for x in facts.get('lineage') or []]:
        return 'fettle'
    exe = leaf_name(holder.get('imagePath'))
    if not holder.get('verified') or not exe:
        return 'unverified'
    if exe.lower() in [str(n).lower() for n in facts.get('neverClose') or []]:
        return 'windows-session'
    return None


_CTRL_RE = re.compile('[\x00-\x1F\x7F\x85\u2028\u2029]')
_WS_RE = re.compile(r'\s+')


def clean_text(text, max_len=60):
    """Mirror of ConvertTo-FettleCleanText: one safe log line out of text another program supplied."""
    if not text:
        return ''
    t = _WS_RE.sub(' ', _CTRL_RE.sub(' ', text)).strip()
    if len(t) > max_len:
        t = t[:max_len - 3].rstrip() + '...'
    return t


def holder_name(h):
    """Mirror of Format-FettleHolderName."""
    name = clean_text(h.get('appName') or '')
    if not name:
        name = clean_text(leaf_name(h.get('imagePath')) or '')
    if not name:
        name = 'a program'
    svc = clean_text(h.get('serviceName') or '', 40)
    if int(h.get('appType') or 0) == 3 and svc:
        return f'{name} (service {svc})'
    return f'{name} (PID {int(h.get("processId") or 0)})'


def holder_list(holders, max_n=3):
    """Mirror of Format-FettleHolderList."""
    if max_n < 1:
        max_n = 1
    names = [holder_name(h) for h in holders or [] if h]
    if len(names) <= max_n:
        return ', '.join(names)
    return f'{", ".join(names[:max_n])} and {len(names) - max_n} more'


def parent_path(p):
    """Mirror of Get-FettleParentPath (normalized paths): the folder above, or None for a drive root."""
    if not p or len(p) <= 3:
        return None
    i = p.rfind('\\')
    if i < 2:
        return None
    if i == 2:
        return p[:3]
    return p[:i]


def _ps_under(path, root):
    """Mirror of Test-FettleUnder, which compares the strings as given."""
    if not path or not root:
        return False
    if path.lower() == root.lower():
        return True
    r = root if root.endswith('\\') else root + '\\'
    return path.lower().startswith(r.lower())


def user_writable_path(path, users_root, acls):
    """Mirror of Test-FettleWritableChain. acls: [{path, owner, rules}], looked up case-insensitively; a component
    missing from it cannot be read, which counts as writable. True when anyone but SYSTEM, Administrators and
    TrustedInstaller could change the object or swap it for a link."""
    n = norm(path)
    if not n:
        return True
    if users_root and _ps_under(n, users_root):
        return True
    look = {str(a['path']).lower(): a for a in acls or []}
    cur, depth = n, 0
    while cur:
        parent = parent_path(cur)
        mask = WRITE_MASK if depth <= 1 else (ANCESTOR_MASK if parent else ROOT_MASK)
        a = look.get(cur.lower())
        if a is None:
            return True
        if acl_writers(a.get('owner'), a.get('rules'), mask):
            return True
        cur, depth = parent, depth + 1
    return False


def _fmt(v):
    """PowerShell's -f formats $null as an empty string."""
    return '' if v is None else str(v)


def format_bytes(b):
    """Mirror of Format-FettleBytes in an English culture (the corpus avoids decimals, which follow the culture)."""
    b = int(b or 0)
    if b >= 1 << 30:
        return f'{b / (1 << 30):,.2f} GB'
    if b >= 1 << 20:
        return f'{b / (1 << 20):,.1f} MB'
    if b >= 1 << 10:
        return f'{b / (1 << 10):,.0f} KB'
    return f'{b} B'


def format_count(n, one, many):
    """Mirror of Format-FettleCount."""
    return f'1 {one}' if n == 1 else f'{n} {many}'


def result_line(r):
    """Mirror of Format-FettleResultLine."""
    parts = []
    files, size = r.get('files') or 0, r.get('bytes') or 0
    if files:
        parts.append(f'{format_count(files, "file", "files")}, {format_bytes(size)}')
    elif size:
        parts.append(format_bytes(size))
    if r.get('regValues') or r.get('regKeys'):
        parts.append(f'{_fmt(r.get("regKeys"))} keys/{_fmt(r.get("regValues"))} values')
    if r.get('changed'):
        parts.append(f'{r["changed"]} changed')
    if r.get('unchanged') and not r.get('changed'):
        parts.append('already done')
    if r.get('locked'):
        by = [x for x in (r.get('lockedBy') or []) if x]
        if len(by) > 2:
            parts.append(f'{r["locked"]} in use by {by[0]}, {by[1]} and {len(by) - 2} more')
        elif by:
            parts.append(f'{r["locked"]} in use by {", ".join(by)}')
        else:
            parts.append(f'{r["locked"]} in use')
    if r.get('queued'):
        parts.append(f'{r["queued"]} to delete at restart')
    if r.get('denied'):
        parts.append(f'{r["denied"]} denied')
    if r.get('refused'):
        parts.append(f'{r["refused"]} refused by guardrails')
    if r.get('reason'):
        parts.append(r['reason'])
    elif r.get('errors'):
        parts.append(format_count(r['errors'], 'error', 'errors'))
    if not parts:
        parts.append('nothing to do')
    return '; '.join(parts)


# --- 1.5.1: command-line selectors ---------------------------------------------------------------------------------
def split_cli_list(values, category=False):
    """Split-FettleCliList: ids split on every comma; a category value only on a comma with no whitespace after it.
    Each part is trimmed and empty parts are dropped."""
    rx = re.compile(r',(?!\s)') if category else re.compile(',')
    out = []
    for v in values or []:
        if v is None:
            continue
        for part in rx.split(str(v)):
            t = part.strip()
            if t:
                out.append(t)
    return out


def ps_like(text, pattern):
    """PowerShell -like: * is any run, ? one character, [abc] or [a-c] one character of the set, ` escapes the next
    character; case-insensitive. An unclosed [ is an invalid pattern, as in PowerShell."""
    rx, i = [], 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == '`' and i + 1 < len(pattern):
            rx.append(re.escape(pattern[i + 1]))
            i += 2
            continue
        if ch == '*':
            rx.append('.*')
        elif ch == '?':
            rx.append('.')
        elif ch == '[':
            j = pattern.find(']', i + 1)
            if j < 0:
                raise ValueError(f'invalid wildcard pattern: {pattern}')
            rx.append('[' + ''.join('-' if c == '-' else re.escape(c) for c in pattern[i + 1:j]) + ']')
            i = j + 1
            continue
        else:
            rx.append(re.escape(ch))
        i += 1
    return re.fullmatch(''.join(rx), text, re.IGNORECASE | re.DOTALL) is not None


DYNAMIC_ID_PREFIXES = ('startup.', 'task.', 'appx.', 'winapp2.')


def dynamic_pattern(pattern):
    """Test-FettleDynamicPattern: the text before the first wildcard starts with a prefix of the items found at
    start-up, or (only when there is a wildcard) is the start of one."""
    parts = re.split(r'[*?\[]', pattern, maxsplit=1)
    lit = parts[0].lower()
    if not lit:
        return False
    wild = len(parts) > 1
    return any(lit.startswith(d) or (wild and d.startswith(lit)) for d in DYNAMIC_ID_PREFIXES)


def unmatched_selectors(items, category, include, exclude):
    """Get-FettleUnmatchedSelectors, formatted as the self-test formats it: '<Parameter> <pattern> blocking|warning'
    for each -Category, -Include and -Exclude pattern (in that order) that matches no item. An unmatched -Exclude
    blocks, unless it is aimed at items found at start-up (never so under -Category); everything else warns."""
    ids = [str(i['id']) for i in items]
    cats = sorted({str(i['category']) for i in items})
    out = []
    for param, pats, names in (('Category', category, cats), ('Include', include, ids), ('Exclude', exclude, ids)):
        for pat in [p for p in (pats or []) if p]:
            if any(ps_like(n, pat) for n in names):
                continue
            dyn = param != 'Category' and dynamic_pattern(pat)
            out.append(f"{param} {pat} {'blocking' if param == 'Exclude' and not dyn else 'warning'}")
    return out


# --- 1.8.0: in-place edits of app settings files -----------------------------------------------------------------
# Mirrors of ConvertFrom-FettleTextBytes, ConvertTo-FettleTextBytes, Edit-FettleIniText, Edit-FettleJsonText and
# Test-FettleXmlSelect. Corpus textCodecCases, iniEditCases, jsonKeyCases and xmlSelectCases; appFileCases replay
# the catalog's inisection and jsonkey actions through them.

def text_decode(data):
    """ConvertFrom-FettleTextBytes: (text, encoding, refuse). A UTF-8 or UTF-16LE byte order mark decides; without
    one the bytes must be valid UTF-8. UTF-16BE and UTF-32 marks, invalid bytes and NUL characters refuse."""
    enc, start = 'utf8', 0
    if data[:3] == b'\xef\xbb\xbf':
        enc, start = 'utf8bom', 3
    elif data[:2] == b'\xff\xfe':
        if data[2:4] == b'\x00\x00':
            return None, None, 'encoding'
        enc, start = 'utf16le', 2
    elif data[:2] == b'\xfe\xff':
        return None, None, 'encoding'
    try:
        text = data[start:].decode('utf-16-le' if enc == 'utf16le' else 'utf-8')
    except UnicodeDecodeError:
        return None, None, 'encoding'
    if '\x00' in text:
        return None, None, 'binary'
    return text, enc, None


def text_encode(text, enc):
    """ConvertTo-FettleTextBytes: the text in the encoding text_decode found, with the same byte order mark."""
    if enc == 'utf16le':
        return b'\xff\xfe' + text.encode('utf-16-le')
    if enc == 'utf8bom':
        return b'\xef\xbb\xbf' + text.encode('utf-8')
    return text.encode('utf-8')


def ini_edit(text, edits, refuse_keys=None):
    """Edit-FettleIniText: {'text', 'count', 'refuse'}. Lines must be blank, comments, [section] headers or key=value
    lines; edits clear, remove or prune sections compared case-insensitively (a trailing * is a prefix)."""
    def no(why):
        return {'text': text, 'count': 0, 'refuse': why}
    lines = [ln for ln in re.split(r'(?<=\n)', text) if ln != '']
    kinds, keys, owner = [], [], []
    sections = ['']
    cur = 0
    for line in lines:
        s = line.strip(' \t\r\n')
        key = None
        if s == '':
            kind = 'blank'
        elif s[0] in ';#':
            kind = 'comment'
        elif s[0] == '[':
            if len(s) < 2 or s[-1] != ']':
                return no('layout')
            sections.append(s[1:-1].strip(' \t'))
            cur = len(sections) - 1
            kind = 'header'
        elif s.find('=') > 0:
            kind = 'key'
            key = s[:s.find('=')].rstrip(' \t')
        else:
            return no('layout')
        kinds.append(kind)
        keys.append(key)
        owner.append(cur)
    refuse = [str(r) for r in (refuse_keys or []) if r]
    drop = [False] * len(lines)
    for e in edits:
        want = str(e.get('section') or '')
        prefix = want.endswith('*')
        base = want[:-1] if prefix else want
        hits = []
        for k, nm in enumerate(sections):
            if prefix:
                if k > 0 and nm.lower().startswith(base.lower()):
                    hits.append(k)
            elif nm.lower() == want.lower() and (k > 0 or want == ''):
                hits.append(k)
        seen = set()
        for k in hits:
            if sections[k].lower() in seen:
                return no('duplicate-section')
            seen.add(sections[k].lower())
        ekeys = [str(x) for x in (e.get('keys') or [])]
        mode = e.get('mode')
        for i in range(len(lines)):
            if owner[i] not in hits:
                continue
            if kinds[i] == 'key' and any(keys[i].lower() == r.lower() for r in refuse):
                return no('refuse-key')
            if mode == 'removeSection':
                drop[i] = True
            elif mode == 'clearSection':
                if kinds[i] == 'key':
                    drop[i] = True
            elif mode == 'removeKeys':
                if kinds[i] == 'key' and any(keys[i].lower() == k.lower() for k in ekeys):
                    drop[i] = True
            else:
                return no('bad-mode')
    count = sum(1 for i in range(len(lines)) if drop[i] and kinds[i] == 'key')
    if not count:
        return {'text': text, 'count': 0, 'refuse': None}
    return {'text': ''.join(ln for i, ln in enumerate(lines) if not drop[i]), 'count': count, 'refuse': None}


_JSON_NUMBER = re.compile(r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?')
_JSON_STRING = re.compile(r'"(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9A-Fa-f]{4}))*"')


def _json_space(t, i):
    """Skip-FettleJsonSpace: the position after JSON whitespace (space, tab, CR, LF)."""
    while i < len(t) and t[i] in ' \t\r\n':
        i += 1
    return i


def _json_string(t, i):
    """Read-FettleJsonString: (decoded string, position after it); ValueError when it is not a JSON string."""
    m = _JSON_STRING.match(t, i)
    if not m:
        raise ValueError('string expected')
    return json.loads(m.group(0)), m.end()


def _json_value(t, i, depth):
    """Read-FettleJsonValue: (kind, position after the value); ValueError on anything that is not JSON."""
    if depth > 64:
        raise ValueError('nested too deep')
    i = _json_space(t, i)
    if i >= len(t):
        raise ValueError('value expected')
    c = t[i]
    if c in '{[':
        close = '}' if c == '{' else ']'
        kind = 'object' if c == '{' else 'array'
        i = _json_space(t, i + 1)
        if i < len(t) and t[i] == close:
            return kind, i + 1
        while True:
            if c == '{':
                i = _json_space(t, i)
                _, i = _json_string(t, i)
                i = _json_space(t, i)
                if i >= len(t) or t[i] != ':':
                    raise ValueError('colon expected')
                i += 1
            _, i = _json_value(t, i, depth + 1)
            i = _json_space(t, i)
            if i >= len(t):
                raise ValueError('unterminated')
            if t[i] == ',':
                i += 1
                continue
            if t[i] == close:
                return kind, i + 1
            raise ValueError('comma expected')
    if c == '"':
        _, i = _json_string(t, i)
        return 'string', i
    m = _JSON_NUMBER.match(t, i)
    if m and m.end() > i:
        return 'number', m.end()
    for w in ('true', 'false', 'null'):
        if t.startswith(w, i):
            return 'literal', i + len(w)
    raise ValueError('not a JSON value')


def json_empty_strings(text, keys):
    """Edit-FettleJsonText: {'text', 'count', 'refuse'}. The whole document must be JSON with an object at the top
    and no duplicate keys; each named key present must hold a string, and a non-empty one becomes ""."""
    def no(why):
        return {'text': text, 'count': 0, 'refuse': why}
    members = []
    try:
        i = _json_space(text, 0)
        if i >= len(text) or text[i] != '{':
            _, i = _json_value(text, i, 0)
            i = _json_space(text, i)
            return no('parse') if i != len(text) else no('not-object')
        i = _json_space(text, i + 1)
        if i < len(text) and text[i] == '}':
            i += 1
        else:
            while True:
                i = _json_space(text, i)
                name, i = _json_string(text, i)
                i = _json_space(text, i)
                if i >= len(text) or text[i] != ':':
                    raise ValueError('colon expected')
                i = _json_space(text, i + 1)
                start = i
                kind, i = _json_value(text, i, 1)
                members.append((name, start, i, kind))
                i = _json_space(text, i)
                if i >= len(text):
                    raise ValueError('unterminated')
                if text[i] == ',':
                    i += 1
                    continue
                if text[i] == '}':
                    i += 1
                    break
                raise ValueError('comma expected')
        i = _json_space(text, i)
        if i != len(text):
            return no('parse')
    except (ValueError, RecursionError):
        return no('parse')
    names = set()
    for name, _, _, _ in members:
        if name in names:
            return no('duplicate-key')
        names.add(name)
    cuts = []
    for name, start, end, kind in members:
        if name not in keys:
            continue
        if kind != 'string':
            return no('not-string')
        if end - start > 2:
            cuts.append((start, end))
    if not cuts:
        return {'text': text, 'count': 0, 'refuse': None}
    out = text
    for start, end in sorted(cuts, reverse=True):
        out = out[:start] + '""' + out[end:]
    return {'text': out, 'count': len(cuts), 'refuse': None}


_XML_Q = r'(?:[A-Za-z_][A-Za-z0-9._-]*:)?[A-Za-z_][A-Za-z0-9._-]*'
_XML_LIT = r'''(?:'[^']*'|"[^"]*")'''
_XML_PATH = rf'{_XML_Q}(?:/{_XML_Q})*'
_XML_COND = (rf'(?:@{_XML_Q}={_XML_LIT}|starts-with\(@{_XML_Q},{_XML_LIT}\)|{_XML_PATH}/@{_XML_Q}={_XML_LIT}'
             rf'|{_XML_PATH}={_XML_LIT})')
_XML_STEP = rf'{_XML_Q}(?:\[{_XML_COND}\]){{0,2}}'


def xml_select_problem(select, relative=False):
    """Test-FettleXmlSelect: None when a select path (relative: a keepIf path) stays inside the restricted grammar,
    otherwise 'bad-select'."""
    if not isinstance(select, str):
        return 'bad-select'
    pat = rf'(?:\.//)?{_XML_STEP}(?:/{_XML_STEP})*' if relative else rf'(?:/{_XML_STEP})+'
    return None if re.fullmatch(pat, select) else 'bad-select'


APP_FILE_TYPES = ('inisection', 'xmlnode', 'jsonkey', 'apphive')
