import bpy
import json
import os
import re

from smks_studio.flow.common.dcc_scripts.blender import utils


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


def transfer_data_from_json(jsonData):
    """
    parse every mesh in scene and compare them with json[data]. Transfer values when matches

    :param jsonData: path to json
    :type jsonData: dict
    """
    for obj in bpy.data.objects:
        if obj.type not in ('MESH', 'EMPTY'):
            continue

        # get maya name
        if "initial_name" not in obj.keys():
            continue
        elif 'rigAdd' in obj.name:
            mayaName = 'c_rigAdd'
            c_rigg_add = True
        else:
            mayaName = obj["initial_name"]
            c_rigg_add = False

        # get reference id
        root = utils.get_root_object(root=obj)
        if "reference_id" not in root.keys():
            continue
        else:
            namespace = root["reference_id"]

        asset_name = "%s:%s" % (namespace, mayaName)
        if asset_name not in jsonData.keys():
            continue

        # dict of short_name -> real blender attr
        attributes_matching = dict()
        for attr in dict(obj).keys():
            attributes_matching[attr.replace('_', '').lower()] = attr

        def find_blender_attr(maya_attr):
            return attributes_matching.get(maya_attr.replace('_', '').lower())

        for attr_dict in jsonData[asset_name]:
            for attr_name, fvalue in attr_dict.items():

                # get_visibility_animation(obj)
                if c_rigg_add:
                    real_values = get_all_keyframes_from_attribute(obj, attr_name)

                    if real_values != fvalue:
                        jsonData[asset_name][attr_name].update(real_values)

    return jsonData


def get_all_keyframes_from_attribute(obj, attr_name):

    vis_data = dict()
    current_frame = bpy.context.scene.frame_current

    if not obj.animation_data:
        vis_data[current_frame] = obj.visible_get()

    else:
        fcurves = [fc for fc in obj.animation_data.action.fcurves if fc.data_path == "hide_viewport"]

        for fc in fcurves:

            keyframe_points = fc.keyframe_points

            for keyframe in keyframe_points:
                frame = keyframe.co[0]
                value = bool(keyframe.co[1])
                vis_data[frame] = value

    return vis_data

def execute_in_blender(json_filepath):
    """
    function to execute

    :param jsonFilePath: path to json
    :type jsonFilePath: string
    """
    json_data = get_json_file(json_filepath)
    new_data = transfer_data_from_json(json_data)

    if new_data != json_data:
        json_tools.write_file(new_data, json_filepath)




