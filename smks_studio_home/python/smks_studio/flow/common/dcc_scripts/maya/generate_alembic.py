"""
Create a clean asset hierarchy from ingest asset and export it to alembic for shading
"""

import os
import shutil
import tempfile
from shutil import rmtree

from maya import cmds, mel
from . import utils


def export_alembic(alembic_filepath, objects_list, attributes_list=None, start=0, end=0, root=True, messenger=None):
    """
    Export an alembic
    :param str alembic_filepath: alembic output filepath
    :param list[str] objects_list: all objects to export, all children of these objects are exported too
    :param list[str] attributes_list: all the attributes to export
    :param int start: first frame
    :param int end: last frame
    :param bool root: if True, objects in the objects_list will be exported as roots
                      and hierarchy above them won't be exported
    :param messenger: visitor function to handle messages of this export
    """
    from smks_studio.flow.common.dcc_scripts.maya.utils import ensure_alembic_loaded

    # utils.set_export_extra_attributes(objects_list)

    messenger = messenger or utils.print_message

    ensure_alembic_loaded(messenger)

    if not os.path.exists(os.path.dirname(alembic_filepath)):
        os.makedirs(os.path.dirname(alembic_filepath))
    tmp_path = tempfile.NamedTemporaryFile(suffix='.abc', delete=False).name

    cmd = "-file {} -frameRange {} {} " \
        "-noNormals -uvWrite -writeUVSets -worldSpace -writeVisibility -dataFormat ogawa".format(
            tmp_path, start, end
        )
    cmd += " -attrPrefix smks_ "

    selection = []

    if root:
        for obj in objects_list:
            cmd += "-root {} ".format(obj)

    if attributes_list:
        for attr in attributes_list:
            cmd += "-attr {} ".format(attr)

    else:
        # Get shapes as selection export will only take the given object and above,
        # ignoring its shape if it has one shape
        for obj in objects_list:
            shapes = cmds.listRelatives(obj, s=True)
            if shapes:
                selection.extend(shapes)
            else:
                selection.append(obj)

        cmds.select(selection, r=True)
        cmd += "-selection "

    if not objects_list and not selection:
        raise RuntimeError("Cannot find any objects to bake for {}".format(alembic_filepath))

    messenger("Bake of {} objects from frame {} to {}".format(len(objects_list), start, end))

    messenger("Execute {}".format(cmd))

    cmds.AbcExport(j=cmd)
    messenger("Copy to file {}".format(alembic_filepath))
    shutil.copyfile(tmp_path, alembic_filepath)
    os.remove(tmp_path)


def export_animated_alembic(alembic_filepath, roots, start=0, end=0, scale=1.0,
                            messager=None):
    """
    Export an alembic
    :param alembic_filepath: alembic output filepath
    :param roots: all objects roots to export
    :param start: first frame
    :param end: last frame
    :param scale: scale to apply before to export
    :param messager: visitor function to handle messages of this export
    """
    from smks_studio.flow.common.dcc_scripts.maya.utils import (
        ensure_alembic_loaded, get_shapes
    )

    messager = messager if messager else utils.print_message

    objects_list = get_shapes(roots)
    # utils.set_export_extra_attributes(objects_list)

    ensure_alembic_loaded(messager)

    if not os.path.exists(os.path.dirname(alembic_filepath)):
        os.makedirs(os.path.dirname(alembic_filepath))

    if not start or not end:
        start = cmds.playbackOptions(min=True, q=True)
        end = cmds.playbackOptions(max=True, q=True)
    cmds.select(objects_list, replace=True)

    cmd = "-file {} -frameRange {} {} -uvWrite " \
          "-worldSpace -writeVisibility".format(alembic_filepath, start, end)
    cmd += ' -attrPrefix smks_'

    if int(scale) != 1:
        locator = cmds.spaceLocator(name='ROOT', absolute=True, position=[0, 0, 0])[0]

        new_objects = []
        for ob in roots:
            new_objects += cmds.parent(ob, locator)

        cmds.setAttr("%s.scaleX" % locator, scale)
        cmds.setAttr("%s.scaleY" % locator, scale)
        cmds.setAttr("%s.scaleZ" % locator, scale)
        utils.apply_transforms([locator])
        cmd += " -root {}".format(locator)
    else:
        cmd += " -selection"

    messager("Bake of {} objects from {} to {}".format(len(cmds.ls(sl=True)), start, end))
    messager("Execute {}".format(cmd))
    cmds.AbcExport(j=cmd)


def export_static_alembic(alembic_filepath, objects_list, scale=1.0, messager=None):
    """
    Export an alembic
    :param alembic_filepath: alembic output filepath
    :param objects_list: all shapes to export
    :param scale: scale to apply before to export
    :param messager: visitor function to handle messages of this export
    """
    from smks_studio.flow.common.dcc_scripts.maya.utils import ensure_alembic_loaded

    messager = messager if messager else utils.print_message

    ensure_alembic_loaded(messager)

    if not os.path.exists(os.path.dirname(alembic_filepath)):
        os.makedirs(os.path.dirname(alembic_filepath))

    objects_roots = utils.get_shapes_transforms(cmds.listRelatives(objects_list, p=True, f=True))

    try:
        utils.delete_history(objects_roots, True)
    except RuntimeError as e:
        messager(str(e))
        utils.delete_history(cmds.ls(cmds.listRelatives(objects_roots, allDescendents=True, f=True)))
    else:
        utils.delete_history(cmds.ls(cmds.listRelatives(objects_roots, allDescendents=True, f=True), True))

    locator = cmds.spaceLocator(name='ROOT', absolute=True, position=[0, 0, 0])[0]
    new_roots = []
    for object_root in objects_roots:
        cmds.lockNode(object_root, lock=False)
        new_roots += cmds.parent(object_root, locator)

    if scale != 1:
        cmds.setAttr("%s.scaleX" % locator, scale)
        cmds.setAttr("%s.scaleY" % locator, scale)
        cmds.setAttr("%s.scaleZ" % locator, scale)

        utils.apply_transforms([locator])

    new_roots = cmds.parent(new_roots, world=True)

    objects_list = new_roots + cmds.ls(cmds.listRelatives(new_roots, allDescendents=True, f=True),
                           shapes=True, l=True)

    messager("Static Bake of {} objects".format(len(objects_list)))
    cmds.select(objects_list, replace=True)

    # utils.set_export_extra_attributes(objects_list)
    cmd = " -file %s -frameRange 1 1 -uvWrite -worldSpace -writeVisibility " \
          " -selection" % alembic_filepath
    cmd += ' -attrPrefix smks_'

    messager("Execute {}".format(cmd))
    cmds.AbcExport(j=cmd)


def export_transforms(parents, alembic_path, scale=1.0, messager=None):
    """
    Export an alembic with just transforms animation (useful for ActorLayout)
    :param parents: parents list of the transforms you want to export
    :param alembic_path: alembic output filepath
    :param scale : a scale value to apply before export
    """

    locators = []
    for parent in parents:

        namespace = parent.split(":")[0]

        if not cmds.objExists(parent):
            messager("%s does not exists, it won't be exported" % parent)
            continue

        if len(cmds.ls(parent)) > 1:
            messager("too much %s, it won't be exported" % parent)
            continue

        children = cmds.listRelatives(parent, children=True, type="transform", pa=True)
        if children:
            parent = children[0]
            for child in children:
                loc, rot, scl = utils.get_transformations(child)
                if loc == [0, 0, 0]:
                    parent = child
        else:
            messager("%s : no c_fly_anim child found, ensure the actor type is correct " % namespace)

        locator = cmds.spaceLocator(name=namespace + ':locator')[0]
        cmds.parentConstraint(parent, locator)
        scale_cst = cmds.scaleConstraint(parent, locator)[0]

        cmds.setAttr("%s.offsetX" % scale_cst, 1/scale)
        cmds.setAttr("%s.offsetY" % scale_cst, 1/scale)
        cmds.setAttr("%s.offsetZ" % scale_cst, 1/scale)

        locators.append(locator)

    export_alembic(alembic_path, objects_list=locators, scale=scale)
    cmds.delete(locators)


def export_alembic_camera(camera, alembic_filepath, start=0, end=0, messenger=None):
    """
    Export an alembic with just transforms animation
    :param messenger: messenger function
    :param camera: camera transform you want to export
    :param alembic_filepath: alembic output filepath
    :param start: first frame
    :param end: last frame
    """

    messenger = utils.print_message if messenger is None else messenger

    if cmds.objectType(camera) == "camera":
        camera = cmds.listRelatives(camera, parent=True)[0]

    messenger("Export camera {}".format(camera))
    export_alembic(
        alembic_filepath,
        [camera],
        start=start,
        end=end,
        messenger=messenger
    )


def double_alembic_export(objects_list, alembic_path, start=None, end=None, scale=1.0, root_name="ROOT", messager=None):
    """
    Export an alembic and remove all hierarchy transforms
    :param root_name: Locator name that will be the parent of the alembic
    :param asset: the namespace of the asset to export
    :param alembic_path: alembic output filepath
    :param start: first frame
    :param end: last frame
    :param scale: scale to apply before to export
    """
    from smks_studio.flow.common.dcc_scripts.maya.utils import ensure_alembic_loaded

    messager = messager if messager else utils.print_message

    ensure_alembic_loaded(messager)
    if not start or not end:
        start = cmds.playbackOptions(min=True, q=True)
        end = cmds.playbackOptions(max=True, q=True)

    # export temp abc
    temp_filepath = os.path.join(tempfile.gettempdir(), "abc_", "smks_from_maya_.abc")
    messager("Temporary bake export into {}".format(temp_filepath))
    export_alembic(temp_filepath, objects_list=objects_list, start=start, end=end, messenger=messager)

    # import temp abc and rescale it
    root_loc = cmds.spaceLocator(name=root_name, absolute=True, position=[0, 0, 0])[0]
    cmds.AbcImport(temp_filepath, m="import", reparent=root_loc)
    export_alembic(alembic_path, root=root_loc, start=start, end=end, scale=scale, messenger=messager)

    cmds.select(root_loc, hi=True)
    cmds.delete()


def double_alembic_export_by_geocache(objects_list, roots, alembic_path, start=1, end=1,
                                      scale=1, messager=None):
    """
    Exports maya objects into an alembic file using geo caches
    It export first the objects into maya geo caches (mcx) then it
    reimport it and remove all animations and constraints to bake them.
    It allows to scale and apply transforms before baking.
    """
    messager = messager if messager else utils.print_message

    if not objects_list:
        raise RuntimeError("No objects to bake !")

    messager("Exporting Geo caches of {} meshes".format(len(objects_list)))
    temp_file = utils.export_mcx_cache(objects_list, start_frame=start, end_frame=end)
    messager("Exported to {}".format(temp_file))

    for root in roots:
        messager("Deleting History of {}".format(root))
        # utils.delete_history([root], remove_connections=True, constraints=True, icn=True)
        utils.unlock_transforms(root, remove_connections=True, recursive=True)
        utils.apply_transforms([root])
        utils.remove_transforms([root])

    objects_list = cmds.ls(cmds.listRelatives(roots, allDescendents=True, f=True),
                           shapes=True, l=True)

    utils.import_mcx_cacheList(objects_list, temp_file)
    export_animated_alembic(alembic_path, roots=roots,
                            start=start, end=end, scale=scale, messager=messager)


def error_warning(message='', raiseError=False):
    """
    Error function.
    Here only in order to avoid typing error calls again and again
    """
    if raiseError is True:
        raise RuntimeError(message)
    else:
        cmds.warning(message)


def create_asset_group(asset_name):
    """
    We create the asset group which will be the export root, and name it with the getAssetNameFromPath() value

    the error raised if the group is already created does not break, simple warning.
    """
    assetName = asset_name
    cmds.select(clear=True)

    newName = '%s_MODEL' % assetName

    if not cmds.ls(newName):
        cmds.group(name=newName, empty=True, world=True)
    else:
        error_warning('Asset already created')

    return newName


def find_world_group_in_scene():
    """
    Search for the ctrl named WORLD.
    raise blocking error if there is nothing named WORLD in scene
    """
    worldGroup = cmds.ls('WORLD')

    if not worldGroup:
        error_warning('No WORLD group to copy', raiseError=True)
    else:
        return worldGroup[0]


def get_asset_name_from_path():
    """
    We get the asset name from the path.
    Not my favorite method to do so. Replace it with an input argument (from Kabaret for exemple)
    in order to avoid splitting the path
    """
    path = cmds.file(query=True, sceneName=True)
    assetName = path.split('/')[7]

    return assetName


def create_new_hierarchy(assetGroup):
    """
    We create the new hierarchy under the new [ASSET]_MODEL group
    """
    worldGroup = find_world_group_in_scene()
    newWorldGroup = cmds.duplicate(worldGroup)[0]
    for asset in cmds.listRelatives(newWorldGroup, children=True, fullPath=True, noIntermediate=True):
        if asset.endswith('Shape'):
            continue

        cmds.delete(asset)

    cmds.parent(newWorldGroup, assetGroup)
    newWorldGroup = cmds.rename(newWorldGroup, 'WORLD')

    return cmds.ls(newWorldGroup, long=True)[0]


def delete_history(asset):
    cmds.delete(asset, constructionHistory=True)


def unlock_assets_from_list(assetList):
    """
    CLeaning process on every asset from the input list.
    (the input as to be a list)
    for each asset :
    - delete history
    - reset pivots
    - freeze transforms
    """
    for asset in assetList:
        utils.unlock_transforms(asset)
        for att in cmds.listAttr(asset):
            try:
                cmds.delete('{0}.{1}'.format(asset, att), inputConnectionsAndNodes=True)
            except ValueError:
                continue


def list_all_msh():
    """
    List all meshes in scene.
    THIS METHOD NEED TO BE EDITED. THERE IS NOT ENOUGH CONSISTENCY IN THE ASSET NAMING.
    MUST USE THE BKSN INSTEAD
    """
    assetList = []

    for shape in cmds.ls(type='mesh'):
        transformList = cmds.listRelatives(shape, parent=True, fullPath=True)
        for rel in transformList:
            if rel.startswith('msh_') and not '_msh_' in rel:
                continue
            if '_shape' in rel:
                continue

            if rel not in assetList:
                assetList.append(rel)

    return assetList


def move_geo(geos, parentGroup):
    """
    move all geo from listAllMsh() into the input parentGroup
    """
    for asset in geos:
        if cmds.objExists(asset):
            cmds.parent(asset, parentGroup)


def get_frame_range_from_playback_options():
    """
    query the frame range from the timeline option.
    Might be better to query it from the render settings if scenes are properly set
    """
    rangeMin = cmds.playbackOptions(minTime=True, query=True)
    rangeMax = cmds.playbackOptions(maxTime=True, query=True)

    return int(rangeMin), int(rangeMax)


def export_alembic_to_path(path, asset_group, object_list, animated=False):
    """
    export alembic with the following options :
    - UV write (-uvWrite)
    - Whole Frame Geo (-wholeFrameGeo)
    - Write Visibility (-writeVisibility)
    - Write Creases (-autoSubd)
    - Write UV Sets (-writeUVSets)

    export format = ogawa
    default export option (animated=False) export at frame 1. If True, export the whole timeline.
    Select the input assetGroup as export root.

    Used the mel.eval instead of cmds.AbcExport() only because I find it easier to read.
    """
    from .utils import ensure_alembic_loaded

    ensure_alembic_loaded()
    if animated is True:
        range_min, range_max = get_frame_range_from_playback_options()
    else:
        range_min = range_max = 1

    # utils.set_export_extra_attributes(object_list)
    command = 'AbcExport -j "-frameRange {0} {1} -worldSpace -uvWrite -wholeFrameGeo -writeVisibility -autoSubd -writeUVSets -dataFormat ogawa -root |{2} -file {3}";'.format(
        range_min,
        range_max,
        asset_group,
        path.replace('\\', '/')
        )
    command += ' -attrPrefix smks_'

    mel.eval(command)


def get_group_children(groupName='GEO', allDescendents=True):
    lists = []
    for asset in cmds.ls(groupName):
        if allDescendents is True:
            lists += (cmds.listRelatives(asset, fullPath=True, allDescendents=True, type='transform') or [])
        else:
            lists += (cmds.listRelatives(asset, fullPath=True, children=True, type='transform') or [])
    return lists


def remove_rig():
    for asset in cmds.ls('RIG'):
        cmds.delete(asset)


def unlockChildrenOf(root, filters=None):
    for mesh in get_group_children(root, allDescendents=True):
        if filters:
            if not any(filter in mesh for filter in filters):
                continue
        delete_history(mesh)
        unlock_assets_from_list([mesh])
        utils.apply_transforms(mesh)


def generateAlembic(asset_name, objects, path):
    """
    call this function with the alembic full path (directory + file_name) arg to execute the tool.
    :param objects: list of objects or set name
    """
    unlockChildrenOf("ALL", ["msh_specu"])

    # remove_rig()
    unlock_assets_from_list(get_group_children())
    if isinstance(objects, list):
        meshList = objects
    else:
        meshList = utils.get_shapes_transforms(cmds.ls(utils.filter_set_content(objects)))

    if not meshList:  # if empty:
        meshList = list_all_msh()

    assetGroup = create_asset_group(asset_name)
    # unlock_assets_from_list(meshList)
    move_geo(meshList, assetGroup)

    for mesh in get_group_children(assetGroup, allDescendents=False):
        if 'specu' in str(mesh):
            delete_history(mesh)
            utils.apply_transforms(mesh)
        unlock_assets_from_list([mesh])
        utils.unlock_transforms(mesh)
        utils.apply_transforms([mesh])

    export_alembic_to_path(path, assetGroup, object_list=meshList)
