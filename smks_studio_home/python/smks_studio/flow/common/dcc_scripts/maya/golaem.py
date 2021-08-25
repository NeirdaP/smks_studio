"""
Golaem utils module
"""
import maya.cmds as cmds
from . import utils


def create_glm_entity(gcha, shader_file=None, name=None):

    glm_entity = cmds.createNode("CrowdEntityTypeNode", n="{}_entity_type".format(name))
    cmds.setAttr("{}.characterFile".format(glm_entity), gcha, type="string")

    if shader_file:
        utils.import_file(shader_file)
