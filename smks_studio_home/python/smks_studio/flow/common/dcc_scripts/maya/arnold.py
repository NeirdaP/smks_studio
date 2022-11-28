"""
Utils module for arnold for maya
"""
try:
    import maya.cmds as cmds
    import maya.utils as mu

except ImportError:
    raise Exception("Arnold module should be used inside maya")

try:
    import mtoa
except ImportError:
    raise Exception("Cant use Arnold module without Arnold plugin loaded")


def set_as_current_renderer():
    """
    Sets arnold as the current renderer
    """
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")

