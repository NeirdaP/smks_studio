def send_to_unity(asset, json_path):
    """
    Copy the asset's outputs in the unity project in an 'ImportedAssets' folder
    Right the version imported from each outputs (WARNING: this part of the function is made with reversion)
    :param asset: the asset object to copy
    :param json_path: path of the json file located in the unity project
    """

    import shutil
    import logging
    import os
    import json

    from .outputs import Outputs

    logger = logging.getLogger("kabaret.smks_studio")
    asset_name = asset.name()

    try:
        json_file = open(json_path, 'r')
    except Exception as e:
        raise RuntimeError("Can't open the json file because %s" % e)
    else:
        json_data = json.load(json_file)
        json_file.close()

    try:
        dst = os.path.join(os.environ.get('EGGO'), json_data['path'], asset_name)
    except Exception as e:
        raise RuntimeError('No dst path found in json because %s' % e)

    if not os.path.isdir(dst):
        os.makedirs(dst)

    logger.info("Asset copy %s" % asset_name)

    # Copy fbx output
    fbx = asset.tasks.get_task_of_type(Outputs).fbx
    fbx_src = os.path.normpath(fbx.path()).replace('Outputs', 'outputs')
    fbx_dst = os.path.join(dst, asset_name + '.fbx')
    fbx_version = fbx.get_valid_version_entry().timestamp

    json_data[asset_name] = []
    json_data[asset_name].append({
        "fbx version": fbx_version
    })

    shutil.copyfile(fbx_src, fbx_dst)

    # TODO: add anims and textures

    # Save datas in json file
    with open(json_path, 'w') as json_file:
        json.dump(json_data, json_file, sort_keys=True, indent=2)
