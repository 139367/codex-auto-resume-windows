# PyInstaller spec: 单文件 exe, 入口 run.py (与源码运行方式一致)
# 构建: pyinstaller --noconfirm packaging/codex-auto-resume.spec
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

a = Analysis(
    [os.path.join(ROOT, "run.py")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=[],
    datas=[],
    hiddenimports=["codex_auto_resume.cockpit_quota",
                   "codex_auto_resume.desktop_codex"],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="codex-auto-resume",
    debug=False,
    strip=False,
    upx=False,
    console=True,
)
