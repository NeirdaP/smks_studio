from maya import cmds


def get_selection(returnType='assembly'):
    selectionList = []

    selectedAssets = cmds.ls(selection=True)

    if not selectedAssets:
        selectionList = cmds.ls(type='assemblyReference')

    for asset in selectedAssets:
        if cmds.objectType(asset, isType='assemblyReference'):
            selectionList.append(asset)
        if cmds.objectType(asset, isType='transform'):
            child = cmds.listRelatives(asset, children=True, type='assemblyReference')
            if not child:
                continue
            # INSERT_NAME_VERIFICATION
            if len(child) == 1:
                selectionList.append(child[0])

    if returnType == 'assembly':
        return selectionList

    elif returnType == 'curve':
        parentList = []
        for asset in selectionList:
            assetParent = cmds.listRelatives(asset, parent=True)
            if len(assetParent) == 1:
                parentList.append(assetParent[0])

        return parentList

    else:
        raise RuntimeError('Unknown Return Type. Type can only be "assembly" or "curve"')


def _get_bbox_max_value(asset):
    bbox_minx, bbox_miny, bbox_minz = cmds.getAttr('{0}.boundingBoxMin'.format(asset))
    bbox_maxx, bbox_maxy, bbox_maxz = cmds.getAttr('{0}.boundingBoxMax'.format(asset))

    sizex = abs(bbox_minx) + abs(bbox_maxx)
    sizey = abs(bbox_miny) + abs(bbox_maxy)
    sizez = abs(bbox_minz) + abs(bbox_maxz)

    maxValue = max([sizex, sizey, sizez])

    return maxValue


def scale_ctrl_to_bbox(selection):
    for asset in selection:
        maxValue = _get_bbox_max_value(asset)




def switch_viewport_visibility(selection, shape=True, state=True):
    for asset in selection:
        if shape is False:
            continue

        meshList = cmds.listRelatives(asset, shapes=True)
        for mesh in meshList:
            cmds.setAttr('{0}.visibility'.format(mesh), state)


def activate_override(selection):
    for asset in selection:
        if cmds.getAttr('{0}.overrideEnabled'.format(asset)) is False:
            cmds.setAttr('{0}.overrideEnabled'.format(asset), True)


def switch_selectability(selection, is_selectable=False):
    for asset in selection:

        if is_selectable:
            cmds.setAttr('{0}.overrideDisplayType'.format(asset), 0)
        else:
            cmds.setAttr('{0}.overrideDisplayType'.format(asset), 2)


def switch_assembly(selection, actor=''):
    for asset in selection:
        cmds.assembly(asset, edit=True, activeLabel=actor)


def execute_in_maya():
    selection = get_selection()
    # cmds.select(selection, replace=True)


if __name__ == '__main__':
    execute_in_maya()