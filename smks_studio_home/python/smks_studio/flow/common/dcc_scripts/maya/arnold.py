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


def connect_cryptomattes():
    """
    Connects a cryptomatte shader to cryptomatte aovs found in the scene
    This will check for any aovs containing 'crypto' in its name, and connect them to a cryptomatte shader
    Shader connection for cryptomattes are not stored when exporting aovs,
    so it won't show up in the render, use this function to fix it.
    """

    # Get or create cryptomatte shader
    cryptomatte_shaders = cmds.ls(type="cryptomatte")

    if cryptomatte_shaders and len(cryptomatte_shaders) > 0:
        cryptomatte_shader = cryptomatte_shaders[len(cryptomatte_shaders) - 1]
    else:
        # to finish, let's create a new shader in the scene if none was found
        ai_name = "_aov_cryptomatte"  # Default name of the cryptomatte shader when Arnold creates it
        cryptomatte_shader = cmds.shadingNode("cryptomatte", name=ai_name, asShader=True)

    current_aovs = mtoa.aovs.getAOVs()
    crypto_aovs = [crypto.node for crypto in current_aovs if "crypto" in crypto.node]

    for crypto_aov in crypto_aovs:
        # connect the output shader to "defaultValue"
        cmds.connectAttr("{}.outColor".format(cryptomatte_shader), "{}.defaultValue".format(crypto_aov), force=True)

