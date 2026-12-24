#!/usr/bin/env python3
"""Mutation tests: each mutant plants one bug, and a named check must report it. A check that lets its mutant
through is vacuous for that rule. Five kinds:

1. Catalog mutants (MUTANTS): each breaks one rule on a copy of the real catalog, and lint_catalog.py must fail
   with the expected message.
2. Logic mutants (LOGIC_MUTANTS): each swaps one fettle_ref.py function for a version with a plausible bug, and a
   named case of the shared corpus must fail. -SelfTest replays the same corpus against the engine, so a case
   that kills a mutant here would also catch that bug in the PowerShell.
3. Static mutants (STATIC_MUTANTS): each plants a bug in a copy of Fettle.ps1 (a help line Get-Help would reject,
   a call before its definition, broken or non-ASCII embedded data, an undefined function, and so on), and
   ps_static_check.py must report it.
4. Issue mutants (ISSUE_MUTANTS): each plants an error in the embedded known-issues table, and the lint must
   report it.
5. Engine-list mutants (PS_LINT_MUTANTS): each changes a list in the engine that the lint compares with the
   Python reference, and the lint must report it.

    python3 -I dev/mutation_lint.py [Fettle.ps1]

Stdlib only. Runs dev/lint_catalog.py or dev/ps_static_check.py as a subprocess per mutant, prints "killed" or
"SURVIVED" for each, and exits 1 when any mutant survives.
"""
import copy
import json
import base64
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
LINT = os.path.join(HERE, 'lint_catalog.py')
PS1 = None  # set in main()
sys.path.insert(0, HERE)
import fettle_ref as ref  # noqa: E402
import embed  # noqa: E402


def run_check(script, mutants, suffix, write):
    """Runs a check on every mutant, half as many at a time as the PC has processors, and yields (mutant, result) in
    order. write(mutant, path) writes the mutant's copy, which is deleted once it is checked."""
    with tempfile.TemporaryDirectory() as tmp:
        def one(pair):
            path = os.path.join(tmp, '%d%s' % (pair[0], suffix))
            write(pair[1], path)
            try:
                return subprocess.run([sys.executable, '-I', script, path], capture_output=True, text=True)
            finally:
                os.remove(path)
        with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
            yield from zip(mutants, pool.map(one, enumerate(mutants)))


def item(doc, iid):
    """The catalog item with this id (KeyError when there is none)."""
    for i in doc['items']:
        if i['id'] == iid:
            return i
    raise KeyError(iid)


def first_action(it, t):
    """The first action of the given type in an item (KeyError when there is none)."""
    for a in it['actions']:
        if a['type'] == t:
            return a
    raise KeyError(t)


def m_hklm_without_admin(d):
    item(d, 'ads.ceip')['admin'] = False


def m_hkcu_policy_without_admin(d):
    item(d, 'ads.startrecommended')['admin'] = False


def m_community_source(d):
    item(d, 'sys.temp.user')['sources'].append('https://github.com/bleachbit/bleachbit')


def m_forum_source(d):
    item(d, 'sys.temp.windows')['sources'].append('https://learn.microsoft.com/en-us/answers/questions/1/temp')


def m_os_min_above_max(d):
    item(d, 'ads.copilot.legacy')['os'] = {'min': 26100, 'max': 22631}


def m_os_max_below_supported(d):
    item(d, 'ads.newsinterests')['os']['max'] = 7600


def m_text_below_other_build(d):
    """1.14.2: a text for Windows below 26100 would change what Windows 11 23H2 shows."""
    item(d, 'bloat.ms.screensketch')['textBelow']['build'] = 26100


def m_text_below_same_text(d):
    it = item(d, 'bloat.ms.windowssoundrecorder')
    it['textBelow']['name'] = it['name']


def m_text_below_other_field(d):
    item(d, 'ads.cloudcontent')['textBelow']['sources'] = ['https://learn.microsoft.com/en-us/windows/']


def m_text_below_never_shown(d):
    """An item that starts at Windows 11 has no older Windows to show another text on."""
    item(d, 'feat.cap.wmic')['textBelow'] = {'build': 22000, 'name': 'WMIC'}


def m_wmic_offered_on_windows_10(d):
    """As before 1.14.2: Windows 10 has no WMIC Feature on Demand."""
    item(d, 'feat.cap.wmic')['os']['min'] = 10240


def m_live_tiles_on_windows_11(d):
    """1.14.4: an item for Windows 10 alone must not reach Windows 11, which has no live tiles."""
    item(d, 'ads.livetiles')['os']['max'] = None


def m_legacy_copilot_on_windows_10(d):
    """As before 1.14.4: offered on Windows 10, where the Copilot app replaced what the item turns off."""
    item(d, 'ads.copilot.legacy')['os']['min'] = 19044


def m_unknown_edition(d):
    item(d, 'ads.widgets')['editions'] = ['Home']


def m_env_path_write(d):
    first_action(item(d, 'ads.pwshtelemetry'), 'regvalue')['name'] = 'PATH'


def m_env_dword(d):
    a = first_action(item(d, 'ads.dotnettelemetry'), 'regvalue')
    a['kind'] = 'DWord'
    a['value'] = 1


def m_env_without_signout(d):
    item(d, 'ads.pwshtelemetry')['flags'].remove('signout')


def m_browser_policy_silent_on_dns(d):
    it = item(d, 'ads.edge.background')
    it['notes'] = 'Any Edge policy makes Edge report that it is managed.'


def m_browser_policy_without_flag(d):
    item(d, 'ads.brave.statsping')['flags'] = []


def m_default_reboot(d):
    it = item(d, 'sys.temp.user')
    it['flags'] = it['flags'] + ['reboot']


def m_duplicate_id(d):
    d['items'].append(copy.deepcopy(item(d, 'sys.temp.user')))


def m_system_value_not_allowlisted(d):
    it = item(d, 'wipe.pagefile')
    first_action(it, 'regvalue')['name'] = 'PagingFiles'


def m_bad_detect_type(d):
    item(d, 'ads.paintai')['detect'] = [{'type': 'npu'}]


def m_dword_string_value(d):
    first_action(item(d, 'ads.ceip'), 'regvalue')['value'] = '0'


def m_guardrail_windir_recursive(d):
    a = first_action(item(d, 'sys.temp.user'), 'files')
    a['path'] = '%WINDIR%'
    a['recurse'] = True


def m_appxreset_without_dataloss(d):
    for it in d['items']:
        if any(a['type'] == 'appxreset' for a in it['actions']):
            it['flags'] = [f for f in it['flags'] if f != 'dataloss']
            return
    raise KeyError('appxreset item')


def m_em_dash(d):
    item(d, 'ads.ceip')['description'] += ' ' + chr(0x2014) + ' extra'   # the house style bans this character


def m_relevance_expectation(d):
    item(d, 'ads.widgets')['editions'] = None   # Home would now see it: catalogRelevance must catch it


# Windows 7 and 8.1 gates
def m_missing_os_min(d):
    item(d, 'sys.temp.user')['os']['min'] = None


def m_componentcleanup_on_win7(d):
    item(d, 'wu.componentcleanup')['os']['min'] = 7601


def m_store_app_on_81(d):
    item(d, 'bloat.ms.bingnews')['os']['min'] = 9600


def m_defrag_o_on_win7(d):
    item(d, 'sto.optimize')['os']['min'] = 7601


def m_store_data_on_win7(d):
    item(d, 'sys.temp.appx')['os']['min'] = 7601


def m_unnamed_build(d):
    item(d, 'exp.activity')['os']['min'] = 17135


def m_inetcache_on_win7(d):
    item(d, 'sys.inetcache')['os']['min'] = 7601   # engine-safe, but catalogRelevance pins it to 8.1 and later


def m_writes_run_key(d):
    item(d, 'net.kerberos')['actions'].append({'type': 'regvalue', 'path': 'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run',
                                               'name': 'Updater', 'kind': 'String', 'value': 'C:\\Users\\Public\\u.exe'})


def m_command_args_widened(d):
    first_action(item(d, 'net.kerberos'), 'command')['args'] = 'purge & calc.exe'


def m_reserved_storage_on_1903(d):
    item(d, 'sto.reserved')['os']['min'] = 18362


def m_category_comma_without_space(d):
    old, new = 'Logs, dumps & diagnostics', 'Logs,dumps & diagnostics'
    d['categories'] = [new if c == old else c for c in d['categories']]
    for it in d['items']:
        if it['category'] == old:
            it['category'] = new


def m_command_dropped(d):
    it = item(d, 'rep.perfcounters')
    it['actions'] = [a for a in it['actions'] if a['type'] != 'command'] or [{'type': 'handler', 'name': 'DnsCache'}]


def m_app_history_closes_app(d):
    del item(d, 'app.7zip.history')['closePolicy']


def m_close_policy_unknown(d):
    item(d, 'app.putty.history')['closePolicy'] = 'close'


def m_app_history_default_on(d):
    item(d, 'app.gimp.history')['default'] = True


def m_app_history_takes_favorites(d):
    first_action(item(d, 'app.7zip.history'), 'regkey')['names'].append('FolderShortcuts')


def m_app_history_shared_group(d):
    item(d, 'app.mpchc.history')['group'] = 'App history'


def m_app_history_misses_list(d):
    acts = item(d, 'app.everything.history')['actions']
    acts[0]['patterns'] = [p for p in acts[0]['patterns'] if p != 'Run History.csv']


def m_app_file_closes_app(d):
    del item(d, 'app.vlc.history')['closePolicy']


def m_app_file_wildcard(d):
    item(d, 'app.notepadpp.history')['actions'][0]['path'] = '%APPDATA%\\Notepad++\\*.xml'


def m_app_file_outside_profile(d):
    item(d, 'app.audacity.history')['actions'][0]['path'] = '%PROGRAMDATA%\\audacity\\audacity.cfg'


def m_app_file_select_widened(d):
    item(d, 'app.notepadpp.history')['actions'][0]['edits'][0]['select'] = '//File'


def m_app_file_keepif_without_note(d):
    del item(d, 'app.libreoffice.history')['actions'][0]['edits'][0]['keepNote']


def m_app_file_takes_whole_section(d):
    item(d, 'app.vlc.history')['actions'][0]['edits'][1]['mode'] = 'removeSection'
    item(d, 'app.vlc.history')['actions'][0]['edits'][1]['keys'] = []


def m_app_file_json_misses_key(d):
    item(d, 'app.handbrake.history')['actions'][0]['keys'] = ['mruFileScanMru']


def m_app_hive_wrong_value(d):
    item(d, 'app.notepad.recent')['actions'][0]['names'] = ['RecentFilesEnabled']


def m_section_misses_category(d):
    d['sections'][1]['categories'].remove('Wipe')


def m_section_category_twice(d):
    d['sections'][1]['categories'].append('Browsers')


def m_section_unknown_category(d):
    cats = d['sections'][1]['categories']
    cats[cats.index('Startup apps')] = 'Startup app'


# Catalog mutants: (function that breaks one rule in a copy of the catalog, text the lint
# must print). Each function's name says what it breaks.
MUTANTS = [
    (m_writes_run_key, 'which the registry deny list refuses (run-key)'),
    (m_command_args_widened, 'the engine refuses klist.exe purge & calc.exe'),
    (m_command_dropped, "allows 'lodctr.exe|/r', which no catalog item runs"),
    (m_hklm_without_admin, 'HKLM write without admin=true'),
    (m_hkcu_policy_without_admin, 'HKCU policy keys are writable only by administrators'),
    (m_os_min_above_max, 'os.min > os.max'),
    (m_community_source, 'sys.temp.user: source is not an official page'),
    (m_forum_source, 'sys.temp.windows: source is not an official page'),
    (m_os_max_below_supported, 'below Windows 7 SP1'),
    (m_text_below_other_build, 'bloat.ms.screensketch: textBelow needs a build'),
    (m_text_below_same_text, "bloat.ms.windowssoundrecorder: a text in textBelow must be a text other than the item's own"),
    (m_text_below_other_field, 'ads.cloudcontent: textBelow takes name, description and notes'),
    (m_text_below_never_shown, 'feat.cap.wmic: textBelow is never shown'),
    (m_wmic_offered_on_windows_10, 'feat.cap.wmic'),
    (m_live_tiles_on_windows_11, 'catalogRelevance ads.livetiles'),
    (m_legacy_copilot_on_windows_10, 'catalogRelevance ads.copilot.legacy'),
    (m_unknown_edition, "unknown edition 'Home'"),
    (m_env_path_write, 'not in the environment allowlist'),
    (m_env_dword, 'HKCU\\Environment values must be String'),
    (m_env_without_signout, 'flag signout'),
    (m_browser_policy_silent_on_dns, 'automatic Secure DNS'),
    (m_browser_policy_without_flag, 'browser policy item without the policy flag'),
    (m_default_reboot, "default=true with flags ['reboot']"),
    (m_duplicate_id, 'duplicate id sys.temp.user'),
    (m_system_value_not_allowlisted, 'not in the system value allowlist'),
    (m_bad_detect_type, "bad detect type 'npu'"),
    (m_dword_string_value, 'DWord value must be int'),
    (m_guardrail_windir_recursive, 'guardrails would refuse'),
    (m_appxreset_without_dataloss, 'appxreset deletes app data'),
    (m_em_dash, 'contains an em dash'),
    (m_relevance_expectation, 'catalogRelevance ads.widgets'),
    (m_missing_os_min, 'sys.temp.user: no os.min'),
    (m_componentcleanup_on_win7, 'wu.componentcleanup: os.min 7601 is below what its actions need (9600'),
    (m_store_app_on_81, 'bloat.ms.bingnews: os.min 9600 is below what its actions need (10240'),
    (m_defrag_o_on_win7, 'sto.optimize: os.min 7601 is below what its actions need (9200'),
    (m_store_data_on_win7, 'sys.temp.appx: os.min 7601 is below what its actions need (9200'),
    (m_unnamed_build, 'build 17135 has no display name'),
    (m_inetcache_on_win7, 'catalogRelevance sys.inetcache'),
    (m_reserved_storage_on_1903, 'sto.reserved: os.min 18362 is below'),
    (m_category_comma_without_space, 'has a comma without a space after it'),
    (m_app_history_closes_app, 'app.7zip.history: app history items list their apps in closeApps with closePolicy skip'),
    (m_close_policy_unknown, 'app.putty.history: closePolicy must be skip'),
    (m_app_history_default_on, 'app.gimp.history: app history items are privacy items, off by default'),
    (m_app_history_takes_favorites, 'HKCU\\Software\\7-Zip\\FM|FolderShortcuts is gone, expected kept'),
    (m_app_history_misses_list, 'Run History.csv is kept, expected gone'),
    (m_app_history_shared_group, 'app.mpchc.history: app history items sit in Applications, in a group named after their app'),
    (m_app_file_closes_app, 'app.vlc.history: an in-place edit needs its app in closeApps with closePolicy skip'),
    (m_app_file_wildcard, 'app.notepadpp.history: xmlnode path must name one file'),
    (m_app_file_outside_profile, 'app.audacity.history: inisection edits one file under %APPDATA% or %LOCALAPPDATA%'),
    (m_app_file_select_widened, "app.notepadpp.history: xmlnode select '//File' is outside the select grammar"),
    (m_app_file_keepif_without_note, 'app.libreoffice.history: xmlnode keepIf needs a keepNote'),
    (m_app_file_takes_whole_section, 'appFileCases app.vlc.history: %APPDATA%\\vlc\\vlc-qt-interface.ini does not end as after'),
    (m_app_file_json_misses_key, 'appFileCases app.handbrake.history: %APPDATA%\\HandBrake\\settings.json does not end as after'),
    (m_app_hive_wrong_value, 'appFileCases app.notepad.recent: gone must be exactly the values the action names'),
    (m_section_misses_category, "category 'Wipe' is in no section"),
    (m_section_category_twice, "category 'Browsers' is in two sections"),
    (m_section_unknown_category, "section 'OS cleanup' lists unknown category 'Startup app'"),
]


# --- logic mutants -----------------------------------------------------------------------------------------
def corpus_failures():
    """Replays the relevance sections of the corpus against the current ref functions; returns failing ids."""
    c = embed.load('corpus', PS1)
    bad = []
    rctx = c['relevanceContexts']
    for k in c['applicabilityCases']:
        ok, code, why = ref.applicability(k['item'], rctx[k['ctx']])
        got = {'applicable': ok, 'code': code}
        if 'why' in k['expect']:
            got['why'] = why
        if got != k['expect']:
            bad.append(k['id'])
    for k in c['implicitPlanCases']:
        plan = ref.implicit_plan(k['item'])
        if ([a['type'] for a in plan] if plan else None) != k['expect']:
            bad.append(k['id'])
    for k in c['probeCombineCases']:
        if ref.resolve_probe_states(k['results']) != k['expect']:
            bad.append(k['id'])
    for k in c['hideCases']:
        if {'code': ref.hide_code(k['item']), 'text': ref.hide_text(k['item'])} != k['expect']:
            bad.append(k['id'])
    for k in c['summaryCases']:
        if ref.format_relevance_summary(ref.relevance_summary(k['items']), k['showAll']) != k['expect']:
            bad.append(k['id'])
    for k in c['regValueSameCases']:
        if ref.reg_value_same(k['existed'], k['prevKind'], k['prev'], k['kind'], k['value']) != k['expect']:
            bad.append(k['id'])
    for k in c['filesProbeCases']:
        with tempfile.TemporaryDirectory() as root:
            for d in k['tree']['dirs']:
                os.makedirs(os.path.join(root, *d.split('\\')), exist_ok=True)
            for f in k['tree']['files']:
                fp = os.path.join(root, *f.split('\\'))
                os.makedirs(os.path.dirname(fp), exist_ok=True)
                open(fp, 'w').close()
            if ref.files_probe_fs(root, k['action'])['state'] != k['expect']:
                bad.append(k['id'])
    issues = embed.load('issues', PS1)['issues']
    for k in c.get('fixHintCases', []):
        i = k['input']
        if ref.fix_hint(issues, i.get('text'), i.get('exitCode'), i.get('tool'), i.get('counters')) != k['expect']:
            bad.append(k['id'])
    for k in c.get('redactionCases', []):
        rules = ref.redaction_rules(c['redactionFacts'][k['facts']])
        if (ref.redact_json if k['json'] else ref.redact)(k['input'], rules) != k['expect']:
            bad.append(k['id'])
    cx = c['context']
    cctx = ref.Context(cx['windir'], cx['systemdrive'], cx['programfiles'], cx['programfilesx86'], cx['programdata'],
                       cx['usersroot'], cx['profiles'], cx['fixedDrives'], cx['oneDriveDirs'], cx['appDataDirs'])
    for key, prefix, fn in (
            ('cases', 'path', lambda k: ref.check_root(cctx, k['root'], k['recurse'], k['patterns'], k['origin'],
                                                       k.get('allowProtectedRoot', False), k.get('allowSystemPath', False))),
            ('registryCases', 'reg', lambda k: ref.check_regkey(k['path'])),
            ('finalPathCases', 'final', lambda k: ref.final_is_under(k['path'], k['root'], k['allowEqual'])),
            ('aclCases', 'acl', lambda k: ref.acl_writers(k['owner'], k['rules'], k['mask'])),
            ('journalCases', 'journal', lambda k: ref.journal_entry_problem(k['entry'], k['windir'], k['requireHash'], k.get('appFiles'))),
            ('textCodecCases', 'codec', lambda k: dict(zip(('text', 'encoding', 'refuse'), ref.text_decode(base64.b64decode(k['bytes']))))),
            ('iniEditCases', 'ini', lambda k: ref.ini_edit(k['text'], k['edits'], k['refuseKeys'])),
            ('jsonKeyCases', 'json', lambda k: ref.json_empty_strings(k['text'], k['keys'])),
            ('xmlSelectCases', 'xsel', lambda k: ref.xml_select_problem(k['select'], k['relative'])),
            ('regExportCases', 'regexport', lambda k: ref.reg_export_problem(k['text'], k['key'])),
            ('regDenyCases', 'deny', lambda k: ref.reg_value_denied(k['path'], k['name'], k['kind'], k['value'])),
            ('runFileCases', 'runfile', lambda k: ref.resolve_run_file(k['recorded'], k['folder'])),
            ('holderVerdictCases', 'holder', lambda k: ref.holder_verdict(k['holder'], k['facts'])),
            ('holderNameCases', 'name', lambda k: ref.holder_name(k['holder'])),
            ('holderListCases', 'list', lambda k: ref.holder_list(k['holders'], k['max'])),
            ('writableChainCases', 'chain', lambda k: ref.user_writable_path(k['path'], k['usersRoot'], k['acls'])),
            ('resultLineCases', 'line', lambda k: ref.result_line(k['result'])),
            ('cliListCases', 'cli', lambda k: ref.split_cli_list(k['values'], k['category'])),
            ('selectorCases', 'sel', lambda k: ref.unmatched_selectors(c['selectorItems'], k['category'], k['include'], k['exclude']))):
        for k in c.get(key, []):
            try:
                got = fn(k)
            except Exception:  # noqa: BLE001 - a mutant that crashes on a case is caught by that case
                got = '<exception>'
            if got != k['expect']:
                bad.append(f'{prefix}:{k.get("id") or k["path"]}')
    return bad


def lm_process_counts_as_work():
    orig = ref.implicit_plan

    def mutant(item):
        acts = [dict(a, type='task') if a['type'] == 'process' else a for a in item.get('actions') or []]
        return orig(dict(item, actions=acts))
    return 'implicit_plan', mutant


def lm_ignore_default_user():
    orig = ref.implicit_plan

    def mutant(item):
        acts = [dict(a, defaultUser=False) for a in item.get('actions') or []]
        return orig(dict(item, actions=acts))
    return 'implicit_plan', mutant


def lm_unknown_does_not_block_absent():
    def mutant(results):
        rs = [r for r in results if r and r['state'] != 'unknown']
        return ref.resolve_probe_states.__wrapped__(rs) if hasattr(ref.resolve_probe_states, '__wrapped__') else _orig_resolve(rs)
    return 'resolve_probe_states', mutant


def lm_set_beats_clean():
    def mutant(results):
        r = _orig_resolve(results)
        reasons = {x.get('reason') for x in results if x and x['state'] == 'absent'}
        if r['state'] == 'absent' and 'already-set' in reasons:
            return {'state': 'absent', 'reason': 'already-set'}
        return r
    return 'resolve_probe_states', mutant


def lm_edition_exact_match():
    orig = ref.applicability

    def mutant(item, ctx):
        if item.get('editions') and ctx['edition'] not in item['editions']:
            return (False, 'edition', 'x')
        return orig(item, ctx)
    return 'applicability', mutant


def lm_os_max_inclusive_off_by_one():
    orig = ref.applicability

    def mutant(item, ctx):
        mx = (item.get('os') or {}).get('max')
        if mx is not None and ctx['build'] >= int(mx):
            return (False, 'os', 'x')
        return orig(item, ctx)
    return 'applicability', mutant


def lm_edition_before_os():
    orig = ref.applicability

    def mutant(item, ctx):
        if item.get('editions') and not any(ctx['edition'].lower().startswith(e.lower()) for e in item['editions']):
            return (False, 'edition', 'x')
        return orig(item, ctx)
    return 'applicability', mutant


def lm_regvalue_case_insensitive():
    orig = ref.reg_value_same

    def mutant(existed, pk, prev, kind, value):
        if kind == 'String' and existed and pk == kind:
            return str(prev).lower() == str(value).lower()
        return orig(existed, pk, prev, kind, value)
    return 'reg_value_same', mutant


def lm_regvalue_ignores_kind():
    orig = ref.reg_value_same

    def mutant(existed, pk, prev, kind, value):
        return orig(existed, kind, prev, kind, value)
    return 'reg_value_same', mutant


def lm_question_mark_zero_or_one():
    orig = ref._wild

    def mutant(pattern):
        rx = ''.join('.*' if ch == '*' else '.?' if ch == '?' else re.escape(ch) for ch in pattern)
        return re.compile('^' + rx + '$', re.IGNORECASE | re.DOTALL)
    return '_wild', mutant


def lm_non_recursive_counts_dirs():
    orig = ref.files_probe_fs

    def mutant(root, action):
        for d in ref.resolve_dirs_fs(root, action['path']):
            if os.listdir(d):
                return {'state': 'present', 'reason': None}
        return orig(root, action)
    return 'files_probe_fs', mutant


def lm_codec_latin1_fallback():
    orig = ref.text_decode

    def mutant(data):
        r = orig(data)
        if r[2] == 'encoding' and not data.startswith((b'\xff\xfe', b'\xfe\xff')):
            return data.decode('latin-1'), 'utf8', None
        return r
    return 'text_decode', mutant


def lm_codec_keeps_nul():
    orig = ref.text_decode

    def mutant(data):
        r = orig(data)
        if r[2] == 'binary':
            return data.decode('utf-8'), 'utf8', None
        return r
    return 'text_decode', mutant


def lm_ini_ignores_refuse_keys():
    orig = ref.ini_edit

    def mutant(text, edits, refuse_keys=None):
        return orig(text, edits, [])
    return 'ini_edit', mutant


def lm_ini_duplicate_sections_ok():
    orig = ref.ini_edit

    def mutant(text, edits, refuse_keys=None):
        r = orig(text, edits, refuse_keys)
        return {'text': text, 'count': 0, 'refuse': None} if r['refuse'] == 'duplicate-section' else r
    return 'ini_edit', mutant


def lm_json_non_string_ok():
    orig = ref.json_empty_strings

    def mutant(text, keys):
        r = orig(text, keys)
        return {'text': text, 'count': 0, 'refuse': None} if r['refuse'] == 'not-string' else r
    return 'json_empty_strings', mutant


def lm_json_trailing_comma_ok():
    orig = ref.json_empty_strings

    def mutant(text, keys):
        return orig(re.sub(r',(\s*[}\]])', r'\1', text), keys)
    return 'json_empty_strings', mutant


def lm_xml_select_descendant_ok():
    orig = ref.xml_select_problem

    def mutant(select, relative=False):
        return orig('/' + select[2:] if select.startswith('//') else select, relative)
    return 'xml_select_problem', mutant


def lm_journal_appfile_any_item():
    orig = ref.journal_entry_problem

    def mutant(e, windir, require_hash=False, app_files=None):
        if app_files:
            every = [p for v in app_files.values() for p in v]
            app_files = {k: every for k in app_files}
        return orig(e, windir, require_hash, app_files)
    return 'journal_entry_problem', mutant


def lm_journal_appfile_item_unchecked():
    orig = ref.journal_entry_problem

    def mutant(e, windir, require_hash=False, app_files=None):
        r = orig(e, windir, require_hash, app_files)
        if r == 'bad-item' and isinstance(e.get('item'), str):
            return orig(dict(e, item=e['item'].strip().lstrip('./')), windir, require_hash, app_files)
        return r
    return 'journal_entry_problem', mutant


def lm_literal_case_sensitive():
    def mutant(base, name, want_dir=None):
        p = os.path.join(base, name)
        # The names as listed: os.path.exists ignores case on Windows, where this mutant would then be no mutant.
        if os.path.isdir(base) and name in os.listdir(base) and (want_dir is None or os.path.isdir(p) == want_dir):
            return p
        return None
    return '_ci_child', mutant


def lm_unknown_hidden():
    orig = ref.hide_code

    def mutant(item):
        if item.get('detected') == 'unknown':
            return 'not-installed'
        return orig(item)
    return 'hide_code', mutant


def lm_remove_self_ignored():
    orig = ref.files_probe_fs

    def mutant(root, action):
        return orig(root, dict(action, removeSelf=False))
    return 'files_probe_fs', mutant


def lm_os_version_81_as_8():
    orig = ref.os_version

    def mutant(build):
        return (6, 2) if int(build) == 9600 else orig(build)
    return 'os_version', mutant


def lm_winapp2_always_10():
    def mutant(build):
        return (10, 0)
    return 'os_version', mutant


def lm_appx_win7_reported_as_host():
    orig = ref.applicability

    def mutant(item, ctx):
        ok, code, why = orig(item, ctx)
        if code == 'os' and why == 'Store apps need Windows 8 or later':
            return (False, 'host', 'the Appx module does not load in this PowerShell host')
        return (ok, code, why)
    return 'applicability', mutant


def _with_const(name, value, fn_name):
    """A mutant that runs the reference function with one module constant changed."""
    orig = getattr(ref, fn_name)

    def mutant(*a, **kw):
        saved = getattr(ref, name)
        setattr(ref, name, value)
        try:
            return orig(*a, **kw)
        finally:
            setattr(ref, name, saved)
    return fn_name, mutant


def lm_redact_shortest_first():
    orig = ref.redaction_rules

    def mutant(facts):
        rules = orig(facts)
        head, lits, tail = rules[:1], [r for r in rules[1:] if r[1] not in ('<ID>', '<USER>')], [r for r in rules[1:] if r[1] in ('<ID>', '<USER>')]
        lits.sort(key=lambda r: len(r[0].pattern))
        return head + lits + tail
    return 'redaction_rules', mutant


def lm_redact_json_as_text():
    return 'redact_json', lambda text, rules: ref.redact(text, rules)


def lm_redact_case_sensitive():
    orig = ref.redaction_rules

    def mutant(facts):
        return [(re.compile(rx.pattern), tok) for rx, tok in orig(facts)]
    return 'redaction_rules', mutant


def lm_sid_drops_rid():
    return _with_const('SID_PATTERNS', [r'(?<=S-1-5-21-)\d+-\d+-\d+(-\d+)?', r'(?<=S-1-12-1-)\d+-\d+-\d+-\d+'], 'redaction_rules')


def lm_email_after_literals():
    orig = ref.redaction_rules

    def mutant(facts):
        rules = orig(facts)
        return rules[1:] + rules[:1]
    return 'redaction_rules', mutant


def lm_users_rule_keeps_nothing():
    return _with_const('USERS_KEEP', '', 'redaction_rules')


def lm_word_no_boundary():
    orig = ref.redaction_rules

    def mutant(facts):
        saved = (ref.WORD_START, ref.WORD_END)
        ref.WORD_START, ref.WORD_END = '', ''
        try:
            return orig(facts)
        finally:
            ref.WORD_START, ref.WORD_END = saved
    return 'redaction_rules', mutant


def _with_account_edges(start, end):
    """A mutant that runs redaction_rules() with other ends for an account name."""
    orig = ref.redaction_rules

    def mutant(facts):
        saved = (ref.ACCOUNT_START, ref.ACCOUNT_END)
        ref.ACCOUNT_START, ref.ACCOUNT_END = start, end
        try:
            return orig(facts)
        finally:
            ref.ACCOUNT_START, ref.ACCOUNT_END = saved
    return 'redaction_rules', mutant


def lm_underscore_joins_words():
    return _with_account_edges(r'(?<!\w)', r'(?!\w)')


def lm_hyphen_joins_account():
    """The rule as before 1.14.1: pytest-of-<account> keeps the name."""
    return _with_account_edges(ref.WORD_START, ref.WORD_END)


def lm_email_needs_at_sign():
    """The pattern as before 1.14.1: an address with %40 for the @ stays."""
    return _with_const('EMAIL_PATTERN', ref.EMAIL_PATTERN.replace('(?:@|%40)', '@'), 'redaction_rules')


def lm_path_no_boundary():
    return _with_const('PATH_END', '', 'redaction_rules')


def lm_no_min_length():
    orig = ref.redaction_rules

    def mutant(facts):
        rules = orig(facts)
        extra = []
        for c in facts.get('computers') or []:
            if c and len(c.strip()) == 1:
                extra.append((re.compile(r'(?<![\w-])' + re.escape(c.strip()) + r'(?![\w-])', re.I), '<COMPUTER>'))
        return rules[:1] + extra + rules[1:]
    return 'redaction_rules', mutant


def lm_json_reencodes_everything():
    def mutant(text, rules):
        if not text:
            return text
        return ref._JSON_STRING.sub(lambda m: '"' + ref.json_escape(ref.redact(ref.json_unescape(m.group(0)[1:-1]), rules)) + '"', text)
    return 'redact_json', mutant


def lm_no_doubled_needles():
    orig = ref.redaction_rules

    def mutant(facts):
        return [r for r in orig(facts) if '\\\\' not in r[0].pattern]
    return 'redaction_rules', mutant


class _Everything:
    """A set that contains everything: swapped in for a list so that every name counts as listed."""
    def __contains__(self, _):
        """Always True."""
        return True


def lm_bare_account_names_skipped():
    return _with_const('GENERIC_ACCOUNTS', _Everything(), 'redaction_rules')


def lm_generic_account_names_redacted():
    return _with_const('GENERIC_ACCOUNTS', frozenset(), 'redaction_rules')


def lm_fix_ignores_tool_scope():
    def mutant(spec, codes, text, tool):
        raw = spec.rpartition(':')[2] if ':' in spec else spec
        v = ref.code_value(raw)
        return v is not None and v in codes
    return '_code_matches', mutant


def lm_fix_ignores_counters():
    orig = ref.fix_hint
    return 'fix_hint', lambda issues, text, exit_code=None, tool=None, counters=None: orig(issues, text, exit_code, tool, None)


def lm_fix_hex_without_boundary():
    return _with_const('_HEX_RE', re.compile(r'(?i)0x([0-9a-f]{1,8})'), 'codes_in_text')


def lm_fix_any_long_number_is_code():
    orig = ref.codes_in_text

    def mutant(text):
        out = orig(text)
        for m in re.finditer(r'\b(\d{9,10})\b', text):
            v = ref.code_value(m.group(1))
            if v is not None:
                out.add(v)
        return out
    return 'codes_in_text', mutant


def lm_fix_last_match_wins():
    orig = ref.fix_hint
    return 'fix_hint', lambda issues, text, exit_code=None, tool=None, counters=None: orig(list(reversed(issues)), text, exit_code, tool, counters)


def lm_fix_signed_codes_not_normalized():
    orig = ref.code_value

    def mutant(s):
        if s is not None and str(s).strip().startswith('-'):
            return None
        return orig(s)
    return 'code_value', mutant


# --- 1.4 logic mutants: final paths, permissions, journal entries, .reg backups, the deny list, backup paths
def lm_final_prefix_without_separator():
    def mutant(path, root, allow_equal):
        p, r = ref.final_normalize(path), ref.final_normalize(root)
        if p is None or r is None:
            return False
        return allow_equal if p.lower() == r.lower() else p.lower().startswith(r.lower())
    return 'final_is_under', mutant


def lm_final_root_always_inside():
    orig = ref.final_is_under
    return 'final_is_under', lambda path, root, allow_equal: orig(path, root, True)


def lm_final_case_sensitive():
    def mutant(path, root, allow_equal):
        p, r = ref.final_normalize(path), ref.final_normalize(root)
        if p is None or r is None:
            return False
        if p == r:
            return allow_equal
        return p.startswith(r if r.endswith('\\') else r + '\\')
    return 'final_is_under', mutant


def lm_final_keeps_streams():
    def mutant(path):
        if path is None:
            return None
        p = path[4:] if path.startswith('\\\\?\\') else path
        if p.startswith('UNC\\'):
            return '\\\\' + p[4:].rstrip('\\')
        if len(p) < 3 or p[1] != ':' or p[2] != '\\':
            return None
        t = p.rstrip('\\')
        return t + '\\' if len(t) == 2 else t
    return 'final_normalize', mutant


def lm_acl_inherit_only_counts():
    orig = ref.acl_writers
    return 'acl_writers', lambda owner, rules, mask: orig(owner, [dict(r, inheritOnly=False) for r in rules or []], mask)


def lm_acl_deny_counts():
    orig = ref.acl_writers
    return 'acl_writers', lambda owner, rules, mask: orig(owner, [dict(r, allow=True) for r in rules or []], mask)


def lm_acl_owner_rights_ignored():
    orig = ref.acl_writers
    return 'acl_writers', lambda owner, rules, mask: orig(owner, [r for r in rules or [] if r.get('sid') != ref.SID_OWNER_RIGHTS], mask)


def lm_acl_owner_trusted():
    orig = ref.acl_writers
    return 'acl_writers', lambda owner, rules, mask: orig(ref.SID_ADMINS, rules, mask)


def lm_acl_creator_owner_counts():
    return _with_const('PLACEHOLDER_SIDS', (), 'acl_writers')


def lm_acl_generic_rights_dropped():
    orig = ref.acl_writers
    return 'acl_writers', lambda owner, rules, mask: orig(owner, rules, mask & 0x0FFFFFFF)


def lm_journal_hash_never_required():
    orig = ref.journal_entry_problem
    return 'journal_entry_problem', lambda e, windir, require_hash=False: orig(e, windir, False)


def lm_journal_any_hash_string():
    return _with_const('_HEX64', re.compile(r'^.*$'), 'journal_entry_problem')


def lm_journal_type_case_insensitive():
    orig = ref.journal_entry_problem

    def mutant(e, windir, require_hash=False):
        if isinstance(e, dict) and isinstance(e.get('type'), str):
            e = dict(e, type=e['type'].lower())
        return orig(e, windir, require_hash)
    return 'journal_entry_problem', mutant


def lm_journal_dotdot_in_manifest():
    return 'rel_path_ok', lambda rel: isinstance(rel, str) and bool(rel) and rel[0] not in '\\/' and ':' not in rel


def lm_journal_windir_defaulted():
    orig = ref.journal_entry_problem
    return 'journal_entry_problem', lambda e, windir, require_hash=False: orig(e, windir or 'C:\\Windows', require_hash)


def lm_journal_system_values_open():
    orig = ref.journal_entry_problem

    def mutant(e, windir, require_hash=False):
        saved = ref.REG_DENY
        ref.REG_DENY = ()
        try:
            return orig(e, windir, require_hash)
        finally:
            ref.REG_DENY = saved
    return 'journal_entry_problem', mutant


def lm_journal_any_file():
    orig = ref.journal_entry_problem

    def mutant(e, windir, require_hash=False):
        if isinstance(e, dict) and e.get('type') == 'file' and isinstance(e.get('original'), str) and not e['original'].startswith('\\\\'):
            e = dict(e, original=e['original'] + '.lnk')
        return orig(e, windir, require_hash)
    return 'journal_entry_problem', mutant


def lm_journal_loose_service_name():
    return _with_const('_SERVICE_NAME', re.compile(r'^[^\\/]{1,80}$'), 'journal_entry_problem')


def lm_journal_bool_is_int():
    return '_int_value', lambda v: isinstance(v, int)


def lm_regexport_delete_headers_skipped():
    orig = ref.reg_export_problem

    def mutant(text, key):
        kept = '\n'.join(l for l in re.split(r'\r?\n', text or '') if not l.strip().startswith('[-'))
        return orig(kept, key)
    return 'reg_export_problem', mutant


def lm_regexport_prefix_match():
    return '_reg_under', lambda p, z: bool(p) and bool(z) and p.lower().startswith(z.lower())


def lm_regexport_header_any_case():
    orig = ref.reg_export_problem

    def mutant(text, key):
        lines = re.split(r'(\r?\n)', text or '')
        if lines and lines[0].strip().lstrip('\ufeff').lower() in ('windows registry editor version 5.00', 'regedit4'):
            lines[0] = 'Windows Registry Editor Version 5.00'
        return orig(''.join(lines), key)
    return 'reg_export_problem', mutant


def lm_regexport_empty_ok():
    orig = ref.reg_export_problem
    return 'reg_export_problem', lambda text, key: (lambda r: None if r == 'no-keys' else r)(orig(text, key))


def lm_deny_keeps_wow64():
    orig = ref.reg_rule_key

    def mutant(full):
        p = ref.reg_norm(full)
        if p and '\\wow6432node\\' in p.lower():
            return p.partition('\\')[2]
        return orig(full)
    return 'reg_rule_key', mutant


def lm_deny_hku_keeps_sid():
    orig = ref.reg_rule_key

    def mutant(full):
        p = ref.reg_norm(full)
        if p and p.upper().startswith('HKU\\'):
            return p.partition('\\')[2]
        return orig(full)
    return 'reg_rule_key', mutant


def lm_deny_hkcr_unmapped():
    orig = ref.reg_rule_key

    def mutant(full):
        p = ref.reg_norm(full)
        if p and p.upper().startswith('HKCR\\'):
            return p.partition('\\')[2]
        return orig(full)
    return 'reg_rule_key', mutant


def lm_deny_write_blocks_deletes():
    table = [(i, k, s, n, 'all' if m == 'write' else m) for i, k, s, n, m in ref.REG_VALUE_DENY]
    return _with_const('REG_VALUE_DENY', table, 'reg_value_denied')


def lm_deny_weaken_allows_delete():
    """No row counts a delete as turning the protection off."""
    orig = ref.reg_value_denied

    def mutant(full, name, kind, value):
        got = orig(full, name, kind, value)
        return None if (kind or '').lower() == 'delete' and got in ('powershell-logging', 'cmdline-audit', 'asr-off') else got
    return 'reg_value_denied', mutant


def lm_deny_zero_only_int():
    orig = ref.reg_value_denied

    def mutant(full, name, kind, value):
        if isinstance(value, (str, list)):
            value = 'x'
        return orig(full, name, kind, value)
    return 'reg_value_denied', mutant


def lm_deny_weaken_zero_only():
    """The weaken rows as before 1.13.0: only a delete or a zero counted."""
    orig = ref.reg_value_denied

    def mutant(full, name, kind, value):
        got = orig(full, name, kind, value)
        k = (kind or '').lower()
        if got == 'powershell-logging' and k in ('dword', 'qword') and ref.reg_number(kind, value) not in (None, 0):
            return None
        return got
    return 'reg_value_denied', mutant


def _without_rule(rid):
    """reg_value_denied() without the rows of one rule."""
    return _with_const('REG_VALUE_DENY', [r for r in ref.REG_VALUE_DENY if r[0] != rid], 'reg_value_denied')


def lm_guard_only_listed_drives():
    """check_root() as before 1.14.0: only the fixed drives the guard lists are protected."""
    orig = ref.check_root

    def mutant(ctx, root, *args, **kw):
        got = orig(ctx, root, *args, **kw)
        r = ref.norm(root)
        listed = [ref.norm(d).lower() for d in ctx.fixed_drives]
        return None if got and r and len(r) == 3 and r.lower() not in listed else got
    return 'check_root', mutant


def lm_multisession_not_enterprise():
    orig = ref.applicability

    def mutant(item, ctx):
        if ctx['edition'] == 'ServerRdsh' and item.get('editions'):
            return (False, 'edition', 'not for Enterprise multi-session')
        return orig(item, ctx)
    return 'applicability', mutant


def lm_deny_no_certificates():
    return _without_rule('certificates')


def lm_deny_no_journal():
    return _without_rule('fettle-journal')


def lm_system_path_switch_enough():
    """allowSystemPath opens the whole of System32."""
    return 'SYSTEM_PATH_ALLOW', (('\\System32', '*'),)


def lm_hku_sid_counts_as_a_level():
    orig = ref.check_regkey

    def mutant(path, *a, **kw):
        got = orig(path, *a, **kw)
        return None if got == 'registry-too-shallow' and path.upper().startswith('HKU\\') else got
    return 'check_regkey', mutant


def lm_sid_word_boundary():
    return _with_const('SID_PATTERNS', [r'(?<=\bS-1-5-21-)\d+-\d+-\d+', r'(?<=\bS-1-12-1-)\d+-\d+-\d+-\d+'], 'redaction_rules')


def lm_email_ascii_only():
    return _with_const('EMAIL_PATTERN', r'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}', 'redaction_rules')


def lm_deny_names_case_sensitive():
    return 'reg_value_denied', _case_sensitive


def _case_sensitive(full, name, kind, value):
    """reg_value_denied() with case-sensitive name matching: the body of a logic mutant."""
    k = ref.reg_rule_key(full)
    if k is None:
        return None
    delete = (kind or '').lower() == 'delete'
    zero = (not delete) and ref.ps_string(value).strip() == '0'
    for rid, key, subtree, names, mode in ref.REG_VALUE_DENY:
        if not (k.lower() == key.lower() or (subtree and k.lower().startswith(key.lower() + '\\'))):
            continue
        if names is not None and not any(ref.fnmatchcase(name or '', n) for n in names):
            continue
        if (mode == 'all' or (mode == 'write' and not delete) or (mode == 'nonzero' and not delete and not zero)
                or (mode == 'off' and (delete or zero)) or (mode == 'weaken' and (delete or zero))):
            return rid
    return None


def lm_deny_no_subtrees():
    table = [(i, k, False, n, m) for i, k, s, n, m in ref.REG_VALUE_DENY]
    return _with_const('REG_VALUE_DENY', table, 'reg_value_denied')


def lm_runfile_any_folder():
    return 'resolve_run_file', lambda recorded, run_folder: ref.norm(recorded)


def lm_runfile_folder_itself():
    orig = ref.resolve_run_file

    def mutant(recorded, run_folder):
        n, rf = ref.norm(recorded), ref.norm(run_folder)
        if n and rf and n.lower() == rf.lower():
            return n
        return orig(recorded, run_folder)
    return 'resolve_run_file', mutant


def lm_runfile_marker_without_separator():
    def mutant(recorded, run_folder):
        n, rf = ref.norm(recorded), ref.norm(run_folder)
        if not n or not rf:
            return None
        if ref.is_strict_ancestor(rf, n):
            return n
        marker = '\\' + rf.rstrip('\\').rsplit('\\', 1)[-1]
        i = n.lower().find(marker.lower())
        if i < 0:
            return None
        out = ref.norm(rf + '\\' + n[i + len(marker):])
        return out if out and ref.is_strict_ancestor(rf, out) else None
    return 'resolve_run_file', mutant


# --- 1.5: files in use ---------------------------------------------------------------------------------------
def _verdict_with(types=(1, 2), session=True, lineage=True, verified=True, never=True, never_ci=True, never_exact=True,
                  never_before_session=False, verified_before_lineage=False):
    """Builds a holder_verdict() mutant; each argument turns one of its rules off or moves it."""
    def mutant(holder, facts):
        t = int(holder.get('appType') or 0)
        fixed = {3: 'service', 4: 'explorer', 1000: 'critical', 5: 'console'}
        if t in fixed and t not in types:
            return fixed[t]
        if t not in types:
            return 'unknown-type'
        exe = ref.leaf_name(holder.get('imagePath'))
        names = [str(n) for n in facts.get('neverClose') or []]

        def in_never():
            if not exe:
                return False
            if not never_exact:
                return any(n.lower() in exe.lower() for n in names)
            if never_ci:
                return exe.lower() in [n.lower() for n in names]
            return exe in names
        if never and never_before_session and in_never():
            return 'windows-session'
        if session and int(holder.get('sessionId') or 0) != int(facts.get('sessionId') or 0):
            return 'other-session'
        if verified and verified_before_lineage and (not holder.get('verified') or not exe):
            return 'unverified'
        if lineage and int(holder.get('processId') or 0) in [int(x) for x in facts.get('lineage') or []]:
            return 'fettle'
        if verified and (not holder.get('verified') or not exe):
            return 'unverified'
        if never and in_never():
            return 'windows-session'
        return None
    return 'holder_verdict', mutant


def lm_holder_console_closable():
    return _verdict_with(types=(1, 2, 5))


def lm_holder_unknown_closable():
    return _verdict_with(types=(0, 1, 2))


def lm_holder_service_closable():
    return _verdict_with(types=(1, 2, 3))


def lm_holder_any_session():
    return _verdict_with(session=False)


def lm_holder_lineage_ignored():
    return _verdict_with(lineage=False)


def lm_holder_unverified_closable():
    return _verdict_with(verified=False)


def lm_holder_never_close_case_sensitive():
    return _verdict_with(never_ci=False)


def lm_holder_never_close_substring():
    return _verdict_with(never_exact=False)


def lm_holder_never_close_first():
    return _verdict_with(never_before_session=True)


def lm_holder_verified_before_lineage():
    return _verdict_with(verified_before_lineage=True)


def lm_name_keeps_control_chars():
    def mutant(h):
        name = (h.get('appName') or '').strip() or ref.leaf_name(h.get('imagePath')) or 'a program'
        if int(h.get('appType') or 0) == 3 and h.get('serviceName'):
            return f'{name} (service {h["serviceName"]})'
        return f'{name} (PID {int(h.get("processId") or 0)})'
    return 'holder_name', mutant


def lm_name_not_capped():
    orig = ref.clean_text
    return 'holder_name', lambda h: _with_clean(lambda t, m=60: orig(t, 10 ** 6), h)


def lm_name_cut_keeps_space():
    def clean(text, max_len=60):
        if not text:
            return ''
        t = ref._WS_RE.sub(' ', ref._CTRL_RE.sub(' ', text)).strip()
        return t[:max_len - 3] + '...' if len(t) > max_len else t
    return 'holder_name', lambda h: _with_clean(clean, h)


def _with_clean(clean, h):
    """holder_name() run with clean_text swapped for another function."""
    saved = ref.clean_text
    ref.clean_text = clean
    try:
        return _ORIG_HOLDER_NAME(h)
    finally:
        ref.clean_text = saved


def lm_name_service_label_for_all():
    def mutant(h):
        name = ref.clean_text(h.get('appName') or '') or ref.clean_text(ref.leaf_name(h.get('imagePath')) or '') or 'a program'
        svc = ref.clean_text(h.get('serviceName') or '', 40)
        if svc:
            return f'{name} (service {svc})'
        return f'{name} (PID {int(h.get("processId") or 0)})'
    return 'holder_name', mutant


def lm_list_one_too_many():
    def mutant(holders, max_n=3):
        names = [ref.holder_name(h) for h in holders or [] if h]
        if len(names) <= max_n + 1:
            return ', '.join(names)
        return f'{", ".join(names[:max_n])} and {len(names) - max_n} more'
    return 'holder_list', mutant


def lm_list_max_not_clamped():
    def mutant(holders, max_n=3):
        names = [ref.holder_name(h) for h in holders or [] if h]
        if len(names) <= max_n:
            return ', '.join(names)
        return f'{", ".join(names[:max_n])} and {len(names) - max_n} more'
    return 'holder_list', mutant


def _chain_with(parent_mask=None, ancestor_mask=None, root_mask=None, users=True, unreadable_ok=False, case_ci=True, normalize=True):
    """Builds a user_writable_path() mutant with one rule changed (a mask, the users-folder rule,
    unreadable paths, case or normalization)."""
    def mutant(path, users_root, acls):
        n = ref.norm(path) if normalize else (path if path and path[1:3] == ':\\' else None)
        if not n:
            return True
        if users and users_root and ref._ps_under(n, users_root):
            return True
        look = {(str(a['path']).lower() if case_ci else str(a['path'])): a for a in acls or []}
        cur, depth = n, 0
        while cur:
            parent = ref.parent_path(cur)
            if depth <= 1:
                mask = parent_mask if parent_mask is not None else ref.WRITE_MASK
            elif parent:
                mask = ancestor_mask if ancestor_mask is not None else ref.ANCESTOR_MASK
            else:
                mask = root_mask if root_mask is not None else ref.ROOT_MASK
            a = look.get(cur.lower() if case_ci else cur)
            if a is None:
                if unreadable_ok:
                    cur, depth = parent, depth + 1
                    continue
                return True
            if ref.acl_writers(a.get('owner'), a.get('rules'), mask):
                return True
            cur, depth = parent, depth + 1
        return False
    return 'user_writable_path', mutant


def lm_chain_parent_ancestor_mask():
    return _chain_with(parent_mask=ref.ANCESTOR_MASK)


def lm_chain_ancestor_write_mask():
    return _chain_with(ancestor_mask=ref.WRITE_MASK)


def lm_chain_root_write_mask():
    return _chain_with(root_mask=ref.WRITE_MASK)


def lm_chain_users_root_ignored():
    return _chain_with(users=False)


def lm_chain_unreadable_is_safe():
    return _chain_with(unreadable_ok=True)


def lm_chain_lookup_case_sensitive():
    return _chain_with(case_ci=False)


def lm_chain_not_normalized():
    return _chain_with(normalize=False)


def lm_line_drops_queued():
    orig = ref.result_line
    return 'result_line', lambda r: orig({k: v for k, v in r.items() if k != 'queued'})


def lm_line_lists_every_holder():
    orig = ref.result_line

    def mutant(r):
        if r.get('locked') and len([x for x in r.get('lockedBy') or [] if x]) > 2:
            by = [x for x in r['lockedBy'] if x]
            r = dict(r, lockedBy=[', '.join(by)])
        return orig(r)
    return 'result_line', mutant


def lm_line_keeps_empty_names():
    orig = ref.result_line

    def mutant(r):
        if r.get('locked') and r.get('lockedBy'):
            parts_by = r['lockedBy']
            if len(parts_by) <= 2:
                return orig(dict(r, lockedBy=[', '.join(parts_by)])) if '' in parts_by else orig(r)
        return orig(r)
    return 'result_line', mutant


_ORIG_HOLDER_NAME = ref.holder_name
_orig_resolve = ref.resolve_probe_states
# --- 1.5.1: command-line selectors -----------------------------------------------------------------------
def lm_category_splits_every_comma():
    orig = ref.split_cli_list

    def mutant(values, category=False):
        return orig(values, False)
    return 'split_cli_list', mutant


def lm_split_keeps_empty_parts():
    def mutant(values, category=False):
        rx = re.compile(r',(?!\s)') if category else re.compile(',')
        return [p.strip() for v in (values or []) if v is not None for p in rx.split(str(v))]
    return 'split_cli_list', mutant


def lm_exclude_only_warns():
    orig = ref.unmatched_selectors

    def mutant(items, category, include, exclude):
        return [x[:-len('blocking')] + 'warning' if x.endswith(' blocking') else x for x in orig(items, category, include, exclude)]
    return 'unmatched_selectors', mutant


def lm_dynamic_empty_prefix():
    orig = ref.dynamic_pattern

    def mutant(pattern):
        return True if re.split(r'[*?\[]', pattern, maxsplit=1)[0] == '' else orig(pattern)
    return 'dynamic_pattern', mutant


def lm_dynamic_prefix_without_wildcard():
    def mutant(pattern):
        lit = re.split(r'[*?\[]', pattern, maxsplit=1)[0].lower()
        return bool(lit) and any(lit.startswith(d) or d.startswith(lit) for d in ref.DYNAMIC_ID_PREFIXES)
    return 'dynamic_pattern', mutant


def _unmatched_variant(dynamic_rule):
    """unmatched_selectors with another rule for start-up patterns: dynamic_rule(param, dyn) returns
    'blocking', 'warning' or None (the pattern is dropped)."""
    def mutant(items, category, include, exclude):
        ids = [str(i['id']) for i in items]
        cats = sorted({str(i['category']) for i in items})
        out = []
        for param, pats, names in (('Category', category, cats), ('Include', include, ids), ('Exclude', exclude, ids)):
            for pat in [p for p in (pats or []) if p]:
                if any(ref.ps_like(n, pat) for n in names):
                    continue
                state = dynamic_rule(param, param != 'Category' and ref.dynamic_pattern(pat))
                if state:
                    out.append(f'{param} {pat} {state}')
        return out
    return mutant


def lm_dynamic_dropped_silently():
    return 'unmatched_selectors', _unmatched_variant(
        lambda param, dyn: None if dyn else ('blocking' if param == 'Exclude' else 'warning'))


def lm_dynamic_exclude_blocks():
    return 'unmatched_selectors', _unmatched_variant(lambda param, dyn: 'blocking' if param == 'Exclude' else 'warning')


def lm_like_case_sensitive():
    def mutant(text, pattern):
        rx = ''.join('.*' if ch == '*' else '.' if ch == '?' else re.escape(ch) for ch in pattern)
        return re.fullmatch(rx, text, re.DOTALL) is not None
    return 'ps_like', mutant


# Logic mutants: (function returning (name of a fettle_ref function, a replacement with
# one plausible bug), id of the corpus case that must fail).
LOGIC_MUTANTS = [
    (lm_process_counts_as_work, 'process-alone-is-not-work'),
    (lm_codec_latin1_fallback, 'codec:ansi-refused'),
    (lm_codec_keeps_nul, 'codec:nul-refused'),
    (lm_ini_ignores_refuse_keys, 'ini:refuse-key-in-target'),
    (lm_ini_duplicate_sections_ok, 'ini:duplicate-target'),
    (lm_json_non_string_ok, 'json:number-refused'),
    (lm_json_trailing_comma_ok, 'json:trailing-comma'),
    (lm_xml_select_descendant_ok, 'xsel:descendant-axis'),
    (lm_journal_appfile_any_item, 'journal:appfile-other-items-file'),
    (lm_journal_appfile_item_unchecked, 'journal:appfile-bad-item'),
    (lm_ignore_default_user, 'hkcu-default-user-not-probeable'),
    (lm_unknown_does_not_block_absent, 'unknown-keeps-shown'),
    (lm_set_beats_clean, 'clean-over-set'),
    (lm_edition_exact_match, 'edition-prefix-workstation'),
    (lm_os_max_inclusive_off_by_one, 'max-met-exactly'),
    (lm_edition_before_os, 'os-checked-before-edition'),
    (lm_regvalue_case_insensitive, 'string-is-case-sensitive'),
    (lm_regvalue_ignores_kind, 'kind-mismatch'),
    (lm_question_mark_zero_or_one, 'question-mark-is-one-char'),
    (lm_non_recursive_counts_dirs, 'subdir-only-not-recursive'),
    (lm_literal_case_sensitive, 'literal-case-insensitive'),
    (lm_unknown_hidden, 'unknown-is-shown'),
    (lm_remove_self_ignored, 'remove-self-empty'),
    (lm_os_version_81_as_8, 'winapp2-detectos-81-up-on-81'),
    (lm_winapp2_always_10, 'winapp2-detectos-win7-only-on-win7'),
    (lm_appx_win7_reported_as_host, 'appx-on-win7-is-os'),
    (lm_redact_shortest_first, 'onedrive-before-profile'),
    (lm_redact_json_as_text, 'json-escaped-apostrophe'),
    (lm_redact_case_sensitive, 'profile-case'),
    (lm_sid_drops_rid, 'sid-keeps-rid'),
    (lm_email_after_literals, 'email-before-domain'),
    (lm_users_rule_keeps_nothing, 'public-default-kept'),
    (lm_word_no_boundary, 'computer-boundary'),
    (lm_underscore_joins_words, 'account-after-underscore'),
    (lm_hyphen_joins_account, 'account-between-hyphens'),
    (lm_email_needs_at_sign, 'email-in-address'),
    (lm_path_no_boundary, 'path-boundary'),
    (lm_no_min_length, 'short-and-empty-needles-ignored'),
    (lm_json_reencodes_everything, 'json-unchanged-verbatim'),
    (lm_no_doubled_needles, 'doubled-backslashes-in-text'),
    (lm_bare_account_names_skipped, 'bare-account-name'),
    (lm_generic_account_names_redacted, 'generic-account-kept'),
    (lm_fix_ignores_tool_scope, '6824-other-tool'),
    (lm_fix_ignores_counters, 'locked-counter'),
    (lm_fix_hex_without_boundary, 'hex-too-long'),
    (lm_fix_any_long_number_is_code, 'big-number-not-a-code'),
    (lm_fix_last_match_wins, 'wu-busy-before-denied'),
    (lm_fix_signed_codes_not_normalized, 'dism-pending-exit'),
    (lm_final_prefix_without_separator, 'final:prefix-sibling'),
    (lm_final_root_always_inside, 'final:root-itself'),
    (lm_final_case_sensitive, 'final:case-insensitive'),
    (lm_final_keeps_streams, 'final:stream-name'),
    (lm_acl_inherit_only_counts, 'acl:inherit-only-ignored'),
    (lm_acl_deny_counts, 'acl:deny-ignored'),
    (lm_acl_owner_rights_ignored, 'acl:user-owned-owner-rights-ro'),
    (lm_acl_owner_trusted, 'acl:user-owned'),
    (lm_acl_creator_owner_counts, 'acl:creator-owner-placeholder'),
    (lm_acl_generic_rights_dropped, 'acl:generic-write'),
    (lm_journal_hash_never_required, 'journal:regimport-hash-required'),
    (lm_journal_any_hash_string, 'journal:regimport-short-hash'),
    (lm_journal_type_case_insensitive, 'journal:type-case'),
    (lm_journal_dotdot_in_manifest, 'journal:copyback-escape'),
    (lm_journal_windir_defaulted, 'journal:move-no-windir'),
    (lm_journal_system_values_open, 'journal:regvalue-system'),
    (lm_journal_any_file, 'journal:file-dll'),
    (lm_journal_loose_service_name, 'journal:service-bad-name'),
    (lm_journal_bool_is_int, 'journal:service-bool-delayed'),
    (lm_regexport_delete_headers_skipped, 'regexport:delete-header-outside'),
    (lm_regexport_prefix_match, 'regexport:prefix-sibling'),
    (lm_regexport_header_any_case, 'regexport:lower-header'),
    (lm_regexport_empty_ok, 'regexport:no-keys'),
    (lm_deny_keeps_wow64, 'deny:ifeo-wow64'),
    (lm_deny_hku_keeps_sid, 'deny:classes-hku'),
    (lm_deny_hkcr_unmapped, 'deny:classes-hkcr'),
    (lm_deny_write_blocks_deletes, 'deny:run-delete'),
    (lm_deny_weaken_allows_delete, 'deny:sbl-delete'),
    (lm_deny_weaken_allows_delete, 'deny:asr-delete'),
    (lm_deny_zero_only_int, 'deny:asr-double-zero'),
    (lm_deny_weaken_zero_only, 'deny:scriptblock-two'),
    (lm_deny_no_certificates, 'deny:root-certificate'),
    (lm_guard_only_listed_drives, 'path:unlisted-drive-root'),
    (lm_multisession_not_enterprise, 'edition-multisession'),
    (lm_deny_no_journal, 'deny:undo-journal-hash'),
    (lm_system_path_switch_enough, 'path:system-path-drivers'),
    (lm_hku_sid_counts_as_a_level, 'reg:HKU\\S-1-5-21-1111111111-2222222222-3333333333-1001\\Environment'),
    (lm_sid_word_boundary, 'sid-after-word'),
    (lm_email_ascii_only, 'email-umlaut'),
    (lm_deny_names_case_sensitive, 'deny:sbl-string-zero'),
    (lm_deny_no_subtrees, 'deny:ifeo-debugger'),
    (lm_runfile_any_folder, 'runfile:other-run'),
    (lm_runfile_folder_itself, 'runfile:folder-itself'),
    (lm_runfile_marker_without_separator, 'runfile:sibling-run'),
    (lm_holder_console_closable, 'holder:console'),
    (lm_holder_unknown_closable, 'holder:unknown-zero'),
    (lm_holder_service_closable, 'holder:service'),
    (lm_holder_any_session, 'holder:other-session'),
    (lm_holder_lineage_ignored, 'holder:own-process'),
    (lm_holder_unverified_closable, 'holder:unverified'),
    (lm_holder_never_close_case_sensitive, 'holder:never-close-case'),
    (lm_holder_never_close_substring, 'holder:never-close-exact-name-only'),
    (lm_holder_never_close_first, 'holder:session-before-never-close'),
    (lm_holder_verified_before_lineage, 'holder:lineage-before-unverified'),
    (lm_name_keeps_control_chars, 'name:log-line-injection'),
    (lm_name_not_capped, 'name:long-name'),
    (lm_name_cut_keeps_space, 'name:cut-at-a-space'),
    (lm_name_service_label_for_all, 'name:short-name-ignored-for-programs'),
    (lm_list_one_too_many, 'list:four-of-three'),
    (lm_list_max_not_clamped, 'list:max-zero-means-one'),
    (lm_chain_parent_ancestor_mask, 'chain:windows-temp-file'),
    (lm_chain_ancestor_write_mask, 'chain:protected-folder-inside-temp'),
    (lm_chain_root_write_mask, 'chain:download-cache-file'),
    (lm_chain_users_root_ignored, 'chain:under-users-root-admin-only-acls'),
    (lm_chain_unreadable_is_safe, 'chain:unreadable-file'),
    (lm_chain_lookup_case_sensitive, 'chain:case-insensitive-lookup'),
    (lm_chain_not_normalized, 'chain:dot-dot-normalized'),
    (lm_line_drops_queued, 'line:queued-only'),
    (lm_line_lists_every_holder, 'line:locked-three-holders'),
    (lm_line_keeps_empty_names, 'line:empty-holder-names-dropped'),
    (lm_category_splits_every_comma, 'cli:category-with-comma'),
    (lm_split_keeps_empty_parts, 'cli:ids-empty-parts-dropped'),
    (lm_exclude_only_warns, 'sel:exclude-typo-blocks'),
    (lm_dynamic_empty_prefix, 'sel:exclude-leading-wildcard-not-dynamic'),
    (lm_dynamic_prefix_without_wildcard, 'sel:exclude-short-prefix-not-dynamic'),
    (lm_dynamic_dropped_silently, 'sel:exclude-dynamic-startup-gone'),
    (lm_dynamic_exclude_blocks, 'sel:exclude-dynamic-startup-gone'),
    (lm_like_case_sensitive, 'sel:id-case-insensitive'),
]


def run_logic_mutants():
    """Swaps in each logic mutant, replays the corpus and counts the mutants whose expected case
    did not fail. The unmutated reference must pass its corpus first."""
    base = corpus_failures()
    if base:
        print('reference fails its own corpus: ' + ', '.join(base))
        return len(LOGIC_MUTANTS)
    failed = 0
    for fn, expect_case in LOGIC_MUTANTS:
        name, mutant = fn()
        orig = getattr(ref, name)
        setattr(ref, name, mutant)
        try:
            bad = corpus_failures()
        finally:
            setattr(ref, name, orig)
        killed = expect_case in bad
        print(f'{"killed " if killed else "SURVIVED"}  {fn.__name__:36s} caught by: {", ".join(bad) or "nothing"}')
        if not killed:
            failed += 1
    print(f'{len(LOGIC_MUTANTS) - failed}/{len(LOGIC_MUTANTS)} logic mutants killed by the shared corpus')
    return failed


# --- static mutants: planted bugs in a copy of Fettle.ps1 that ps_static_check.py must report ------------
STATIC = os.path.join(HERE, 'ps_static_check.py')


def _sub_once(text, old, new):
    """text with the first occurrence of old replaced. KeyError when old is missing, so a mutant whose
    anchor moved fails loudly instead of testing nothing."""
    if text.count(old) < 1:
        raise KeyError(old[:60])
    return text.replace(old, new, 1)


def _move_line(text, prefix, after):
    """text with the whole line that starts with prefix moved to just after the first occurrence of after (which
    must end with a line break). KeyError when either is missing."""
    start = text.find(prefix)
    if start < 0 or text.count(after) < 1:
        raise KeyError((prefix if start < 0 else after)[:60])
    end = text.index('\n', start) + 1
    line, rest = text[start:end], text[:start] + text[end:]
    at = rest.index(after) + len(after)
    return rest[:at] + line + rest[at:]


def _sub_all(text, old, new):
    """Like _sub_once, for every occurrence."""
    if text.count(old) < 1:
        raise KeyError(old[:60])
    return text.replace(old, new)


# Static mutants: (description, function that edits the text of Fettle.ps1, text
# ps_static_check.py must print).
STATIC_MUTANTS = [
    ('help line that is not a keyword', lambda t: _sub_once(t, '.SYNOPSIS\r\n', '.SYNOPSIS\r\n.NET tools are covered too.\r\n'),
     'is not a help keyword'),
    ('parameter without help', lambda t: _sub_once(t, '.PARAMETER Quiet\r\n', '.PARAMETER Quieter\r\n'),
     'parameter -Quiet has no .PARAMETER help'),
    ('top-level call before its definition', lambda t: _sub_once(t, "$ErrorActionPreference = 'Stop'\r\n",
                                                                "$ErrorActionPreference = 'Stop'\r\n$x = Get-FettleShortHash 'a'\r\n"),
     'comes before its definition'),
    ('function defined after the entry point', lambda t: t.rstrip() + '\r\nfunction Get-FettleLate { 1 }\r\n',
     'defined after the entry point'),
    ('sibling file lookup', lambda t: _sub_once(t, "$ErrorActionPreference = 'Stop'\r\n",
                                               "$ErrorActionPreference = 'Stop'\r\n$lib = Join-Path $PSScriptRoot 'lib'\r\n"),
     '$PSScriptRoot is used'),
    ('non-ASCII in the catalog data', lambda t: _sub_once(t, '"schema": "fettle.catalog/1"', '"schema": "fettle.catalog/1", "x": "caf' + chr(0xE9) + '"'),
     'embedded catalog JSON is not ASCII'),
    ('broken catalog JSON', lambda t: _sub_once(t, '"schema": "fettle.catalog/1",', '"schema": "fettle.catalog/1"'),
     'embedded catalog JSON does not parse'),
    ('unbalanced brace', lambda t: _sub_once(t, 'function Get-FettleShortHash([string]$Text) {', 'function Get-FettleShortHash([string]$Text) { {'),
     'unclosed'),
    ('PowerShell 7-only operator', lambda t: _sub_once(t, "$ErrorActionPreference = 'Stop'\r\n", "$ErrorActionPreference = 'Stop'\r\n$y = $null ?? 1\r\n"),
     'null-coalescing'),
    ('call to an undefined function', lambda t: _sub_once(t, 'Update-FettleApplicability $ctx $catalog.Items', 'Update-FettleApplicabilty $ctx $catalog.Items'),
     'call to undefined function update-fettleapplicabilty'),
    ('-or swallowed by a command', lambda t: _sub_once(t, 'if (Test-FettleFlag $It \'reboot\') {', 'if (Test-FettleFlag $It \'reboot\' -or $false) {'),
     'passes -or as an argument'),
    ('XAML element renamed', lambda t: _sub_once(t, 'x:Name="TxtRelevance"', 'x:Name="TxtRelevancy"'),
     'GUI element TxtRelevance is looked up but not named in the XAML'),
    ('Windows 8 cmdlet outside its wrapper', lambda t: _sub_once(t, 'function Invoke-FettleTask($Ctx, $Item, $Action, [bool]$Analyze, $Stats) {\r\n',
                                                                 'function Invoke-FettleTask($Ctx, $Item, $Action, [bool]$Analyze, $Stats) {\r\n    $t = Get-ScheduledTask -TaskPath $Action.path\r\n'),
     'Get-ScheduledTask called from invoke-fettletask'),
    ('DNS flush without the ipconfig fallback', lambda t: _sub_once(t, 'try { Clear-FettleDnsCache $Ctx } catch { }', 'try { Clear-DnsClientCache -ErrorAction Stop } catch { }'),
     'Clear-DnsClientCache called from invoke-fettlehandler_hostsreset'),
    ('Windows 8 host let through', lambda t: _sub_once(t, 'if ($hostBuild -eq 9200)', 'if ($hostBuild -eq 9201)'),
     'host floor check'),
    ('stale item count in the help', lambda t: _sub_once(t, '478 items in 14 categories', '441 items in 13 categories'),
     'help says 441 items in 13 categories'),
    ('-in operator PowerShell 2.0 cannot parse', lambda t: _sub_once(t, "Where-Object { @('failed', 'partial') -contains $_.status }", "Where-Object { $_.status -in @('failed', 'partial') }"),
     '-in/-notin need PowerShell 3.0'),
    ('bug report writes without redaction', lambda t: _sub_once(t, "    Write-FettleBugText $bugFile $md $rules\r\n", "    [IO.File]::WriteAllText($bugFile, $md)\r\n"),
     'writes bug report data without redaction'),
    ('bug report copies the registry exports', lambda t: _sub_once(t, "        foreach ($x in $script:FettleBugLeftOut) {", "        Copy-Item -LiteralPath (Join-Path $runDir 'registry') -Destination $folder -Recurse\r\n        foreach ($x in $script:FettleBugLeftOut) {"),
     'Copy-Item in new-fettlebugreport'),
    ('self-test output that skips its log', lambda t: _sub_once(t, "Write-TestLine 'XAML check needs an STA thread; skipped.' 'Yellow'", "Write-Host 'XAML check needs an STA thread; skipped.'"),
     'bypasses its log file'),
    ('unknown known-issue id in the code', lambda t: _sub_once(t, "-Issue 'pending-restart'))", "-Issue 'pending-reboot'))"),
     "known issue 'pending-reboot'"),
    ('doctor-only issue never reported', lambda t: _sub_all(t, " -Issue 'controlled-folder-access'", ''),
     "known issue 'controlled-folder-access' (phase doctor) is never named"),
    ('a mode left out of the exclusivity check', lambda t: _sub_once(t, ", $RunReport.IsPresent, $About.IsPresent)", ", $RunReport.IsPresent)"),
     '-About is missing from $modes'),
    # 1.4 review findings: each rule must notice its fix being undone
    ('files engine deletes by path again', lambda t: _sub_once(t, '[Fettle.SafeFs]::Delete($full, $rootFinal, $false, $false, $keepAfter)', '[Fettle.SafeFs]::Delete($full, $null, $false, $false, $keepAfter)'),
     'F1: Invoke-FettleFilesInRoot must delete files through'),
    ('undo replays entries unchecked', lambda t: _sub_once(t, '$why = Test-FettleJournalEntry $e $Ctx.WinDir $requireHash', '$why = $null'),
     'F2: Restore-FettleJournal must call Test-FettleJournalEntry'),
    ('undo copies a backup tree', lambda t: _sub_once(t, "                        foreach ($d in @($e.dirs)) {", "                        Copy-Item -LiteralPath $bk -Destination $orig -Recurse\r\n                        foreach ($d in @($e.dirs)) {"),
     'F2: Restore-FettleJournal must not copy backups with Copy-Item'),
    ('journal entry without a hash', lambda t: _sub_once(t, "type = 'file'; original = $hosts; backup = $bk; sha256 = $sha })", "type = 'file'; original = $hosts; backup = $bk })"),
     "F2: a 'file' journal entry without a SHA-256"),
    ('command resolved before the allowlist', lambda t: _sub_once(t, "    if (-not (Test-FettleCommandAllowed ([string]$Action.file) ([string]$Action.args))) {",
                                                                   "    $exe = Resolve-FettleSystemTool $Action.file\r\n    if (-not (Test-FettleCommandAllowed ([string]$Action.file) ([string]$Action.args))) {"),
     'F4: Invoke-FettleCommand must check Test-FettleCommandAllowed before it resolves the tool'),
    ('registry deny list skipped', lambda t: _sub_once(t, '$deny = Test-FettleRegValueDenied $r.Full ([string]$Action.name) ([string]$Action.kind) $Action.value', '$deny = $null'),
     'F4: Invoke-FettleRegValue must check Test-FettleRegValueDenied'),
    ('journal saved only at the end', lambda t: _sub_all(_sub_all(t, 'Save-FettleJournal $Ctx -Force', '$null = $Ctx'), 'Save-FettleJournal $Ctx', '$null = $Ctx'),
     'R1: Invoke-FettleRun must save the journal'),
    ('C# compiled outside SafeFs', lambda t: _sub_once(t, 'function Invoke-FettleTask($Ctx, $Item, $Action, [bool]$Analyze, $Stats) {\r\n',
                                                      'function Invoke-FettleTask($Ctx, $Item, $Action, [bool]$Analyze, $Stats) {\r\n    Add-Type -TypeDefinition $Action.source\r\n'),
     'Add-Type -TypeDefinition in invoke-fettletask'),
    ('array returned with a comma, then wrapped in @()', lambda t: _sub_once(t, "{ $out.Add($ownerTag) }\r\n    return $out.ToArray()", "{ $out.Add($ownerTag) }\r\n    return ,$out.ToArray()"),
     'puts the array that Get-FettleAclWriters returns'),
    ('elevated run folder made the old way', lambda t: _sub_once(t, '$made = New-FettleProtectedDir $Ctx $base', '$made = [pscustomobject]@{ Path = $base; Hold = $null; Final = $null }'),
     'F6: Initialize-FettleRunDir must create an elevated run folder'),
    ('crash log written by path', lambda t: _sub_once(t, "        Write-FettleOwnText $path (($lines -join [Environment]::NewLine) + [Environment]::NewLine)",
                                                     "        [IO.File]::WriteAllText($path, (($lines -join [Environment]::NewLine) + [Environment]::NewLine))"),
     'F6: Save-FettleCrashLog must write through Write-FettleOwnText'),
    ('folder hold that takes no part in sharing', lambda t: _sub_once(t, 'FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES | SYNCHRONIZE, FILE_SHARE_READ_WRITE', 'FILE_READ_ATTRIBUTES | SYNCHRONIZE, FILE_SHARE_READ_WRITE'),
     'F6: SafeFs.Hold must open with FILE_LIST_DIRECTORY'),
    ('bug report folder made the old way', lambda t: _sub_once(t, "$made = New-FettleProtectedDir $Ctx $folder 'The bug report folder' ''", '$made = [pscustomobject]@{ Path = $folder; Hold = $null }'),
     'F6: New-FettleBugReport must create an elevated report folder'),
    # 1.5 files in use: each rule must notice its safeguard being undone
    ('programs forced closed', lambda t: _sub_once(t, 'RmShutdown(s, 0, IntPtr.Zero)', 'RmShutdown(s, 1, IntPtr.Zero)'),
     'L1: RmShutdown must be called once'),
    ('handles closed in another process', lambda t: _sub_once(t, '        [DllImport("kernel32.dll")]\r\n        private static extern int GetCurrentProcessId();',
                                                             '        [DllImport("kernel32.dll")]\r\n        private static extern bool TerminateProcess(IntPtr process, uint code);\r\n\r\n        [DllImport("kernel32.dll")]\r\n        private static extern int GetCurrentProcessId();'),
     'L1: the C# source must not force programs closed'),
    ('services registered for a shutdown', lambda t: _sub_once(t, 'RmRegisterResources(session, 0, null, (uint)apps.Length, apps, 0, null)', 'RmRegisterResources(session, 0, null, (uint)apps.Length, apps, 1, new string[] { "WSearch" })'),
     'L1: RmRegisterResources must register files only in Query and processes only in Prepare'),
    ('every holder closed', lambda t: _sub_once(t, '[Fettle.Locks]::Prepare([int[]]@($closable', '[Fettle.Locks]::Prepare([int[]]@($Holders'),
     'L1: Close-FettleLockHolders must pass only the holders'),
    ('programs closed without asking', lambda t: _sub_once(_sub_once(t, '    if ($Ctx.OnConfirmClose) {', '    if ($true) {'),
                                                           '        try { $ok = [bool](& $Ctx.OnConfirmClose $Item $closable.ToArray() $Stats.LockedFiles.Count) } catch { $ok = $false }', '        $ok = $true'),
     'L1: Close-FettleLockHolders must ask the window'),
    ('own processes not checked', lambda t: _sub_once(t, '$lineage -notcontains [Diagnostics.Process]::GetCurrentProcess().Id', '$false'),
     "L1: Close-FettleLockHolders must stop when it cannot list Fettle's own processes"),
    ('console programs closable', lambda t: _sub_once(t, "if ($type -ne 1 -and $type -ne 2) { return 'unknown-type' }", "if ($type -ne 1 -and $type -ne 2 -and $type -ne 0) { return 'unknown-type' }"),
     'L1: Get-FettleHolderVerdict may clear only'),
    ('shutdown started outside its function', lambda t: _sub_once(t, '    $Stats.LockedFiles = $left\r\n    # Also when', '    $Stats.LockedFiles = $left\r\n    $null = [Fettle.Locks]::BeginShutdown(0)\r\n    # Also when'),
     'L1: [Fettle.Locks]::BeginShutdown is called from invoke-fettlelockedretry'),
    ('queued before the path check', lambda t: _sub_once(t, 'if (fin == null || !string.Equals(fin, want, StringComparison.OrdinalIgnoreCase)) { return Redirected; }', ''),
     'L2: SafeFs.QueueDeleteAtRestart must check the final path'),
    ('queued without elevation', lambda t: _sub_once(t, '    if (-not $Ctx.IsAdmin) {\r\n        Add-FettleMessage $Stats', '    if ($false) {\r\n        Add-FettleMessage $Stats'),
     'L2: Add-FettleRestartDeletes must refuse without elevation'),
    ('queued where others can write', lambda t: _sub_once(t, 'if (Test-FettleUserWritablePath $Ctx ([string]$f.Path) $cache) { $writable++; $left.Add($f); continue }', ''),
     'L2: Add-FettleRestartDeletes must refuse without elevation'),
    ('restart delete queued elsewhere', lambda t: _sub_once(t, '    $Stats.LockedFiles = $left\r\n    # Also when', '    $Stats.LockedFiles = $left\r\n    $null = [Fettle.SafeFs]::QueueDeleteAtRestart([string]$f.Path)\r\n    # Also when'),
     'L1: [Fettle.SafeFs]::QueueDeleteAtRestart is called from invoke-fettlelockedretry'),
    ('programs reopened from an elevated run', lambda t: _sub_once(t, '$restart = -not $Ctx.IsAdmin', '$restart = $true'),
     'L3: Complete-FettleLockSession must not reopen programs'),
    ('reopen forced elsewhere', lambda t: _sub_once(t, '[void][Fettle.Locks]::Finish([int]$prep.Session, $false)', '[void][Fettle.Locks]::Finish([int]$prep.Session, $true)'),
     'L3: [Fettle.Locks]::Finish may reopen programs only through $restart'),
    ('closed programs not reopened after an error', lambda t: _sub_once(t, '        $null = Complete-FettleLockSessions $Ctx\r\n    }\r\n', '    }\r\n    $null = Complete-FettleLockSessions $Ctx\r\n'),
     'L3: Invoke-FettleRun must reopen closed programs in a finally block'),
    ('files in use handled during analyze', lambda t: _sub_once(t, 'if (-not $Analyze -and $status -ne', 'if ($status -ne'),
     'L4: Invoke-FettleItem must deal with files in use only when it is not analyzing'),
    ('category split on every comma', lambda t: _sub_once(t, '$Category = @(Split-FettleCliList $Category -Category)',
                                                          '$Category = @(Split-FettleCliList $Category)'), 'S1:'),
    ('old comma split restored', lambda t: _sub_once(t, '$Category = @(Split-FettleCliList $Category -Category)',
                                                     "$Category = @($Category | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })"),
     'S1:'),
    ('category regex splits every comma', lambda t: _sub_once(t, "$rx = if ($Category) { ',(?!\\s)' } else { ',' }", "$rx = ','"), 'S1:'),
    ('unmatched exclude only warns', lambda t: _sub_once(t, 'if ($blocked.Count) { Exit-Fettle 2 ', 'if ($false) { Exit-Fettle 2 '), 'S2:'),
    ('exclude never blocking', lambda t: _sub_once(t, "Blocking = ($set[0] -eq 'Exclude' -and -not $dyn)", 'Blocking = $false'), 'S2:'),
    ('start-up exclude blocking', lambda t: _sub_once(t, "Blocking = ($set[0] -eq 'Exclude' -and -not $dyn)", "Blocking = ($set[0] -eq 'Exclude')"), 'S2:'),
    ('start-up patterns dropped silently', lambda t: _sub_once(t, "            $dyn = ($set[0] -ne 'Category') -and (Test-FettleDynamicPattern $pat)\r\n",
                                                                "            $dyn = ($set[0] -ne 'Category') -and (Test-FettleDynamicPattern $pat)\r\n            if ($dyn) { continue }\r\n"), 'S2:'),
    # P1 (1.5.3): ways back to the 1.5.2 crash, @() over a List[object] wrapped in a PSObject. Each of these forms was
    # shown to throw in Windows PowerShell 5.1.26100 and PowerShell 7.7 (REFERENCE.md 9.10).
    ('catalog list made with New-Object', lambda t: _sub_once(t, '    $items = [System.Collections.Generic.List[object]]::new()\r\n    $order = 0',
                                                              '    $items = New-Object System.Collections.Generic.List[object]\r\n    $order = 0'), 'P1:'),
    ('stats list made with New-Object -TypeName', lambda t: _sub_once(t, 'LockedFiles = ([System.Collections.Generic.List[object]]::new())',
                                                                      "LockedFiles = (New-Object -TypeName 'System.Collections.Generic.List[System.Object]')"), 'P1:'),
    ('list made with New-Object -TypeName:', lambda t: _sub_once(t, '$grants = [System.Collections.Generic.List[object]]::new()',
                                                                 '$grants = New-Object -TypeName:System.Collections.Generic.List[object]'), 'P1:'),
    ('list made with the List`1 type name', lambda t: _sub_once(t, '$closable = [System.Collections.Generic.List[object]]::new()',
                                                                "$closable = New-Object 'System.Collections.Generic.List`1[System.Object]'"), 'P1:'),
    ('New-Object of a splatted type', lambda t: _sub_once(t, 'LockedDirs = ([System.Collections.Generic.List[object]]::new())',
                                                          'LockedDirs = (New-Object @listArgs)'), 'P1:'),
    ('list wrapped again by -NoEnumerate', lambda t: _sub_once(t, '$Ctx.Cache.Uninstall = $list.ToArray()',
                                                               '$Ctx.Cache.Uninstall = Write-Output $list -NoEnumerate'), 'P1:'),
    ('list wrapped again by -NoEnum', lambda t: _sub_once(t, '    return ,$out\r\n', '    Write-Output $out -NoEnum\r\n'), 'P1:'),
    ('catalog list taken as a [psobject] parameter', lambda t: _sub_once(t, 'function Update-FettleApplicability($Ctx, $Items) {',
                                                                         'function Update-FettleApplicability($Ctx, [psobject]$Items) {'), 'P1:'),
    ('catalog list piped as one object', lambda t: _sub_once(t, '    foreach ($it in @($Items)) {',
                                                             '    foreach ($it in @(,$Items | Where-Object { $_ })) {'), 'P1:'),
    # P5 (1.12.0): the two typed catches of 1.11.0 are back.
    ('two typed catches on one try', lambda t: _sub_once(t, 'catch [IO.FileNotFoundException], [IO.DirectoryNotFoundException] { return $true }',
                                                         'catch [IO.FileNotFoundException] { return $true }\r\n    catch [IO.DirectoryNotFoundException] { return $true }'), 'P5:'),
    # P6 (1.13.2): a search that follows the PC's culture.
    ('a text search that follows the culture', lambda t: _sub_once(t, "$end = $l.IndexOf([char]'\"', 1)", "$end = $l.IndexOf('\"', 1)"), 'P6:'),
    # P2 (1.5.3): -Analyze starts no program; the 1.5.2 order of the WMI repository handler is back.
    ('WMI verify run before the analyze check', lambda t: _move_line(t, "    if ($Analyze) { Add-FettleMessage $Stats 'would run winmgmt",
                                                                    "    $text = ($v.StdOut + ' ' + $v.StdErr).Trim()\r\n"),
     'P2: Invoke-FettleHandler_WmiSalvage'),
    # P3 (1.8.1): the window's state stored in the -Gui parameter's variable again.
    ('window state in the -Gui parameter', lambda t: _sub_once(t, '    $script:FettleGui = [pscustomobject]@{', '    $script:Gui = [pscustomobject]@{'),
     'P3: $script:Gui is the script parameter -Gui'),
    # P4 (1.8.2): checkboxes back on Click, which a UI Automation toggle does not raise.
    ('show-all box on Click', lambda t: _sub_once(t, '    $ui.ChkShowAll.Add_Checked({ Update-FettleTree })', '    $ui.ChkShowAll.Add_Click({ Update-FettleTree })'),
     'P4: $ui.ChkShowAll is a CheckBox'),
    ('tree checkboxes on Click', lambda t: _sub_once(t, '    $Cb.Add_Checked($script:FettleTreeCheckHandler)', '    $Cb.Add_Click($script:FettleTreeCheckHandler)'),
     'P4: $Cb is a CheckBox'),
    # N1 (1.9.0): the winapp2.ini download over plain HTTP, and a network call outside it.
    ('winapp2.ini downloaded over http', lambda t: _sub_once(t, "$script:FettleWinapp2Url = 'https://", "$script:FettleWinapp2Url = 'http://"),
     'N1: $script:FettleWinapp2Url'),
    ('a network call outside the winapp2 download', lambda t: _sub_once(t, '    $info = [pscustomobject]@{ Exists = $false; Version = \'\'; Entries = 0; Date = $null }\r\n',
                                                                       '    $info = [pscustomobject]@{ Exists = $false; Version = \'\'; Entries = 0; Date = $null }\r\n    $null = Invoke-RestMethod $Path\r\n'),
     'N1: Invoke-RestMethod outside Save-FettleWinapp2Download'),
    # 1.8.0: the app hive helper, the appfile journal entry and the in-place write.
    ('app hive helper imports another function', lambda t: _sub_once(t, 'private static extern int RegLoadAppKey(string file, out SafeRegistryHandle key, int sam, int options, int reserved);',
                                                                     'private static extern int RegLoadAppKey(string file, out SafeRegistryHandle key, int sam, int options, int reserved);\r\n        [DllImport("advapi32.dll")] private static extern int RegSaveKeyW(SafeRegistryHandle key, string file, IntPtr sa);'),
     'may import RegLoadAppKeyW and nothing else'),
    ('app hive loaded without REG_PROCESS_APPKEY', lambda t: _sub_once(t, 'write ? KeyAllAccess : KeyRead, ProcessAppKey, 0);', 'write ? KeyAllAccess : KeyRead, 0, 0);'),
     'must load hives with REG_PROCESS_APPKEY'),
    ('appfile journal entry without its hash', lambda t: _sub_once(t, "original = $Path; backup = $bk.Path; sha256 = $bk.Sha })", "original = $Path; backup = $bk.Path })"),
     "F2: a 'appfile' journal entry without a SHA-256"),
    ('in-place edit shares the file while it writes', lambda t: _sub_once(t, "else { $fs = New-Object IO.FileStream($Path, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None) }",
                                                                        "else { $fs = New-Object IO.FileStream($Path, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::ReadWrite) }"),
     'F7: Invoke-FettleAppFile'),
    ('in-place edit writes before its backup', lambda t: _move_line(t, '        Write-FettleStreamBytes $fs $r.Bytes\r\n', '        if ($Analyze) { $Stats.Changed += $r.Count; Add-FettleMessage $Stats "${leaf}: $what"; return }\r\n'),
     'F7: Invoke-FettleAppFile'),
    # 1.9.0: themes, the logo, Settings and About (dev/theme_check.py and dev/logo.py, through the static check).
    ('grey text too light in the Light theme', lambda t: _sub_once(t, "    'Muted|#595959|", "    'Muted|#A0A0A0|"),
     'T3 Light: '),
    ('a theme key the table lacks', lambda t: _sub_once(t, "$n.SetResourceReference([Windows.Controls.TextBlock]::ForegroundProperty, 'Fe.Muted')",
                                                        "$n.SetResourceReference([Windows.Controls.TextBlock]::ForegroundProperty, 'Fe.Grey')"),
     'T4 the script uses Fe.Grey, which the theme table lacks'),
    # Both uses of Fe.NA: a tree row that does not apply, and its row in a report (1.11.0).
    ('a theme colour nobody uses', lambda t: _sub_once(_sub_once(t, "$name.SetResourceReference([Windows.Controls.TextBlock]::ForegroundProperty, 'Fe.NA')",
                                                                 "$name.SetResourceReference([Windows.Controls.TextBlock]::ForegroundProperty, 'Fe.Muted')"),
                                                       "{ 'Fe.Text' } else { 'Fe.NA' }", "{ 'Fe.Text' } else { 'Fe.Muted' }"),
     'T4 the theme table has NA, which the script never uses'),
    ('a theme row one value short', lambda t: _sub_once(t, "    'CloseFg|#FFFFFF|", "    'CloseFg|"),
     "T1 theme table row 'CloseFg' has 9 values, not 10"),
    ('a colour of its own in the window code', lambda t: _sub_once(t, "$status.SetResourceReference([Windows.Controls.TextBlock]::ForegroundProperty, 'Fe.Muted'); ",
                                                                   "$status.Foreground = '#666666'; "),
     'T5 the window code names the colour'),
    ('a named colour in the window XAML', lambda t: _sub_once(t, 'x:Name="TxtRelevance" VerticalAlignment="Center" Foreground="{DynamicResource Fe.Muted}"',
                                                              'x:Name="TxtRelevance" VerticalAlignment="Center" Foreground="Gray"'),
     'T5 the window code sets Foreground="Gray"'),
    ('Contrast offered on the command line', lambda t: _sub_once(t, "'Starship', 'Phosphor')][string]$Theme", "'Starship', 'Phosphor', 'Contrast')][string]$Theme"),
     'T6 the -Theme parameter must offer Auto and every theme but Contrast'),
    ('the logo outline edited by hand', lambda t: re.sub(r"(\$script:FettleLogoPath = 'F1 M)(\d)", lambda m: m.group(1) + str((int(m.group(2)) + 1) % 10), t, count=1),
     'logo: $script:FettleLogoPath or $script:FettleLogoIco is not what dev/logo.py draws'),
    ('a Settings control renamed', lambda t: _sub_once(t, 'x:Name="TxtAge"', 'x:Name="TxtAgeHours"'),
     'Settings element TxtAge is looked up but not named in its XAML'),
    ('#Requires straight above the help block', lambda t: _sub_once(t, '#Requires -Version 5.1\r\n\r\n<#', '#Requires -Version 5.1\r\n<#'),
     'a comment line sits directly above the help block'),
    ('a window without the frame of its title bar', lambda t: _sub_once(t, '<!--FE-FRAME-TAIL-->\r\n</Window>', '</Window>'),
     'GUI main window: the window definition lacks <!--FE-FRAME-TAIL-->'),
]


# --- issues-table mutants: planted errors in the embedded known-issues table that the lint must report ---
def _issue(doc, iid):
    """The known issue with this id (KeyError when there is none)."""
    for i in doc['issues']:
        if i['id'] == iid:
            return i
    raise KeyError(iid)


# Issue mutants: (description, function that edits the issues table, text the lint must
# print).
ISSUE_MUTANTS = [
    ('small code without its tool', lambda d: _issue(d, 'dism-option-unsupported')['match'].update(codes=['87']), 'small code 87 must name its tool'),
    ('duplicate issue id', lambda d: d['issues'].append(dict(_issue(d, 'disk-full'))), 'issue disk-full: duplicate id'),
    ('regex that does not compile', lambda d: _issue(d, 'timed-out')['match'].update(text=['timed out (after']), 'does not compile'),
    ('verified issue without a source', lambda d: _issue(d, 'app-in-use').update(sources=[]), 'issue app-in-use: verified evidence needs at least one source'),
    ('issue citing a third-party blog', lambda d: _issue(d, 'disk-full')['sources'].append('https://www.example.com/blog/disk-full'),
     'issue disk-full: source is not an official page'),
    ('run issue with no match rule', lambda d: _issue(d, 'journal-missing')['match'].update(text=[]), 'issue journal-missing: phase run needs at least one match rule'),
    ('en dash in a fix', lambda d: _issue(d, 'disk-full').update(fix='Free space ' + chr(0x2013) + ' then retry.'), 'issue disk-full: fix is not ASCII'),
    ('fix hint case that expects the wrong issue', lambda d: _issue(d, 'app-in-use')['match'].update(codes=['0x80073D03']), 'fix hint corpus appx-in-use'),
    ('files-in-use ahead of the specific outcomes', lambda d: d['issues'].insert(0, d['issues'].pop(d['issues'].index(_issue(d, 'files-in-use')))),
     'fix hint corpus inuse-did-not-close'),
    ('restart refusal no longer matched', lambda d: _issue(d, 'restart-delete-refused')['match'].update(text=['not queued for deletion at reboot']),
     'fix hint corpus inuse-restart-refused-writable'),
]


# --- lint mutants on the engine text: lists the lint compares with the Python reference -------------------
# Engine-list mutants: (description, function that edits the text of Fettle.ps1, text
# the lint must print).
PS_LINT_MUTANTS = [
    ('Explorer dropped from the never-close list', lambda t: _sub_once(t, "'dwm.exe',\r\n    'explorer.exe', ", "'dwm.exe',\r\n    "),
     '$script:FettleNeverClose must list explorer.exe'),
    ('never-close entry in mixed case', lambda t: _sub_once(t, "'windowsterminal.exe', 'wudfhost.exe')", "'WindowsTerminal.exe', 'wudfhost.exe')"),
     '$script:FettleNeverClose must be lower case'),
    ('an overlap missing from the size list', lambda t: _sub_once(t, "@('sys.recyclebin.user|sys.recyclebin.all')", '@()'),
     '$script:FettleSizePartOf must list'),
    ('a size overlap that is none', lambda t: _sub_once(t, "@('sys.recyclebin.user|sys.recyclebin.all')", "@('sys.recyclebin.user|sys.recyclebin.all', 'sys.temp.user|sys.temp.allusers')"),
     '$script:FettleSizePartOf must list'),
    # 1.14.3: as until 1.14.2, when the EventLogs handler compared a log's type with a name .NET does not have.
    ("an event log type by the word 'Analytic'", lambda t: _sub_once(t, "$script:FettleEventLogTypesKept = @('Analytical', 'Debug')", "$script:FettleEventLogTypesKept = @('Analytic', 'Debug')"),
     "$script:FettleEventLogTypesKept: 'Analytic' is no name of .NET's EventLogType"),
    ('analytic logs no longer left alone', lambda t: _sub_once(t, "$script:FettleEventLogTypesKept = @('Analytical', 'Debug')", "$script:FettleEventLogTypesKept = @('Debug')"),
     '$script:FettleEventLogTypesKept and fettle_ref.EVENT_LOG_TYPES_KEPT differ'),
    ('the event logs handler with a list of its own', lambda t: _sub_once(t, '$script:FettleEventLogTypesKept -notcontains [string]$_.LogType', "@('Analytic', 'Debug') -notcontains [string]$_.LogType"),
     "the EventLogs handler must compare a log's type, as text, with $script:FettleEventLogTypesKept"),
]


def run_ps_lint_mutants(ps1):
    """Runs the lint on a copy of Fettle.ps1 for each engine-list mutant; returns how many
    survived."""
    with open(ps1, encoding='utf-8-sig', newline='') as fh:
        base = fh.read()
    failed = 0
    with tempfile.TemporaryDirectory() as tmp:
        mp = os.path.join(tmp, 'Fettle.ps1')
        for name, fn, expect in PS_LINT_MUTANTS:
            with open(mp, 'w', encoding='utf-8-sig', newline='') as fh:
                fh.write(fn(base))
            r = subprocess.run([sys.executable, '-I', LINT, mp], capture_output=True, text=True)
            killed = r.returncode != 0 and expect in r.stdout
            print(f'{"killed " if killed else "SURVIVED"}  engine lists: {name:40s} expects: {expect}')
            if not killed:
                failed += 1
                print('    ' + '\n    '.join(r.stdout.strip().splitlines()[-4:]))
    print(f'{len(PS_LINT_MUTANTS) - failed}/{len(PS_LINT_MUTANTS)} engine-list mutants killed by the lint')
    return failed


def run_issue_mutants(ps1):
    """Runs the lint on a copy of Fettle.ps1 with each issues-table mutant embedded; returns how
    many survived."""
    base = embed.load('issues', ps1)
    failed = 0
    with tempfile.TemporaryDirectory() as tmp:
        mp = os.path.join(tmp, 'Fettle.ps1')
        for name, fn, expect in ISSUE_MUTANTS:
            with open(ps1, encoding='utf-8-sig', newline='') as fh:
                text = fh.read()
            with open(mp, 'w', encoding='utf-8-sig', newline='') as fh:
                fh.write(text)
            doc = copy.deepcopy(base)
            fn(doc)
            embed.put('issues', doc, mp)
            r = subprocess.run([sys.executable, '-I', LINT, mp], capture_output=True, text=True)
            killed = r.returncode != 0 and expect in r.stdout
            print(f'{"killed " if killed else "SURVIVED"}  issues: {name:40s} expects: {expect}')
            if not killed:
                failed += 1
                print('    ' + '\n    '.join(r.stdout.strip().splitlines()[-4:]))
    print(f'{len(ISSUE_MUTANTS) - failed}/{len(ISSUE_MUTANTS)} issues-table mutants killed by the lint')
    return failed


def run_static_mutants(ps1):
    """Runs ps_static_check.py on a copy of Fettle.ps1 for each static mutant; returns how many
    survived. The unmutated file must pass first."""
    with open(ps1, encoding='utf-8-sig', newline='') as fh:
        base = fh.read()
    r = subprocess.run([sys.executable, '-I', STATIC, ps1], capture_output=True, text=True)
    if r.returncode != 0:
        print('baseline Fettle.ps1 fails the static check; fix it first')
        return len(STATIC_MUTANTS)
    failed = 0

    def write(mutant, mp):
        with open(mp, 'w', encoding='utf-8-sig', newline='') as fh:
            fh.write(mutant[1](base))

    for (name, fn, expect), r in run_check(STATIC, STATIC_MUTANTS, '.ps1', write):
        killed = r.returncode != 0 and expect in r.stdout
        print(f'{"killed " if killed else "SURVIVED"}  static: {name:40s} expects: {expect}')
        if not killed:
            failed += 1
            print('    ' + '\n    '.join(r.stdout.strip().splitlines()[-4:]))
    print(f'{len(STATIC_MUTANTS) - failed}/{len(STATIC_MUTANTS)} static mutants killed by the static check')
    return failed


def main():
    """Runs all five kinds and returns 1 when any mutant survived. The unmutated catalog must pass the
    lint first."""
    global PS1
    PS1 = sys.argv[1] if len(sys.argv) > 1 else embed.DEFAULT_PS1
    path = PS1
    base = embed.load('catalog', PS1)
    # the unmutated catalog must pass, or every result below is meaningless
    r = subprocess.run([sys.executable, '-I', LINT, path], capture_output=True, text=True)
    if r.returncode != 0:
        print('baseline catalog fails the lint; fix it first')
        print(r.stdout[-2000:])
        return 1
    failed = 0

    def write(mutant, mp):
        doc = copy.deepcopy(base)
        mutant[0](doc)
        with open(mp, 'w', encoding='utf-8') as fh:
            json.dump(doc, fh, ensure_ascii=False)

    for (fn, expect), r in run_check(LINT, MUTANTS, '.json', write):
        killed = r.returncode != 0 and expect in r.stdout
        print(f'{"killed " if killed else "SURVIVED"}  {fn.__name__:36s} expects: {expect}')
        if not killed:
            failed += 1
            print('    lint exit %d; last lines:\n    %s' % (r.returncode, '\n    '.join(r.stdout.strip().splitlines()[-4:])))
    print(f'{len(MUTANTS) - failed}/{len(MUTANTS)} catalog mutants killed by the lint')
    failed += run_logic_mutants()
    failed += run_static_mutants(PS1)
    failed += run_issue_mutants(PS1)
    failed += run_ps_lint_mutants(PS1)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
