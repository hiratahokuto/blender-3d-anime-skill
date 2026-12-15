# 1-line PowerShell installer for 3d-anime skill (Windows: Claude Code & Google Antigravity)
$ErrorActionPreference = "Stop"

$Repo = if ($env:ANIME_SKILL_REPO) { $env:ANIME_SKILL_REPO } else { "hiratahokuto/blender-3d-anime-skill" }
$Branch = if ($env:ANIME_SKILL_BRANCH) { $env:ANIME_SKILL_BRANCH } else { "main" }
$Tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("3d_anime_" + [System.Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Tmp | Out-Null

try {
    Write-Host ">>> Downloading 3d-anime skill from github.com/$Repo ..."
    $ZipPath = Join-Path $Tmp "repo.zip"
    Invoke-WebRequest -Uri "https://github.com/$Repo/archive/refs/heads/$Branch.zip" -OutFile $ZipPath
    Expand-Archive -Path $ZipPath -DestinationPath $Tmp -Force
    $Extracted = Get-ChildItem -Path $Tmp -Directory | Where-Object { $_.Name -ne "__MACOSX" } | Select-Object -First 1
    $Src = Join-Path $Extracted.FullName "skills\3d-anime"

    $ClaudeDst = Join-Path $HOME ".claude\skills\3d-anime"
    New-Item -ItemType Directory -Path (Split-Path $ClaudeDst) -Force | Out-Null
    if (Test-Path $ClaudeDst) { Remove-Item -Recurse -Force $ClaudeDst }
    Copy-Item -Recurse -Force $Src $ClaudeDst
    Write-Host "  [OK] Installed to Claude Code: $ClaudeDst"

    $GeminiRoot = Join-Path $HOME ".gemini"
    if (Test-Path $GeminiRoot) {
        $AgyDst = Join-Path $GeminiRoot "config\skills\3d-anime"
        New-Item -ItemType Directory -Path (Split-Path $AgyDst) -Force | Out-Null
        if (Test-Path $AgyDst) { Remove-Item -Recurse -Force $AgyDst }
        Copy-Item -Recurse -Force $Src $AgyDst
        Write-Host "  [OK] Installed to Antigravity: $AgyDst"
    }

    Write-Host ""
    Write-Host "Done! Restart your AI agent and ask: '3d-anime スキルで光学系のテストアニメを1本作って'"
} finally {
    if (Test-Path $Tmp) { Remove-Item -Recurse -Force $Tmp }
}
