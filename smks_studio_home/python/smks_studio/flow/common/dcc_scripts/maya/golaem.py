"""
Golaem utils module
"""
import maya.cmds as cmds
from . import utils
from smks_core.utils.maya import attributes

CROWD_MANAGER_TRANSFORM = "crowd_manager"
CROWD_MANAGER = "{}_shape".format(CROWD_MANAGER_TRANSFORM)
CROWD_CONTAINERS_GRP = "golaem_behaviors"

ENTITY_TYPES_GRP = "golaem_entity_types"


def create_glm_entity(gcha, shader_file=None, name=None):
    """
    creates golaem entity with given gcha, needs a golaem crowd manager in the scene otherwise crashes
    """

    # load golaem
    utils.ensure_golaem_loaded()

    # create a golaem crowd manager first otherwise it crashes
    crowd_manager = get_crowd_manager()

    # create entity type
    entity_grp = get_entity_type_grp()
    entity_name = "{}_entity_type".format(name)
    glm_entity_node = cmds.createNode("CrowdEntityTypeNode", n="{}_shape".format(entity_name))
    glm_entity_transform = cmds.listRelatives(glm_entity_node, p=True)[0]
    glm_entity_transform = cmds.rename(glm_entity_transform, entity_name)
    cmds.parent(glm_entity_transform, entity_grp)

    # connect entity to crowd manager
    available_attr = attributes.get_available_attr_from_multi("{}.inEntityTypes".format(crowd_manager))
    cmds.connectAttr("{}.message".format(glm_entity_node), available_attr)

    # connect color of node in viewport
    cmds.setAttr("{}.useOutlinerColor".format(glm_entity_transform), True)
    cmds.connectAttr("{}.displayColor".format(glm_entity_node), "{}.outlinerColor".format(glm_entity_transform))

    # set display mode to render
    cmds.setAttr("{}.renderFilter".format(glm_entity_node), 3)

    # set gcha path
    cmds.setAttr("{}.characterFile".format(glm_entity_node), gcha, type="string")

    # create container
    containers_grp = get_crowd_containers_grp()
    container_node = create_entity_type_container(name)
    cmds.parent(container_node, containers_grp)
    cmds.connectAttr("{}.message".format(container_node), "{}.inBeContainer".format(glm_entity_node))

    if shader_file:
        utils.import_file(shader_file)


def get_crowd_containers_grp():

    if not cmds.objExists(CROWD_CONTAINERS_GRP):
        grp = cmds.group(n=CROWD_CONTAINERS_GRP, em=True, w=True)
        return grp

    return CROWD_CONTAINERS_GRP


def create_entity_type_container(name=""):
    transform_name = "{}_entity_type_container".format(name)
    node_name = "{}_shape".format(transform_name)

    container_node = cmds.createNode("CrowdBeContainer", n=node_name)
    cmds.rename(cmds.listRelatives(container_node, p=True), transform_name)
    cmds.connectAttr("{}.initialBehavior".format(container_node), "{}.finalBehaviors[0]".format(container_node))

    return container_node


def create_crowd_manager():
    crowd_manager = cmds.createNode("CrowdManagerNode", n=CROWD_MANAGER)
    cmds.rename(cmds.listRelatives(crowd_manager, p=True)[0], CROWD_MANAGER_TRANSFORM)

    return crowd_manager


def get_crowd_manager():
    if not cmds.objExists(CROWD_MANAGER):
        crowd_manager = create_crowd_manager()
        return crowd_manager
    else:
        return CROWD_MANAGER


def get_entity_type_grp():

    if cmds.objExists(ENTITY_TYPES_GRP):
        grp = cmds.ls(ENTITY_TYPES_GRP)[0]

        return grp

    grp = cmds.group(n=ENTITY_TYPES_GRP, em=True, w=True)

    return grp


def get_crowd_field_nodes():
    crowd_field_nodes = []
    for obj in cmds.ls(dag=True):
        if cmds.objectType(obj, i="CrowdField"):
            crowd_field_nodes.append(obj)

    return crowd_field_nodes


def export_gcg(gcha_path, gcg_path, link_to_gcha=True):

    cmds.glmExportCharacterGeometry(cf=gcha_path, gcg=gcg_path)

    if link_to_gcha:
        link_gcg_to_gcha(gcha_path, gcg_path)


def link_gcg_to_gcha(gcha_path, gcg_path):

    cmds.glmCharacterMaker(script=True,
                           f=gcha_path,
                           editProperties=["CharacterNode", "Character",
                                           "geometry={}, 3, 5, 0, 0, 1000".format(gcg_path)],
                           of=gcha_path)


def remove_character_maker_locators():
    loc_nodes = cmds.ls(typ="CharacterMakerLocator")
    if loc_nodes:
        for loc in loc_nodes:
            cmds.delete(cmds.listRelatives(loc, p=True))


def export_gmo(gmo_path, gcha_path, root_jnt):

    cmds.glmExportMotion(outputFile=gmo_path, fromRoot=root_jnt, characterFile=gcha_path)