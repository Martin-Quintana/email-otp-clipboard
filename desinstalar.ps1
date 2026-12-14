# Desinstala "Códigos de verificación al portapapeles":
# cierra el programa, borra la contraseña guardada, los accesos directos,
# la configuración y la carpeta del programa. No toca Python.

$destino = Join-Path $env:LOCALAPPDATA 'Programs\CodigosVerificacion'
$datos   = Join-Path $env:APPDATA 'CodigosVerificacion'
$nombre  = 'Codigos de verificacion'

Write-Host 'Cerrando el programa...'
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*codigos.py*' } |
    ForEach-Object { Invoke-CimMethod -InputObject $_ -MethodName Terminate -ErrorAction SilentlyContinue | Out-Null }
Start-Sleep -Seconds 1

Write-Host 'Borrando la contraseña del Administrador de credenciales...'
$py = Join-Path $destino 'venv\Scripts\python.exe'
if (Test-Path $py) {
    & $py -c "import json, os, keyring; p = os.path.join(os.environ['APPDATA'], 'CodigosVerificacion', 'config.json'); e = json.load(open(p, encoding='utf-8')).get('email') if os.path.exists(p) else None; e and keyring.delete_password('CodigosVerificacion', e)"
}

Write-Host 'Borrando accesos directos, configuración y archivos...'
foreach ($carpeta in @([Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('Programs'))) {
    Remove-Item (Join-Path $carpeta "$nombre.lnk") -ErrorAction SilentlyContinue
}
Remove-Item $datos -Recurse -Force -ErrorAction SilentlyContinue
# La carpeta del programa se borra al final, porque este script puede estar dentro.
Start-Process cmd -ArgumentList "/c timeout /t 2 >nul & rmdir /s /q `"$destino`"" -WindowStyle Hidden

Write-Host "`nDesinstalado. Si ya no la necesitas, revoca la contraseña de aplicación en https://myaccount.google.com/apppasswords" -ForegroundColor Green
