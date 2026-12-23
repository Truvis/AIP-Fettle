<#
.SYNOPSIS
    End-to-end tests for Fettle.ps1 on a Windows machine that can be thrown away.

.DESCRIPTION
    -SelfTest checks the engine from the inside and changes nothing. This starts Fettle.ps1 as a user does, one process
    per command, and checks what it did to the machine: it plants data, runs the items that remove it, and undoes them.

    IT CHANGES THE MACHINE IT RUNS ON: it clears event logs, disables startup apps, scheduled tasks and a service, and
    runs low-risk items for real. The GitHub Actions workflow (.github/workflows/checks.yml) runs it on hosted runners,
    which are deleted afterwards. Without -Disposable it stops. Run it elevated, in Windows PowerShell 5.1.

    Parts, which do not depend on each other:
      modes    every mode that changes nothing, wrong command lines, and a dry run of every item
      run      planted data: dry run, real run, reports, undo, bug report
      broad    a real run of every item up to low risk, except slow servicing and repair ones
      window   the window through UI Automation: analyze, run, run report, Settings, About

.EXAMPLE
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File dev\e2e.ps1 -Part run -Disposable
#>
param(
    [Parameter(Mandatory = $true)][ValidateSet('modes', 'run', 'broad', 'window')][string]$Part,
    [switch]$Disposable,
    # Where run folders and screenshots go.
    [string]$Out = (Join-Path $env:SystemDrive '\fettle-e2e')
)
$ErrorActionPreference = 'Stop'
if (-not $Disposable) { Write-Host 'This changes the machine it runs on. Pass -Disposable on a machine you can throw away.' -ForegroundColor Red; exit 2 }
if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { Write-Host 'Run this elevated.' -ForegroundColor Red; exit 2 }

$fettle = Join-Path (Split-Path -Parent $PSScriptRoot) 'Fettle.ps1'
$ps51 = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$runs = Join-Path $Out 'runs'
[void][IO.Directory]::CreateDirectory($Out)
$script:Pass = 0; $script:Fail = 0

# Counts a check, and prints it when it fails.
function Assert-E2e([bool]$Ok, [string]$What) {
    if ($Ok) { $script:Pass++; Write-Host "ok    $What" } else { $script:Fail++; Write-Host "FAIL  $What" -ForegroundColor Red }
}

# Runs Fettle in its own process and returns @{ Code; Text; Seconds }.
function Invoke-Fettle([string[]]$Arguments) {
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $was = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try { $text = (& $ps51 -NoProfile -ExecutionPolicy Bypass -File $fettle @Arguments 2>&1 | ForEach-Object { [string]$_ }) -join "`n" } finally { $ErrorActionPreference = $was }
    $r = [pscustomobject]@{ Code = $LASTEXITCODE; Text = $text; Seconds = [Math]::Round($watch.Elapsed.TotalSeconds, 1) }
    Write-Host ('----  Fettle {0}  -> exit {1}, {2} s' -f ($Arguments -join ' '), $r.Code, $r.Seconds)
    return $r
}

# The newest run folder of a mode, and its report.json.
function Get-NewestRun([string]$Mode) { return @(Get-ChildItem -LiteralPath $runs -Directory | Where-Object { $_.Name -match "^\d{8}-\d{6}-$Mode(-\d+)?$" } | Sort-Object Name -Descending)[0].FullName }
function Read-Report([string]$Folder) { return (Get-Content -LiteralPath (Join-Path $Folder 'report.json') -Raw -Encoding UTF8 | ConvertFrom-Json) }
function Get-Value([string]$Key, [string]$Name) { return (Get-ItemProperty -LiteralPath $Key -Name $Name -ErrorAction SilentlyContinue).$Name }
function Set-TextFile([string]$Path, [string]$Text, [int]$DaysOld = 3) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path))
    [IO.File]::WriteAllText($Path, $Text)
    if ($DaysOld) { [IO.File]::SetLastWriteTime($Path, (Get-Date).AddDays(-$DaysOld)); [IO.File]::SetCreationTime($Path, (Get-Date).AddDays(-$DaysOld)) }
}
# Every item of a report that did not end well, for the log.
function Show-Problems($Report) {
    foreach ($i in @($Report.items | Where-Object { @('failed', 'partial') -contains $_.status })) { Write-Host ('      {0} {1}: {2}{3}' -f $i.status, $i.id, $i.reason, $(if ($i.messages) { ' | ' + ((@($i.messages) | Select-Object -First 3) -join ' | ') })) }
}
function Test-ReportFiles([string]$Folder, [string]$What) {
    $rep = Read-Report $Folder
    $csv = @(Import-Csv -LiteralPath (Join-Path $Folder 'report.csv') -Encoding UTF8)
    $html = Get-Content -LiteralPath (Join-Path $Folder 'report.html') -Raw -Encoding UTF8
    # What another item counts too is in the total once.
    $twice = @{}; foreach ($i in @($rep.items)) { if ($i.countedIn) { $twice[[string]$i.id] = 1 } }
    $sum = [int64]0; foreach ($r in $csv) { if (-not $twice.ContainsKey([string]$r.Id)) { $sum += [int64]$r.Bytes } }
    Assert-E2e ($csv.Count -eq @($rep.items).Count -and $sum -eq [int64]$rep.bytes) "$What`: report.csv has every item and the same total ($($csv.Count) items, $sum bytes)"
    Assert-E2e ($html.Contains('</html>') -and ([regex]::Matches($html, '<div class="id">')).Count -eq @($rep.items).Count) "$What`: report.html has every item"
}

if ($Part -eq 'modes') {
    $r = Invoke-Fettle @('-About'); Assert-E2e ($r.Code -eq 0 -and $r.Text -match 'SHA-256') '-About'
    $r = Invoke-Fettle @('-Doctor'); Assert-E2e ($r.Code -eq 0 -and $r.Text -match '0 problem\(s\)') '-Doctor finds no problem on a fresh machine'
    $r = Invoke-Fettle @('-RunReport', '-LogRoot', $runs); Assert-E2e ($r.Code -eq 2 -and $r.Text -match 'no finished run') '-RunReport before any run says there is none'
    $r = Invoke-Fettle @('-List', '-MaxRisk', 'low'); Assert-E2e ($r.Code -eq 0 -and $r.Text -match 'sys\.temp\.user') '-List'
    $r = Invoke-Fettle @('-List', '-All', '-Category', 'Debloat*'); Assert-E2e ($r.Code -eq 0 -and $r.Text -match 'n/a: ') '-List -All gives the reasons'
    $csvPath = Join-Path $Out 'catalog.csv'
    $r = Invoke-Fettle @('-ExportCatalog', $csvPath); Assert-E2e ($r.Code -eq 0 -and @(Import-Csv -LiteralPath $csvPath).Count -ge 455) '-ExportCatalog writes every item'
    foreach ($bad in @(@('-Run', '-Analyze'), @('-RunReport', '-BugReport'), @('-List', '-RunFolder', 'C:\x'), @('-Analyze', '-Exclude', 'no.such.item'), @('-Analyze', '-Include', 'no.such.item'), @('-Restore', 'C:\no\such\run'), @('-Analyze', '-CatalogPath', 'C:\no\such.json'))) {
        $r = Invoke-Fettle ($bad + $(if (@('-Run', '-RunReport') -notcontains $bad[0]) { @('-LogRoot', $runs) })); Assert-E2e ($r.Code -eq 2) "a wrong command line exits 2: $($bad -join ' ')"
    }
    $before = @(Get-ChildItem -LiteralPath ([IO.Path]::GetTempPath()) -Force).Count
    $r = Invoke-Fettle @('-Analyze', '-Include', '*', '-AcknowledgeForensic', '-LogRoot', $runs)
    $dir = Get-NewestRun 'analyze'; $rep = Read-Report $dir
    Show-Problems $rep
    Assert-E2e (@($rep.items | Where-Object { $_.status -eq 'failed' }).Count -eq 0) "a dry run of every item fails on none ($(@($rep.items).Count) items: $((@($rep.items) | Group-Object status | ForEach-Object { "$($_.Count) $($_.Name)" }) -join ', '))"
    Assert-E2e ($rep.mode -eq 'analyze' -and @(Get-ChildItem -LiteralPath ([IO.Path]::GetTempPath()) -Force).Count -ge $before) 'a dry run deletes nothing in the temp folder'
    Assert-E2e (-not (Test-Path -LiteralPath (Join-Path $dir 'journal.json')) -or @((Get-Content -LiteralPath (Join-Path $dir 'journal.json') -Raw | ConvertFrom-Json).entries).Count -eq 0) 'a dry run journals no change'
    Test-ReportFiles $dir 'dry run'
    $both = @($rep.items | Where-Object { $_.id -eq 'sys.temp.user' })[0]
    Assert-E2e ([int64]$both.bytes -gt 0 -and $both.countedIn -eq 'sys.temp.allusers') "a dry run counts the user's temp folder once ($($both.bytes) bytes, also in '$($both.countedIn)')"
    $r = Invoke-Fettle @('-RunReport', '-LogRoot', $runs); Assert-E2e ($r.Code -eq 0 -and $r.Text -match 'Dry run of ' -and $r.Text -match 'report\.html') '-RunReport reports on the dry run'
}

if ($Part -eq 'run') {
    # --- plant
    $temp = [IO.Path]::GetTempPath().TrimEnd('\')
    $old = Join-Path $temp 'fettle-e2e\old.tmp'; $new = Join-Path $temp 'fettle-e2e-new.tmp'
    Set-TextFile $old ('x' * 5000); Set-TextFile $new 'new' 0
    $mru = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\RunMRU'
    $null = New-Item -Path $mru -Force
    Set-ItemProperty -LiteralPath $mru -Name 'a' -Value 'notepad\1'; Set-ItemProperty -LiteralPath $mru -Name 'MRUList' -Value 'a'
    $cdm = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager'
    if (-not (Test-Path -LiteralPath $cdm)) { $null = New-Item -Path $cdm -Force }
    Set-ItemProperty -LiteralPath $cdm -Name 'SystemPaneSuggestionsEnabled' -Value 1 -Type DWord
    $runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'; $approved = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
    if (-not (Test-Path -LiteralPath $runKey)) { $null = New-Item -Path $runKey -Force }
    Set-ItemProperty -LiteralPath $runKey -Name 'FettleE2E' -Value "$env:SystemRoot\notepad.exe"
    $null = Register-ScheduledTask -TaskName 'FettleE2E' -Action (New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c exit') -Trigger (New-ScheduledTaskTrigger -Daily -At '3am') -Force
    $hosts = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
    Add-Content -LiteralPath $hosts -Value '127.0.0.1 fettle-e2e.invalid'
    $hostsText = [IO.File]::ReadAllText($hosts)
    $vlc = Join-Path $env:APPDATA 'vlc\vlc-qt-interface.ini'
    $vlcText = "[MainWindow]`r`nstatus-bar-visible=true`r`n[RecentsMRL]`r`nlist=file:///C:/secret.mkv`r`ntimes=5`r`n"
    Set-TextFile $vlc $vlcText
    $hb = Join-Path $env:APPDATA 'HandBrake\settings.json'
    $hbText = "{`r`n  `"mruFileScanMru`": `"C:\\\\a.mkv`",`r`n  `"useDarkTheme`": 1`r`n}"
    Set-TextFile $hb $hbText
    $edge = Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\User Data\Default'
    Set-TextFile (Join-Path $edge 'Preferences') '{}'; Set-TextFile (Join-Path $edge 'Cache\Cache_Data\f_000001') ('e' * 7000); Set-TextFile (Join-Path $edge 'Bookmarks') '{"keep":1}'
    $ffLocal = Join-Path $env:LOCALAPPDATA 'Mozilla\Firefox\Profiles\e2e.default'; $ffRoam = Join-Path $env:APPDATA 'Mozilla\Firefox'
    Set-TextFile (Join-Path $ffRoam 'profiles.ini') "[Profile0]`r`nName=default`r`nIsRelative=1`r`nPath=Profiles/e2e.default`r`n"
    Set-TextFile (Join-Path $ffRoam 'Profiles\e2e.default\places.sqlite') 'keep'; Set-TextFile (Join-Path $ffLocal 'cache2\entries\A1') ('f' * 9000)
    $lnk = Join-Path ([Environment]::GetFolderPath('Programs')) 'FettleE2E.lnk'
    $sh = New-Object -ComObject WScript.Shell; $s = $sh.CreateShortcut($lnk); $s.TargetPath = "$env:SystemDrive\fettle-gone\app.exe"; $s.Save()
    $bin = Join-Path $Out 'to-recycle.txt'; Set-TextFile $bin 'recycled'
    Add-Type -AssemblyName Microsoft.VisualBasic
    [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($bin, 'OnlyErrorDialogs', 'SendToRecycleBin')
    # Windows Server has it disabled already; then the item would have nothing to do.
    if (Get-Service -Name DiagTrack -ErrorAction SilentlyContinue) { Set-Service -Name DiagTrack -StartupType Automatic }
    $svcWas = (Get-Service -Name DiagTrack -ErrorAction SilentlyContinue).StartType

    $ids = 'sys.temp.user,exp.runmru,ads.suggestions,startup.*,task.*,net.hosts,app.vlc.history,app.handbrake.history,browser.edge.cache,browser.firefox.cache,exp.shortcuts.broken,sys.recyclebin.user,ads.diagtrack,net.dns'
    $state = {
        [ordered]@{
            old = [IO.File]::Exists($old); new = [IO.File]::Exists($new); mru = [string](Get-Value $mru 'a'); cdm = Get-Value $cdm 'SystemPaneSuggestionsEnabled'
            startup = $(if ($v = Get-Value $approved 'FettleE2E') { [string]$v[0] } else { 'enabled' }); task = [string](Get-ScheduledTask -TaskName 'FettleE2E').State; hosts = ([IO.File]::ReadAllText($hosts) -ceq $hostsText)
            vlc = ([IO.File]::ReadAllText($vlc) -ceq $vlcText); hb = ([IO.File]::ReadAllText($hb) -ceq $hbText); edge = [IO.File]::Exists((Join-Path $edge 'Cache\Cache_Data\f_000001'))
            firefox = [IO.File]::Exists((Join-Path $ffLocal 'cache2\entries\A1')); lnk = [IO.File]::Exists($lnk); svc = [string](Get-Service -Name DiagTrack -ErrorAction SilentlyContinue).StartType
        }
    }
    $s0 = & $state

    # --- dry run: the same items, nothing changes
    $r = Invoke-Fettle @('-Analyze', '-Include', $ids, '-LogRoot', $runs)
    $dry = Read-Report (Get-NewestRun 'analyze')
    Assert-E2e (((& $state) | ConvertTo-Json) -eq ($s0 | ConvertTo-Json)) 'the dry run changed nothing'

    # --- what destroys forensic artifacts is skipped until it is acknowledged
    $r = Invoke-Fettle @('-Run', '-Include', 'log.eventlogs,exp.runmru', '-Force', '-LogRoot', $runs)
    $rep = Read-Report (Get-NewestRun 'run')
    Assert-E2e (@($rep.items | Where-Object { $_.status -eq 'skipped' }).Count -eq 2 -and (Get-Value $mru 'a') -eq 'notepad\1') 'event logs and the Run history are not cleared without -AcknowledgeForensic'

    # --- real run
    $r = Invoke-Fettle @('-Run', '-Include', $ids, '-AcknowledgeForensic', '-Force', '-LogRoot', $runs)
    $dir = Get-NewestRun 'run'; $rep = Read-Report $dir
    Show-Problems $rep
    $by = @{}; foreach ($i in $rep.items) { $by[$i.id] = $i }
    $dryBy = @{}; foreach ($i in $dry.items) { $dryBy[$i.id] = $i }
    $s1 = & $state
    Assert-E2e (@($rep.items | Where-Object { $_.status -eq 'failed' }).Count -eq 0) "no item failed ($((@($rep.items) | Group-Object status | ForEach-Object { "$($_.Count) $($_.Name)" }) -join ', '))"
    Assert-E2e (-not $s1.old -and $s1.new) 'an old temp file is gone and a new one is kept'
    Assert-E2e (-not $s1.mru -and $s1.cdm -eq 0) 'the Run history is empty and the suggestion setting is off'
    Assert-E2e ($s1.startup -eq '3' -and (Get-Value $runKey 'FettleE2E')) 'the startup app is disabled, not deleted'
    Assert-E2e ($s1.task -eq 'Disabled') 'the scheduled task is disabled'
    Assert-E2e (-not $s1.hosts -and [IO.File]::ReadAllText($hosts) -notmatch 'fettle-e2e') 'the hosts file is reset'
    $vlcNow = [IO.File]::ReadAllText($vlc); $hbNow = [IO.File]::ReadAllText($hb)
    Assert-E2e ($vlcNow -notmatch 'secret' -and $vlcNow -match 'status-bar-visible=true') 'VLC forgets its recent files and keeps its settings'
    Assert-E2e ($hbNow -notmatch 'a\.mkv' -and $hbNow -match '"useDarkTheme": 1') 'HandBrake forgets its recent files and keeps its settings'
    Assert-E2e (-not $s1.edge -and [IO.File]::Exists((Join-Path $edge 'Bookmarks')) -and -not $s1.firefox -and [IO.File]::Exists((Join-Path $ffRoam 'Profiles\e2e.default\places.sqlite'))) 'browser caches are gone; bookmarks and history stay'
    Assert-E2e (-not $s1.lnk) 'the broken shortcut is moved away'
    if ($svcWas) { Assert-E2e ($s1.svc -eq 'Disabled') "the service is disabled (was $svcWas)" }
    foreach ($i in @('browser.edge.cache', 'browser.firefox.cache')) { Assert-E2e ([int64]$by[$i].bytes -gt 0 -and [int64]$by[$i].bytes -eq [int64]$dryBy[$i].bytes) "$i`: the dry run predicted what the run freed ($($by[$i].bytes) bytes)" }
    Assert-E2e (@((New-Object -ComObject Shell.Application).NameSpace(10).Items()).Count -eq 0 -and [int64]$by['sys.recyclebin.user'].files -ge 1) "the Recycle Bin is empty ($($by['sys.recyclebin.user'].files) item(s))"
    $ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'Application'; ProviderName = 'Fettle' } -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
    Assert-E2e ($ev -contains 1000 -and $ev -contains 1001) "the run wrote its events to the Application log ($(($ev | Sort-Object -Unique) -join ', '))"
    Test-ReportFiles $dir 'run'
    $writers = @((Get-Acl -LiteralPath $dir).Access | Where-Object { $_.AccessControlType -eq 'Allow' -and ($_.FileSystemRights -band [Security.AccessControl.FileSystemRights]'Write') -and $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -notin @('S-1-5-18', 'S-1-5-32-544') })
    Assert-E2e ($writers.Count -eq 0) "only administrators can change the run folder ($(@($writers | ForEach-Object { $_.IdentityReference }) -join ', '))"

    # --- reports afterwards
    $r = Invoke-Fettle @('-RunReport', '-LogRoot', $runs)
    Assert-E2e ($r.Code -eq 0 -and $r.Text -match 'Run of ' -and $r.Text -match 'Space freed: ' -and $r.Text.Contains((Join-Path $dir 'report.html'))) '-RunReport reports on the finished run'
    [IO.File]::Delete((Join-Path $dir 'report.html')); [IO.File]::Delete((Join-Path $dir 'report.csv'))
    $r = Invoke-Fettle @('-RunReport', '-RunFolder', $dir)
    $page = $(if ($r.Text -match 'Web page:\s+(\S.*)') { $Matches[1].Trim() })
    Assert-E2e ($r.Code -eq 0 -and $page -like '*\Fettle\reports\*' -and [IO.File]::Exists($page) -and [IO.File]::Exists((Join-Path (Split-Path $page) 'report.csv'))) "a run from an older version gets its report files too ($page)"

    # --- bug report: redacted
    $r = Invoke-Fettle @('-BugReport', '-LogRoot', $runs)
    $bug = $(if ($r.Text -match 'Bug report folder: (\S.*)') { $Matches[1].Trim() })
    Assert-E2e ($r.Code -eq 0 -and $bug -and (Test-Path -LiteralPath (Join-Path $bug 'BUG.md')) -and $r.Text -match 'Zip to attach') "-BugReport packages the run ($bug)"
    if ($bug) {
        $leaks = @(Get-ChildItem -LiteralPath $bug -File | Where-Object { $_.Extension -ne '.zip' } | Select-String -SimpleMatch -Pattern @($env:USERNAME, $env:COMPUTERNAME, [Security.Principal.WindowsIdentity]::GetCurrent().User.Value) | Select-Object -First 5)
        Assert-E2e ($leaks.Count -eq 0) "the bug report holds no user name, computer name or SID ($(@($leaks | ForEach-Object { $_.Filename + ':' + $_.LineNumber + ' ' + $_.Line.Trim().Substring(0, [Math]::Min(120, $_.Line.Trim().Length)) }) -join ' | '))"
    }

    # --- undo
    $r = Invoke-Fettle @('-Restore', $dir, '-LogRoot', $runs)
    $s2 = & $state
    Assert-E2e ($r.Code -eq 0) "-Restore exits 0 ($(($r.Text -split "`n" | Select-Object -Last 2) -join ' '))"
    foreach ($k in @('mru', 'cdm', 'startup', 'task', 'hosts', 'vlc', 'hb', 'lnk', 'svc')) { Assert-E2e ([string]$s2[$k] -eq [string]$s0[$k]) "undo puts back: $k (now '$($s2[$k])', was '$($s0[$k])')" }

    # --- TEMP set to somewhere else in the user's environment, which an elevated run must not follow blindly
    $wasTemp = $env:TEMP; $wasTmp = $env:TMP
    $theirs = Join-Path $env:ProgramFiles 'fettle-e2e'; Set-TextFile (Join-Path $theirs 'app.dat') 'keep'
    foreach ($t in @('Q:\fettle-not-there', $theirs)) {
        try {
            $env:TEMP = $t; $env:TMP = $t
            $r = Invoke-Fettle @('-Run', '-Include', 'sys.temp.user', '-AgeHours', '0', '-Force', '-LogRoot', $runs)
        } finally { $env:TEMP = $wasTemp; $env:TMP = $wasTmp }
        $said = $r.Text + "`n" + [IO.File]::ReadAllText((Join-Path (Get-NewestRun 'run') 'fettle.log'))
        $ok = $r.Code -le 1 -and $said -notmatch 'helper is unavailable' -and $said -match 'is used instead'
        Assert-E2e $ok "TEMP=$t`: the standard folder is used, with the safe deletes (exit $($r.Code))"
        if (-not $ok) { $said -split "`n" | Select-String 'TEMP|helper|WARN|ERROR|sys\.temp' | Select-Object -First 12 | ForEach-Object { Write-Host "      $_" } }
    }
    Assert-E2e ([IO.File]::Exists((Join-Path $theirs 'app.dat'))) 'and a folder only administrators can clean is left alone'

    # --- event logs, acknowledged: archived, then cleared
    $r = Invoke-Fettle @('-Run', '-Include', 'log.eventlogs', '-AcknowledgeForensic', '-Force', '-LogRoot', $runs)
    $dir = Get-NewestRun 'run'; $rep = Read-Report $dir
    Show-Problems $rep
    $evtx = @(Get-ChildItem -LiteralPath $dir -Recurse -Filter '*.evtx').Count
    Assert-E2e (@('done', 'partial') -contains $rep.items[0].status -and $evtx -gt 0) "event logs are archived before they are cleared ($evtx archives, $($rep.items[0].status))"
    $ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'Application'; ProviderName = 'Fettle'; Id = 1002 } -ErrorAction SilentlyContinue)
    Assert-E2e ($ev.Count -gt 0) 'clearing them writes event 1002 for defenders'
}

if ($Part -eq 'broad') {
    # Left out: DISM and SFC repairs, component cleanup and Disk Cleanup take many minutes and test Windows, not Fettle.
    $r = Invoke-Fettle @('-Run', '-Include', '*', '-Exclude', 'wu.*,rep.dism,rep.sfc,rep.store,rep.diskscan,sto.optimize,*.cleanmgr.*,feat.*', '-MaxRisk', 'low', '-Force', '-AcknowledgeForensic', '-LogRoot', $runs)
    $dir = Get-NewestRun 'run'; $rep = Read-Report $dir
    Show-Problems $rep
    Assert-E2e ($r.Code -le 1 -and @($rep.items).Count -gt 100) "a real run of every low-risk item finishes ($(@($rep.items).Count) items: $((@($rep.items) | Group-Object status | ForEach-Object { "$($_.Count) $($_.Name)" }) -join ', '))"
    Assert-E2e (@($rep.items | Where-Object { $_.status -eq 'failed' }).Count -eq 0) 'and none fails'
    Test-ReportFiles $dir 'broad run'
    $cert = (& (Join-Path $env:SystemRoot 'System32\certutil.exe') -urlcache 2>&1 | ForEach-Object { [string]$_ }) -join "`n"
    Assert-E2e ($cert -notmatch '(?m)^\s*(ldap|https?)://') 'the certificate cache is empty'
    $r = Invoke-Fettle @('-Restore', $dir, '-LogRoot', $runs)
    Assert-E2e ($r.Code -eq 0) "and all of it that can be undone is ($(($r.Text -split "`n" | Select-Object -Last 2) -join ' '))"
    if ($r.Code) { $r.Text -split "`n" | Select-String 'WARN|ERROR|failed' | Select-Object -First 20 | ForEach-Object { Write-Host "      $_" } }
}

if ($Part -eq 'window') {
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing, System.Windows.Forms
    Add-Type -Namespace E2e -Name Native -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);'
    [void][E2e.Native]::SetProcessDPIAware()
    $AE = [Windows.Automation.AutomationElement]
    Set-TextFile (Join-Path ([IO.Path]::GetTempPath()) 'fettle-e2e\window.tmp') ('w' * 60000)
    $mru = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\RunMRU'
    $null = New-Item -Path $mru -Force; Set-ItemProperty -LiteralPath $mru -Name 'a' -Value 'notepad\1'
    $log = Join-Path $Out 'window-out.txt'
    $p = Start-Process -FilePath $ps51 -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -LogRoot "{1}" -Theme Light -Include sys.temp.user,exp.runmru' -f $fettle, $runs) -PassThru -RedirectStandardOutput $log

    function Wait-For([scriptblock]$Test, [int]$Seconds, [string]$What) {
        $end = (Get-Date).AddSeconds($Seconds)
        while ((Get-Date) -lt $end) { try { $v = & $Test; if ($v) { return $v } } catch { }; if ($p.HasExited) { break }; Start-Sleep -Milliseconds 250 }
        Assert-E2e $false "$What (waited $Seconds s; the window's process $(if ($p.HasExited) { "exited with $($p.ExitCode)" } else { 'is running' }))"
        return $null
    }
    # The top-level windows of Fettle's process, dialogs and message boxes included, newest first.
    function Get-Windows { return @($AE::RootElement.FindAll('Descendants', (New-Object Windows.Automation.AndCondition((New-Object Windows.Automation.PropertyCondition($AE::ProcessIdProperty, $p.Id)), (New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, [Windows.Automation.ControlType]::Window)))))) }
    function Find-Id($Root, [string]$Id) { return $Root.FindFirst('Descendants', (New-Object Windows.Automation.PropertyCondition($AE::AutomationIdProperty, $Id))) }
    function Find-Name($Root, [string]$Name) { return $Root.FindFirst('Descendants', (New-Object Windows.Automation.PropertyCondition($AE::NameProperty, $Name))) }
    function Push-Button($El) { $El.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke() }
    function Get-Texts($Root) { return @($Root.FindAll('Descendants', (New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, [Windows.Automation.ControlType]::Text))) | ForEach-Object { $_.Current.Name }) }
    # Every name in a window, whatever its kind: this client sees the text and buttons of a native message box as panes.
    function Get-Names($Root) { return @($Root.FindAll('Descendants', [Windows.Automation.Condition]::TrueCondition) | ForEach-Object { $_.Current.Name }) }
    function Save-Shot($Win, [string]$Name) {
        try {
            [void][E2e.Native]::SetForegroundWindow([IntPtr]$Win.Current.NativeWindowHandle); Start-Sleep -Milliseconds 500
            $b = $Win.Current.BoundingRectangle
            $bmp = New-Object Drawing.Bitmap ([int]$b.Width), ([int]$b.Height); $gr = [Drawing.Graphics]::FromImage($bmp)
            $gr.CopyFromScreen([int]$b.X, [int]$b.Y, 0, 0, $bmp.Size); $bmp.Save((Join-Path $Out "$Name.png")); $gr.Dispose(); $bmp.Dispose()
        } catch { Write-Host "      no screenshot ${Name}: $($_.Exception.Message)" }
    }

    $main = Wait-For { @(Get-Windows | Where-Object { Find-Id $_ 'BtnRunReport' })[0] } 90 'the window opens'
    if ($main) {
        $idle = { (Find-Id $main 'BtnAnalyze').Current.IsEnabled }
        $status = { (Find-Id $main 'TxtStatus').Current.Name }
        $null = Wait-For { (& $idle) -and (& $status) -match 'Measure space finished' } 240 'the window checks the PC and measures it'
        Assert-E2e ((& $status) -match 'Ready\..*Measure space finished') "the window opened and measured ($(& $status))"
        Assert-E2e ((Find-Id $main 'TxtSelCount').Current.Name -match '^2 ') "-Include sets the first selection ($((Find-Id $main 'TxtSelCount').Current.Name))"
        $main.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).SetWindowVisualState('Maximized')
        Save-Shot $main '1-open'

        Push-Button (Find-Id $main 'BtnRunReport')
        Assert-E2e ([bool](Wait-For { @(Get-Texts $main) -match 'nothing to report yet' } 10 'Run report before a run answers')) 'Run report before any run says there is nothing yet'

        Push-Button (Find-Id $main 'BtnAnalyze')
        $null = Wait-For { (& $idle) -and (& $status) -match '^Analyze finished' } 120 'Analyze finishes'
        Push-Button (Find-Id $main 'BtnRunReport')
        Assert-E2e ([bool](Wait-For { @(Get-Texts $main) -match '^Dry run of ' } 10 'the dry run report shows')) 'Run report shows what Analyze found'
        Assert-E2e ($null -ne (Get-Value $mru 'a')) 'Analyze in the window changed nothing'
        Save-Shot $main '2-dry-run-report'

        Push-Button (Find-Id $main 'BtnRun')
        # One box to confirm, and one for the item that destroys forensic artifacts: OK, then Yes. They are native message
        # boxes, whose buttons this client cannot press; the box takes its button's number (WM_COMMAND, IDOK 1, IDYES 6).
        foreach ($b in @(@('Run 2 item', 1), @('forensic artifacts', 6))) {
            $box = Wait-For { foreach ($w in @(Get-Windows)) { if ($w.Current.ClassName -eq '#32770' -and @(Get-Names $w) -match $b[0]) { return $w } } } 20 "the box that says '$($b[0])'"
            if ($box) { Save-Shot $box "2-box-$($b[1])"; [void][E2e.Native]::PostMessage([IntPtr]$box.Current.NativeWindowHandle, 0x111, [IntPtr]$b[1], [IntPtr]::Zero) }
            else { Get-Windows | ForEach-Object { Write-Host "      window '$($_.Current.Name)' $($_.Current.ClassName): $((Get-Names $_ | Select-Object -First 6) -join ' | ')" }; Stop-Process -Id $p.Id -Force; break }
        }
    }
    if ($main -and -not $p.HasExited) {
        $null = Wait-For { (& $idle) -and (& $status) -match '^Run finished' } 120 'the run finishes'
        Assert-E2e ((& $status) -match '^Run finished: 2 item') "the run finished ($(& $status))"
        Assert-E2e ($null -eq (Get-Value $mru 'a')) 'the run cleared the Run history'
        $texts = @(Get-Texts $main)
        Assert-E2e ([bool]($texts -match '^Run of ') -and [bool]($texts -match '^Space freed: ')) 'after a run the panel reports what it did'
        Assert-E2e (($null -ne (Find-Name $main 'Copy')) -and ($null -ne (Find-Name $main 'Save as CSV...')) -and ($null -ne (Find-Name $main 'Open web page'))) 'the run report can be copied, saved and opened'
        Save-Shot $main '3-run-report'
        Push-Button (Find-Name $main 'Copy')
        Assert-E2e ([bool](Wait-For { @(Get-Texts $main) -match '^Copied 2 rows' } 10 'Copy answers')) 'Copy puts the run report on the clipboard'

        foreach ($d in @(@('BtnSettings', 'BtnSettingsCancel', '4-settings'), @('BtnAbout', 'BtnAboutClose', '5-about'))) {
            Push-Button (Find-Id $main $d[0])
            $close = Wait-For { Find-Id $main $d[1] } 20 "$($d[0]) opens its dialog"
            if ($close) {
                Save-Shot (@(Get-Windows | Where-Object { $_.Current.NativeWindowHandle -ne $main.Current.NativeWindowHandle })[0]) $d[2]
                Push-Button $close
                Assert-E2e ([bool](Wait-For { -not (Find-Id $main $d[1]) } 20 "$($d[0]) closes")) "$($d[0]) opens and closes"
            }
        }
        [void][E2e.Native]::PostMessage([IntPtr]$main.Current.NativeWindowHandle, 0x10, [IntPtr]::Zero, [IntPtr]::Zero)   # WM_CLOSE
        Assert-E2e ($p.WaitForExit(30000)) 'the window closes'
        Test-ReportFiles (Get-NewestRun 'run') 'window run'
        Copy-Item -LiteralPath (Join-Path (Get-NewestRun 'run') 'report.html') -Destination (Join-Path $Out 'window-run-report.html')
    }
    if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
    if ($script:Fail -and (Test-Path -LiteralPath $log)) { Get-Content -LiteralPath $log | Select-Object -Last 30 }
}

Write-Host ''
Write-Host ('{0}: {1} passed, {2} failed' -f $Part, $script:Pass, $script:Fail)
if ($script:Fail) { exit 1 } else { exit 0 }
