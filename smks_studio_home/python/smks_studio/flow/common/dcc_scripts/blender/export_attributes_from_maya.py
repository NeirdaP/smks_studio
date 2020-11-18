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
        attributeList = [('{0}.visibility'.format(asset))]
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
    keyframeList = cmds.keyframe(asset, attribute=attrib, query=True)
    if not keyframeList:
        keyframeList = [1]

    return keyframeList


'''
def list_extra_attr_from_asset(meshList, jsonPath, rigAdd=True, writeVisibility=True):
    """
    We list all extra attributes from the input list and parse into a json file
    :param meshList: list of every object we need to write the attributes
    :type meshList: list
    :param jsonPath: path we will write the .json at
    :type jsonPath: string
    :param rigAdd: if we want to export the attributes of the c_rigAdd ctl. defaults to True
    :type rigAdd: bool
    :param writeVisibility: if we want to export the visibility attributes for meshList objects. defaults to True
    :type writeVisibility: bool
    """
    if not os.path.exists(jsonPath):
        data = {}
        write_json(data, jsonPath)

    # Could be upgraded. The c_rigAdd and the objects from meshList are treated separately, c_rigAdd causing a breaking
    # error in the meshList loop due to some extra attributes values.
    if rigAdd:
        with open(jsonPath) as f:
            data = json.load(f)
            ass = get_rig_add_in_scene()
            for attrib in cmds.listAttr(ass, userDefined=True):
                frameList = get_all_keyframes_from_attribute(ass, attrib)
                attribLongName = '{0}.{1}'.format(ass, attrib)

                for frame in frameList:
                    dataUpdate = {
                        ass: [
                            {
                                'frame': frame,
                                'attribute': attribLongName,
                                'attribute_value': cmds.getAttr(attribLongName),
                            }
                        ]
                    }
                    cmds.currentTime(frame)
                    data.update(dataUpdate)

                write_json(data, jsonPath)

    if writeVisibility:
        with open(jsonPath) as f:
            data = json.load(f)
            for ass in meshList:
                for attrib in cmds.listAttr(ass):
                    data.update(dataUpdate)
                    if attrib != 'visibility':
                        continue
                    frameList = get_all_keyframes_from_attribute(ass, attrib)
                    attribLongName = '{0}.{1}'.format(ass, attrib)
                    for frame in frameList:
                        cmds.currentTime(frame)
                        dataUpdate = {
                            ass: [
                                {
                                    'attribute': attribLongName,
                                    'attribute_value': cmds.getAttr(attribLongName),
                                    'frame': frame
                                }
                            ]
                        }

                        write_json(data, jsonPath)
'''
def


def write_json(data, path):
    """
    write json input data into given path
    :param data: the data we want to write in the json
    :type data: dict
    :param path: the path we want to write the json at
    :type path: string
    """
    with open(path, 'w') as outfile:
        json.dump(data, outfile, indent=4)


def execute_in_maya(meshList, jsonPath):
    """
    this is what will be executed in maya scene (could be skipped directly for the list_extra_attr_from_asset)
    :param meshList: list of all the mesh we want to write the attributes.
    :type meshList: list
    :param jsonPath: the path we want to write the json at
    :type jsonPath: string
    """
    list_extra_attr_from_asset(meshList, jsonPath)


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
