# PyInstaller spec for FindMyHaystack Studio.
#
#   pip install -r studio/requirements.txt pyinstaller
#   pyinstaller studio/studio.spec
#
# Optional, put next to this file before building (the CI does this):
#   build/firmware/nrf51_firmware.bin, nrf52810_firmware.bin, nrf52_firmware.bin, esp32/{bootloader,partitions,firmware}.bin
#   build/openocd/  (an OpenOCD distribution with bin/ and openocd/scripts/)
# Works the same on macOS and Linux (then also build/openocd from the matching xPack OpenOCD).
import os
import sys

from PyInstaller.utils.hooks import collect_all, copy_metadata

HERE = os.path.abspath(SPECPATH)
REPO = os.path.dirname(HERE)
ENDPOINT = os.path.join(REPO, 'endpoint')
GOOGLE = os.path.join(ENDPOINT, 'google_findmy')

# The vendored GoogleFindMyTools are imported at runtime; list them so PyInstaller follows their imports
google_modules = []
for root, _, files in os.walk(GOOGLE):
    for name in files:
        if name.endswith('.py') and name != '__main__.py':
            rel = os.path.relpath(os.path.join(root, name), GOOGLE)[:-3]
            google_modules.append(rel.replace(os.sep, '.').removesuffix('.__init__'))

datas = [
    (os.path.join(HERE, 'ui'), 'ui'),
    (os.path.join(REPO, 'version'), '.'),
]
for folder in ('firmware', 'openocd'):
    path = os.path.join(HERE, 'build', folder)
    if os.path.isdir(path):
        datas.append((path, folder))

# Packages that read their own version at runtime (importlib.metadata) need their metadata
for package in ('gpsoauth', 'esptool', 'pywebview', 'selenium', 'undetected-chromedriver'):
    try:
        datas += copy_metadata(package)
    except Exception:
        pass

binaries = []
hiddenimports = ['google_service', 'patch_firmware', 'setuptools._distutils', 'setuptools._distutils.version'] + google_modules
for package in ('esptool', 'webview', 'undetected_chromedriver', 'selenium'):
    d, b, h = collect_all(package)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    [os.path.join(HERE, 'findmyhaystack_studio.py')],
    pathex=[HERE, REPO, ENDPOINT, GOOGLE],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=['tkinter', 'matplotlib', 'numpy', 'pytest'],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='FindMyHaystackStudio',
    icon=os.path.join(HERE, 'assets', 'icon.ico'),
    console=False,
    upx=False,
    disable_windowed_traceback=False,
)

if sys.platform == 'darwin':
    app = BUNDLE(exe, name='FindMyHaystack Studio.app', icon=os.path.join(HERE, 'assets', 'icon.png'),
                 bundle_identifier='de.supaeasy.findmyhaystack.studio')
