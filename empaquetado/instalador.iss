; Instalador de "OTP to Clipboard – Códigos de verificación" (Inno Setup 6)
; Se compila con empaquetado\compilar.ps1, que pasa /DVersion=x.y.z
; Instala para el usuario actual (sin permisos de administrador) en
; %LOCALAPPDATA%\Programs\CodigosVerificacion, la misma carpeta que el
; instalador antiguo de PowerShell, al que sustituye.

#ifndef Version
  #define Version "0.0.0"
#endif
#define Nombre "OTP to Clipboard"
#define Acceso "Códigos de verificación (OTP to Clipboard)"
#define Exe "CodigosVerificacion.exe"
#define Web "https://martin-quintana.github.io/email-otp-clipboard/"

[Setup]
AppId={{5849B48E-5BF1-439B-8CCE-A605BB048B27}
AppName={#Nombre}
AppVersion={#Version}
AppVerName={#Nombre} {#Version}
AppPublisher=Martin-Quintana
AppPublisherURL={#Web}
AppSupportURL=https://github.com/Martin-Quintana/email-otp-clipboard/issues
AppUpdatesURL=https://github.com/Martin-Quintana/email-otp-clipboard/releases
AppComments=Copia al portapapeles los códigos de verificación del correo y muestra tus códigos de Google Authenticator.
VersionInfoVersion={#Version}
VersionInfoProductName={#Nombre}
VersionInfoDescription=Instalador de {#Nombre}
PrivilegesRequired=lowest
DefaultDirName={userpf}\CodigosVerificacion
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
UsePreviousTasks=yes
OutputDir=..\dist
OutputBaseFilename=OTP-to-Clipboard-Setup
SetupIconFile=icono.ico
UninstallDisplayIcon={app}\{#Exe}
UninstallDisplayName={#Nombre}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
ShowLanguageDialog=auto
CloseApplications=no

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
es.Arranque=Abrir automáticamente al iniciar Windows
en.Arranque=Start automatically with Windows
es.Abrir=Abrir {#Nombre} ahora
en.Abrir=Open {#Nombre} now
es.BorrarDatos=¿Borrar también tu configuración, la contraseña de aplicación guardada y tus cuentas 2FA de este PC?%n%nTus cuentas siguen en el móvil. Si vas a volver a instalarla, pulsa No.
en.BorrarDatos=Also delete your settings, the saved app password and your 2FA accounts from this PC?%n%nYour accounts stay on your phone. If you plan to reinstall, click No.

[Tasks]
Name: "arranque"; Description: "{cm:Arranque}"

[InstallDelete]
; Restos del instalador antiguo (script de Python con su propio entorno)
Type: filesandordirs; Name: "{app}\venv"
Type: files; Name: "{app}\codigos.py"
Type: files; Name: "{app}\autenticador.py"
Type: files; Name: "{app}\estilo.py"
Type: files; Name: "{app}\requirements.txt"
Type: files; Name: "{app}\desinstalar.ps1"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: files; Name: "{userstartup}\Codigos de verificacion.lnk"
Type: files; Name: "{userprograms}\Codigos de verificacion.lnk"
; Versión anterior del .exe: se sustituye entera para no dejar librerías viejas
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\CodigosVerificacion\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\{#Acceso}"; Filename: "{app}\{#Exe}"; Comment: "Copia al portapapeles los códigos de verificación del correo"
Name: "{userstartup}\{#Acceso}"; Filename: "{app}\{#Exe}"; Tasks: arranque

[Run]
Filename: "{app}\{#Exe}"; Description: "{cm:Abrir}"; Flags: nowait postinstall

[Code]
procedure CerrarApp();
var
  Codigo: Integer;
begin
  { La versión .exe }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM {#Exe}', '', SW_HIDE, ewWaitUntilTerminated, Codigo);
  { La versión antigua, que corría con pythonw.exe codigos.py }
  Exec('powershell.exe',
    '-NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name=''pythonw.exe''\" | ' +
    'Where-Object { $_.CommandLine -like ''*CodigosVerificacion*codigos.py*'' } | ' +
    'ForEach-Object { Invoke-CimMethod -InputObject $_ -MethodName Terminate | Out-Null }"',
    '', SW_HIDE, ewWaitUntilTerminated, Codigo);
  Sleep(800);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  CerrarApp();
  Result := '';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Codigo: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    CerrarApp();
    { En la desinstalación silenciosa (winget) se conservan los datos }
    if (not UninstallSilent) and
       (MsgBox(CustomMessage('BorrarDatos'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES) then
      Exec(ExpandConstant('{app}\{#Exe}'), '--borrar-datos', '', SW_HIDE, ewWaitUntilTerminated, Codigo);
  end;
end;
