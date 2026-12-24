# pyinstaller Guionlisys.spec  ->  dist/Guionlisys.exe
a = Analysis(
    ["ventana.py"],
    datas=[("criterio.md", "."), ("assets/icon.ico", "assets"), ("guion.md", ".")],
    excludes=["rich", "pygments", "unittest", "pydoc", "numpy", "PIL._avif", "PIL._imagingft", "PIL._imagingcms", "setuptools", "pip"],
    optimize=2,
)
# Zonas horarias, traducciones y demos de Tcl/Tk: cientos de archivos que no se usan y frenan el arranque.
SOBRA = ("_tcl_data/tzdata", "_tcl_data/msgs", "_tk_data/msgs", "_tk_data/demos", "_tk_data/images")
a.datas = [d for d in a.datas if not d[0].replace("\\", "/").startswith(SOBRA)]
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, name="Guionlisys", icon="assets/icon.ico", console=False, upx=False)
