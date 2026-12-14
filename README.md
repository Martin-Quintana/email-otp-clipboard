<p align="center">
  <img src="docs/banner-en.svg" alt="OTP to Clipboard" width="100%">
</p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a></p>

<p align="center">
  <a href="https://github.com/Martin-Quintana/email-otp-clipboard/releases/latest/download/OTP-to-Clipboard-Setup.exe"><img alt="Download" src="https://img.shields.io/badge/download-Windows-2563eb?style=for-the-badge&logo=windows&logoColor=white"></a>
  <a href="https://github.com/Martin-Quintana/email-otp-clipboard/actions/workflows/tests.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/Martin-Quintana/email-otp-clipboard/tests.yml?style=for-the-badge&label=tests"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.9%2B-3776ab?style=for-the-badge&logo=python&logoColor=white">
  <img alt="MIT license" src="https://img.shields.io/badge/license-MIT-16a34a?style=for-the-badge">
</p>

<p align="center">
  <b>An email with a verification code arrives → the code is already on your clipboard.</b><br>
  Just press <kbd>Ctrl</kbd> + <kbd>V</kbd>.<br>
  And your <b>Google Authenticator</b> codes on your PC, one shortcut away.
</p>

---

iPhone and Mac do it on their own: a code arrives and they offer to fill it in. **Windows has nothing like it for email codes**, and since Authy shut down its desktop app there's no simple way to get your **2FA codes on a Windows PC** either. This is a small free, open-source tray app that does both:

- It **watches your Gmail inbox** and, when a verification code (OTP) arrives, **copies it to the clipboard** and shows a notification.
- It shows your **Google Authenticator (TOTP) codes on your PC**, the same ones as your phone, at the same time and offline. Press <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>C</kbd>, type part of the name, hit <kbd>Enter</kbd>.

🌐 Website: **https://martin-quintana.github.io/email-otp-clipboard/**

> The interface is currently in Spanish. Code detection works with English and Spanish emails.

## ✨ Features

- 📋 **Auto-copies email verification codes** to your clipboard within seconds.
- 🔔 **Windows notification**: *"482913 copied to clipboard"*.
- 🧠 **Understands common formats** in English and Spanish: `482913`, `482 913`, `482-913`, `G-482913`, alphanumeric codes like `F7K2Q`, codes in the subject or in big type in HTML emails…
- 🚫 **No false positives** from order numbers, invoices, years or links.
- 👀 **Doesn't touch your email**: never marks anything as read, deletes or moves messages.
- 🔢 **Google Authenticator codes on Windows**: import your accounts once from Google Authenticator's *Transfer accounts* QR. They **stay on your phone too**.
- 🔐 **Your secrets are safe**: the Gmail app password lives in the Windows Credential Manager and 2FA keys are encrypted with Windows DPAPI. No servers in between: everything stays between your PC and Gmail.
- 🎨 **Modern Windows 11 look**, light or dark following your Windows theme.
- 🚀 **Starts with Windows** and lives next to the clock.

<p align="center">
  <img src="docs/selector.png" alt="2FA codes window" width="400">
  &nbsp;
  <img src="docs/importar.png" alt="Import accounts window" width="448">
</p>

## 📥 Install

1. **[Download the installer](https://github.com/Martin-Quintana/email-otp-clipboard/releases/latest/download/OTP-to-Clipboard-Setup.exe)** (`OTP-to-Clipboard-Setup.exe`) and run it. No Python or admin rights needed.
   - The installer isn't digitally signed yet, so Windows may show *"Windows protected your PC"*: click **More info → Run anyway**.
2. A window opens to **connect your Gmail** (see below how to get an app password).
3. Done! You'll see a blue icon with three dots next to the clock. In the Start menu it's called *Códigos de verificación (OTP to Clipboard)*.

To update, download and install the new version on top: your settings and accounts are kept.

<details>
<summary>Alternative: install from source (with Python)</summary>

[Download the ZIP](https://github.com/Martin-Quintana/email-otp-clipboard/releases/latest/download/email-otp-clipboard.zip), unzip it and double-click `instalar.bat`. It installs Python if you don't have it.
</details>

### 🔑 Google app password

The app **doesn't use your normal Gmail password**. It uses an *app password*: a 16-letter key that can only read your email and that you can revoke at any time.

1. Turn on [2-Step Verification](https://myaccount.google.com/signinoptions/twosv) if you haven't (required for app passwords).
2. Go to **[myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)**.
3. Type a name (e.g. *PC codes*) and click **Create**.
4. Copy the 16 letters into the app's window (spaces don't matter).

## 🔢 Google Authenticator codes on your PC

The 6-digit codes that change every 30 seconds aren't sent to you: your phone computes them from a secret key. Copy those keys to your PC and the app computes exactly the same codes as your phone.

**Import your accounts (once)**

1. Right-click the tray icon → **Códigos 2FA → Importar desde Google Authenticator…**
2. On your phone, open Google Authenticator → menu → **Transfer accounts → Export accounts**, pick the accounts and a QR code appears (several if you have many).
3. Read the QR with one of these options:
   - **Webcam** scan.
   - **Open a screenshot or photo of the QR** (iPhone allows screenshots there; Android blocks them, so take a photo with another device). Transfer it by cable and delete it afterwards: it contains your keys.
   - **Read a QR shown on screen**, e.g. when a website offers to set up 2FA: scan it with your phone and read it here too.
   - **Paste an `otpauth://` link** or **type the secret key**.

> **Your accounts stay on your phone.** Exporting doesn't remove them: if Google Authenticator asks whether to delete them, say no.

**Use them**: press <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>C</kbd> anywhere, type part of the name (e.g. `git`) and press <kbd>Enter</kbd>. The code is copied and the window closes. If the code has less than 4 seconds left, the app waits for the next one so it doesn't expire while you paste it.

## ⚙️ How it works

```mermaid
flowchart LR
    A[📧 Email arrives<br>in Gmail] --> B{Is it about a<br>verification code?}
    B -- No --> X[Ignored]
    B -- Yes --> C[Extracts the code<br>from subject or body]
    C --> D[📋 Copies it to<br>the clipboard]
    D --> E[🔔 Windows<br>notification]
```

- Connects to Gmail over **IMAP** (encrypted) and checks the inbox every 5 seconds.
- Only looks at emails that **arrive while it's running** and are less than 15 minutes old.
- Reconnects on its own after network drops or sleep.

## 🛠️ Advanced settings

Settings live in `%APPDATA%\CodigosVerificacion\config.json`:

```json
{
  "email": "you@gmail.com",
  "servidor_imap": "imap.gmail.com",
  "puerto": 993,
  "intervalo_segundos": 5,
  "antiguedad_maxima_minutos": 15,
  "atajo_2fa": "ctrl+alt+c"
}
```

Changing `servidor_imap` should work with other providers that allow IMAP with an app password (e.g. `imap.mail.yahoo.com`, or `imap.mail.me.com` for iCloud), though it's only tested with Gmail. `atajo_2fa` accepts shortcuts like `ctrl+shift+f9` or `win+alt+2`. Restart the app after editing.

## ❓ FAQ

<details>
<summary><b>Is it safe to keep 2FA codes on my PC?</b></summary>

It's a trade-off between convenience and security, the same one password managers like Bitwarden or 1Password make when they store 2FA. The keys are encrypted and tied to your Windows user, so a stolen file is useless on another PC, but anyone who can log into your Windows session would have your second factor. Use a password or Windows Hello on your PC, and keep 2FA for very sensitive accounts (bank, main email) on your phone only if you prefer.
</details>

<details>
<summary><b>No notification when a code arrives</b></summary>

- Check the icon is next to the clock (it may be hidden behind the <kbd>^</kbd> arrow).
- Hover over the icon: it should say *Vigilando* (watching). If it says *Contraseña rechazada*, use **Cambiar cuenta…** and create a new app password.
- Emails in **Spam** aren't read (only the inbox is watched).
- If a specific email isn't detected, [open an issue](https://github.com/Martin-Quintana/email-otp-clipboard/issues) with its text (change the code and your details!).
</details>

<details>
<summary><b>Does it work with Outlook / Hotmail?</b></summary>

Microsoft no longer allows IMAP with passwords on personal Outlook.com accounts, so not for now. As a workaround, auto-forward those emails to a Gmail account.
</details>

<details>
<summary><b>What about codes sent by SMS?</b></summary>

This app is for email. For SMS on an Android phone, Windows' **Phone Link** app already shows a *Copy code* button in the notification.
</details>

<details>
<summary><b>Is it a good Authy Desktop alternative?</b></summary>

For TOTP codes, yes: it shows the same codes as your authenticator app on your Windows PC, encrypted and offline. It doesn't sync between devices like Authy did. Your phone keeps being the main copy.
</details>

## 🗑️ Uninstall

Go to *Settings → Apps → Installed apps*, find **OTP to Clipboard** and click **Uninstall**. It asks whether to also delete the saved password, the 2FA keys on the PC (your phone isn't touched) and the settings.

If you installed it from the ZIP (Python version), run this in PowerShell instead:

```powershell
powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\CodigosVerificacion\desinstalar.ps1"
```
 Then revoke the app password at [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).

## 👩‍💻 For developers

```powershell
pip install -r requirements.txt
python codigos.py                 # run the app
python tests/test_extraccion.py   # code detection tests
python tests/test_autenticador.py # 2FA tests (RFC 6238 vectors, import, encryption, QR)

# Build the .exe and the installer (needs Inno Setup 6: winget install JRSoftware.InnoSetup)
powershell -ExecutionPolicy Bypass -File empaquetado\compilar.ps1   # → dist\OTP-to-Clipboard-Setup.exe
```

When a GitHub release is published, [a workflow](.github/workflows/release.yml) builds the installer from source and attaches it automatically.

- [`codigos.py`](codigos.py): the app, tray icon and email watcher. Code detection is in `extraer_codigo()`; if you add a format, add a case to [`tests/test_extraccion.py`](tests/test_extraccion.py).
- [`autenticador.py`](autenticador.py): 2FA (TOTP, Google Authenticator import, encrypted storage, global shortcut and windows).
- [`estilo.py`](estilo.py): the Windows 11 look (light/dark theme with [sv-ttk](https://github.com/rdbende/Sun-Valley-ttk-theme), title bar, Fluent icons and components).

Pull requests are welcome, including translations of the interface!

---

<p align="center"><sub>Made with ☕ so you don't have to open your email every time a website asks for a code.</sub></p>
