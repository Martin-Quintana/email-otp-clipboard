# Compila la app como .exe (PyInstaller) y crea el instalador (Inno Setup).
# Uso:  powershell -ExecutionPolicy Bypass -File empaquetado\compilar.ps1
# Resultado: dist\OTP-to-Clipboard-Setup.exe
param(
    [string]$Python = '',
    [string]$Iscc = ''
)
$ErrorActionPreference = 'Stop'
$raiz = Split-Path $PSScriptRoot -Parent
Set-Location $raiz

# Versión: la que pone en codigos.py
$version = [regex]::Match((Get-Content codigos.py -Raw -Encoding UTF8), 'VERSION = "([\d.]+)"').Groups[1].Value
if (-not $version) { throw 'No se encontró VERSION en codigos.py' }
Write-Host "Versión $version"

# Entorno de compilación aparte (no toca el Python del sistema)
$venvPy = Join-Path $raiz '.venv-build\Scripts\python.exe'
if (-not (Test-Path $venvPy)) {
    if (-not $Python) { $Python = (Get-Command python -ErrorAction Stop).Source }
    & $Python -m venv .venv-build
    if ($LASTEXITCODE) { throw 'No se pudo crear .venv-build' }
}
& $venvPy -m pip install -q --disable-pip-version-check -r requirements.txt pyinstaller
if ($LASTEXITCODE) { throw 'pip install falló' }

# Información de versión que Windows muestra en las propiedades del .exe
$v = ($version.Split('.') + @('0', '0', '0'))[0..3] -join ', '
$info = @"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($v), prodvers=($v)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Martin-Quintana'),
      StringStruct('FileDescription', 'OTP to Clipboard - Códigos de verificación'),
      StringStruct('FileVersion', '$version'),
      StringStruct('InternalName', 'CodigosVerificacion'),
      StringStruct('LegalCopyright', 'MIT License'),
      StringStruct('OriginalFilename', 'CodigosVerificacion.exe'),
      StringStruct('ProductName', 'OTP to Clipboard'),
      StringStruct('ProductVersion', '$version')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@
Set-Content -Path empaquetado\version_info.txt -Value $info -Encoding UTF8

& $venvPy -m PyInstaller --noconfirm --clean --distpath dist --workpath build empaquetado\codigos.spec
if ($LASTEXITCODE) { throw 'PyInstaller falló' }

# Instalador
if (-not $Iscc) {
    $Iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
              "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
              "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $Iscc) { throw 'No se encontró Inno Setup 6 (winget install JRSoftware.InnoSetup)' }
& $Iscc /Qp "/DVersion=$version" empaquetado\instalador.iss
if ($LASTEXITCODE) { throw 'Inno Setup falló' }
Get-Item dist\OTP-to-Clipboard-Setup.exe | Select-Object Name, @{n = 'MB'; e = { [math]::Round($_.Length / 1MB, 1) } }
