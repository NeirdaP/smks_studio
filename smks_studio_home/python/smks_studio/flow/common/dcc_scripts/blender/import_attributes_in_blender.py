import bpy
import json
import os

from smks_studio.flow.common.dcc_scripts.blender import utils

MATCHING = {
    "shutterAngle": "",
    "focalLength": "data.lens",
    "centerOfInterest": "",
    "fStop": "data.dof.aperture_fstop",
    "focusDistance": "data.dof.focus_distance",
}


def get_json_file(jsonFilePath):
    """
    search for the json file

    :param jsonFilePath: path to the json file
    :type jsonFilePath: string
    :return: json data content
    :rtype: dict
    """
    if os.path.exists(jsonFilePath):
        with open(jsonFilePath) as f:
            data = json.load(f)

            return data


def insert_keyframe(asset, attribute, extraAttribute=False):
    """
    insert keyframe on the given attribute on current frame

    :param asset: asset name
    :type asset: bpy object
    :param attribute: attribute name
    :type attribute: string
    :param extraAttribute: is the current attribute a custom one or not
    :type extraAttribute: bool
    """
    if extraAttribute:
        try:
            asset.keyframe_insert(data_path='["{0}"]'.format(attribute))
        except TypeError:
            print('TypeError, is extra attribute', asset.name, attribute)
            return

    else:
        try:
            asset.keyframe_insert(data_path=attribute)
        except TypeError:
            print('TypeError, is not extra attribute', asset.name, attribute)
            return


def transfer_data_from_json(jsonData):
    """
    parse every mesh in scene and compare them with json[data]. Transfer values when matches

    :param jsonData: path to json
    :type jsonData: dict
    """
    for asset in bpy.data.objects:
        if asset.type not in ('MESH', 'EMPTY'):
            continue

        if "initial_name" not in asset.keys():
            continue
        else:
            mayaName = asset["initial_name"]

        root = utils.get_root_object(root=asset)
        if "reference_id" not in root.keys():
            continue
        else:
            namespace = root["reference_id"]

        if 'rigAdd' in asset.name:
            mayaName = 'c_rigAdd'

        asset_name = "%s:%s" % (namespace, mayaName)
        if asset_name not in jsonData.keys():
            continue

        print(asset_name)
        for attr_dict in jsonData[asset_name]:
            for attr_name, fvalue in attr_dict.items():

                if not attr_name in asset.keys():
                    continue

                for frame, value in fvalue.items():

                    if attr_name == 'visibility':
                        col = asset.users_collection[0]
                        print(col)
                        for obj in col.all_objects:
                            if obj is None:
                                continue
                            for attr in ["hide_render", "hide_viewport"]:
                                set_value_on_attr(obj, attr, not value, frame=frame)

                    else:
                        print(asset)
                        print(attr_name)
                        print(frame, value)
                        set_value_on_attr(asset, attr_name, value, frame=frame, is_custom=True)


def execute_in_blender(jsonFilePath):
    """
    function to execute

    :param jsonFilePath: path to json
    :type jsonFilePath: string
    """
    jsonData = get_json_file(jsonFilePath)
    transfer_data_from_json(jsonData)


def execute_for_camera(json_path, camera):

    if not camera:
        raise ValueError("Invalid camera")

    data = get_json_file(json_path)

    for m_attr, anim_dict in data.items():

        b_attr = MATCHING.get(m_attr, None)
        if not b_attr:
            continue

        for frame, value in anim_dict.items():
            bpy.context.scene.frame_set(int(frame))
            set_value_on_attr(camera, b_attr, value, frame=frame)


def set_value_on_attr(root, attr, value, frame=None, is_custom=False):

    attr_splitted = attr.split(".")
    for n in range(len(attr_splitted) - 1):
        if is_custom:
            root = root[attr_splitted[n]]
        else:
            root = getattr(root, attr_splitted[n])

    attr = attr_splitted[-1]
    if is_custom:
        root[attr] = value
    else:
        setattr(root, attr, value)

    if frame:
        if is_custom:
            attr ='["%s"]' % attr
        root.keyframe_insert(data_path=attr, frame=int(frame))


if __name__ == '__main__':
    """
    only there for tests
    """
    jsonPath = r'E:\dev_workspace\TEST\test_json.json'
    execute_in_blender(jsonPath)
