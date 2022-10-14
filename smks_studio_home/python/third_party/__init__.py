def activate_kabaret_blender_session():
    import sys
    import os
    import importlib

    sys.path.append(os.path.join(os.path.dirname(__file__), "kabaret.blender_session", "src", "kabaret"))
    sys.modules["kabaret.blender_session"] = importlib.import_module("blender_session")


def install_smks_core():
    import sys
    import os

    smks_core_path = os.path.dirname(__file__)

    if smks_core_path not in sys.path:
        sys.path.append(smks_core_path)
