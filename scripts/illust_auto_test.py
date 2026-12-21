"""BLENDER_USER_SCRIPTS を付けて起動しただけで「イラスト調」が使えるか"""
import bpy

sc = bpy.context.scene
before = sc.compositing_node_group, sc.render.engine
assert hasattr(bpy.types.Scene, "illust_look") and hasattr(bpy.types.Material, "illust_outline"), "自動で登録されていない"
assert before[0] is None, "頼んでいないのにイラスト調がオンになっている"
bpy.ops.wm.read_homefile(use_empty=False, use_factory_startup=True)
sc = bpy.context.scene
assert "FINISHED" in bpy.ops.illust_look.toggle() and sc.compositing_node_group, "ファイルを開き直したあとに使えない"
import illust_look
illust_look.enable(sc, 影の濃さ=.6)
print("OK: 自動で読み込まれる")
