import bpy
import json
import os
import re

from smks_studio.flow.common.dcc_scripts.blender import utils

MATCHING = {
    "shutterAngle": "",
    "focalLength": "data.lens",
    "centerOfInterest": "",
    "fStop": "data.dof.aperture_fstop",
    "focusDistance": "data.dof.focus_distance",
    "nearClipPlane": "data.clip_start",
    "farClipPlane": "data.clip_end"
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


def get_matching_attribute(asset, attr_name):
    asset_props = {}
    for prop in asset.keys():
        if prop.startswith("Ubi_Black_Eye"):
            m_prop = prop.replace("Ubi_Black_Eye_", "ubi_blackEye")

        elif prop.startswith("Ubi_Cat_Hurt"):
            m_prop = prop.replace("Ubi_Cat_Hurt", "ubi_catHurt")

        else:
            m_prop = prop

        asset_props[m_prop.lower()] = prop

    if attr_name.lower() not in asset_props.keys():
        return

    return asset_props[attr_name.lower()]


def transfer_data_from_json(jsonData, messager=None):
    """
    parse every mesh in scene and compare them with json[data]. Transfer values when matches

    :param jsonData: path to json
    :type jsonData: dict
    """
    from smks_studio.flow.common.dcc_scripts.blender.utils import print_message

    messager = messager or print_message

    for obj in bpy.data.objects:
        if obj.type not in ('MESH', 'EMPTY'):
            continue

        # get maya name-
        if "initial_name" not in obj.keys():
            continue
        elif 'rigAdd' in obj.name:
            mayaName = 'c_rigAdd'
        else:
            mayaName = obj["initial_name"]

        # get reference id
        root = utils.get_root_object(root=obj)
        if "reference_id" not in root.keys():
            continue
        else:
            namespace = root["reference_id"]

        asset_name = "%s:%s" % (namespace, mayaName)
        if asset_name not in jsonData.keys():
            messager("Cannot find attributes for {} ({})".format(asset_name, obj.name))
            continue

        # dict of short_name -> real blender attr
        attributes_matching = dict()
        for attr in dict(obj).keys():
            attributes_matching[attr.replace('_', '').lower()] = attr

        def find_blender_attr(maya_attr):
            return attributes_matching.get(maya_attr.replace('_', '').lower())

        for attr_dict in jsonData[asset_name]:
            for attr_name, fvalue in attr_dict.items():
                for frame, value in fvalue.items():
                    if attr_name == 'visibility':
                        for attr in ["hide_render", "hide_viewport"]:
                            set_value_on_attr(obj, attr, not value, frame=frame)
                    elif attr_name in ("maya_name", "initial_name", "currentUVSet"):
                        continue
                    else:
                        b_attr = find_blender_attr(attr_name)
                        if b_attr:
                            try:
                                set_value_on_attr(obj, b_attr, value, frame=frame, is_custom=True)
                            except Exception as e:
                                print(e)


def transfer_data_from_confo_anim_json(json_data, messager=None):
    """
    TODO: this function may be optimized, find objects rather than travelling all objects
    parse every mesh in scene and compare them with json[data]. Transfer values when matches

    :param json_data: path to json
    :type json_data: dict
    """
    from .utils import print_message

    messager = messager or print_message

    ATTR_MATCHING = dict(
        visibility=["hide_render", "hide_viewport"],
        maya_name=[],
        initial_name=[],
        currentUVSet=[],
    )

    for obj in bpy.data.objects:
        if obj.type not in ('MESH', 'EMPTY'):
            continue

        if obj.name not in json_data:
            continue

        for attr_dict in json_data[obj.name]:
            messager("Applying attributes to {}".format(obj.name))
            for attr_name, fvalue in attr_dict.items():
                for frame, value in fvalue.items():
                    blender_attrs = ATTR_MATCHING.get(attr_name)
                    if blender_attrs is None:
                        blender_attrs = [attr_name]

                    for attr in blender_attrs:
                        set_value_on_attr(obj, attr, not value, frame=frame)
                        # try:
                        #     set_value_on_attr(obj, attr_name, value, frame=frame, is_custom=True)
                        # except Exception as e:
                        #     print(e)


def execute_in_blender(jsonFilePath):
    """
    function to execute

    :param jsonFilePath: path to json
    :type jsonFilePath: string
    """
    jsonData = get_json_file(jsonFilePath)
    transfer_data_from_json(jsonData)


def execute_in_blender_lighting(jsonFilePath):
    """
    function to execute

    :param jsonFilePath: path to json
    :type jsonFilePath: string
    """



def execute_for_camera(json_path, camera):

    if not camera:
        raise ValueError("Invalid camera")

    data = get_json_file(json_path)

    for m_attr, anim_dict in data.items():

        b_attr = MATCHING.get(m_attr, None)
        if not b_attr:
            continue

        for frame, value in anim_dict.items():
            # bpy.context.scene.frame_set(int(frame))
            if b_attr in ("data.clip_end", "data.clip_start"):
                value *= 0.1

            set_value_on_attr(camera, b_attr, value, frame=frame)


def set_value_on_attr(root, attr, value, frame=None, is_custom=False):
    from smks_studio.flow.common.dcc_scripts.blender.utils import get_driver_obj, has_driver

    object = root

    attr_splitted = attr.split(".")
    for n in range(len(attr_splitted) - 1):
        if is_custom:
            root = root[attr_splitted[n]]
        else:
            root = getattr(root, attr_splitted[n])

    attr = attr_splitted[-1]

    if has_driver(object, attr):
        root, attr = get_driver_obj(object, attr)
        if "[" in attr:
            is_custom = True
            attr = re.findall(r'\w+', attr)[0]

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
