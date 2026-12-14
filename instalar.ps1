# Instalador de "Códigos de verificación al portapapeles"
# - Instala Python si no lo tienes (con winget, desde python.org)
# - Copia el programa a %LOCALAPPDATA%\Programs\CodigosVerificacion
# - Crea un entorno aislado con sus dependencias
# - Lo añade al menú Inicio y al arranque de Windows, y lo abre

$ErrorActionPreference = 'Continue'
$origen  = $PSScriptRoot
$destino = Join-Path $env:LOCALAPPDATA 'Programs\CodigosVerificacion'
$nombre  = 'Codigos de verificacion'

function Paso($texto) { Write-Host "`n> $texto" -ForegroundColor Cyan }
function Fallo($texto) {
    Write-Host "`nERROR: $texto" -ForegroundColor Red
    Read-Host 'Pulsa Enter para cerrar'
    exit 1
}

function Buscar-Python {
    $candidatos = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $p = & py -3 -c "import sys; print(sys.executable)"
        if ($LASTEXITCODE -eq 0) { $candidatos += $p }
    }
    foreach ($patron in @("$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe",
                          "$env:ProgramFiles\Python3*\python.exe")) {
        $candidatos += Get-ChildItem $patron -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending | ForEach-Object FullName
    }
    foreach ($p in $candidatos) {
        if ($p -and (Test-Path $p)) {
            & $p -c "import sys, tkinter, venv; sys.exit(0 if sys.version_info >= (3, 9) else 1)"
            if ($LASTEXITCODE -eq 0) { return $p }
        }
    }
    return $null
}

Write-Host 'Códigos de verificación al portapapeles - instalador' -ForegroundColor White

Paso 'Buscando Python 3.9 o superior...'
$python = Buscar-Python
if (-not $python) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Fallo 'No se encontró Python ni winget. Instala Python desde https://www.python.org/downloads/ y vuelve a ejecutar el instalador.'
    }
    Paso 'Instalando Python 3.13 (puede tardar un par de minutos)...'
    winget install --id Python.Python.3.13 --scope user --silent --accept-package-agreements --disable-interactivity
    $python = Buscar-Python
    if (-not $python) { Fallo 'No se pudo instalar Python automáticamente. Instálalo desde https://www.python.org/downloads/' }
}
Write-Host "  Usando $python"

Paso 'Cerrando versiones anteriores que estén abiertas...'
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*codigos.py*' } |
    ForEach-Object { Invoke-CimMethod -InputObject $_ -MethodName Terminate -ErrorAction SilentlyContinue | Out-Null }

Paso "Copiando el programa a $destino..."
New-Item -ItemType Directory -Force $destino | Out-Null
Copy-Item (Join-Path $origen 'codigos.py'), (Join-Path $origen 'autenticador.py'), (Join-Path $origen 'estilo.py'), (Join-Path $origen 'requirements.txt'), (Join-Path $origen 'desinstalar.ps1') $destino -Force
if (-not (Test-Path (Join-Path $destino 'autenticador.py'))) { Fallo 'No se pudieron copiar los archivos.' }

Paso 'Preparando el entorno y las dependencias...'
$venv = Join-Path $destino 'venv'
if (-not (Test-Path "$venv\Scripts\python.exe")) {
    & $python -m venv $venv
    if ($LASTEXITCODE -ne 0) { Fallo 'No se pudo crear el entorno de Python.' }
}
& "$venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade -r (Join-Path $destino 'requirements.txt')
if ($LASTEXITCODE -ne 0) { Fallo 'No se pudieron instalar las dependencias (¿hay conexión a Internet?).' }

Paso 'Creando accesos directos (menú Inicio y arranque de Windows)...'
$pythonw = "$venv\Scripts\pythonw.exe"
$script  = Join-Path $destino 'codigos.py'
$shell   = New-Object -ComObject WScript.Shell
foreach ($carpeta in @([Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('Programs'))) {
    $acceso = $shell.CreateShortcut((Join-Path $carpeta "$nombre.lnk"))
    $acceso.TargetPath       = $pythonw
    $acceso.Arguments        = "`"$script`""
    $acceso.WorkingDirectory = $destino
    $acceso.Description      = 'Copia al portapapeles los códigos de verificación que te llegan por correo'
    $acceso.Save()
}

Paso 'Abriendo el programa...'
Start-Process -FilePath $pythonw -ArgumentList "`"$script`"" -WorkingDirectory $destino

Write-Host "`nListo. Si es la primera vez, se abrirá una ventana para conectar tu Gmail." -ForegroundColor Green
Write-Host 'Después verás un icono azul junto al reloj. Arrancará solo cada vez que enciendas el PC.'
Start-Sleep -Seconds 4
