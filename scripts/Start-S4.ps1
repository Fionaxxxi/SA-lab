param([Parameter(Mandatory)][string]$ListenAddress,[string]$Output='gateway-health.json')
$ErrorActionPreference='Stop'
if (!$env:CONDA_PREFIX) { throw '先激活自己的项目 Conda 环境' }
$py=Join-Path $env:CONDA_PREFIX 'python.exe'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
  & $py -c "import uvicorn, fastapi, vosk, onnxruntime, jsonschema; import sys; assert sys.version_info[:2] == (3,11)"
  if ($LASTEXITCODE) { throw '请安装项目锁定依赖，确认 Python 3.11' }
  $job=Start-Job -ArgumentList $ListenAddress,([IO.Path]::GetFullPath($Output,(Get-Location).Path)) -ScriptBlock {
    param($ip,$file)
    $client=New-Object System.Net.WebClient
    $client.Proxy=$null
    $deadline=(Get-Date).AddMinutes(3)
    while ((Get-Date) -lt $deadline) {
      try {
        $body=$client.DownloadString("http://${ip}:8000/healthz")
        $h=$body | ConvertFrom-Json
        if ($h.demo -eq $false -and $h.config_version -eq 'rules-v2' -and
            (@('M1','M2','M3','M4' | Where-Object {$h.modules.$_.available -ne $true}).Count -eq 0)) {
          [IO.File]::WriteAllText($file,$body)
          Write-Host "探活通过：$file"
          return
        }
      } catch {}
      Start-Sleep -Seconds 2
    }
    Write-Warning '探活未通过，请检查网关窗口和模型'
  }
  try { & "$PSScriptRoot/Start-Gateway.ps1" -Python $py -ListenAddress $ListenAddress }
  finally { Receive-Job $job; Remove-Job $job -Force }
} finally { Pop-Location }
