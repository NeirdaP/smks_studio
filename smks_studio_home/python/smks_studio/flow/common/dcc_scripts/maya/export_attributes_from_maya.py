from maya import cmds
import json
import os


def get_rig_add_in_scene():
    """
    Check if the ctl c_rigAdd exists in scene
    :return: 'c_rigAdd' ctl
    :rtype: string
    """
    if cmds.objExists('c_rigAdd'):
        return cmds.ls('c_rigAdd')[0]


def get_asset_visibility(asset):
    """
    get the .visibility attribute value of input asset
    :param asset: asset name
    :type asset: string
    :return: value of the visibility attribute
    :rtype: bool
    """
    visibilityAttr = cmds.getAttr('{0}.visibility'.format(asset))

    return visibilityAttr


def parse_additive_rig_attributes(jsonPath, asset='c_rigAdd'):
    data = get_json_file(jsonPath)

    attrList = []

    for attrib in cmds.listAttr(asset, userDefined=True):
        if cmds.attributeQuery(attrib, node=asset, hidden=True):
            continue

        if cmds.getAttr('{0}.{1}'.format(asset, attrib), type=True) == 'enum':
            attribDict = unfold_enum_attrib(asset, attrib, data, jsonPath)
            attrList.append(attribDict)
            continue

        else:
            attributes = list_asset_attr_to_save(asset)
            """
            for attr in attributes:
                if attr.startswith('ubi_'):
                    keyframeListValues = get_all_keyframes_from_attribute(asset, attr)
                    parse_attributes_for_json(asset, attr, keyframeListValues, jsonPath)
            """

    data[asset] = attrList
    write_json(data, jsonPath)


def list_asset_attr_to_save(asset, attributeList=None):

    if attributeList is None:
        attributeList = ['visibility']
        if cmds.listAttr(asset, userDefined=True):
            attributeList += cmds.listAttr(asset, userDefined=True)

    return attributeList


def unfold_enum_attrib(asset, attrib, data, jsonPath):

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
    keyframeList = cmds.keyframe(asset, attribute=attrib, query=True)

    if not keyframeList:
        if cmds.attributeQuery(attrib, node=asset, exists=True):
            if cmds.attributeQuery(attrib, node=asset, hidden=True) is False:
                try:
                    keyframeListValues['1'] = cmds.getAttr('{0}.{1}'.format(str(asset), str(attrib)))
                except RuntimeError:
                    print('RuntimeError : ', asset, attrib)
    else:
        for key in keyframeList:
            cmds.currentTime(key)
            if cmds.attributeQuery(attrib, node=asset, exists=True):
                if cmds.attributeQuery(attrib, node=asset, hidden=True):
                    continue
                keyframeListValues[key] = cmds.getAttr('{0}.{1}'.format(asset, attrib))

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

    if data is None or data == {}:
        data = {asset: [{attribut: keyframeListValues}]}

    else:
        if asset in data:
            for attr in data[asset]:
                for keyframeDict in attr.keys():
                    if str(keyframeDict) == str(attribut):
                        continue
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

    for asset in meshList:
        attributes = list_asset_attr_to_save(asset)
        for attrib in attributes:
            keyframeListValues = get_all_keyframes_from_attribute(asset, attrib)

            parse_attributes_for_json(asset, attrib, keyframeListValues, jsonPath)

    for rig in cmds.ls("*:c_rigAdd", l=True):
        parse_additive_rig_attributes(jsonPath, asset=rig)


def execute_for_camera(json_path, start, end):
    delete_json(json_path)

    camera = cmds.ls("CM_*:*", type="camera")

    if not camera or len(camera) > 1:
        raise ValueError("Invalid camera")

    data = {}
    for attr in cmds.listAnimatable(camera[0]):
        short_attr = attr.split(".")[-1]
        data[short_attr] = {}

        cmds.bakeResults(attr, t=(start, end))
        key_values = cmds.keyframe(attr, q=True, vc=True)

        for frame, value in enumerate(key_values or []):
            if frame == 0:
                data[short_attr][int(start + frame)] = value
                continue
            if value != key_values[frame - 1]:
                data[short_attr][int(start + frame)] = value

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
