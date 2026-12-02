param([Parameter(Mandatory=$true)][switch]$BenchConfirmed)
$ErrorActionPreference = 'Stop'
if (!$BenchConfirmed) { throw "Confirm unchanged USB-only bench, antenna and preserved backups/config first." }
Set-Location (Join-Path $PSScriptRoot '..')
$env:PLATFORMIO_CORE_DIR = 'D:\PlatformIO'
$env:TEMP = 'D:\PlatformIO\Temp'
$env:TMP = 'D:\PlatformIO\Temp'
# Click dependency tree uses Unicode; avoid cp1252 output failure through Tee-Object.
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$env:Path = "D:\msys64\ucrt64\bin;$env:Path"
if (!(Test-Path $env:PLATFORMIO_CORE_DIR -PathType Container)) { throw "Existing PlatformIO installation missing; do not reinstall." }
New-Item -ItemType Directory -Force $env:TEMP | Out-Null
$head = (git rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0) { throw "Git HEAD unavailable" }
$branch = (git branch --show-current).Trim()
if ($branch -ne 'feature/task-002-sw-gamepad-input-mvp') { throw "Wrong branch" }
$dirty = git status --porcelain -- .
if ($LASTEXITCODE -ne 0 -or $dirty) { throw "Scoped tracked/untracked changes; stop before build" }
$ad = Get-Content evidence/g0_admission.json -Raw | ConvertFrom-Json
if ($ad.status -ne 'SA_APPROVED_WITH_DOCUMENTARY_EXCEPTION' -or $ad.scope -ne 'TASK-002 USB-only diagnostic bench') { throw "G0 admission missing" }
$blob = (git rev-parse HEAD:experiments/gamepad_input/evidence/GP-HW-001.md).Trim()
if ($blob -ne $ad.report_git_blob) { throw "R1 blob mismatch" }
$old = '../espnow_link/include/local_config.h'
$new = 'include/local_config.h'
if (!(Test-Path $old -PathType Leaf)) { throw "Original private config missing; no reprovision" }
git check-ignore -q $new
if ($LASTEXITCODE -ne 0) { throw "New config not ignored" }
if (!(Test-Path $new)) { Copy-Item -LiteralPath $old -Destination $new }
if ((Get-FileHash -LiteralPath $old -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $new -Algorithm SHA256).Hash) { throw "Private config mismatch; no overwrite or reprovision" }
$run = Join-Path 'local' ("G1_" + (Get-Date -Format 'yyyyMMdd_HHmmss_fff'))
if (Test-Path $run) { throw "Run directory exists" }
New-Item -ItemType Directory -Path $run | Out-Null
$summary = Join-Path $run 'summary.txt'
function Note([string]$line) { $line | Tee-Object -FilePath $summary -Append }
function Run-Step([string]$name,[string]$exe,[string[]]$arguments) {
    Note "STEP=$name"
    $previous = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $exe @arguments 2>&1 | Tee-Object -FilePath (Join-Path $run "$name.log")
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $previous }
    Note "STEP=$name EXIT=$code"
    if ($code -ne 0) { throw "STOP $name exit=$code; preserve logs; no automatic retry" }
}
Note "BUILD_SHA=$head"
Note "G0=SA_APPROVED_WITH_DOCUMENTARY_EXCEPTION; OWNER_LOCAL_BENCH_CONFIRMED=YES"
Note "PRIVATE_CONFIG_MATCH=YES; NO_REPROVISION=YES"
Note "NO_UPLOAD=YES; TASK001_REBUILD=NO; PORTABLE_MOCK_RERUN=NO"
Run-Step 'pio_version' 'python' @('-m','platformio','--version')
Run-Step 'gcc_version' 'g++' @('--version')
Run-Step 'native' 'python' @('-m','platformio','test','-e','native')
Run-Step 'gp_tx' 'python' @('-m','platformio','run','-e','gp_tx')
Run-Step 'gp_rx' 'python' @('-m','platformio','run','-e','gp_rx')
foreach ($envName in @('native','gp_tx','gp_rx')) {
    Run-Step "packages_$envName" 'python' @('-m','platformio','pkg','list','-e',$envName)
}
$gen = Join-Path $env:PLATFORMIO_CORE_DIR 'packages\framework-arduinoespressif32\tools\gen_esp32part.py'
foreach ($role in @('tx','rx')) {
    $current = ".pio/build/gp_$role"
    $prior = "../espnow_link/.pio/build/link_$role"
    foreach ($image in @('firmware.bin','partitions.bin','bootloader.bin')) {
        $file = Join-Path $current $image
        if (!(Test-Path $file -PathType Leaf)) { throw "Expected build artifact missing: $file" }
        $hash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
        $len = (Get-Item -LiteralPath $file).Length
        Note "NEW role=$role file=$image bytes=$len sha256=$hash"
        $oldFile = Join-Path $prior $image
        if (Test-Path $oldFile -PathType Leaf) {
            $oldHash = (Get-FileHash -LiteralPath $oldFile -Algorithm SHA256).Hash
            $oldLen = (Get-Item -LiteralPath $oldFile).Length
            Note "TASK001_LOCAL role=$role file=$image bytes=$oldLen sha256=$oldHash equal_to_new=$($oldHash -eq $hash)"
        } else { Note "TASK001_LOCAL role=$role file=$image MISSING" }
    }
    if (Test-Path $gen -PathType Leaf) {
        Run-Step "new_partitions_$role" 'python' @($gen,(Join-Path $current 'partitions.bin'))
        Get-Content (Join-Path $run "new_partitions_$role.log") | ForEach-Object { Note "$_" }
        if (Test-Path (Join-Path $prior 'partitions.bin') -PathType Leaf) {
            Run-Step "old_partitions_$role" 'python' @($gen,(Join-Path $prior 'partitions.bin'))
            Get-Content (Join-Path $run "old_partitions_$role.log") | ForEach-Object { Note "$_" }
        }
    } else { Note "PARTITION_DECODER_NOT_FOUND: need offline layout review" }
}
if ((git rev-parse HEAD).Trim() -ne $head -or (git status --porcelain -- .)) { throw "Build provenance changed" }
if ((Get-FileHash -LiteralPath $old -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $new -Algorithm SHA256).Hash) { throw "Private config changed" }
Note "G1_LOCAL_COMMANDS_EXIT_0; REVIEW_LOGS_REQUIRED"
Note "INSTALLED_LAYOUT_NOT_PROVEN_BY_GENERATED_IMAGE_COMPARISON; G2_PENDING"
Note "SUMMARY=$summary"
Note "Return summary and relevant sanitized build/test/package logs. Do not share configs or firmware binaries."
