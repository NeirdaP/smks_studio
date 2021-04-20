from maya import cmds
import json
import os

from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils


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



def parse_additive_rig_attributes(jsonPath, asset='c_rigAdd'):

    for attrib in list_asset_attr_to_save(asset):
        if cmds.attributeQuery(attrib, node=asset, hidden=True):
            continue

        if cmds.getAttr('{0}.{1}'.format(asset, attrib), type=True) == 'enum'\
                and "A:B" in cmds.attributeQuery(attrib, node=asset, listEnum=True)[0]:
            attribDict = unfold_enum_attrib(asset, attrib)

            data = get_json_file(jsonPath)

            if asset in data.keys():
                data[asset].append(attribDict)
            else:
                data[asset] = [attribDict]

            write_json(data, jsonPath)

        else:
            keyframeListValues = get_all_keyframes_from_attribute(asset, attrib)
            parse_attributes_for_json(asset, attrib, keyframeListValues, jsonPath)


def get_visibility_animation(jsonPath, assets_list=None):
    start, end = [int(handle) for handle in maya_utils.get_range()]
    attrib = "visibility"
    keys_data = {}

    n = 0
    for frame in range(start, end):
        n += 1
        cmds.currentTime(frame)
        visible = cmds.ls(assets_list, v=True, l=True)

        for asset in assets_list:
            if not keys_data.get(asset):
                keys_data[asset] = {}
            visibility = asset in visible

            try:
                if frame == start:
                    keys_data[asset][start] = visibility
                    n = 0
                    continue

                elif keys_data[asset][frame-n] != visibility:
                    keys_data[asset][frame] = visibility
                    n = 0
            except:
                keys_data[asset][frame] = visibility
                n = 0

    for asset in assets_list:
        parse_attributes_for_json(asset, attrib, keys_data[asset], jsonPath)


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


def parse_attributes_for_json(asset, attribut, keyframeListValues, jsonPath):

    data = get_json_file(jsonPath)
    asset = asset.split("|")[-1]

    if data is None or data == {}:
        data = {asset: [{attribut: keyframeListValues}]}

    else:
        if asset in data.keys():
            data[asset].append({attribut: keyframeListValues})
        else:
            data[asset] = [{attribut: keyframeListValues}]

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
    with open(path, 'w+') as outfile:
        json.dump(data, outfile, indent=4, sort_keys=True)


def delete_json(jsonPath):
    if os.path.exists(jsonPath):
        os.remove(jsonPath)


def execute_in_maya(meshList, jsonPath):
    """
    this is what will be executed in maya scene (could be skipped directly for the list_extra_attr_from_asset)
    :param meshList: list of all the mesh we want to write the attributes.
    :type meshList: list
    :param jsonPath: the path we want to write the json at
    :type jsonPath: string
    """
    delete_json(jsonPath)

    if not meshList:
        write_json({}, jsonPath)

    asset_to_visibility = []

    for asset in meshList:
        if asset == '%s:c_rigAdd' % asset:
            parse_additive_rig_attributes(jsonPath, asset=asset)

        elif cmds.objExists(asset):
            asset_to_visibility.append(asset)

            """
            attributes = [attr for attr in list_asset_attr_to_save(asset) if attr != "visibility"]
            for attrib in attributes:
                keyframeListValues = get_all_keyframes_from_attribute(asset, attrib)
                parse_attributes_for_json(asset, attrib, keyframeListValues, jsonPath)
            """

    get_visibility_animation(jsonPath, assets_list=asset_to_visibility)


def execute_for_camera(camera, json_path, start, end):
    delete_json(json_path)

    if not camera or not cmds.objExists(camera):
        raise ValueError("Invalid camera")

    data = {}
    for short_attr in cmds.listAttr(camera):
        attr = "%s.%s" % (camera, short_attr)

        if not cmds.objExists(attr):
            continue

        data[short_attr] = {}
        cmds.bakeResults(attr, t=(start, end))
        key_values = cmds.keyframe(attr, q=True, vc=True)

        for frame, value in enumerate(key_values or []):
            if frame == 0:
                data[short_attr][int(start + frame)] = value
                continue
            data[short_attr][int(start + frame)] = value

        if not key_values:
            try:
                data[short_attr][int(start)] = cmds.getAttr(attr)
            except RuntimeError:
                continue

    with open(json_path, "w") as file:
        json.dump(data, file, indent=4)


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
