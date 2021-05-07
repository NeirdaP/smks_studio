import bpy

from smks_core.utils.python import json_tools


def execute_in_blender(json_filepath):
    """
    function to execute

    :param jsonFilePath: path to json
    :type jsonFilePath: string
    """

    export_blender_attributes(json_filepath)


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

    all_objects = bpy.data.objects
    data = dict()

    for obj in all_objects:

        if obj.type not in ('MESH', 'EMPTY'):
            continue

        prop_data = dict()
        unwanted_properties = ["cycles", "cycles_visibility", "_RNA_UI"]

        if "rigAdd" in obj.name:
            for prop in obj.keys():
                if prop not in unwanted_properties:
                    prop_data[prop] = get_all_keyframes_from_attribute(obj, prop)

        else:

            prop_data["visibility"] = get_visibility_keyframes(obj)

        data[obj.name] = [prop_data]

    print(data)
    json_tools.write_file(data, json_filepath)










