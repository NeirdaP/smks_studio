import sys
import os
import importlib


def activate_kabaret_blender_session():
    sys.path.append(os.path.join(os.path.dirname(__file__), "kabaret.blender_session", "src", "kabaret"))
    sys.modules["kabaret.blender_session"] = importlib.import_module("blender_session")


def smks_core_path():
    return os.path.join(os.path.dirname(__file__), "smks_core")


def install_smks_core():
    sys.path.append(smks_core_path())


def install_guibedos():
    sys.path.append(os.path.join(os.path.dirname(__file__), "guibedos"))
    import guibedos
    return guibedos
