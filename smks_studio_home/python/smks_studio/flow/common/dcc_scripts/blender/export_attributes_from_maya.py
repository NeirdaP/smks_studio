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


def list_asset_attr_to_save(asset, attributeList=None):

    if attributeList is None:
        attributeList = ['visibility']
        if cmds.listAttr(asset, userDefined=True):
            attributeList += cmds.listAttr(asset, userDefined=True)

    return attributeList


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
        keyframeListValues['1'] = cmds.getAttr('{0}.{1}'.format(asset, attrib))

    else:
        for key in keyframeList:

            keyframeListValues[key] = cmds.getAttr('{0}.{1}'.format(asset, attrib))
            cmds.currentTime(key)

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

    if asset not in data:
        dataUpdate = {asset: [{attribut: keyframeListValues}]}
        data.update(dataUpdate)

    """
    else:
        print 'data[asset] : ', data[asset]
        data[asset] = data[asset].append({attribut: keyframeListValues})
        dataUpdate = {asset: data[asset]}
        data.update(dataUpdate)
    """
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


def execute_in_maya(meshList, jsonPath):
    """
    this is what will be executed in maya scene (could be skipped directly for the list_extra_attr_from_asset)
    :param meshList: list of all the mesh we want to write the attributes.
    :type meshList: list
    :param jsonPath: the path we want to write the json at
    :type jsonPath: string
    """
    for asset in meshList:
        attributes = list_asset_attr_to_save(asset)
        for attrib in attributes:
            keyframeListValues = get_all_keyframes_from_attribute(asset, attrib)

            data = get_json_file(jsonPath)
            data = parse_attributes_for_json(asset, attrib, keyframeListValues, jsonPath)

    write_json(data, jsonPath)


if __name__ == '__main__':
    """
    Only there for testing purposes.
    """
    mList = cmds.ls(type='mesh')
    assetList = []
    for obj in mList:
        if 'msh' not in obj:
            continue
        ast = cmds.listRelatives(obj, parent=True)
        assetList.append(ast[0])

    jsp = r'E:\dev_workspace\TEST\test_json.json'

    execute_in_maya(assetList, jsp)
