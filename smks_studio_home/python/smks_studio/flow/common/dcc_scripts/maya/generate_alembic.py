"""
Create a clean asset hierarchy from ingest asset and export it to alembic for lookdev
"""
from maya import cmds, mel

from . import utils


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


def reset_transforms(asset):
    """
    Freeze transforms and force pivots to 0.
    For some reasons it works with the mel FreezeTransformations; but not with the python makeIdentity
    :param asset: asset name
    :type asset: string
    """
    cmds.xform(asset, zeroTransformPivots=True)
    cmds.xform(asset, zeroTransformPivots=True, worldSpace=True)

    cmds.makeIdentity(
        asset,
        apply=True,
        translate=True,
        rotate=True,
        scale=True,
        normal=True,
        preserveNormals=True
    )
    # cmds.select(asset, replace=True)
    # mel.eval("FreezeTransformations;")

    # delete_history(asset)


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
        cmds.parent(asset, parentGroup)


def get_frame_range_from_playback_options():
    """
    query the frame range from the timeline option.
    Might be better to query it from the render settings if scenes are properly set
    """
    rangeMin = cmds.playbackOptions(minTime=True, query=True)
    rangeMax = cmds.playbackOptions(maxTime=True, query=True)

    return int(rangeMin), int(rangeMax)


def export_alembic_to_path(path, assetGroup, animated=False):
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
    from .bake import _ensure_alembic_loaded

    _ensure_alembic_loaded()
    if animated is True:
        rangeMin, rangeMax = get_frame_range_from_playback_options()
    else:
        rangeMin = rangeMax = 1

    command = 'AbcExport -j "-frameRange {0} {1} -worldSpace -uvWrite -wholeFrameGeo -writeVisibility -autoSubd -writeUVSets -dataFormat ogawa -root |{2} -file {3}";'.format(
        rangeMin,
        rangeMax,
        assetGroup,
        path.replace('\\', '/')
        )

    mel.eval(command)


def get_group_children(groupName='GEO', allDescendents=True):
    for asset in cmds.ls(groupName):
        if allDescendents is True:
            geoChildrenList = cmds.listRelatives(asset, allDescendents=True, type='transform')

        else:
            geoChildrenList = cmds.listRelatives(asset, children=True, type='transform')

    return geoChildrenList


def remove_rig():
    for asset in cmds.ls('RIG'):
        cmds.delete(asset)


def import_alembic(path):
    command = 'AbcImport -mode import "E:/system/profiles/boris/Desktop/test.abc";'
    mel.eval(command)


def generateAlembic(asset_name, objects, path):
    """
    call this function with the alembic full path (directory + file_name) arg to execute the tool.
    :param objects: list of objects or set name
    """
    for mesh in get_group_children('ALL', allDescendents=True):
        if 'msh_specu' in str(mesh):
            longMesh = cmds.ls(mesh, long=True)[0]
            export_alembic_to_path(
                r'E:\system\profiles\boris\Documents\maya\projects\default\cache\alembic\specu.abc',
                longMesh,
                animated=False
            )
            cmds.delete(longMesh)
            import_alembic(r'E:/system/profiles/boris/Desktop/test.abc')

            delete_history(mesh)
            unlock_assets_from_list([mesh])
            reset_transforms(mesh)

    remove_rig()

    unlock_assets_from_list(get_group_children())
    if isinstance(objects, list):
        meshList = objects
    else:
        meshList = cmds.ls(utils.list_set_content(objects), transforms=True)

    if not meshList:  # if empty:
        meshList = list_all_msh()

    assetGroup = create_asset_group(asset_name)
    # unlock_assets_from_list(meshList)
    move_geo(meshList, assetGroup)

    for mesh in get_group_children(assetGroup, allDescendents=False):
        if 'specu' in str(mesh):
            delete_history(mesh)
            reset_transforms(mesh)
        utils.unlock_transforms(mesh)
        reset_transforms(mesh)

    export_alembic_to_path(path, assetGroup)
    """
    # unlock_assets_from_list(get_group_children())

    assetGroup = create_asset_group(asset_name)
    # unlock_assets_from_list(meshList)

    move_geo(meshList, assetGroup)

    for mesh in get_group_children(assetGroup, allDescendents=False):
        # utils.unlock_transforms(mesh)
        reset_transforms(mesh)

    export_alembic_to_path(path, assetGroup)
    """


