"""Blender(headless)で、ダウンロード済みのアドオンzipを実行時に入れて有効にする。
使い方(Blenderのスクリプト内):
    import addons_lib; addons_lib.enable("antlandscape", "cell_fracture", "CityGenerator")
    addons_lib.enable()  # ADDONS_DIR にあるzipを全部
--factory-startup でも効く(設定ファイルに頼らず、毎回この場で入れる)。
"""
import glob, os
import bpy

def enable(*ids, addons_dir=None):
    d = addons_dir or os.environ.get("ADDONS_DIR", "addons")
    ids = ids or [os.path.basename(p)[:-4] for p in sorted(glob.glob(os.path.join(d, "*.zip")))]
    done = []
    for i in ids:
        mod = f"bl_ext.user_default.{i}"
        if mod not in bpy.context.preferences.addons:
            p = os.path.join(d, f"{i}.zip")
            if not os.path.isfile(p):
                raise FileNotFoundError(f"{p} が無い(workflowの addons 入力に {i} を入れたか)")
            bpy.ops.extensions.package_install_files(filepath=p, repo="user_default", enable_on_install=True)
        if mod not in bpy.context.preferences.addons:
            raise RuntimeError(f"{i} を有効にできなかった")
        done.append(i)
    print("addons enabled:", done)
    return done
