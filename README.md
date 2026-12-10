<p align="center">
  <img src="docs/banner.svg" alt="Códigos al portapapeles" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Martin-Quintana/email-otp-clipboard/releases/latest/download/email-otp-clipboard.zip"><img alt="Descargar" src="https://img.shields.io/badge/descargar-Windows-2563eb?style=for-the-badge&logo=windows&logoColor=white"></a>
  <a href="https://github.com/Martin-Quintana/email-otp-clipboard/actions/workflows/tests.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/Martin-Quintana/email-otp-clipboard/tests.yml?style=for-the-badge&label=tests"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.9%2B-3776ab?style=for-the-badge&logo=python&logoColor=white">
  <img alt="Licencia MIT" src="https://img.shields.io/badge/licencia-MIT-16a34a?style=for-the-badge">
</p>

<p align="center">
  <b>Te llega un correo con un código de verificación → el código ya está en tu portapapeles.</b><br>
  Solo tienes que pegarlo con <kbd>Ctrl</kbd> + <kbd>V</kbd>.
</p>

---

El iPhone y el Mac lo hacen solos: llega un código y te lo ofrecen para rellenar. **En Windows no existe nada parecido para el correo**, así que esto es una pequeña app que se queda junto al reloj, vigila tu bandeja de entrada y, cuando llega un código, lo copia y te avisa con una notificación.

## ✨ Qué hace

- 📋 **Copia el código automáticamente** al portapapeles en unos segundos.
- 🔔 **Te avisa** con una notificación de Windows: *«482913 copiado al portapapeles»*.
- 🧠 **Entiende los formatos habituales**, en español y en inglés: `482913`, `482 913`, `482-913`, `G-482913`, códigos alfanuméricos como `F7K2Q`, el código en el asunto o en grande en un correo HTML…
- 🚫 **No se confunde** con números de pedido, facturas, años ni enlaces.
- 👀 **No toca tu correo**: no marca nada como leído, no borra ni mueve nada.
- 🔐 **Tu contraseña está a salvo**: se guarda cifrada en el Administrador de credenciales de Windows, nunca en un archivo de texto. No hay servidores intermedios: todo pasa entre tu PC y Gmail.
- 🚀 **Arranca sola** al encender el PC.

## 📥 Instalación

1. **[Descarga el ZIP](https://github.com/Martin-Quintana/email-otp-clipboard/releases/latest/download/email-otp-clipboard.zip)** y descomprímelo.
2. Haz **doble clic en `instalar.bat`**.
   - Si no tienes Python, lo instala él solo.
   - Si Windows te avisa de que el archivo viene de Internet, pulsa *Más información → Ejecutar de todas formas*.
3. Se abrirá una ventana para **conectar tu Gmail** (mira abajo cómo conseguir la contraseña de aplicación).
4. ¡Listo! Verás un icono azul con tres puntos junto al reloj.

Después de instalar ya puedes borrar el ZIP y la carpeta descomprimida.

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
| **Pausar** | Deja de vigilar el correo hasta que lo vuelvas a activar. |
| **Cambiar cuenta…** | Borra la contraseña guardada y te pide otra cuenta. |
| **Abrir registro** | Muestra qué ha hecho el programa (nunca guarda los códigos). |
| **Salir** | Cierra el programa hasta el próximo reinicio. |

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
  "antiguedad_maxima_minutos": 15
}
```

Cambiando `servidor_imap` debería funcionar con otros proveedores que permitan IMAP con contraseña de aplicación (por ejemplo `imap.mail.yahoo.com` o `imap.mail.me.com` para iCloud), aunque solo está probado con Gmail. Reinicia el programa después de editarlo.

## ❓ Preguntas frecuentes

<details>
<summary><b>No aparece la notificación al llegar un código</b></summary>

- Comprueba que el icono está junto al reloj (puede estar escondido en la flecha <kbd>^</kbd>).
- Pasa el ratón por encima del icono: debe decir *Vigilando*. Si dice *Contraseña rechazada*, usa **Cambiar cuenta…** y crea una contraseña de aplicación nueva.
- Si el correo cae en **Spam**, no se lee (solo se vigila la bandeja de entrada).
- Revisa que las notificaciones de Python no estén silenciadas en *Configuración → Sistema → Notificaciones*.
- Si un correo concreto no se detecta, [abre un issue](https://github.com/Martin-Quintana/email-otp-clipboard/issues) con el texto del correo (¡cambia el código y tus datos!).
</details>

<details>
<summary><b>¿Es seguro?</b></summary>

El programa solo habla con el servidor de tu correo, con conexión cifrada. La contraseña de aplicación se guarda con el Administrador de credenciales de Windows, igual que las contraseñas de otras apps. El código es corto y abierto: puedes leer exactamente lo que hace en [`codigos.py`](codigos.py). Y si dejas de usarlo, revoca la contraseña de aplicación en Google y deja de funcionar al instante.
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

Ejecuta en PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\CodigosVerificacion\desinstalar.ps1"
```

Cierra el programa y borra la contraseña guardada, los accesos directos y la configuración. Python se queda instalado. Después, revoca la contraseña de aplicación en [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).

## 👩‍💻 Para desarrolladores

```powershell
pip install -r requirements.txt
python codigos.py                 # arranca la app
python tests/test_extraccion.py   # pruebas de la detección de códigos
```

Todo está en un solo archivo, [`codigos.py`](codigos.py). La detección de códigos está en `extraer_codigo()`. Si añades un formato nuevo, añade también un caso en [`tests/test_extraccion.py`](tests/test_extraccion.py). ¡Los pull requests son bienvenidos!

---

<details>
<summary>🇬🇧 <b>English</b></summary>

**Email verification codes → clipboard, automatically, on Windows.** Like iOS/macOS do, but for any PC: a tiny tray app watches your Gmail inbox over IMAP and, when an email with a verification code arrives, copies the code to your clipboard and shows a notification. Just press <kbd>Ctrl</kbd> + <kbd>V</kbd>.

- Download the [ZIP](https://github.com/Martin-Quintana/email-otp-clipboard/releases/latest/download/email-otp-clipboard.zip), unzip it and double-click `instalar.bat` (it installs Python if needed).
- Create a Google [app password](https://myaccount.google.com/apppasswords) (requires 2-Step Verification) and paste it in the window that opens.
- Your password is stored in the Windows Credential Manager. Nothing goes through third-party servers, emails are never marked as read, and codes are never logged.
- Detects Spanish and English emails (`code`, `OTP`, `PIN`, `G-123456`, `123 456`, alphanumeric codes…).
</details>

<p align="center"><sub>Hecho con ☕ para no tener que abrir el correo cada vez que una web te pide un código.</sub></p>
