import bpy
import json
import os
import re

from smks_core.api.smks_studio import write_json_file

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

UNWANTED_ATTRS = ["cycles", "cycles_visibility", "_RNA_UI"]


def get_json_data(json_file):
    """
    :param str json_file: path to the json file
    :return: json data content
    :rtype: dict
    """
    with open(json_file) as f:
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


def transfer_data_from_json(json_file_path, messager=None):
    """
    parse every mesh in scene and compare them with json[data]. Transfer values when matches

    :param str json_file_path: path to json
    """
    from smks_studio.flow.common.dcc_scripts.blender.utils import print_message

    messager = messager or print_message

    json_data = get_json_data(json_file_path)

    for obj in bpy.data.objects:
        if obj.type not in ('MESH', 'EMPTY'):
            continue

        # get maya name-
        if "initial_name" not in obj:  # check if object has the right attributes
            continue
        elif 'rigAdd' in obj.name:
            maya_name = 'c_rigAdd'
        else:
            maya_name = obj["initial_name"]

        # get reference id
        root = utils.get_root_object(root=obj)
        if "reference_id" not in root:
            messager("Cannot find reference id of {}".format(obj.name))
            continue

        namespace = root["reference_id"]

        asset_name = "%s:%s" % (namespace, maya_name)
        asset_attributes = json_data.get(asset_name)
        if not asset_attributes:
            # messager("Cannot find attributes for {} ({})".format(asset_name, obj.name))
            continue

        # dict of short_name -> real blender attr
        attributes_matching = dict()
        for attr in dict(obj).keys():
            attributes_matching[attr.replace('_', '').lower()] = attr

        def find_blender_attr(maya_attr):
            return attributes_matching.get(maya_attr.replace('_', '').lower())

        for attr_name, fvalue in asset_attributes.items():
            if not isinstance(fvalue, dict):  # not animated value
                fvalue = dict({None: fvalue})

            for frame, value in fvalue.items():
                if attr_name in ("maya_name", "initial_name", "currentUVSet"):
                    continue

                if attr_name == 'visibility':
                    for attr in ["hide_render", "hide_viewport"]:
                        set_value_on_attr(obj, attr, not value, frame=frame)
                else:
                    b_attr = find_blender_attr(attr_name)
                    if b_attr:
                        try:
                            set_value_on_attr(obj, b_attr, value, frame=frame, is_custom=True)
                        except Exception as e:
                            messager("Cannot set {} to {}: {}".format(b_attr, obj, e))


def execute_for_camera(json_path, camera):
    if not camera:
        raise ValueError("Invalid camera")

    data = get_json_data(json_path)

    for m_attr, anim_dict in data.items():

        b_attr = MATCHING.get(m_attr, None)
        print("ingest m_attr {} b_attr {}".format(m_attr, b_attr))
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


def get_all_keyframes_from_attribute(obj, prop_name):
    data = dict()
    start_frame = bpy.context.scene.frame_start

    if obj.animation_data:
        if obj.animation_data.action:
            fcurves = [fc for fc in obj.animation_data.action.fcurves if fc.data_path == prop_name]

            if not fcurves:
                data[start_frame] = obj.get(prop_name)

            for fc in fcurves:
                keyframe_points = fc.keyframe_points
                for keyframe in keyframe_points:
                    frame = keyframe.co[0]
                    value = bool(keyframe.co[1])
                    data[frame] = value

    if not data:
        data[start_frame] = obj.get(prop_name)

    for key in list(data.keys()):
        if isinstance(data[key], object):
            del data[key]

    return data


def get_visibility_keyframes(obj):

    data = dict()
    start_frame = bpy.context.scene.frame_start
    end_frame = bpy.context.scene.frame_end

    if not obj.animation_data:
        data[start_frame] = obj.visible_get()

    elif not obj.animation_data.action:
        data[start_frame] = obj.visible_get()

    else:
        fcurves = [fc for fc in obj.animation_data.action.fcurves if fc.data_path == "hide_viewport"]

        for fc in fcurves:

            keyframe_points = fc.keyframe_points

            for keyframe in keyframe_points:

                frame = int(keyframe.co[0])
                value = bool(keyframe.co[1])

                if frame < start_frame or frame > end_frame:
                    continue

                else:
                    data[frame] = not value

            if not data.keys():
                data[start_frame] = obj.visible_get()

    return data


def export_blender_attributes(json_filepath):
    """
    Get objects attributes, especially visibility and custom attributes for c_rigAdd controllers
    :param json_filepath:
    """
    data = dict()

    for obj in bpy.data.objects:

        if obj.type not in ('MESH', 'EMPTY'):
            continue

        prop_data = dict()

        if "rigAdd" in obj.name:
            for attr in obj.keys():
                if attr not in UNWANTED_ATTRS:
                    prop_data[attr] = get_all_keyframes_from_attribute(obj, attr)

        else:
            prop_data["visibility"] = get_visibility_keyframes(obj)

        data[obj.name] = [prop_data]
    write_json_file(data, json_filepath)
