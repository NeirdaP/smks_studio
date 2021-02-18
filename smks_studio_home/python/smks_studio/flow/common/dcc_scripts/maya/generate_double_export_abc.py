from smks_studio.flow.common.dcc_scripts.maya import utils
from smks_studio import flow
from maya import cmds

reload(utils)


def create_root_locator():
    return cmds.spaceLocator(name='ROOT', absolute=True, position=[0, 0, 0])


def generate_double_export_alembic(asset, alembic_path):
    bksn_list = []

    for asset in cmds.listRelatives('{0}_BKSN'.format(asset), children=True, fullPath=True):
        if cmds.listRelatives(asset, parent=True, fullPath=True)[0] in bksn_list:
            continue
        bksn_list.append(cmds.listRelatives(asset, parent=True, fullPath=True)[0])

    temp_file = utils.export_mcx_cache(bksn_list, start_frame=1, end_frame=1)
    utils.delete_history(bksn_list)

    root_loc = create_root_locator()
    utils.delete_history(bksn_list)

    cmds.select(clear=True)

    asset_list = []

    for asset in bksn_list:
        asset_reparent = cmds.parent(asset, root_loc)
        asset_list.append(asset_reparent)

    utils.import_mcx_cacheList(bksn_list, temp_file)

    # GET KABARET PUBLISH
    utils.generate_alembic_for_asset(filepath=alembic_path, root=root_loc[0], one_frame=True, is_temp=False)


def generate_double_export_alembic_from_anim(root, alembic_path):
    bksn_list = []

    for asset in cmds.listRelatives('{0}_BKSN'.format(asset), children=True, fullPath=True):
        if cmds.listRelatives(asset, parent=True, fullPath=True)[0] in bksn_list:
            continue
        bksn_list.append(cmds.listRelatives(asset, parent=True, fullPath=True)[0])

    temp_file = utils.export_mcx_cache(bksn_list, start_frame=1, end_frame=1)
    utils.delete_history(bksn_list)

    root_loc = create_root_locator()
    utils.delete_history(bksn_list)

    cmds.select(clear=True)

    asset_list = []

    for asset in bksn_list:
        asset_reparent = cmds.parent(asset, root_loc)
        asset_list.append(asset_reparent)

    utils.import_mcx_cacheList(bksn_list, temp_file)

    # GET KABARET PUBLISH
    utils.generate_alembic_for_asset(filepath=alembic_path, root=root_loc[0], one_frame=True, is_temp=False)
