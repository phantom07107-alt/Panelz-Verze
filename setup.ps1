$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
}
function Install-Package([string]$Id) {
  & winget install --id $Id --exact --source winget
  if ($LASTEXITCODE -ne 0) { throw "Installation failed: $Id. If already installed, reopen Setup.bat." }
  Refresh-Path
}
function Python312 {
  $candidates = @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe","$env:ProgramFiles\Python312\python.exe","C:\Python312\python.exe")
  foreach ($p in $candidates) { if (Test-Path $p) { return $p } }
  if (Get-Command py -ErrorAction SilentlyContinue) {
     $p = & py -3.12 -c "import sys; print(sys.executable)" 2>$null
     if ($LASTEXITCODE -eq 0) { return $p }
  }
  return $null
}
try {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'Install Microsoft App Installer (winget) from the Microsoft Store first.' }
  $python = Python312
  if (-not $python) { Install-Package 'Python.Python.3.12'; $python = Python312 }
  if (-not $python) { throw 'Python 3.12 not found after installation. Restart Setup.bat.' }
  if (-not (Get-Command tesseract -ErrorAction SilentlyContinue) -and -not (Test-Path "$env:ProgramFiles\Tesseract-OCR\tesseract.exe")) { Install-Package 'UB-Mannheim.TesseractOCR' }
  if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { Install-Package 'Gyan.FFmpeg' }
  if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) { Install-Package 'Ollama.Ollama' }
  if (-not (Test-Path '.venv\Scripts\python.exe')) { & $python -m venv .venv; if ($LASTEXITCODE) { throw 'Virtual environment creation failed.' } }
  & .\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-optional.txt
  if ($LASTEXITCODE) { throw 'Python dependency installation failed.' }
  if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) { throw 'Ollama not found. Restart Setup.bat after installation.' }
  & ollama pull qwen2.5:3b
  if ($LASTEXITCODE) { throw 'Ollama model download failed. Start Ollama and retry Setup.bat.' }
  & .\.venv\Scripts\python.exe -m unittest discover -v
  if ($LASTEXITCODE) { throw 'Smoke checks failed. Please report the failure on GitHub.' }
  Write-Host 'Setup complete. Opening Panelz Verze.'
  & .\.venv\Scripts\python.exe desktop_app.py
  exit $LASTEXITCODE
} catch { Write-Error $_ -ErrorAction Continue; exit 1 }
