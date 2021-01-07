import os
from maya import cmds


def get_selection():

    selectionCurves = []
    selectedAssets = cmds.ls(selection=True)

    # If nothing is selected, get all transform curves
    if not selectedAssets:
        for curve in cmds.ls(type='nurbsCurve'):
            parent = cmds.listRelatives(asset, parent=True, type="transform")

            if len(parent) == 1:
                selectionCurves.append(parent[0])

    # get only transform curves from selection 
    for asset in selectedAssets:
        if cmds.objectType(asset, isType='transform'):
            curve = cmds.listRelatives(asset, children=True, type="nurbsCurve")
            if not curve:
                continue
            selectionCurves.append(asset)

    # get all children from curve
    childList = []
    for curve in selectionCurves:
        mesh = cmds.listRelatives(curve, children=True, type="transform")
        if len(mesh) == 1:
            childList.append(assetParent[0])

    return selectionCurves, childList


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


def get_reference(selection=True):

    if not selection:
        return cmds.ls(rf=True)

    references = []
    for asset in cmds.ls(sl=True):
        namespace = asset.split(':')[0]
        for ref in cmds.ls(rf=True):
            if namespace in ref:
                references.append(ref)

    if not references:
        raise Exception("no reference found for %s" % cmds.ls(sl=True))

    return list(set(references))


def replace_reference(ref, actor=''):

    filepath = cmds.referenceQuery(ref, filename=True)

    dirpath = os.path.dirname(filepath)
    basename = os.path.basename(filepath)
    assetName = basename.split("-")[0]
    newFilepath = os.path.join(dirpath, "%s-Actor%s.VALID.ma" % (assetName, actor))

    if not os.path.exists(newFilepath):
        raise Exception("%s does not exist" % newFilepath)

    cmds.file(newFilepath, lr=ref)


def execute_in_maya():
    selection = get_selection()
    # cmds.select(selection, replace=True)


if __name__ == '__main__':
    execute_in_maya()