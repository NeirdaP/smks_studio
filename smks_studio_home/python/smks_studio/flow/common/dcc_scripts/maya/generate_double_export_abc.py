from smks_studio.flow.common.dcc_scripts.maya import utils
reload(utils)

from maya import cmds


def create_root_locator():
    return cmds.spaceLocator(name='ROOT', absolute=True, position=[0, 0, 0])


def generate_double_export_alembic(asset, alembic_path, start=1, end=1, id=1, scale=1):

    id = id if id>1 else ""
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
                                     end=end,
                                     freeze=True,
                                     scale=scale)
