"""
Golaem utils module
"""
import os

import maya.cmds as cmds
import json
from . import utils
from smks_core.utils.maya import connections

CROWD_MANAGER_TRANSFORM = "crowd_manager"
CROWD_MANAGER = "{}_shape".format(CROWD_MANAGER_TRANSFORM)
CROWD_CONTAINERS_GRP = "golaem_behaviors"
CROWD_ARCHIVER = "crowd_archiver"

ENTITY_TYPES_GRP = "golaem_entity_types"


def create_glm_entity(gcha, shader_file=None, name=None):
    """
    Function to create golaem entities with given gcha,
    WARNING : needs a golaem crowd manager in the scene otherwise crashes
              (created by this function automatticaly if doesnt exist)

    :param str gcha: path of gcha
    :param str shader_file: path of the scene containing shaders of the character
    :param str name: name of the created entity node
    :return: None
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
    available_attr = connections.get_available_attr_from_multi("{}.inEntityTypes".format(crowd_manager))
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
        new_nodes = utils.import_file(shader_file)
        print(new_nodes)
        cmds.hide(cmds.ls(new_nodes, transforms=True))

    return glm_entity_node


def get_crowd_containers_grp():

    """
    Get crowd container in the current scene, if none is found, creates it
    :return str: crowd containers group
    """

    if not cmds.objExists(CROWD_CONTAINERS_GRP):
        grp = cmds.group(n=CROWD_CONTAINERS_GRP, em=True, w=True)
        return grp

    return CROWD_CONTAINERS_GRP


def create_entity_type_container(name=""):

    """
    Function to create a golaem entity type container
    :param str name: name of the created entity type container
    :return str: entity type container node
    """
    transform_name = "{}_entity_type_container".format(name)
    node_name = "{}_shape".format(transform_name)

    container_node = cmds.createNode("CrowdBeContainer", n=node_name)
    cmds.rename(cmds.listRelatives(container_node, p=True), transform_name)
    cmds.connectAttr("{}.initialBehavior".format(container_node), "{}.finalBehaviors[0]".format(container_node))

    return container_node


def create_crowd_manager():
    """
    Function to create crowd manager
    :return str: crowd manager node
    """
    crowd_manager = cmds.createNode("CrowdManagerNode", n=CROWD_MANAGER)
    cmds.rename(cmds.listRelatives(crowd_manager, p=True)[0], CROWD_MANAGER_TRANSFORM)

    # connect a crowd archiver and connect it to crowd manager if doesnt already exists
    if not cmds.listConnections("{}.inCrowdArchiver".format(crowd_manager)):
        archiver = get_crowd_archiver()
        cmds.connectAttr("{}.message".format(archiver), "{}.inCrowdArchiver".format(crowd_manager))

    return crowd_manager


def get_crowd_manager():
    """
    Get crowd manager node in the scene
    If doesnt exist, creates it
    :return str: crowd manager node
    """
    if not cmds.objExists(CROWD_MANAGER):
        crowd_manager = create_crowd_manager()
        return crowd_manager
    else:
        return CROWD_MANAGER


def get_entity_type_grp():
    """
    Function to get the entity type group
    If doesnt exists, creates it
    :return str: entity type group node
    """
    if cmds.objExists(ENTITY_TYPES_GRP):
        grp = cmds.ls(ENTITY_TYPES_GRP)[0]

        return grp

    grp = cmds.group(n=ENTITY_TYPES_GRP, em=True, w=True)

    return grp


def get_crowd_field_nodes():
    """
    Function that get all crowd field nodes in the scene
    :return list(str): crowd field nodes
    """
    return cmds.ls(typ="CrowdField")


def get_terrain_nodes():
    """
    Function that gets all terrain nodes in the scene
    :return: list(str) crowd field nodes
    """
    return cmds.ls(typ="TerrainLocator")


def export_gcg(gcha_path, gcg_path, link_to_gcha=True):
    """
    Function to export golaem model file (gcg)
    :param str gcha_path: location of golaem character file (gcha) of the character
    :param str gcg_path: export destination of golaem model (gcg)
    :param bool link_to_gcha: give True to link gcg in gcha
    :return: None
    """
    cmds.glmExportCharacterGeometry(cf=gcha_path, gcg=gcg_path)

    if link_to_gcha:
        link_gcg_to_gcha(gcha_path, gcg_path)


def link_gcg_to_gcha(gcha_path, gcg_path):
    """
    Function to link golaem model (gcg) to golaem character file (gcha)
    :param str gcha_path: gcha file to edit gcg path
    :param str gcg_path: path of the gcg file to link to gcha file
    :return: None
    """
    cmds.glmCharacterMaker(script=True,
                           f=gcha_path,
                           editProperties=["CharacterNode", "Character",
                                           "geometry={}, 3, 5, 0, 0, 1000".format(gcg_path)],
                           of=gcha_path)


def remove_character_maker_locators():
    """
    Removes all character locators
    :return: None
    """
    loc_nodes = cmds.ls(typ="CharacterMakerLocator")
    if loc_nodes:
        for loc in loc_nodes:
            cmds.delete(cmds.listRelatives(loc, p=True))


def export_gmo(gmo_path, gcha_path, root_jnt):

    """
    Function to export motion (gmo) from golaem rig
    :param str gmo_path: destination of gmo file to export
    :param str gcha_path: location of the character file (gcha) of the golaem rig
    :param str root_jnt: root joint name of the golaem rig
    :return: None
    """
    cmds.glmExportMotion(outputFile=gmo_path, fromRoot=root_jnt, characterFile=gcha_path)


def edit_gscb(file_path, cache_dir="", start_frame="", end_frame=""):
    """
    Function to edit golaem simulation cache library file (gscb)

    :param str file_path: file path of the gscb
    :param str cache_dir: directory where the cache files (gscf) are stored
    :param str/int start_frame: start frame of simulation
    :param str/int end_frame: end frame of simulation
    :return: None
    """
    with open(file_path, 'r') as f:
        data = json.load(f)

    items = data["items"][0]

    if cache_dir:
        items["cacheDir"] = cache_dir
    if start_frame:
        items["startFrame"] = start_frame
    if end_frame:
        items["endFrame"] = end_frame

    with open(file_path, 'w') as f:
        json.dump(data, f, indent=4)


def export_all_terrains(export_dir, file_prefix=""):
    """
    Function to export all terrains with all crowd fields found in the scene
    :param str export_dir: export directory of the gtg files
    :param str file_prefix: prefix of the gtg files created
    :return: None
    """

    terrains = get_terrain_nodes()
    crowd_fields = get_crowd_field_nodes()
    for terrain in terrains:
        for crowd_field in crowd_fields:
            export_terrain(terrain, crowd_field, export_dir, file_prefix)


def export_terrain(terrain, crowd_field, export_dir, file_prefix=""):
    """

    :param str terrain: name od the terrain node
    :param str crowd_field: name of the crowd field attached to this terrain
    :param str export_dir: path to export the gtg file
    :param str file_prefix: prefix of the gtg file created
    :return: None
    """
    meshes = cmds.listConnections("{}.inMayaGeometry".format(terrain))
    terrain_name = cmds.listRelatives(terrain, p=True)[0]
    cmds.glmExportTerrain(meshes=meshes,
                          cf=crowd_field,
                          fn="{}_{}".format(file_prefix, terrain_name),
                          fd=export_dir)


def create_crowd_archiver():
    """
    Function to create crowd archiver if it does not exists
    Crowd Archiver is used to send data to golaem support for debugging
    :return str: crowd archiver name
    """

    return cmds.createNode("CrowdArchiverNode", n=CROWD_ARCHIVER)


def get_crowd_archiver():
    """
    Function to get crowd archiver, creates it if does not exists
    :return str: crowd archiver name
    """
    archiver = cmds.ls(typ="CrowdArchiverNode")
    if not archiver:
        archiver = create_crowd_archiver()

    else:
        archiver = archiver[0]

    return archiver


def get_character_maker_locator():
    """
    Gets the Character Maker Locator
    :return: str or None if not found
    """
    loc = cmds.ls(typ="CharacterMakerLocator")
    if loc:
        return loc[0]
    else:
        return None


def add_motion(entity, motion_file):
    """
    TODO: Not working at all yet, but can be helpfull in simulation to import motions automatically
    WIP
    Add a motion file to the entity node
    :param entity: str, entity node
    :param motion_file: str, path of the motion file to import
    :return: None
    """
    import maya.mel as mel
    from glm import mapNodeUtils as mnutils

    be_container = mnutils.getMapNode(entityType + ".inBeContainer")
    be_motion = mel.eval("addCrowdBeMotion()")
    mnutils.mapNode(be_container, "childrenBehaviors", be_motion, "parentBehavior")
    mnutils.mapNode(be_container, "initialBehavior", be_motion, "previousBehaviors[0]")
    mnutils.mapNode(be_motion, "nextBehaviors", be_container, "finalBehaviors[0]")
    motion_clip = mnutils.getMapNode(be_motion + ".motionClips")
    cmds.setAttr(motion_clip + ".motionFile", motion_file, type="string")
    cmds.setAttr(be_motion + ".startPercentMax", 1)
    cmds.setAttr(be_motion + ".startingDurationMin", 0)


def export_motion_mapping(out_file, gcha_path, gmo_path):
    """
    Exports Golaem Motion Mapping
    :param out_file: str, out file path
    :param gcha_path: str, gcha path to create the motion mapping from
    :param gmo_path: str, gmo path to create the motion mapping from
    :return: NOne
    """
    cmds.glmExportMotionMapping(outputFile=out_file,
                                characterFile=gcha_path,
                                refAnimation=gmo_path,
                                replayRoot=True,
                                replaySpine=True,
                                autoMapBlindDataByName=True)


def import_simulation_cache(cache_folder_path, layout_path=None, namespace=""):
    """
    Imports crowd simulations from a cache folder and create SimCacheProxy node

    :param cache_folder_path: str, path of the crowd cache folder
    :param layout_path: str, path of the layout file
    :param namespace: str, namespace of the imported simulation
    :return: the SimCacheLibrary object (.gscb) (Golaem\<version>\Maya2020\scripts\glm\simCacheLib\simCacheLib.py)
    """
    import glob
    from glm.simCacheLib import simCacheLib
    from glm import simCacheUtils

    # get cache library files
    cache_lib = simCacheLib.SimCacheLib()
    cache_files = glob.glob(os.path.join(cache_folder_path, "*.gscb"))

    # add namespace
    if namespace:
        if not cmds.namespace(exists=namespace):
            cmds.namespace(add=namespace)

    # import caches
    for cache_file in cache_files:
        cache_lib.importLibFile(cache_file)

    for item in cache_lib.items:
        proxy_name = item.cacheName.split('.', 1)[0]
        proxy = simCacheUtils.createSimCacheProxyFromItem(item)
        parent = cmds.listRelatives(proxy, p=True)[0]
        if namespace:
            # add name space to proxy
            proxy_name = ":{}:{}".format(namespace, proxy_name)
        cmds.rename(parent, proxy_name)

        # set layout file
        if layout_path:
            cmds.setAttr("{}.layoutFiles[0].path".format(proxy_name), layout_path, type="string")

    return cache_lib


def save_layout():
    """
    Saves Golaem Layout
    :return: None
    """
    from glm.layout import layout
    layout.saveLayoutFile(True)


def has_ple_license():
    """
    Checks if current scene is using PLE
    :return: bool
    """
    return cmds.glmCheckLicense(ple=True)


def check_scene_license():
    """
    Checks all licenses used in the current scene
    :return: str, licences informations
    """
    import maya.mel as mel
    return mel.eval("glmGetSceneLicenseCheck()")


def is_saved_with_ple():
    """
    Checks if current scene is saved with PLE
    :return: bool
    """
    return cmds.glmCheckLicense(spl=True)

