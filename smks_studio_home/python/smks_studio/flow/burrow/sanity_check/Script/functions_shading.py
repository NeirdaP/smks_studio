from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult
from smks_studio.flow.common.dcc_scripts.maya import utils
from smks_studio.flow.common.dcc_scripts.maya.utils import list_set_content

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None

"""
All the functions present in 'Shading' category.
"""

def viewport_shaders(set_list):
    from smks_core.utils.maya.surfacing import shading

    # meshes = cmds.ls(type='mesh')

    cmds.select(set_list.mandatory_sets[0])
    cmds.select(cmds.listRelatives(set_list.mandatory_sets[0], ad=True), add=True)
    meshes = cmds.ls(type='mesh', selection=True)
    assignation = shading.get_shaders_assignations(meshes)[0]

    list_items = []

    for shader in assignation.keys():
        if not cmds.nodeType(shader).startswith("ai"):
            continue
        shading_engines = cmds.listConnections(shader + ".outColor", d=True, p=True)
        for shading_engine in shading_engines:
            connection = shading_engine.rsplit('.')
            if not connection[-1] == 'surfaceShader':
                continue
            if shading_engine not in list_items:
                list_items.append(connection[-2])

    if not list_items:
        return SanityCheckResult(State.VALID, "", [])
    else:
        return SanityCheckResult(State.WARNING, "Following shader engine(s) are not compatible with GPU cache.", list_items)
