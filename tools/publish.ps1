param(
    [string]$Owner = "",
    [string]$Repo = "BLAZAR-Installer",
    [string]$Tag = ""
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..

if (-not $Owner) { $Owner = (Read-Host "GitHub username").Trim() }
if (-not $Owner) { throw "Owner is empty" }

$cfgPath = Join-Path (Get-Location) "publish.json"
$cfg = Get-Content $cfgPath -Raw | ConvertFrom-Json
$cfg.owner = $Owner
if (-not $Repo) { $Repo = $cfg.repo }
if (-not $Tag) { $Tag = $cfg.tag }
$cfg.repo = $Repo
$cfg.tag = $Tag
$cfg | ConvertTo-Json | Set-Content $cfgPath -Encoding utf8

foreach ($t in @("installer/installer_core.py", "installer/config.json")) {
    if (Test-Path $t) {
        (Get-Content $t -Raw) -replace "YOUR_GITHUB_USER", $Owner | Set-Content $t -Encoding utf8
    }
}

if (-not (Test-Path ".git")) { git init -b main | Out-Null }
git add -A
git -c user.name="BLAZAR" -c user.email="blazar@local" commit -m "installer $Tag" 2>$null
if ($LASTEXITCODE -ne 0) { Write-Host "Nothing to commit" }

cmd /c "git remote remove origin 2>nul"
git remote add origin "https://github.com/$Owner/$Repo.git"

Write-Host "Pushing main..."
git push -u origin main
if ($LASTEXITCODE -ne 0) { throw "git push failed" }

Write-Host "Tagging $Tag..."
git tag $Tag 2>$null
git push origin $Tag
if ($LASTEXITCODE -ne 0) { throw "tag push failed" }

Write-Host "Done: https://github.com/$Owner/$Repo/releases"
