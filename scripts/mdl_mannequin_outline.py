"""
マネキン(mdl_mannequin.py)に、モディファイアだけのアウトライン(Solidify の裏返しの殻。Freestyleなし)を付けた版。
実行: gh workflow run model.yml -f script=mdl_mannequin_outline -f tag=mannequin-outline-v1
"""
import sys, os
sys.path.append(os.path.dirname(__file__))
import mdl_mannequin as M

if __name__ == "__main__":
    M.main(outline=True)
