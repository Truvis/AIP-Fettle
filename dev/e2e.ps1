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
      options  the switches the others do not use, community rules, an own catalog, files in use
      system   the resets and repairs that change Windows itself, and their undo
      removals an app, a program, features and capabilities, removed for real
      account  Fettle elevated as another account than the one signed in: what it writes must be within that one's reach
      window   the window through UI Automation: analyze, run, run report, Settings, About
      controls every other button and list of the window: presets, filter, Cancel, themes, community rules, undo

.EXAMPLE
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File dev\e2e.ps1 -Part run -Disposable
#>
param(
    [Parameter(Mandatory = $true)][ValidateSet('modes', 'run', 'broad', 'options', 'system', 'removals', 'account', 'window', 'controls')][string]$Part,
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
# An error in the script itself: say where, which 5.1 does not for a script started with -File.
trap { Write-Host "FAIL  the test script stopped at line $($_.InvocationInfo.ScriptLineNumber): $($_.Exception.Message) $($_.InvocationInfo.Line.Trim())"; if ($p -and -not $p.HasExited) { Stop-Process -Id $p.Id -Force }; exit 1 }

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
    $less = @{}; foreach ($i in @($rep.items)) { $less[[string]$i.id] = [int64]$i.bytes - [int64]$i.inTotal }
    $sum = [int64]0; foreach ($r in $csv) { $sum += [int64]$r.Bytes - $less[[string]$r.Id] }
    Assert-E2e ($csv.Count -eq @($rep.items).Count -and $sum -eq [int64]$rep.bytes) "$What`: report.csv has every item and the same total ($($csv.Count) items, $sum bytes)"
    Assert-E2e ($html.Contains('</html>') -and ([regex]::Matches($html, '<div class="id">')).Count -eq @($rep.items).Count) "$What`: report.html has every item"
}

if ($Part -eq 'modes') {
    $r = Invoke-Fettle @('-About'); Assert-E2e ($r.Code -eq 0 -and $r.Text -match 'SHA-256') '-About'
    $r = Invoke-Fettle @('-Doctor'); Assert-E2e ($r.Code -eq 0 -and $r.Text -match '0 problem\(s\)' -and $r.Text -match 'Registry changes made from here reach Windows') '-Doctor finds no problem on a fresh machine'
    $r = Invoke-Fettle @('-RunReport', '-LogRoot', $runs); Assert-E2e ($r.Code -eq 2 -and $r.Text -match 'no finished run') '-RunReport before any run says there is none'
    $r = Invoke-Fettle @('-List', '-MaxRisk', 'low'); Assert-E2e ($r.Code -eq 0 -and $r.Text -match 'sys\.temp\.user') '-List'
    $r = Invoke-Fettle @('-List', '-All', '-Category', 'Debloat*'); Assert-E2e ($r.Code -eq 0 -and $r.Text -match 'n/a: ') '-List -All gives the reasons'
    $csvPath = Join-Path $Out 'catalog.csv'
    $r = Invoke-Fettle @('-ExportCatalog', $csvPath); Assert-E2e ($r.Code -eq 0 -and @(Import-Csv -LiteralPath $csvPath).Count -ge 476) '-ExportCatalog writes every item'
    $r = Invoke-Fettle @('-ExportCatalog', $csvPath, '-Force'); Assert-E2e ($r.Code -eq 0) '-Force is taken where there is nothing to ask'
    # Without the mark at its start, Excel reads the file in the PC's own code page (1.14.1).
    Assert-E2e ((([IO.File]::ReadAllBytes($csvPath))[0..2] -join ',') -eq '239,187,191') 'the catalog file says that it is UTF-8'
    foreach ($bad in @(@('-Run', '-Analyze'), @('-RunReport', '-BugReport'), @('-List', '-RunFolder', 'C:\x'), @('-Analyze', '-Exclude', 'no.such.item'), @('-Analyze', '-Include', 'no.such.item'), @('-Restore', 'C:\no\such\run'), @('-Analyze', '-CatalogPath', 'C:\no\such.json'))) {
        $r = Invoke-Fettle ($bad + $(if (@('-Run', '-RunReport') -notcontains $bad[0]) { @('-LogRoot', $runs) })); Assert-E2e ($r.Code -eq 2) "a wrong command line exits 2: $($bad -join ' ')"
    }
    # 1.14.1: a value left empty, a switch the mode does not use, and a folder that cannot be one, each with its reason. They
    # were passed over before, so a run could do other things than the command line said. A blank stands for an empty value:
    # Windows PowerShell 5.1 drops an empty argument when it starts a program.
    foreach ($bad in @(@('without a value', '-Analyze', '-Include', ' '), @('without a value', '-Analyze', '-Preset', 'safe', '-Exclude', ' '), @('without a value', '-Analyze', '-LogRoot', ' '),
            @('does not apply to this mode', '-About', '-Include', 'sys.temp.user'), @('does not apply to this mode', '-Doctor', '-AgeHours', '5'),
            @('only apply to -Run, -Analyze and the window', '-List', '-DeleteAtRestart'), @('not a folder path', '-Analyze', '-LogRoot', 'a|b'), @('run folder', '-Analyze', '-Include', 'sys.temp.user', '-LogRoot', "$env:SystemRoot\win.ini\x"))) {
        $r = Invoke-Fettle $bad[1..($bad.Count - 1)]
        Assert-E2e ($r.Code -eq 2 -and ($r.Text -replace '\s+', ' ') -match [regex]::Escape($bad[0])) "a wrong command line exits 2 and says why: $($bad[1..($bad.Count - 1)] -join ' ')"
    }
    # Allowed, and said that they do nothing here or that a run would skip something.
    $r = Invoke-Fettle @('-Analyze', '-Include', 'log.eventlogs', '-CloseLockingApps', '-DeleteAtRestart', '-LogRoot', $runs)
    $said = $r.Text -replace '\s+', ' '
    Assert-E2e ($r.Code -eq 0 -and $said -match 'act only with -Run' -and $said -match 'skips them without -AcknowledgeForensic') 'a dry run says which switches act only with -Run, and what a run would skip'
    $before = @(Get-ChildItem -LiteralPath ([IO.Path]::GetTempPath()) -Force).Count
    $r = Invoke-Fettle @('-Analyze', '-Include', '*', '-AcknowledgeForensic', '-LogRoot', $runs)
    $dir = Get-NewestRun 'analyze'; $rep = Read-Report $dir
    Show-Problems $rep
    Assert-E2e (@($rep.items | Where-Object { $_.status -eq 'failed' }).Count -eq 0) "a dry run of every item fails on none ($(@($rep.items).Count) items: $((@($rep.items) | Group-Object status | ForEach-Object { "$($_.Count) $($_.Name)" }) -join ', '))"
    Assert-E2e ($rep.mode -eq 'analyze' -and @(Get-ChildItem -LiteralPath ([IO.Path]::GetTempPath()) -Force).Count -ge $before) 'a dry run deletes nothing in the temp folder'
    Assert-E2e (-not (Test-Path -LiteralPath (Join-Path $dir 'journal.json')) -or @((Get-Content -LiteralPath (Join-Path $dir 'journal.json') -Raw | ConvertFrom-Json).entries).Count -eq 0) 'a dry run journals no change'
    Test-ReportFiles $dir 'dry run'
    $one = @($rep.items | Where-Object { $_.id -eq 'sys.temp.user' })[0]; $all = @($rep.items | Where-Object { $_.id -eq 'sys.temp.allusers' })[0]
    Assert-E2e ([int64]$one.bytes -gt 0 -and [int64]$one.inTotal + [int64]$all.inTotal -eq [Math]::Max([int64]$one.bytes, [int64]$all.bytes)) "a dry run counts the user's temp folder once ($($one.inTotal) and $($all.inTotal) in the total, of $($one.bytes) and $($all.bytes) bytes)"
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

# A run of some items, its report by item id, and a line for each that did not end well.
function Invoke-Items([string]$Ids, [string[]]$More = @()) {
    $r = Invoke-Fettle (@('-Run', '-Include', $Ids, '-Force', '-LogRoot', $runs) + $More)
    $dir = Get-NewestRun 'run'; $rep = Read-Report $dir
    Show-Problems $rep
    $by = @{}; foreach ($i in $rep.items) { $by[[string]$i.id] = $i }
    return [pscustomobject]@{ Code = $r.Code; Text = $r.Text; Dir = $dir; Report = $rep; By = $by; Log = [IO.File]::ReadAllText((Join-Path $dir 'fettle.log')) }
}
# What a result says, for a failed check.
function Format-Item($I) { return $(if ($I) { "$($I.status) $($I.reason) $((@($I.messages) | Select-Object -First 3) -join ' | ')" } else { 'not in the report' }) }

if ($Part -eq 'options') {
    # --- community rules: one that cleans, one that reaches into System32
    $app = Join-Path $env:LOCALAPPDATA 'FettleE2E'
    Set-TextFile (Join-Path $app 'Cache\deep\a.tmp') ('c' * 3000); Set-TextFile (Join-Path $app 'Cache\keep.dat') 'keep'
    $null = New-Item -Path 'HKCU:\Software\FettleE2E\Recent' -Force; Set-ItemProperty -LiteralPath 'HKCU:\Software\FettleE2E\Recent' -Name 'f1' -Value 'C:\secret.txt'
    $bait = Join-Path $env:SystemRoot 'System32\fettle-e2e.log'; Set-TextFile $bait 'keep'
    $ini = Join-Path $Out 'winapp2.ini'
    [IO.File]::WriteAllText($ini, "; Version: 261223`r`n; # of entries: 2`r`n`r`n[E2E App *]`r`nLangSecRef=3021`r`nDetect=HKCU\Software\FettleE2E`r`nDefault=False`r`nFileKey1=%LocalAppData%\FettleE2E\Cache|*.tmp|RECURSE`r`nRegKey1=HKCU\Software\FettleE2E\Recent`r`n`r`n[E2E Bad *]`r`nLangSecRef=3021`r`nDetect=HKCU\Software\FettleE2E`r`nDefault=False`r`nFileKey1=%WinDir%\System32|fettle-e2e.log`r`n")
    $r = Invoke-Fettle @('-List', '-Winapp2', $ini, '-Category', 'winapp2*'); Assert-E2e ($r.Code -eq 0 -and $r.Text -match 'E2E App') '-Winapp2 lists the community rules'
    $x = Invoke-Items 'winapp2.*' @('-Winapp2', $ini)
    $good = @($x.Report.items | Where-Object { $_.name -like 'E2E App*' })[0]; $bad = @($x.Report.items | Where-Object { $_.name -like 'E2E Bad*' })[0]
    Assert-E2e ($good.status -eq 'done' -and -not (Test-Path -LiteralPath (Join-Path $app 'Cache\deep\a.tmp')) -and (Test-Path -LiteralPath (Join-Path $app 'Cache\keep.dat')) -and -not (Test-Path -LiteralPath 'HKCU:\Software\FettleE2E\Recent')) "a community rule cleans what it names, and nothing else ($(Format-Item $good))"
    Assert-E2e ([IO.File]::Exists($bait) -and $bad.status -ne 'done') "a community rule cannot reach into System32 ($(Format-Item $bad))"
    # The same temp files by a catalog item and two community rules: once in the total.
    [IO.File]::WriteAllText($ini, "; Version: 261223`r`n; # of entries: 1`r`n`r`n[E2E Temp *]`r`nLangSecRef=3021`r`nDetect=HKCU\Software`r`nDefault=False`r`nFileKey1=%Temp%|*|RECURSE`r`nFileKey2=%Temp%|*.tmp|RECURSE`r`n")
    Set-TextFile (Join-Path ([IO.Path]::GetTempPath()) 'fettle-e2e\both.tmp') ('b' * 5000)
    $r = Invoke-Fettle @('-Analyze', '-Include', 'sys.temp.user,winapp2.*', '-Winapp2', $ini, '-LogRoot', $runs); $rep = Read-Report (Get-NewestRun 'analyze')
    $big = [int64](@($rep.items | Measure-Object -Property bytes -Maximum)[0].Maximum)
    Assert-E2e (@($rep.items | Where-Object { $_.bytes -gt 0 }).Count -eq 2 -and [int64]$rep.bytes -eq $big) "files that a community rule and an item clean are in the total once ($($rep.bytes) of $((@($rep.items | ForEach-Object { $_.bytes })) -join ' and '))"
    $r = Invoke-Fettle @('-Restore', $x.Dir, '-LogRoot', $runs)
    Assert-E2e ($r.Code -eq 0 -and (Get-Value 'HKCU:\Software\FettleE2E\Recent' 'f1') -eq 'C:\secret.txt') 'undo puts back the registry key a community rule removed'

    # --- an own catalog can change the items, not what they may touch
    $json = [regex]::Match([IO.File]::ReadAllText($fettle), "(?s)\`$script:FettleCatalogJson = @'\r?\n(.*?)\r?\n'@").Groups[1].Value
    $cat = $json | ConvertFrom-Json
    $svc = @($cat.items | Where-Object { $_.id -eq 'ads.diagtrack' })[0]; $cmd = @($cat.items | Where-Object { $_.id -eq 'net.arp' })[0]; $ok = @($cat.items | Where-Object { $_.id -eq 'net.dns' })[0]
    $svc.detect = $null; foreach ($a in $svc.actions) { if ($a.type -eq 'service') { $a.name = 'Spooler' } }
    $cmd.actions[0].args = 'interface ip delete arpcache & calc'
    $cat.items = @($svc, $cmd, $ok)
    $own = Join-Path $Out 'own.json'; [IO.File]::WriteAllText($own, ($cat | ConvertTo-Json -Depth 14))
    $spool = (Get-Service -Name Spooler).StartType
    $x = Invoke-Items 'ads.diagtrack,net.arp,net.dns' @('-CatalogPath', $own)
    Assert-E2e ((Get-Service -Name Spooler).StartType -eq $spool -and (@($x.By['ads.diagtrack'].messages) -join ' ') -match 'service-not-allowlisted') "an own catalog cannot switch off another service ($(Format-Item $x.By['ads.diagtrack']))"
    Assert-E2e ($x.By['net.arp'].status -ne 'done' -and [int]$x.By['net.arp'].refused -ge 1) "nor run another command ($(Format-Item $x.By['net.arp']))"
    Assert-E2e ($x.By['net.dns'].status -eq 'done') "and what it may do still works ($(Format-Item $x.By['net.dns']))"

    # --- presets, and the safety copies switched off
    foreach ($p in @('safe', 'deep', 'privacy', 'debloat', 'network', 'repair')) {
        $r = Invoke-Fettle @('-Analyze', '-Preset', $p, '-AcknowledgeForensic', '-LogRoot', $runs)
        $rep = Read-Report (Get-NewestRun 'analyze')
        Assert-E2e ($r.Code -eq 0 -and @($rep.items).Count -gt 0 -and @($rep.items | Where-Object { $_.status -eq 'failed' }).Count -eq 0) "-Preset $p ($(@($rep.items).Count) items)"
    }
    $r = Invoke-Fettle @('-Analyze', '-Preset', 'deep', '-MaxRisk', 'safe', '-LogRoot', $runs); $rep = Read-Report (Get-NewestRun 'analyze')
    Assert-E2e (@($rep.items | Where-Object { $_.risk -ne 'safe' }).Count -eq 0) '-MaxRisk is applied last'
    $mru = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\RunMRU'
    $null = New-Item -Path $mru -Force; Set-ItemProperty -LiteralPath $mru -Name 'a' -Value 'notepad\1'; Set-ItemProperty -LiteralPath $mru -Name 'MRUList' -Value 'a'
    $x = Invoke-Items 'exp.runmru' @('-AcknowledgeForensic', '-NoRegistryBackup')
    Assert-E2e ($null -eq (Get-Value $mru 'a') -and @(Get-ChildItem -LiteralPath $x.Dir -Recurse -Filter '*.reg').Count -eq 0) '-NoRegistryBackup makes no export'
    $x = Invoke-Items 'log.eventlogs' @('-AcknowledgeForensic', '-NoEventLogArchive')
    Assert-E2e (@(Get-ChildItem -LiteralPath $x.Dir -Recurse -Filter '*.evtx').Count -eq 0 -and @('done', 'partial') -contains $x.By['log.eventlogs'].status) '-NoEventLogArchive makes no archive'
    $loud = Invoke-Fettle @('-Analyze', '-Preset', 'safe', '-LogRoot', $runs); $quiet = Invoke-Fettle @('-Analyze', '-Preset', 'safe', '-Quiet', '-LogRoot', $runs)
    Assert-E2e ($quiet.Code -eq 0 -and $quiet.Text.Length -lt $loud.Text.Length) "-Quiet prints less ($($quiet.Text.Length) characters, not $($loud.Text.Length))"

    # --- PowerShell 7
    $p7 = (Get-Command pwsh.exe -ErrorAction SilentlyContinue).Source
    if ($p7) {
        $a = (& $p7 -NoProfile -File $fettle -About 2>&1 | ForEach-Object { [string]$_ }) -join "`n"
        $n = (& $p7 -NoProfile -File $fettle -About -NoRelaunch 2>&1 | ForEach-Object { [string]$_ }) -join "`n"
        Assert-E2e ($a -match 'PowerShell\s+PowerShell 5\.1' -and $n -match 'PowerShell\s+PowerShell 7') 'from PowerShell 7 it goes on in 5.1, and stays with -NoRelaunch'
    } else { Assert-E2e $false 'PowerShell 7 is there to test with' }

    # --- a browser that is running
    $edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe" | Where-Object { [IO.File]::Exists($_) })[0]
    if ($edge) {
        $null = Start-Process -FilePath $edge -ArgumentList '--no-first-run about:blank' -PassThru; Start-Sleep -Seconds 6
        $f = Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\User Data\Default\Cache\Cache_Data\f_e2e'; Set-TextFile $f 'x'
        $x = Invoke-Items 'browser.edge.cache'
        Assert-E2e ($x.By['browser.edge.cache'].status -eq 'skipped' -and [IO.File]::Exists($f) -and @(Get-Process -Name msedge -ErrorAction SilentlyContinue).Count) "a running browser is left alone ($(Format-Item $x.By['browser.edge.cache']))"
        $x = Invoke-Items 'browser.edge.cache' @('-CloseApps')
        Assert-E2e (@('done', 'partial') -contains $x.By['browser.edge.cache'].status -and -not [IO.File]::Exists($f)) "-CloseApps closes it and cleans ($(Format-Item $x.By['browser.edge.cache']))"
    } else { Assert-E2e $false 'Microsoft Edge is there to test with' }

    # --- files in use: a program with a window that holds one, and a file only administrators can change
    $exe = Join-Path $Out 'holder.exe'
    Add-Type -OutputType WindowsApplication -OutputAssembly $exe -ReferencedAssemblies System.Windows.Forms -TypeDefinition 'using System; using System.IO; using System.Windows.Forms; static class P { [STAThread] static void Main(string[] a) { using (var f = new FileStream(a[0], FileMode.Open, FileAccess.ReadWrite, FileShare.None)) { Application.Run(new Form { Text = "Fettle e2e holder" }); } } }'
    $held = Join-Path ([IO.Path]::GetTempPath()) 'fettle-e2e\held.tmp'; Set-TextFile $held 'held'
    $p = Start-Process -FilePath $exe -ArgumentList ('"{0}"' -f $held) -PassThru; Start-Sleep -Seconds 3
    $x = Invoke-Items 'sys.temp.user'
    Assert-E2e ([IO.File]::Exists($held) -and -not $p.HasExited -and ((@($x.By['sys.temp.user'].lockedBy) -join ' ') + (@($x.By['sys.temp.user'].messages) -join ' ')) -match 'holder') "a file in use stays, and the report names who holds it ($(Format-Item $x.By['sys.temp.user']))"
    $x = Invoke-Items 'sys.temp.user' @('-CloseLockingApps')
    Assert-E2e (-not [IO.File]::Exists($held) -and $p.WaitForExit(5000)) "-CloseLockingApps asks the program to close and deletes the file ($(Format-Item $x.By['sys.temp.user']))"
    if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
    # On the hosted machines the account that built the image owns these folders, and Fettle rightly queues nothing there:
    # first that, then with the permissions Windows gives them.
    $cbs = Join-Path $env:SystemRoot 'Logs\CBS\fettle-e2e.log'; Set-TextFile $cbs 'held'
    $h = [IO.File]::Open($cbs, 'Open', 'ReadWrite', 'None')
    $null = & icacls.exe (Join-Path $env:SystemRoot 'Logs\CBS') /grant '*S-1-5-32-545:(M)'
    try { $x = Invoke-Items 'log.cbs' @('-DeleteAtRestart') } finally { $h.Dispose() }
    Assert-E2e ([int]$x.By['log.cbs'].queued -eq 0 -and (@($x.By['log.cbs'].messages) -join ' ') -match 'not queued') "-DeleteAtRestart queues nothing where others can change the folder ($(Format-Item $x.By['log.cbs']))"
    foreach ($f in @('Logs', 'Logs\CBS')) { $null = & icacls.exe (Join-Path $env:SystemRoot $f) /setowner '*S-1-5-32-544'; $null = & icacls.exe (Join-Path $env:SystemRoot $f) /remove:g $env:USERNAME; $null = & icacls.exe (Join-Path $env:SystemRoot $f) /remove:g '*S-1-5-32-545' }
    $h = [IO.File]::Open($cbs, 'Open', 'ReadWrite', 'None')
    try { $x = Invoke-Items 'log.cbs' @('-DeleteAtRestart') } finally { $h.Dispose() }
    $pend = @((Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager' -Name PendingFileRenameOperations -ErrorAction SilentlyContinue).PendingFileRenameOperations)
    $queued = [IO.File]::Exists($cbs) -and ($pend -join '|') -match 'fettle-e2e\.log' -and [int]$x.By['log.cbs'].queued -ge 1
    Assert-E2e $queued "-DeleteAtRestart queues a file in use ($(Format-Item $x.By['log.cbs']))"
    if (-not $queued) { foreach ($f in @($cbs, (Join-Path $env:SystemRoot 'Logs\CBS\CBS.log'), (Join-Path $env:SystemRoot 'Logs\CBS'), (Join-Path $env:SystemRoot 'Logs'), $env:SystemRoot, "$env:SystemDrive\")) { $acl = Get-Acl -LiteralPath $f; Write-Host "      $f owner $($acl.Owner): $((@($acl.Access | ForEach-Object { "$($_.IdentityReference) $($_.AccessControlType) $([int]$_.FileSystemRights) $($_.PropagationFlags)" })) -join '; ')" } }
}

if ($Part -eq 'system') {
    # --- Local Group Policy: a policy file as gpedit writes it, moved away and put back
    $gp = Join-Path $env:SystemRoot 'System32\GroupPolicy'; $pol = Join-Path $gp 'Machine\Registry.pol'
    $u = [Text.Encoding]::Unicode
    $bytes = [byte[]](0x50, 0x52, 0x65, 0x67, 1, 0, 0, 0) + $u.GetBytes("[Software\Policies\FettleE2E`0;x`0;") + [byte[]](4, 0, 0, 0) + $u.GetBytes(';') + [byte[]](4, 0, 0, 0) + $u.GetBytes(';') + [byte[]](1, 0, 0, 0) + $u.GetBytes(']')
    [void][IO.Directory]::CreateDirectory((Split-Path $pol)); [IO.File]::WriteAllBytes($pol, $bytes)
    $x = Invoke-Items 'rep.localgpo'
    Assert-E2e ($x.By['rep.localgpo'].status -eq 'done' -and -not [IO.File]::Exists($pol)) "Local Group Policy is reset ($(Format-Item $x.By['rep.localgpo']))"
    $r = Invoke-Fettle @('-Restore', $x.Dir, '-LogRoot', $runs)
    Assert-E2e ($r.Code -eq 0 -and [IO.File]::Exists($pol) -and [Convert]::ToBase64String([IO.File]::ReadAllBytes($pol)) -eq [Convert]::ToBase64String($bytes)) 'undo puts the policy file back, byte for byte'
    [IO.File]::Delete($pol)

    # --- page file: automatic, and back
    $cs = { Get-CimInstance -ClassName Win32_ComputerSystem }
    if ((& $cs).AutomaticManagedPagefile) { Set-CimInstance -InputObject (& $cs) -Property @{ AutomaticManagedPagefile = $false } }
    $mm = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management'; $was = @((Get-ItemProperty -LiteralPath $mm).PagingFiles) -join '|'
    $x = Invoke-Items 'rep.pagefile'
    Assert-E2e ((& $cs).AutomaticManagedPagefile) "the page file is managed by Windows ($(Format-Item $x.By['rep.pagefile']))"
    $r = Invoke-Fettle @('-Restore', $x.Dir, '-LogRoot', $runs)
    Assert-E2e ($r.Code -eq 0 -and -not (& $cs).AutomaticManagedPagefile -and (@((Get-ItemProperty -LiteralPath $mm).PagingFiles) -join '|') -eq $was) "undo puts the page file setting back ($was)"

    # --- Windows Update folders: renamed, and back
    $sd = Join-Path $env:SystemRoot 'SoftwareDistribution'; [void][IO.Directory]::CreateDirectory((Join-Path $sd 'Download')); Set-TextFile (Join-Path $sd 'Download\fettle-e2e.txt') 'x'
    $x = Invoke-Items 'wu.reset'
    Assert-E2e ($x.By['wu.reset'].status -eq 'done' -and -not [IO.File]::Exists((Join-Path $sd 'Download\fettle-e2e.txt')) -and (Get-Service cryptsvc).Status -eq 'Running') "Windows Update is reset, and its services run again ($(Format-Item $x.By['wu.reset']))"
    $r = Invoke-Fettle @('-Restore', $x.Dir, '-LogRoot', $runs)
    $left = @(Get-ChildItem -LiteralPath $sd, (Join-Path $env:SystemRoot 'System32') -Directory -Filter '*.fettle-*' | ForEach-Object { $_.Name })
    Assert-E2e ($r.Code -eq 0 -and [IO.File]::Exists((Join-Path $sd 'Download\fettle-e2e.txt')) -and (Get-Service cryptsvc).Status -eq 'Running') "undo puts every folder back, though Windows made new ones (exit $($r.Code); $(($r.Text -split "`n" | Select-Object -Last 1)); set aside: $($left -join ', '))"

    # --- saved credentials
    $null = & cmdkey.exe /generic:fettle-e2e /user:u /pass:p
    $x = Invoke-Items 'exp.credentials'
    Assert-E2e (((& cmdkey.exe /list) -join ' ') -notmatch 'fettle-e2e') "saved credentials are cleared ($(Format-Item $x.By['exp.credentials']))"

    # --- shadow copies: all but the newest, then all
    $count = { @(Get-CimInstance -ClassName Win32_ShadowCopy | Where-Object { $_.ClientAccessible }).Count }
    foreach ($n in 1..2) { $null = Invoke-CimMethod -ClassName Win32_ShadowCopy -MethodName Create -Arguments @{ Volume = "$env:SystemDrive\"; Context = 'ClientAccessible' } }
    $n0 = & $count
    $x = Invoke-Items 'sto.restorepoints.old' @('-AcknowledgeForensic'); $n1 = & $count
    $y = Invoke-Items 'sto.restorepoints.all' @('-AcknowledgeForensic'); $n2 = & $count
    Assert-E2e ($n0 -ge 2 -and $n1 -eq 1 -and $n2 -eq 0) "shadow copies: $n0, then the newest one ($n1), then none ($n2)"

    # --- the other repairs and resets. Left out: what cuts the network (net.reset, winsock, tcpip), wipes, DISM and SFC.
    foreach ($set in @(@('network', 'net.arp,net.netbios,net.winhttp,net.wininet,net.firewall,net.kerberos'), @('shell and settings', 'rep.iconcache,rep.fontcache,rep.power,rep.perfcounters,rep.spooler,exp.clipboard,sto.hibernate.off,sto.storagesense.policy'),
            @('search and WMI', 'rep.search,rep.wmi'), @('apps', 'rep.appx.reregister'), @('drives', 'rep.diskscan,sto.optimize'))) {
        $x = Invoke-Items $set[1] @('-AcknowledgeForensic')
        foreach ($i in $x.Report.items) { Write-Host ('      {0} {1}, {2} s' -f $i.id, (Format-Item $i), $i.seconds) }
        Assert-E2e (@($x.Report.items | Where-Object { $_.status -eq 'failed' }).Count -eq 0 -and @($x.Report.items | Where-Object { @('done', 'partial') -contains $_.status }).Count -ge 1) "repairs and resets, $($set[0]): $((@($x.Report.items) | Group-Object status | ForEach-Object { "$($_.Count) $($_.Name)" }) -join ', ')"
        Test-ReportFiles $x.Dir $set[0]
        $r = Invoke-Fettle @('-Restore', $x.Dir, '-LogRoot', $runs); Assert-E2e ($r.Code -eq 0) "undo of $($set[0]) ($(($r.Text -split "`n" | Select-Object -Last 1)))"
    }
    $x = Invoke-Items 'sto.ghostdevices,sto.drivers.old'
    foreach ($i in $x.Report.items) { Write-Host ('      {0} {1}, {2} s' -f $i.id, (Format-Item $i), $i.seconds) }
    Assert-E2e (@($x.Report.items | Where-Object { $_.status -eq 'failed' }).Count -eq 0) "old drivers and devices that are gone ($(Format-Item $x.By['sto.drivers.old']); $(Format-Item $x.By['sto.ghostdevices']))"

    # --- a reset that Explorer keeps in the registry (1.14.2): below Windows 11, Explorer is stopped once more after the
    # item, so the copy Windows started again cannot write the old state back; from Windows 11 on it is stopped once, as
    # before. Last in this part: it ends Explorer.
    $tray = 'HKCU:\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\TrayNotify'
    if (-not (Test-Path -LiteralPath $tray)) { [void](New-Item -Path $tray -Force) }
    Set-ItemProperty -LiteralPath $tray -Name 'IconStreams' -Value ([byte[]](1, 2, 3, 4)) -Type Binary
    $build = [int](Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').CurrentBuildNumber
    $x = Invoke-Items 'exp.trayicons'
    $shell = @($x.Log -split "`n" | Where-Object { $_ -match 'Explorer' } | ForEach-Object { $_.Trim() })
    foreach ($l in $shell) { Write-Host "      $l" }
    $stops = @($shell | Where-Object { $_ -match 'Explorer stopped' }).Count
    $want = $(if ($build -lt 22000) { 2 } else { 1 })
    Assert-E2e ($x.By['exp.trayicons'].status -eq 'done' -and ([int]$x.By['exp.trayicons'].regValues + [int]$x.By['exp.trayicons'].regKeys) -ge 1 -and $stops -eq $want) "the notification area icons are reset, and Explorer is stopped $want time(s) on build $build ($stops; $(Format-Item $x.By['exp.trayicons']))"
}

if ($Part -eq 'removals') {
    # --- a program with an uninstaller in Program Files, one anybody could change, and one of the user's
    $src = 'using System; using Microsoft.Win32; static class U { static int Main(string[] a) { if (a[0] == "E2EStay") return 0; using (var k = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", true)) k.DeleteSubKeyTree(a[0], false); return 3010; } }'
    $un = Join-Path $env:ProgramFiles 'FettleE2E\un.exe'; [void][IO.Directory]::CreateDirectory((Split-Path $un)); Add-Type -TypeDefinition $src -OutputType ConsoleApplication -OutputAssembly $un
    $open = Join-Path $Out 'un.exe'; Copy-Item -LiteralPath $un -Destination $open
    $uk = 'Microsoft\Windows\CurrentVersion\Uninstall'
    foreach ($e in @(@('HKLM:\SOFTWARE', 'E2EGood', $un), @('HKLM:\SOFTWARE', 'E2EOpen', $open), @('HKCU:\Software', 'E2EUser', $un), @('HKLM:\SOFTWARE', 'E2EStay', $un))) {
        $k = "$($e[0])\$uk\$($e[1])"; $null = New-Item -Path $k -Force
        Set-ItemProperty -LiteralPath $k -Name DisplayName -Value "Windows PC Health Check $($e[1])"; Set-ItemProperty -LiteralPath $k -Name QuietUninstallString -Value ('"{0}" {1}' -f $e[2], $e[1])
    }
    $x = Invoke-Items 'bloat.win32.ms.pchealthcheck'; $i = $x.By['bloat.win32.ms.pchealthcheck']
    Assert-E2e (-not (Test-Path -LiteralPath "HKLM:\SOFTWARE\$uk\E2EGood") -and (@($i.messages) -join ' ') -match 'restart needed') "a program is uninstalled quietly, and its restart passed on ($(Format-Item $i))"
    Assert-E2e ((Test-Path -LiteralPath "HKLM:\SOFTWARE\$uk\E2EOpen") -and (Test-Path -LiteralPath "HKCU:\Software\$uk\E2EUser") -and [int]$i.refused -ge 1) 'an uninstaller others can change, or of the user, is not run elevated'

    Assert-E2e ($i.status -eq 'partial' -and (@($i.messages) -join ' ') -match 'E2EStay: its uninstaller ended, but it is still installed') 'an uninstaller that ends without uninstalling is not a success'
    $csv = @(Import-Csv -LiteralPath (Join-Path $x.Dir 'report.csv') -Encoding UTF8)[0]
    Assert-E2e ($csv.Details -match 'still installed') "and the report says so ($($csv.Details))"

    # --- an optional feature
    $null = Enable-WindowsOptionalFeature -Online -FeatureName TelnetClient -All -NoRestart -ErrorAction SilentlyContinue
    if ((Get-WindowsOptionalFeature -Online -FeatureName TelnetClient).State -eq 'Enabled') {
        $x = Invoke-Items 'feat.opt.telnetclient'
        Assert-E2e ((Get-WindowsOptionalFeature -Online -FeatureName TelnetClient).State -ne 'Enabled') "an optional feature is turned off ($(Format-Item $x.By['feat.opt.telnetclient']))"
    } else { Assert-E2e $false 'the Telnet client can be turned on to test with' }

    # --- Features on Demand: every one that is installed, up to low risk
    $caps = { @(Get-WindowsCapability -Online | Where-Object { $_.State -eq 'Installed' } | ForEach-Object { $_.Name }) }
    $c0 = & $caps
    $x = Invoke-Items 'feat.cap.*' @('-MaxRisk', 'low')
    $c1 = & $caps
    $done = @($x.Report.items | Where-Object { $_.status -eq 'done' })
    Assert-E2e (@($x.Report.items | Where-Object { $_.status -eq 'failed' }).Count -eq 0 -and ($c0.Count - $c1.Count) -eq $done.Count) "Features on Demand: $($done.Count) removed ($((@($done | ForEach-Object { $_.id })) -join ', ')), $($c0.Count) installed before and $($c1.Count) after"

    # --- a Store app: made, signed and installed here, for this account and for new ones
    $bin = @(Get-ChildItem -Path "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\makeappx.exe" -ErrorAction SilentlyContinue | Sort-Object FullName -Descending)[0]
    if ($bin) {
        $dir = Join-Path $Out 'appx'; [void][IO.Directory]::CreateDirectory("$dir\src")
        Copy-Item -LiteralPath $un -Destination "$dir\src\app.exe"
        Add-Type -AssemblyName System.Drawing; $bmp = New-Object Drawing.Bitmap 150, 150; $bmp.Save("$dir\src\logo.png", [Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
        [IO.File]::WriteAllText("$dir\src\AppxManifest.xml", '<?xml version="1.0" encoding="utf-8"?><Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10" xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10" xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"><Identity Name="king.com.FettleE2E" Publisher="CN=FettleE2E" Version="1.0.0.0" ProcessorArchitecture="x64"/><Properties><DisplayName>Fettle E2E</DisplayName><PublisherDisplayName>Fettle</PublisherDisplayName><Logo>logo.png</Logo></Properties><Dependencies><TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0"/></Dependencies><Resources><Resource Language="en-us"/></Resources><Applications><Application Id="App" Executable="app.exe" EntryPoint="Windows.FullTrustApplication"><uap:VisualElements DisplayName="Fettle E2E" Description="Fettle E2E" BackgroundColor="transparent" Square150x150Logo="logo.png" Square44x44Logo="logo.png"/></Application></Applications><Capabilities><rescap:Capability Name="runFullTrust"/></Capabilities></Package>')
        $cert = New-SelfSignedCertificate -Type Custom -Subject 'CN=FettleE2E' -KeyUsage DigitalSignature -CertStoreLocation 'Cert:\CurrentUser\My' -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}')
        $null = Export-Certificate -Cert $cert -FilePath "$dir\e2e.cer"; $null = Import-Certificate -FilePath "$dir\e2e.cer" -CertStoreLocation 'Cert:\LocalMachine\TrustedPeople'
        $was = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
        $made = (& $bin.FullName pack /o /d "$dir\src" /p "$dir\e2e.appx" 2>&1 | Select-Object -Last 2) -join ' '
        $signed = (& (Join-Path (Split-Path $bin.FullName) 'signtool.exe') sign /fd SHA256 /sha1 $cert.Thumbprint "$dir\e2e.appx" 2>&1 | Select-Object -Last 2) -join ' '
        $ErrorActionPreference = $was
        $mine = { @(Get-AppxPackage -Name 'king.com.FettleE2E').Count }; $prov = { @(Get-AppxProvisionedPackage -Online | Where-Object { $_.DisplayName -eq 'king.com.FettleE2E' }).Count }
        try {
            Add-AppxPackage -Path "$dir\e2e.appx" -ErrorAction Stop
            $x = Invoke-Items 'bloat.sponsored.king-com-' @('-AppxScope', 'CurrentUser')
            Assert-E2e ((& $mine) -eq 0 -and $x.By['bloat.sponsored.king-com-'].status -eq 'done') "a Store app is removed for this account ($(Format-Item $x.By['bloat.sponsored.king-com-']))"
            $null = Add-AppxProvisionedPackage -Online -PackagePath "$dir\e2e.appx" -SkipLicense -ErrorAction Stop
            Add-AppxPackage -Path "$dir\e2e.appx" -ErrorAction SilentlyContinue
            $before = "$(& $mine) installed, $(& $prov) provisioned"
            $x = Invoke-Items 'bloat.sponsored.king-com-'
            Assert-E2e ((& $mine) -eq 0 -and (& $prov) -eq 0) "and for every account and new ones ($before; $(Format-Item $x.By['bloat.sponsored.king-com-']))"
        } catch { Assert-E2e $false "the test app can be installed ($($_.Exception.Message); $made; $signed)" }
    } else { Assert-E2e $false 'the Windows SDK is there to make a test app with' }
}

if ($Part -eq 'account') {
    # Windows 11's Administrator protection elevates programs as a hidden account, ADMIN_<name>, whose AppData leads to the
    # signed-in user's. Here: a second administrator, first with a profile of its own, then with that link.
    $me = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    if (-not @(Get-CimInstance Win32_Process -Filter "Name='explorer.exe'").Count) { Start-Process explorer.exe; Start-Sleep -Seconds 5 }
    $own = @(Get-CimInstance Win32_Process -Filter "Name='explorer.exe'" | Where-Object { $_.SessionId -eq (Get-Process -Id $PID).SessionId } | ForEach-Object { (Invoke-CimMethod -InputObject $_ -MethodName GetOwnerSid).Sid })
    Write-Host "      signed in: $me; Explorer belongs to: $($own -join ', '); UAC: $((Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System').EnableLUA)"
    $pw = 'E2e!' + [guid]::NewGuid().ToString('N').Substring(0, 16)
    $null = New-LocalUser -Name 'ADMIN_e2e' -Password (ConvertTo-SecureString $pw -AsPlainText -Force); Add-LocalGroupMember -SID 'S-1-5-32-544' -Member 'ADMIN_e2e'
    $cred = New-Object Management.Automation.PSCredential "$env:COMPUTERNAME\ADMIN_e2e", (ConvertTo-SecureString $pw -AsPlainText -Force)
    $copy = Join-Path $env:ProgramData 'fettle-e2e'; [void][IO.Directory]::CreateDirectory($copy); Copy-Item -LiteralPath $fettle -Destination $copy
    $null = & icacls.exe $copy /grant '*S-1-5-32-544:(OI)(CI)F'
    # Windows starts it without administrator rights, and it then elevates itself: without a prompt, on this throwaway machine.
    Set-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' -Name ConsentPromptBehaviorAdmin -Value 0
    # With $script:LinkTo, the account's AppData\Local is that link while the line runs. Only then: Windows itself keeps a
    # registry file of the account there, and gives it a temporary profile when that one is the other user's.
    $script:LinkTo = ''
    function Invoke-AsOther([string]$Line) {
        $id = [guid]::NewGuid().ToString('N'); $o = Join-Path $copy "out-$id.txt"; $in = Join-Path $copy "in-$id.ps1"; $up = Join-Path $copy "up-$id.ps1"
        $body = $Line
        if ($script:LinkTo) {
            $body = "`$k = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders'; `$was = (Get-Item -LiteralPath `$k).GetValue('Local AppData', '%USERPROFILE%\AppData\Local', 'DoNotExpandEnvironmentNames')`r`n" +
                "Set-ItemProperty -LiteralPath `$k -Name 'Local AppData' -Value '$($script:LinkTo)' -Type ExpandString`r`ntry { powershell.exe -NoProfile -ExecutionPolicy Bypass -Command { $Line } } finally { Set-ItemProperty -LiteralPath `$k -Name 'Local AppData' -Value `$was -Type ExpandString }"
        }
        Set-Content -LiteralPath $in -Encoding ASCII -Value "& {`r`n$body`r`n} *>&1 | Out-File -LiteralPath '$o' -Width 400 -Encoding utf8"
        Set-Content -LiteralPath $up -Encoding ASCII -Value "try { Start-Process -FilePath '$ps51' -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File `"$in`"' } catch { `$_ | Out-File -LiteralPath '$o' -Encoding utf8 }"
        Start-Process -FilePath $ps51 -Credential $cred -LoadUserProfile -WorkingDirectory $copy -Wait -WindowStyle Hidden -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $up)
        Write-Host "----  as ADMIN_e2e: $Line"
        return $(if ([IO.File]::Exists($o)) { [IO.File]::ReadAllText($o) } else { '' })
    }
    # Whether the signed-in user may read a file by rules made for that user or for everybody, not as an administrator.
    function Test-Reach([string]$Path) {
        if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return $false }
        $cur = $Path
        while ($cur -and $cur.Length -gt 3) {
            $hit = @((Get-Acl -LiteralPath $cur).GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]) | Where-Object { $_.AccessControlType -eq 'Allow' -and @($me, 'S-1-1-0', 'S-1-5-11', 'S-1-5-32-545', 'S-1-5-4') -contains $_.IdentityReference.Value -and ([int]$_.FileSystemRights -band 1 -or [int]$_.FileSystemRights -lt 0) -and $_.PropagationFlags -ne 'InheritOnly' })
            if (-not $hit.Count) { return $false }
            $cur = Split-Path -Parent $cur
        }
        return $true
    }
    # The paths in what Fettle printed that are its own files and folders.
    function Get-Printed([string]$Text) { return @([regex]::Matches($Text, '(?m)[A-Z]:\\[^\r\n]*?\\Fettle\\(?:runs|reports|bugreports|selftest|crash)\\[^\r\n()''"]*') | ForEach-Object { $_.Value.Trim().TrimEnd('.', ',') } | Sort-Object -Unique) }

    $go = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File '$copy\Fettle.ps1'"
    foreach ($kind in @('its own profile', 'a link to the user''s')) {
        if ($kind -ne 'its own profile') {
            $sid = (Get-LocalUser -Name 'ADMIN_e2e').SID.Value; $home2 = (Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList\$sid").ProfileImagePath
            $link = Join-Path $home2 'LinkedLocal'; $null = & cmd.exe /d /c ('mklink /J "{0}" "{1}"' -f $link, $env:LOCALAPPDATA)
            $script:LinkTo = $link
        }
        # Without this the rest would prove nothing.
        $self = (Invoke-AsOther "whoami; [Environment]::GetFolderPath('LocalApplicationData'); 'elevated ' + (New-Object Security.Principal.WindowsPrincipal ([Security.Principal.WindowsIdentity]::GetCurrent())).IsInRole(544)") -replace '\s+', ' '
        $where = $(if ($script:LinkTo) { $script:LinkTo } else { '\ADMIN_e2e\AppData\Local' })
        Assert-E2e ($self -match 'admin_e2e' -and $self -match 'elevated True' -and $self.Contains($where)) "with ${kind}: the other account is elevated ($self)"
        foreach ($step in @(@('a dry run', "$go -Analyze -Include sys.temp.windows,net.dns"), @('a run', "$go -Run -Include net.dns -Force"), @('-RunReport', "$go -RunReport"), @('the self-test', "$go -SelfTest"), @('-BugReport', "$go -BugReport"))) {
            $t = Invoke-AsOther $step[1]
            $paths = Get-Printed $t
            $lost = @($paths | Where-Object { -not (Test-Reach $_) })
            $told = $t -match 'cannot open it from your own account'
            Assert-E2e ($paths.Count -gt 0 -and ($lost.Count -eq 0 -or ($told -and -not $script:LinkTo))) "with $kind, $($step[0]): what it names is within the user's reach$(if (-not $script:LinkTo) { ', or it says it is not' }) ($($paths.Count) named, $($lost.Count) out of reach$(if ($lost.Count) { ': ' + ($lost | Select-Object -First 3) -join '; ' }))"
            if (-not $paths.Count) { $t -split "`n" | Select-Object -Last 8 | ForEach-Object { Write-Host "      $_" } }
            if ($step[0] -eq '-BugReport') {
                $md = @($paths | ForEach-Object { Join-Path $_ 'BUG.md' } | Where-Object { Test-Path -LiteralPath $_ })[0]
                $row = $(if ($md) { @([IO.File]::ReadAllLines($md) | Where-Object { $_ -match '^\| Account \|' })[0] } else { '' })
                Assert-E2e ($row -match $(if ($script:LinkTo) { 'your own folder all the same' } else { 'cannot open them without elevation' })) "with ${kind}, the bug report says whose folder it is in ($row)"
                if (-not $script:LinkTo) {
                    # The command it prints, run as printed.
                    $cmd = [regex]::Match($t, "Copy-Item -LiteralPath '([^']+\.zip)' -Destination '([^']+)'")
                    $null = Invoke-AsOther $cmd.Value
                    $got = Join-Path $cmd.Groups[2].Value ([IO.Path]::GetFileName($cmd.Groups[1].Value))
                    Assert-E2e ($cmd.Success -and (Test-Reach $got)) "the command it prints brings the zip within the user's reach ($got)"
                }
            }
        }
        if ($kind -ne 'its own profile') {
            $r = Invoke-Fettle @('-RunReport'); Assert-E2e ($r.Code -eq 0 -and $r.Text -match 'Run of |Dry run of ') "the user's own Fettle finds the run the other account made (exit $($r.Code))"
        }
    }
}

if ($Part -eq 'broad') {
    # --- a service Windows starts again at once, as it does for any program that draws text: the item stops it again
    $comeback = Join-Path $Out 'comeback.ps1'; $seen = Join-Path $Out 'comeback.txt'
    [IO.File]::WriteAllText($comeback, @'
param([string]$Out)
Add-Type -AssemblyName System.ServiceProcess
$s = New-Object ServiceProcess.ServiceController 'FontCache'
[IO.File]::WriteAllText($Out, 'watching')
$until = (Get-Date).AddSeconds(90)
while ((Get-Date) -lt $until) {
    $s.Refresh()
    if ($s.Status -eq 'Stopped') { try { $s.Start(); [IO.File]::WriteAllText($Out, 'started it again'); break } catch { } }
    Start-Sleep -Milliseconds 1
}
'@)
    Start-Service -Name FontCache
    $watcher = Start-Process -FilePath $ps51 -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -Out "{1}"' -f $comeback, $seen) -PassThru -WindowStyle Hidden
    foreach ($n in 1..60) { if ([IO.File]::Exists($seen)) { break }; Start-Sleep -Milliseconds 500 }
    $x = Invoke-Items 'rep.fontcache'
    if (-not $watcher.HasExited) { Stop-Process -Id $watcher.Id -Force }
    $did = [IO.File]::ReadAllText($seen)
    $x.Log -split "`n" | Select-String 'service' | ForEach-Object { Write-Host "      $("$_".Trim())" }
    Assert-E2e ($did -eq 'started it again' -and @('done', 'partial') -contains $x.By['rep.fontcache'].status -and (Get-Service -Name FontCache).Status -eq 'Running') "a service that starts again by itself does not fail its item (another process $did; $(Format-Item $x.By['rep.fontcache']))"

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

if (@('window', 'controls') -contains $Part) {
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing, System.Windows.Forms
    Add-Type -Namespace E2e -Name Native -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l); [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, string l); [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, Cb f, IntPtr l); delegate bool Cb(IntPtr h, IntPtr l); [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, System.Text.StringBuilder s, int n); [DllImport("user32.dll")] static extern IntPtr GetParent(IntPtr h); [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h); [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h); [DllImport("user32.dll")] public static extern IntPtr GetDlgItem(IntPtr h, int id); static string Cls(IntPtr h) { var s = new System.Text.StringBuilder(99); GetClassName(h, s, 99); return s.ToString(); } public static IntPtr NameBox(IntPtr dlg) { IntPtr hit = IntPtr.Zero; EnumChildWindows(dlg, (h, l) => { if (Cls(h) == "Edit" && IsWindowVisible(h) && Cls(GetParent(h)) == "ComboBox") { hit = h; return false; } return true; }, IntPtr.Zero); return hit; }'
    [void][E2e.Native]::SetProcessDPIAware()
    $AE = [Windows.Automation.AutomationElement]
    Set-TextFile (Join-Path ([IO.Path]::GetTempPath()) 'fettle-e2e\window.tmp') ('w' * 60000)
    $mru = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\RunMRU'
    $null = New-Item -Path $mru -Force; Set-ItemProperty -LiteralPath $mru -Name 'a' -Value 'notepad\1'
    $log = Join-Path $Out 'window-out.txt'
    # controls undoes a run in the window: this one.
    $toUndo = $(if ($Part -eq 'controls') { (Invoke-Items 'exp.runmru' @('-AcknowledgeForensic')).Dir })
    $p = Start-Process -FilePath $ps51 -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -LogRoot "{1}" {2}' -f $fettle, $runs, $(if ($Part -eq 'controls') { '-Gui' } else { '-Theme Light -Include sys.temp.user,exp.runmru' })) -PassThru -RedirectStandardOutput $log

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

    # A native box or dialog of Fettle whose text matches, once it is there.
    function Wait-Box([string]$Text) { return (Wait-For { foreach ($w in @(Get-Windows)) { if ($w.Current.ClassName -eq '#32770' -and @(@($w.Current.Name) + @(Get-Names $w)) -match $Text) { return $w } } } 20 "the box that says '$Text'") }
    function Send-Command($Box, [int]$Id) { if ($Box) { [void][E2e.Native]::PostMessage([IntPtr]$Box.Current.NativeWindowHandle, 0x111, [IntPtr]$Id, [IntPtr]::Zero) } }
    # Types a path into a file dialog and presses its button.
    # The dialog for saving keeps its own name unless the path is typed.
    function Send-File($Dialog, [string]$Path, [switch]$Typed) {
        if (-not $Dialog) { return }
        $h = [IntPtr]$Dialog.Current.NativeWindowHandle
        if ($Typed) {
            [void][E2e.Native]::SetForegroundWindow($h); Start-Sleep -Milliseconds 700; [Windows.Forms.SendKeys]::SendWait('^a' + $Path); Start-Sleep -Milliseconds 500
            Save-Shot $Dialog "8-dialog-$([IO.Path]::GetFileName($Path))"; [Windows.Forms.SendKeys]::SendWait('{ENTER}'); Start-Sleep -Seconds 2
            if ([E2e.Native]::IsWindow($h)) { Write-Host '      the file dialog did not take the path'; Send-Command $Dialog 2 }
            return
        }
        $edit = Wait-For { $e = [E2e.Native]::NameBox($h); if ($e -ne [IntPtr]::Zero) { $e } } 15 'the file name box'
        if ($edit) { [void][E2e.Native]::SendMessage($edit, 0xC, [IntPtr]::Zero, $Path) }
        Start-Sleep -Milliseconds 500; Save-Shot $Dialog "8-dialog-$([IO.Path]::GetFileName($Path))"
        [void][E2e.Native]::PostMessage([E2e.Native]::GetDlgItem($h, 1), 0xF5, [IntPtr]::Zero, [IntPtr]::Zero); Start-Sleep -Seconds 2
        # Some builds take only what is typed.
        if ([E2e.Native]::IsWindow($h)) { [void][E2e.Native]::SetForegroundWindow($h); Start-Sleep -Milliseconds 300; [Windows.Forms.SendKeys]::SendWait('^a' + $Path + '{ENTER}'); Start-Sleep -Seconds 2 }
        if ([E2e.Native]::IsWindow($h)) { Write-Host '      the file dialog did not take the path'; Send-Command $Dialog 2 }
    }
    function Select-Entry($List, [int]$Index) {
        $x = $List.GetCurrentPattern([Windows.Automation.ExpandCollapsePattern]::Pattern); $x.Expand(); Start-Sleep -Milliseconds 400
        $all = $List.FindAll('Descendants', (New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, [Windows.Automation.ControlType]::ListItem)))
        $all[$Index].GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern).Select(); $x.Collapse(); Start-Sleep -Milliseconds 400
    }
    function Switch-Box($El) { $El.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern).Toggle(); Start-Sleep -Milliseconds 400 }

    $main = Wait-For { @(Get-Windows | Where-Object { Find-Id $_ 'BtnRunReport' })[0] } 90 'the window opens'
    if ($main -and $Part -eq 'controls') {
        $idle = { (Find-Id $main 'BtnAnalyze').Current.IsEnabled }
        $text = { param($id) (Find-Id $main $id).Current.Name }
        $count = { [int]((& $text 'TxtSelCount') -replace '\D.*') }
        $null = Wait-For { (& $idle) -and (& $text 'TxtStatus') -match 'Measure space finished' } 240 'the window checks the PC and measures it'
        $safe = & $count; Assert-E2e ($safe -gt 0) "the Safe items are selected at first ($safe)"

        # Selection, presets, filter and risk
        Push-Button (Find-Id $main 'BtnSelectNone'); Assert-E2e ((& $count) -eq 0) 'Clear selection'
        Push-Button (Find-Id $main 'BtnSelectAll'); $every = & $count; Assert-E2e ($every -gt $safe) "Select all ($every)"
        Select-Entry (Find-Id $main 'CmbPreset') 2; Push-Button (Find-Id $main 'BtnApplyPreset'); $privacy = & $count
        Assert-E2e ($privacy -gt 0 -and $privacy -ne $safe -and $privacy -lt $every) "Select preset: Privacy sweep ($privacy)"
        Push-Button (Find-Id $main 'BtnSelectNone')
        (Find-Id $main 'TxtFilter').GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).SetValue('recycle bin'); Start-Sleep -Seconds 1
        Push-Button (Find-Id $main 'BtnSelectAll'); $few = & $count; Assert-E2e ($few -ge 1 -and $few -le 5) "Filter narrows what Select all takes ($few)"
        (Find-Id $main 'TxtFilter').GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).SetValue(''); Start-Sleep -Seconds 1
        Push-Button (Find-Id $main 'BtnSelectNone'); Select-Entry (Find-Id $main 'CmbRisk') 0; Push-Button (Find-Id $main 'BtnSelectAll'); $low = & $count
        Assert-E2e ($low -gt 0 -and $low -lt $every) "Max risk safe narrows it too ($low)"
        Select-Entry (Find-Id $main 'CmbRisk') 3
        Switch-Box (Find-Id $main 'ChkShowAll'); $rel = & $text 'TxtRelevance'; Assert-E2e ($rel -match '^Showing all') "Show items that do not apply ($rel)"; Switch-Box (Find-Id $main 'ChkShowAll')

        # Reports, copy and CSV; measure and re-check
        Push-Button (Find-Id $main 'BtnReport'); Assert-E2e ([bool](Wait-For { @(Get-Texts $main) -match '^Selection report' } 10 'the selection report shows')) 'Selection report'
        $csvFile = Join-Path $Out 'selection.csv'
        Push-Button (Find-Name $main 'Save as CSV...'); Send-File (Wait-Box 'Save') $csvFile -Typed
        $null = Wait-For { [IO.File]::Exists($csvFile) } 15 'the CSV file is written'
        Assert-E2e ([IO.File]::Exists($csvFile) -and @(Import-Csv -LiteralPath $csvFile).Count -eq $low) "Save as CSV writes every row ($low)"
        $m0 = Get-NewestRun 'measure'; Push-Button (Find-Id $main 'BtnMeasure')
        $null = Wait-For { (& $idle) -and (Get-NewestRun 'measure') -ne $m0 -and (& $text 'TxtStatus') -match '^Measure space finished' } 180 'Measure space finishes'; Assert-E2e ((Get-NewestRun 'measure') -ne $m0 -and (& $text 'TxtStatus') -match '^Measure space finished') "Measure space ($(& $text 'TxtStatus'))"
        Push-Button (Find-Id $main 'BtnRecheck'); $null = Wait-For { (& $idle) -and (& $text 'TxtStatus') -match '^Re-check finished' } 90 'Re-check finishes'; Assert-E2e ((& $text 'TxtStatus') -match '^Re-check finished') 'Re-check this PC'

        # Cancel stops an analysis of everything
        $null = Wait-For { (Find-Id $main 'BtnSelectAll').Current.IsEnabled } 20 'the buttons are back'
        # Both buttons are looked up before: a search through the window while it works takes seconds, which was most of the
        # analysis, and once all of it.
        $cancel = Find-Id $main 'BtnCancel'; $analyze = Find-Id $main 'BtnAnalyze'
        Push-Button (Find-Id $main 'BtnSelectAll'); $sw = [Diagnostics.Stopwatch]::StartNew(); Push-Button $analyze
        $null = Wait-For { if ($cancel.Current.IsEnabled -and (Get-NewestRun 'analyze')) { Push-Button $cancel; $true } } 60 'Cancel can be pressed'
        $t1 = $sw.Elapsed.TotalSeconds
        $null = Wait-For { $analyze.Current.IsEnabled } 60 'the analysis stops'
        $t2 = $sw.Elapsed.TotalSeconds
        Assert-E2e (($t2 - $t1) -lt 10) ('Cancel answers: pressed after {0:N1} s, stopped {1:N1} s later' -f $t1, ($t2 - $t1))
        $rep = Read-Report (Get-NewestRun 'analyze'); Assert-E2e ($rep.cancelled -and (& $text 'TxtStatus') -match '^Analyze stopped by Cancel' -and @($rep.items | Where-Object { $_.status -eq 'cancelled' }).Count -gt 0) "Cancel stops the analysis, and the report says so ($(& $text 'TxtStatus'))"

        # Settings: a theme, an option, and the community rules, downloaded
        $items = [int]([regex]::Match((& $text 'TxtHeaderSub'), '(\d+) items').Groups[1].Value)
        Push-Button (Find-Id $main 'BtnSettings'); $null = Wait-For { Find-Id $main 'BtnSettingsOk' } 20 'Settings opens'
        Select-Entry (Find-Id $main 'CmbTheme') 5; Switch-Box (Find-Id $main 'ChkCloseApps')
        Push-Button (Find-Id $main 'BtnWinapp2Download')
        $state = Wait-For { $t = & $text 'TxtWinapp2State'; if ($t -match 'OK shows its rules|failed') { $t } } 90 'winapp2.ini is downloaded'
        Save-Shot (@(Get-Windows | Where-Object { $_.Current.NativeWindowHandle -ne $main.Current.NativeWindowHandle })[0]) '6-settings-rules'
        Push-Button (Find-Id $main 'BtnSettingsOk'); $null = Wait-For { (& $idle) -and (& $text 'TxtStatus') -match 'Community rules shown|Could not' } 180 'the rules are read'
        $now = [int]([regex]::Match((& $text 'TxtHeaderSub'), '(\d+) items').Groups[1].Value)
        $kept = Get-Content -LiteralPath (Join-Path $env:LOCALAPPDATA 'Fettle\settings.json') -Raw
        Assert-E2e ($state -notmatch 'failed' -and $now -gt ($items + 1000)) "Settings downloads the community rules and shows them ($items items, then $now; $(& $text 'TxtStatus'))"
        Assert-E2e ($kept -match 'Midnight' -and $kept -match '(?i)winapp2\W+true') "Settings remembers the theme and the rules ($($kept -replace '\s+', ' '))"
        Save-Shot $main '7-community-rules'

        # Undo a run, chosen in the file dialog
        Push-Button (Find-Id $main 'BtnRestore'); Send-File (Wait-Box 'journal\.json') (Join-Path $toUndo 'journal.json'); Send-Command (Wait-Box 'Undo the registry') 1
        $null = Wait-For { (& $idle) -and (& $text 'TxtStatus') -match '^Undo finished' } 60 'the undo finishes'
        Assert-E2e ((& $text 'TxtStatus') -match ', 0 failed' -and (Get-Value $mru 'a') -eq 'notepad\1') "Undo a run ($(& $text 'TxtStatus'))"

        # Report a bug, the run folder, About's Copy
        Push-Button (Find-Id $main 'BtnBugReport'); Send-Command (Wait-Box 'Bug report saved') 2; $null = Wait-For $idle 30 'the bug report is done'
        Assert-E2e ((& $text 'TxtStatus') -match '^Bug report saved: (.+)$' -and [IO.File]::Exists((Join-Path $Matches[1] 'BUG.md'))) "Report a bug ($(& $text 'TxtStatus'))"
        Push-Button (Find-Id $main 'BtnOpenRuns')
        Push-Button (Find-Id $main 'BtnAbout'); $null = Wait-For { Find-Id $main 'BtnAboutCopy' } 20 'About opens'
        Push-Button (Find-Id $main 'BtnAboutCopy'); Assert-E2e ([bool](Wait-For { (& $text 'TxtAboutHint') -match '^Copied' } 10 'About answers')) 'About copies its text'
        # Told to close with About open, both go; before 1.14.0 Fettle stayed behind without a window.
        [void][E2e.Native]::PostMessage([IntPtr]$main.Current.NativeWindowHandle, 0x10, [IntPtr]::Zero, [IntPtr]::Zero)
        Assert-E2e ($p.WaitForExit(30000)) 'the window closes, and an open dialog with it'
        if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }

        # Closing the window at the second question of a run is no answer to it. Windows reports it as No, which used to
        # start the run without its forensic items.
        $before = Get-NewestRun 'run'
        $p = Start-Process -FilePath $ps51 -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -LogRoot "{1}" -Include sys.temp.user,exp.runmru' -f $fettle, $runs) -PassThru -RedirectStandardOutput $log
        $main = Wait-For { @(Get-Windows | Where-Object { Find-Id $_ 'BtnRunReport' })[0] } 90 'the window opens again'
        if ($main) {
            $null = Wait-For { (& $idle) -and (& $text 'TxtStatus') -match 'Measure space finished' } 240 'the second window is ready'
            Push-Button (Find-Id $main 'BtnRun'); Send-Command (Wait-Box 'Run 2 item') 1
            if (Wait-Box 'forensic artifacts') { [void][E2e.Native]::PostMessage([IntPtr]$main.Current.NativeWindowHandle, 0x10, [IntPtr]::Zero, [IntPtr]::Zero) }
            Assert-E2e ($p.WaitForExit(30000)) 'the window closes at a question of a run'
            Assert-E2e ((Get-NewestRun 'run') -eq $before -and [IO.File]::Exists((Join-Path ([IO.Path]::GetTempPath()) 'fettle-e2e\window.tmp')) -and (Get-Value $mru 'a') -eq 'notepad\1') 'and nothing runs'
        }
    }
    elseif ($main) {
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
    if ($main -and $Part -eq 'window' -and -not $p.HasExited) {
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
