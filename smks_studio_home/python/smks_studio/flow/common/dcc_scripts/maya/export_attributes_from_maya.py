from maya import cmds
import json
import os

from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
from .utils import print_message


def get_rig_add_in_scene(namespace=None):
    """
    Check if the ctl c_rigAdd exists in scene
    :return: 'c_rigAdd' ctl
    :rtype: string
    """

    ctrl = "c_rigAdd"
    if namespace:
        ctrl = "%s:%s" % (namespace, ctrl)

    if cmds.objExists(ctrl):
        return cmds.ls(ctrl)[0]
    else:
        return ''


def get_additive_rig_attributes(asset='c_rigAdd', messager=None):
    messager = messager if messager else print_message

    data = dict()

    for attrib in list_asset_attr_to_save(asset):
        if cmds.attributeQuery(attrib, node=asset, hidden=True):
            continue

        if cmds.getAttr('{0}.{1}'.format(asset, attrib), type=True) == 'enum'\
                and "A:B" in cmds.attributeQuery(attrib, node=asset, listEnum=True)[0]:
            messager("Get enum attribute {}.{}".format(asset, attrib))
            enum_value = unfold_enum_attrib(asset, attrib)

            data[attrib] = enum_value
        else:
            messager("Get normal attribute {}.{}".format(asset, attrib))
            keyframes = get_all_keyframes_from_attribute(asset, attrib)
            data[attrib] = keyframes
    return data


def get_visibility_animation(assets_list=None, start=-1, end=-1, messager=None):
    """
    :param json_path:
    :param assets_list:
    :param messager:
    """
    messager = messager if messager else print_message

    scene_range = maya_utils.get_range()
    if start < 0:
        start = scene_range[0]
    if end < 0:
        end = scene_range[1]

    attrib = "visibility"
    visibility_anim = dict((asset, {-1: None}) for asset in assets_list)

    messager("Get visibility of {} objects form {} to {}".format(len(assets_list), start, end))
    for frame in range(int(start), int(end)):
        cmds.currentTime(frame)
        for asset in assets_list:
            visible = bool(cmds.ls(asset, v=True))
            try:
                if visibility_anim[asset][-1] != visible:
                    visibility_anim[asset][frame] = visible
                    visibility_anim[asset][-1] = visible
            except (KeyError, IndexError):
                visibility_anim[asset][frame] = visible
                visibility_anim[asset][-1] = visible

    data = dict()
    for asset_name, asset_visibility in visibility_anim.items():
        asset_key = asset_name.rsplit('|', 1)[-1]
        del asset_visibility[-1]
        data[asset_key] = {attrib: asset_visibility}

    return data


def list_asset_attr_to_save(asset, attributeList=None):

    if attributeList is None:
        attributeList = ['visibility']
        if cmds.listAttr(asset, userDefined=True, keyable=True):
            attributeList += cmds.listAttr(asset, userDefined=True)

    return attributeList


def unfold_enum_attrib(asset, attrib):

    attribBoolNameDict = {}
    enumAttribList = cmds.attributeQuery(attrib, node=asset, listEnum=True)[0].split(':')
    keyframeDict = get_all_keyframes_from_attribute(asset, attrib)

    for frame in keyframeDict.keys():
        cmds.currentTime(frame)
        activeValue = cmds.getAttr('{0}.{1}'.format(asset, attrib))

        for i, enumValue in enumerate(enumAttribList):
            if i == activeValue:
                value = True
            else:
                value = False

            attribBoolName = '{0}__{1}'.format(attrib, enumValue)

            if attribBoolName in attribBoolNameDict:
                attribBoolNameDict[attribBoolName].update({frame: value})
            else:
                attribBoolNameDict[attribBoolName] = {frame: value}

    return attribBoolNameDict


def get_visibility_driver(node):

    attrib = "visibility"

    if cmds.attributeQuery(attrib, node=node, exists=True):
        source_attr = cmds.listConnections('%s.%s' % (node, attrib), s=True, p=True)
        visible = cmds.getAttr('%s.%s' % (node, attrib))
        keys = cmds.keyframe(node, attribute=attrib, query=True)

        if keys:
            visible = not any([not cmds.getAttr('%s.%s' % (node, attrib),t=key) for key in keys])

        elif source_attr and not cmds.nodeType(source_attr[0]).startswith("animCurve"):
            start, end = [int(v) for v in maya_utils.get_range()]
            visible = not any([not cmds.getAttr('%s.%s' % (node, attrib), t=frame) for frame in range(start , end)])

            if not visible:
                return source_attr[0].rsplit('.')

    else:
        return node, attrib  # The node is not a DAG node, thus not "visible"

    if visible:
        parent = cmds.listRelatives(node, parent=True, path=True)
        if parent:
            return get_visibility_driver(parent[0])
        else:
            return node, attrib
    else:
        return node, attrib


def get_all_keyframes_from_attribute(asset, attrib):
    """
    list all keyframe from the given asset attribute.
    :param asset: asset name
    :type asset: string
    :param attrib: attribute name
    :type attrib: string
    :return: list of all keyframe on the given attribute
    :rtype: list
    """
    keyframeListValues = {}

    if attrib == "visibility":
        asset, attrib = get_visibility_driver(asset)

    keyframeList = cmds.keyframe(asset, attribute=attrib, query=True)

    if keyframeList:
        for key in keyframeList:
            key = int(key)
            keyframeListValues[key] = cmds.getAttr('{0}.{1}'.format(asset, attrib), time=key)

    else:
        try:
            cmds.getAttr('{0}.{1}'.format(asset, attrib))
        except:
            print('RuntimeError : ', asset, attrib)
            return keyframeListValues

        start, end = [int(v) for v in maya_utils.get_range()]
        keyframeListValues[start] = cmds.getAttr('{0}.{1}'.format(asset, attrib), time=start)
        n = 0
        for frame in range(start + 1, end):
            n += 1
            value = cmds.getAttr('{0}.{1}'.format(asset, attrib), time=frame)

            if value != keyframeListValues[frame - n]:
                keyframeListValues[frame] = value
                n = 0

    return keyframeListValues


def get_json_file(jsonPath):
    if not os.path.exists(jsonPath):
        data = {}
        write_json(data, jsonPath)

    else:
        with open(jsonPath) as f:
            data = json.load(f)

    return data


def parse_attributes_for_json(asset, attribut, keyframeListValues, jsonPath, messager=None):
    messager = messager if messager else print_message

    data = json.load(jsonPath) if os.path.isfile(jsonPath) else dict()

    if data is None or data == {}:
        data = {asset: [{attribut: keyframeListValues}]}
    else:
        if asset in data.keys():
            data[asset].append({attribut: keyframeListValues})
        else:
            data[asset] = [{attribut: keyframeListValues}]

    messager("Write {} data ({} keys) into {}".format(attribut, keyframeListValues, jsonPath))
    write_json(data, jsonPath)

    return data


def write_json(data, path):
    """
    write json input data into given path
    :param data: the data we want to write in the json
    :type data: dict
    :param path: the path we want to write the json at
    :type path: string
    """
    with open(path, 'w') as outfile:
        json.dump(data, outfile, indent=2)


def delete_json(jsonPath):
    if os.path.exists(jsonPath):
        os.remove(jsonPath)


def execute_in_maya(mesh_list, json_path, start=-1, end=-1, messager=None):
    """
    this is what will be executed in maya scene (could be skipped directly for the list_extra_attr_from_asset)
    :param mesh_list: list of all the mesh we want to write the attributes.
    :type mesh_list: list
    :param json_path: the path we want to write the json at
    :type json_path: string
    """
    messager = messager if messager else print_message
    asset_to_visibility = []

    data = dict()

    for asset in mesh_list:
        if "c_rigAdd" in asset:
            data[asset.rsplit('|', 1)[-1]] = get_additive_rig_attributes(asset=asset, messager=messager)

        elif cmds.objExists(asset):
            asset_to_visibility.append(asset)

    data.update(get_visibility_animation(assets_list=asset_to_visibility, start=start, end=end,
                                         messager=messager))
    write_json(data, json_path)


def export_camera_attributes(camera, json_path, start, end):
    if not camera or not cmds.objExists(camera):
        raise ValueError("Invalid camera {}\nAvailable Cameras:{}".format(camera, cmds.ls(cameras=True)))

    data = {}
    for attr in cmds.listAttr(camera):
        cam_attr = "{}.{}".format(camera, attr)

        try:
            cmds.bakeResults(cam_attr, t=(start, end))
        except ValueError:
            key_values = []
        else:
            key_values = cmds.keyframe(cam_attr, q=True, vc=True)

        if attr not in data:
            data[attr] = dict()

        if key_values:
            print("{}: {} keys".format(cam_attr, len(key_values)))
            for frame, value in enumerate(key_values):
                data[attr][int(start + frame)] = value
        else:
            try:
                data[attr][int(start)] = cmds.getAttr(cam_attr)
            except (RuntimeError, ValueError):
                continue
        print("{}={}".format(cam_attr, cmds.getAttr(cam_attr)))

    with open(json_path, "w") as file:
        json.dump(data, file)


if __name__ == '__main__':
    """
    Only there for testing purposes.
    """
    mList = cmds.ls(type='mesh')
    assetList = []
    for obj in mList:
        if 'msh' not in obj:
            continue
        if obj.endswith('_shapes'):
            continue
        ast = cmds.listRelatives(obj, parent=True)
        if str(ast[0]) not in assetList:
            assetList.append(ast[0])

    # if cmds.ls('c_rigAdd'):
    #     assetList.append('c_rigAdd')

    jsp = r'E:\dev_workspace\TEST\test_json.json'

    execute_in_maya(assetList, jsp)
