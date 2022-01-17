def activate_kabaret_blender_session():
    import sys
    import os
    import importlib

    sys.path.append(os.path.join(os.path.dirname(__file__), "kabaret.blender_session", "src", "kabaret"))
    sys.modules["kabaret.blender_session"] = importlib.import_module("blender_session")


def install_smks_core():
    import sys
    import os

    sys.path.append(os.path.join(os.path.dirname(__file__)))
