from smks_studio.flow.common.dcc_scripts.maya import utils
reload(utils)

import tempfile
import os
from maya import cmds


def create_root_locator():
    return cmds.spaceLocator(name='ROOT', absolute=True, position=[0, 0, 0])


def export_alembic(alembic_filepath, root=None, objects_list=[], start=0, end=0, scale=1.0):

    if not os.path.exists(os.path.dirname(alembic_filepath)):
        os.makedirs(os.path.dirname(alembic_filepath))

    if not start or not end:
        start = cmds.playbackOptions(min=True, q=True)
        end = cmds.playbackOptions(max=True, q=True)

    if scale != 1 and root:
        cmds.select(root, hi=True)
        utils.clean_transforms(cmds.ls(sl=True))

        cmds.setAttr("%s.scaleX" % root, scale)
        cmds.setAttr("%s.scaleY" % root, scale)
        cmds.setAttr("%s.scaleZ" % root, scale)

        utils.clean_transforms(cmds.ls(sl=True))

    cmd = "-file %s -frameRange %s %s -uvWrite -worldSpace -selection" % (alembic_filepath, start, end)

    if root:
        cmd += " -root %s" % root

    if objects_list :
        cmds.select(objects_list)
        cmd += " -selection"

    cmds.AbcExport(j=cmd)


def export_transforms(namespaces, alembic_path):
    locators = []
    for namespace in namespaces:
        locator = cmds.spaceLocator(name=namespace + ':locator')[0]
        locators.append(locator)
        parent = cmds.parentConstraint(namespace+':c_FLY', locator)[0]
        scale = cmds.scaleConstraint(namespace+':c_FLY', locator)[0]
    export_alembic(alembic_path, objects_list=locators)
    cmds.delete(locators)


def double_alembic_export(asset, alembic_path, start=None, end=None, scale=1.0):
    from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

    bksn = get_bksn_name(asset)

    if not start or not end:
        start = cmds.playbackOptions(min=True, q=True)
        end = cmds.playbackOptions(max=True, q=True)

    bksn_list = []
    for mesh in cmds.sets(bksn, q=True):
        shape = next(child for child in cmds.listRelatives(mesh, shapes=True, f=True) if child.endswith("Shape"))
        bksn_list.append(shape)

    # export temp abc
    temp_filepath = os.path.join(tempfile.gettempdir(), "RR", "abc", "from_maya_%s.abc" % bksn)
    export_alembic(temp_filepath, objects_list=bksn_list, start=start, end=end)

    # import temp abc and rescale it
    root_loc = cmds.spaceLocator(name='ROOT', absolute=True, position=[0, 0, 0])[0]
    cmds.AbcImport(temp_filepath, m="import", reparent=root_loc)
    export_alembic(alembic_path, root=root_loc, start=start, end=end, scale=scale)

    cmds.select(root_loc, hi=True)
    cmds.delete()


def generate_double_export_alembic(asset, alembic_path, start=1, end=1, id=1):

    id = id if id else ""
    bksn = '{0}_BKSN{1}'.format(asset, id)

    bksn_list = []

    for asset in cmds.listRelatives(bksn, children=True, fullPath=True):
        if cmds.listRelatives(asset, parent=True, fullPath=True)[0] in bksn_list:
            continue
        bksn_list.append(cmds.listRelatives(asset, parent=True, fullPath=True)[0])

    temp_file = utils.export_mcx_cache(bksn_list, start_frame=start, end_frame=end)
    utils.delete_history(bksn_list)

    root_loc = cmds.spaceLocator(name='ROOT', absolute=True, position=[0, 0, 0])[0]
    utils.delete_history(bksn_list)

    cmds.select(clear=True)

    asset_list = []
    for asset in bksn_list:
        asset_reparent = cmds.parent(asset, root_loc)[0]
        asset_list.append(asset_reparent)

    utils.import_mcx_cacheList(asset_list, temp_file)

    # GET KABARET PUBLISH
    utils.generate_alembic_for_asset(filepath=alembic_path,
                                     root=root_loc,
                                     one_frame=False if end-start else True,
                                     is_temp=False,
                                     start=start,
                                     end=end)
