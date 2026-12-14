# Especificación de PyInstaller: genera dist/CodigosVerificacion/CodigosVerificacion.exe
# Se usa desde empaquetado/compilar.ps1 (que antes crea version_info.txt).
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

RAIZ = Path(SPECPATH).parent
AQUI = Path(SPECPATH)

a = Analysis(
    [str(RAIZ / "codigos.py")],
    pathex=[str(RAIZ)],
    datas=collect_data_files("sv_ttk"),
    hiddenimports=["pystray._win32", "keyring.backends.Windows", "win32ctypes.core.ctypes"],
    excludes=["matplotlib", "numpy.tests", "pytest", "IPython"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CodigosVerificacion",
    icon=str(AQUI / "icono.ico"),
    version=str(AQUI / "version_info.txt"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="CodigosVerificacion", upx=False)
