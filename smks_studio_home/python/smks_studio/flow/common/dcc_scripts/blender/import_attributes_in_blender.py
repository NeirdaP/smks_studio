import bpy
import json
import os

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
        if asset.type != 'MESH':
            continue

        if "initial_name" not in asset:
            continue

        else:
            mayaName = asset["initial_name"]

        if 'rigAdd' in asset.name:
            mayaName = 'c_rigAdd'

        if mayaName not in jsonData:
            continue

        for attrib in jsonData[mayaName]:
            for attrList in attrib.items():
                attr = attrList[0]
                asset[attr] = ''
                for f in attrList[1].keys():
                    bpy.context.scene.frame_set(float(f))

                    attributeValue = attrList[1][f]

                    if attr == 'visibility':
                        if attributeValue is True:
                            attributeValue = float(1)
                            asset[attr] = attributeValue
                            insert_keyframe(asset, "{0}".format(attr))
                            asset.hide_render = False
                            asset.hide_viewport = False
                            for a in ["hide_render", "hide_viewport"]:
                                insert_keyframe(asset, a)

                        elif attributeValue is False:
                            attributeValue = float(0)
                            asset[attr] = attributeValue
                            insert_keyframe(asset, "{0}".format(attr))
                            asset.hide_render = True
                            asset.hide_viewport = True
                            for a in ["hide_render", "hide_viewport"]:
                                insert_keyframe(asset, a)

                    else:
                        asset[attr] = attributeValue
                        insert_keyframe(asset, "{0}".format(attr), extraAttribute=True)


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
            set_value_on_attr(camera, b_attr, value, frame=int(frame))


def set_value_on_attr(root, attr, value, frame=None):
    attr_splitted = attr.split(".")
    for n in range(len(attr_splitted) - 1):
        root = getattr(root, attr_splitted[n])

    attr = attr_splitted[-1]
    setattr(root, attr, value)

    if frame:
        root.keyframe_insert(data_path=attr, frame=int(frame))


if __name__ == '__main__':
    """
    only there for tests
    """
    jsonPath = r'E:\dev_workspace\TEST\test_json.json'
    execute_in_blender(jsonPath)
