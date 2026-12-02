# PyInstaller spec of the desktop app: one folder dist\PravaahForge with PravaahForge.exe - runs without
# Python. Each program's pages, rules and decisions go with it; the data goes to the master folder chosen on the
# first run (app.py).
#     .venv\Scripts\python -m PyInstaller PravaahForge.spec --noconfirm        (build_exe.bat)
from PyInstaller.utils.hooks import collect_submodules

datas = []
for prog in ("sewer", "water"):
    datas += [(f"{prog}/static", f"{prog}/static"), (f"{prog}/rules", f"{prog}/rules"),
              (f"{prog}/decisions", f"{prog}/decisions")]
datas += [("launcher/static", "launcher/static"),             # the start page's script and icons
          ("installer/PravaahForge.ico", "."),           # the icon of the windows and of the tray (app.py)
          ("LICENSE", ".")]

a = Analysis(
    ["app.py"],
    pathex=["."],
    datas=datas,
    # the modules imported inside functions (the launcher imports a program only when it is chosen): all of them
    hiddenimports=collect_submodules("sewer") + collect_submodules("water") + collect_submodules("launcher"),
    excludes=["tkinter", "pytest", "IPython", "ruff"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="PravaahForge", console=False,
          icon="installer/PravaahForge.ico")
coll = COLLECT(exe, a.binaries, a.datas, name="PravaahForge")
