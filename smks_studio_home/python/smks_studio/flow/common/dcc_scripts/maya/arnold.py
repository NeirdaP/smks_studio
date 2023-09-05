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

    if cryptomatte_shaders:
        cryptomatte_shader = cryptomatte_shaders[-1]
    else:
        # to finish, let's create a new shader in the scene if none was found
        ai_name = "_aov_cryptomatte"  # Default name of the cryptomatte shader when Arnold creates it
        cryptomatte_shader = cmds.shadingNode("cryptomatte", name=ai_name, asShader=True)

    current_aovs = mtoa.aovs.getAOVs()
    crypto_aovs = [crypto.node for crypto in current_aovs if "crypto" in crypto.node]

    for crypto_aov in crypto_aovs:
        # connect the output shader to "defaultValue"
        cmds.connectAttr("{}.outColor".format(cryptomatte_shader), "{}.defaultValue".format(crypto_aov), force=True)


def remove_aovs():
    """
    Removes all aovs in scene
    """
    from mtoa import aovs
    aovs_list = [aov.name for aov in aovs.getAOVs()]
    aovs.AOVInterface().removeAOVs(aovs_list)


def get_aovs():
    from mtoa import aovs
    return aovs.getAOVs()


def remove_filters():
    """
    Removes all filters in scene
    """
    cmds.delete(cmds.ls(type="aiAOVFilter"))


def remove_drivers():
    """
    Removes all drivers in scene
    """
    cmds.delete(cmds.ls(type="aiAOVDriver"))


def export_ass_file(file_path, objects):
    from arnold import ai_node_entry
    cmds.select(objects, r=True)
    cmds.arnoldExportAss(
        f=file_path,
        s=True,
        boundingBox=True,
        mask=ai_node_entry.AI_NODE_ALL,
        lightLinks=1,
        shadowLinks=1,
        asciiAss=True,
    )


def import_ass_file(file_path, node_name):
    node = cmds.createNode("aiStandIn", n=node_name + "Shape")
    transform = cmds.listRelatives(node, parent=True)
    if transform:
        cmds.rename(transform[0], node_name)
    print("AAAAAAAAAAAAAAAAAAAAAAAAa")
    print(cmds.pluginInfo("mtoa.mll", q=True, loaded=True))
    print(cmds.pluginInfo("mtoa.py", q=True, loaded=True))
    print(cmds.ls())
    cmds.setAttr("{}.dso".format(node), file_path, type="string")


def load_mtoa():
    cmds.loadPlugin("mtoa.mll")