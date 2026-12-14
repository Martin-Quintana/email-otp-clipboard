<p align="center">
  <img src="docs/banner.svg" alt="Códigos al portapapeles" width="100%">
</p>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

<p align="center">
  <a href="https://github.com/Martin-Quintana/email-otp-clipboard/releases/latest/download/OTP-to-Clipboard-Setup.exe"><img alt="Descargar" src="https://img.shields.io/badge/descargar-Windows-2563eb?style=for-the-badge&logo=windows&logoColor=white"></a>
  <a href="https://github.com/Martin-Quintana/email-otp-clipboard/actions/workflows/tests.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/Martin-Quintana/email-otp-clipboard/tests.yml?style=for-the-badge&label=tests"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.9%2B-3776ab?style=for-the-badge&logo=python&logoColor=white">
  <img alt="Licencia MIT" src="https://img.shields.io/badge/licencia-MIT-16a34a?style=for-the-badge">
</p>

<p align="center">
  <b>Te llega un correo con un código de verificación → el código ya está en tu portapapeles.</b><br>
  Solo tienes que pegarlo con <kbd>Ctrl</kbd> + <kbd>V</kbd>.<br>
  Y tus códigos de <b>Google Authenticator</b>, a un atajo de teclado.
</p>

---

El iPhone y el Mac lo hacen solos: llega un código y te lo ofrecen para rellenar. **En Windows no existe nada parecido para el correo**, así que esto es una pequeña app que se queda junto al reloj, vigila tu bandeja de entrada y, cuando llega un código, lo copia y te avisa con una notificación.

🌐 Web: **https://martin-quintana.github.io/email-otp-clipboard/es.html**

## ✨ Qué hace

- 📋 **Copia el código automáticamente** al portapapeles en unos segundos.
- 🔔 **Te avisa** con una notificación de Windows: *«482913 copiado al portapapeles»*.
- 🧠 **Entiende los formatos habituales**, en español y en inglés: `482913`, `482 913`, `482-913`, `G-482913`, códigos alfanuméricos como `F7K2Q`, el código en el asunto o en grande en un correo HTML…
- 🚫 **No se confunde** con números de pedido, facturas, años ni enlaces.
- 👀 **No toca tu correo**: no marca nada como leído, no borra ni mueve nada.
- 🔐 **Tu contraseña está a salvo**: se guarda cifrada en el Administrador de credenciales de Windows, nunca en un archivo de texto. No hay servidores intermedios: todo pasa entre tu PC y Gmail.
- 🔢 **Códigos 2FA de Google Authenticator en el PC**: los importas una vez (siguen también en tu móvil) y los copias con <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>C</kbd>.
- 🎨 **Interfaz moderna al estilo Windows 11**, en modo claro u oscuro según tu Windows.
- 🚀 **Arranca sola** al encender el PC.

## 📥 Instalación

1. **[Descarga el instalador](https://github.com/Martin-Quintana/email-otp-clipboard/releases/latest/download/OTP-to-Clipboard-Setup.exe)** (`OTP-to-Clipboard-Setup.exe`) y ábrelo. No necesitas Python ni permisos de administrador.
   - Como el instalador aún no está firmado digitalmente, Windows puede mostrar *«Windows protegió su PC»*: pulsa **Más información → Ejecutar de todas formas**.
2. Se abrirá una ventana para **conectar tu Gmail** (mira abajo cómo conseguir la contraseña de aplicación).
3. ¡Listo! Verás un icono azul con tres puntos junto al reloj. La encontrarás en el menú Inicio como *Códigos de verificación*.

Para actualizar, descarga e instala la versión nueva encima: se conservan tu configuración y tus cuentas.

<details>
<summary>Otra forma: instalar desde el código (con Python)</summary>

[Descarga el ZIP](https://github.com/Martin-Quintana/email-otp-clipboard/releases/latest/download/email-otp-clipboard.zip), descomprímelo y haz doble clic en `instalar.bat`. Si no tienes Python, lo instala él solo.
</details>

### 🔑 La contraseña de aplicación de Google

Por seguridad, el programa **no usa tu contraseña normal de Gmail**, sino una *contraseña de aplicación*: una clave de 16 letras que solo sirve para leer el correo y que puedes revocar cuando quieras.

1. Activa la [verificación en 2 pasos](https://myaccount.google.com/signinoptions/twosv) si no la tienes (es obligatoria para crear contraseñas de aplicación).
2. Entra en **[myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)**.
3. Escribe un nombre (por ejemplo, *Códigos PC*) y pulsa **Crear**.
4. Copia las 16 letras y pégalas en la ventana del programa (con o sin espacios, da igual).

## 🖱️ Uso

No tienes que hacer nada: pide un código en cualquier web y, cuando llegue el correo, aparecerá la notificación y el código estará listo para pegar.

Con **clic derecho en el icono** tienes:

| Opción | Para qué |
| --- | --- |
| **Copiar último código** | Vuelve a copiarlo si has copiado otra cosa entre medias (también con un clic normal en el icono). |
| **Códigos 2FA** | Tus cuentas de Google Authenticator: elige una y copia su código. También para importar y gestionar cuentas. |
| **Pausar** | Deja de vigilar el correo hasta que lo vuelvas a activar. |
| **Cambiar cuenta…** | Borra la contraseña guardada y te pide otra cuenta. |
| **Abrir registro** | Muestra qué ha hecho el programa (nunca guarda los códigos). |
| **Salir** | Cierra el programa hasta el próximo reinicio. |

## 🔢 Códigos de Google Authenticator (2FA)

Los códigos de 6 cifras que cambian cada 30 segundos no llegan por correo: el móvil los calcula con una clave secreta. Si copias esas claves al PC, la app calcula exactamente los mismos códigos que tu móvil, **a la vez y sin conexión**.

<p align="center">
  <img src="docs/selector.png" alt="Ventana de códigos 2FA" width="400">
  &nbsp;
  <img src="docs/importar.png" alt="Ventana para importar cuentas" width="448">
</p>

**Importar tus cuentas (una sola vez)**

1. Clic derecho en el icono → **Códigos 2FA → Importar desde Google Authenticator…**
2. En el móvil, abre Google Authenticator → menú → **Transferir cuentas → Exportar cuentas**, elige las cuentas y aparecerá un QR (o varios, si tienes muchas).
3. Lee el QR con una de estas opciones:
   - **Escanear con la cámara del PC**, si tienes webcam.
   - **Abrir una imagen o captura del QR**: haz una captura en el móvil (en iPhone se puede; en Android, Google Authenticator la bloquea y tendrás que hacerle una foto con otro dispositivo) y pásala al PC por cable. Después borra la imagen, porque contiene tus claves.
   - **Leer un QR que se ve en la pantalla**: para QR que ya están en el PC (por ejemplo, cuando una web te ofrece activar el 2FA: escanéalo con el móvil y léelo también aquí).
   - **Escribir la clave a mano**, si la web te da la clave en texto.

> **Tus cuentas siguen en el móvil.** Exportar no las borra: si Google Authenticator te pregunta si quieres eliminarlas, di que no.

**Usarlos**

Pulsa <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>C</kbd> en cualquier momento, escribe parte del nombre (por ejemplo `git`) y pulsa <kbd>Enter</kbd>: el código queda copiado y la ventana se cierra. Si al código le quedan menos de 4 segundos, la app espera al siguiente para que no te caduque al pegarlo. También puedes elegir la cuenta desde el menú del icono.

Las claves se guardan **cifradas con DPAPI de Windows** en `%APPDATA%\CodigosVerificacion\cuentas2fa.dat`: solo tu usuario de Windows puede descifrarlas.

## ⚙️ Cómo funciona

```mermaid
flowchart LR
    A[📧 Llega un correo<br>a Gmail] --> B{¿Habla de un código<br>de verificación?}
    B -- No --> X[Se ignora]
    B -- Sí --> C[Extrae el código<br>del asunto o del texto]
    C --> D[📋 Lo copia al<br>portapapeles]
    D --> E[🔔 Notificación<br>de Windows]
```

- Se conecta a Gmail por **IMAP** (conexión cifrada) y mira la bandeja de entrada cada 5 segundos.
- Solo revisa los correos que **llegan mientras está abierto** y que tengan menos de 15 minutos; los antiguos los ignora.
- Si se corta Internet o el PC entra en suspensión, se reconecta solo.

## 🛠️ Configuración avanzada

Los ajustes están en `%APPDATA%\CodigosVerificacion\config.json`:

```json
{
  "email": "tu.correo@gmail.com",
  "servidor_imap": "imap.gmail.com",
  "puerto": 993,
  "intervalo_segundos": 5,
  "antiguedad_maxima_minutos": 15,
  "atajo_2fa": "ctrl+alt+c"
}
```

`atajo_2fa` admite combinaciones como `ctrl+shift+f9` o `win+alt+2`.

Cambiando `servidor_imap` debería funcionar con otros proveedores que permitan IMAP con contraseña de aplicación (por ejemplo `imap.mail.yahoo.com` o `imap.mail.me.com` para iCloud), aunque solo está probado con Gmail. Reinicia el programa después de editarlo.

## ❓ Preguntas frecuentes

<details>
<summary><b>No aparece la notificación al llegar un código</b></summary>

- Comprueba que el icono está junto al reloj (puede estar escondido en la flecha <kbd>^</kbd>).
- Pasa el ratón por encima del icono: debe decir *Vigilando*. Si dice *Contraseña rechazada*, usa **Cambiar cuenta…** y crea una contraseña de aplicación nueva.
- Si el correo cae en **Spam**, no se lee (solo se vigila la bandeja de entrada).
- Revisa que las notificaciones de la app no estén silenciadas en *Configuración → Sistema → Notificaciones*.
- Si un correo concreto no se detecta, [abre un issue](https://github.com/Martin-Quintana/email-otp-clipboard/issues) con el texto del correo (¡cambia el código y tus datos!).
</details>

<details>
<summary><b>¿Es seguro?</b></summary>

El programa solo habla con el servidor de tu correo, con conexión cifrada. La contraseña de aplicación se guarda con el Administrador de credenciales de Windows, igual que las contraseñas de otras apps. El código es corto y abierto: puedes leer exactamente lo que hace en [`codigos.py`](codigos.py). Y si dejas de usarlo, revoca la contraseña de aplicación en Google y deja de funcionar al instante.
</details>

<details>
<summary><b>¿Es seguro tener los códigos 2FA en el PC?</b></summary>

Es un compromiso entre comodidad y seguridad, el mismo que haces con gestores de contraseñas como Bitwarden o 1Password cuando guardan el 2FA. Las claves están cifradas y ligadas a tu usuario de Windows, así que un archivo robado no sirve en otro PC. Pero quien pueda entrar en tu sesión de Windows tendría el segundo factor. Usa una contraseña o Windows Hello en tu PC, y para cuentas muy sensibles (banco, correo principal) puedes dejar el 2FA solo en el móvil.
</details>

<details>
<summary><b>¿Sirve como alternativa a Authy Desktop?</b></summary>

Para los códigos TOTP, sí: muestra en tu PC con Windows los mismos códigos que tu app de autenticación, cifrados y sin conexión. No sincroniza entre dispositivos como hacía Authy: tu móvil sigue siendo la copia principal.
</details>

<details>
<summary><b>¿Funciona con Outlook / Hotmail?</b></summary>

Microsoft ya no permite el acceso IMAP con contraseña a las cuentas personales de Outlook.com, así que por ahora no. Una alternativa es reenviar automáticamente los correos a una cuenta de Gmail.
</details>

<details>
<summary><b>¿Y los códigos que llegan por SMS?</b></summary>

Esta app es solo para el correo. Para los SMS en un móvil Android, la app **Enlace Móvil** de Windows ya muestra un botón *Copiar código* en la notificación.
</details>

## 🗑️ Desinstalar

Ve a *Configuración → Aplicaciones → Aplicaciones instaladas*, busca **OTP to Clipboard** y pulsa **Desinstalar**. Te preguntará si quieres borrar también la contraseña guardada, tus cuentas 2FA del PC (las del móvil no se tocan) y la configuración.

Si la instalaste con el ZIP (versión de Python), ejecuta en su lugar en PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\CodigosVerificacion\desinstalar.ps1"
```
 Después, revoca la contraseña de aplicación en [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).

## 👩‍💻 Para desarrolladores

```powershell
pip install -r requirements.txt
python codigos.py                 # arranca la app
python tests/test_extraccion.py   # pruebas de la detección de códigos
python tests/test_autenticador.py # pruebas de 2FA (vectores del RFC 6238, importación, cifrado, QR)

# Crear el .exe y el instalador (necesita Inno Setup 6: winget install JRSoftware.InnoSetup)
powershell -ExecutionPolicy Bypass -File empaquetado\compilar.ps1   # → dist\OTP-to-Clipboard-Setup.exe
```

Al publicar una release en GitHub, [una acción](.github/workflows/release.yml) compila el instalador desde el código y lo adjunta automáticamente.

- [`codigos.py`](codigos.py): la app, el icono y la vigilancia del correo. La detección de códigos está en `extraer_codigo()`; si añades un formato nuevo, añade también un caso en [`tests/test_extraccion.py`](tests/test_extraccion.py).
- [`autenticador.py`](autenticador.py): el 2FA (TOTP, importación de Google Authenticator, almacén cifrado, atajo y ventanas).
- [`estilo.py`](estilo.py): el aspecto Windows 11 (tema claro/oscuro con [sv-ttk](https://github.com/rdbende/Sun-Valley-ttk-theme), barra de título, iconos Fluent y componentes).

¡Los pull requests son bienvenidos!

---

<p align="center"><sub>Hecho con ☕ para no tener que abrir el correo cada vez que una web te pide un código.</sub></p>
