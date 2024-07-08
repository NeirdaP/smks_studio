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
    cmds.select(set_list.mandatory_sets[0])
    cmds.select(cmds.listRelatives(set_list.mandatory_sets[0], ad=True), add=True)
    meshes = cmds.ls(type='mesh', selection=True)

    list_items = []

    for shape in meshes:
        # don't test intermediate shapes
        if cmds.getAttr(shape+'.intermediateObject'):
            continue

        shading_engine = cmds.listConnections(shape, type='shadingEngine')

        if not shading_engine:
            continue

        shader = cmds.listConnections(shading_engine[0] + '.surfaceShader', s=True)

        if not shader:
            if shading_engine[0] not in list_items:
                list_items.append(shading_engine[0])
            continue

        if cmds.nodeType(shader).startswith("ai") and shading_engine[0] not in list_items:
            list_items.append(shading_engine[0])

    if not list_items:
        return SanityCheckResult(State.VALID, "", [])
    else:
        return SanityCheckResult(State.WARNING, "Following shader engine(s) are not compatible with GPU cache.", list_items)
