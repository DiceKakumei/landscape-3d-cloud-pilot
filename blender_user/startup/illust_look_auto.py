"""Blenderの起動時に addons/illust_look を自動で登録する(登録だけ。絵は enable するまで変わらない)。
環境変数 BLENDER_USER_SCRIPTS をこの blender_user フォルダに向けると効く。以後どのスクリプトでも import illust_look でよい。
--factory-startup を付けた起動では読まれない(Blenderの仕様)。そのときは addons を sys.path に足し、illust_look.register() を呼ぶ。
"""
import os
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "addons"))
from illust_look import register, unregister  # noqa: E402,F401  Blender が startup の register() を呼ぶ
