from smks_studio.flow.common.dcc_scripts.maya import utils
reload(utils)

import tempfile
import os
from maya import cmds

def double_alembic_export(asset, alembic_path, start=None, end=None, scale=1.0):
    """
    Export an alembic and remove all hierarchy transforms
    :param asset: the namespace of the asset to export
    :param alembic_path: alembic output filepath
    :param start: first frame
    :param end: last frame
    :param scale: scale to apply before to export
    """

    from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
    from smks_studio.flow.common.dcc_scripts.maya.generate_alembic import export_alembic
    from smks_studio.flow.common.dcc_scripts.maya.utils import ensure_alembic_loaded

    ensure_alembic_loaded()

    bksn = get_bksn_name(asset)
    if not bksn:
        raise Exception("BKSN not found for %s" % asset)

    if not start or not end:
        start = cmds.playbackOptions(min=True, q=True)
        end = cmds.playbackOptions(max=True, q=True)

    bksn_list = []
    for mesh in cmds.sets(bksn, q=True):
        bksn_list += cmds.listRelatives(mesh, shapes=True, f=True)
        #bksn_list.append(shape)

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
