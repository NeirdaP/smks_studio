import os
from maya import cmds


def get_selection(all=False):
    """get queried controllers and its associated meshes

    Args:
        all (bool, optional): to get all from scene. Defaults to False.

    Returns:
        list: a list of assets' controller transforms
        list: a list of assets' mesh transforms
    """

    ctrl = []
    geo = []

    if all:
        references = cmds.ls(rf=True)
    else:
        selected_obj = cmds.ls(selection=True)

        references = []

        for obj in selected_obj:
            namespace = obj.split(':')[0]
            for ref in cmds.ls(rf=True):
                if namespace in ref and ref not in references:
                    references.append(ref)

    for ref in references:
        ref_nodes = cmds.referenceQuery(ref, nodes=True)

        geo += [cmds.listRelatives(g, parent=True, type="transform")[0] for g in
               cmds.ls(ref_nodes, type=("mesh", "gpuCache"))]
        ctrl += [cmds.listRelatives(c, parent=True, type="transform")[0] for c in
                cmds.ls(ref_nodes, type="nurbsCurve")]

    return geo, ctrl


def get_curve_from_mesh(asset):
    """find controller curve from a mesh"""

    ctrl = cmds.listRelatives(asset, parent=True, type="transform")
    if ctrl:
        shape = cmds.listRelatives(ctrl[0], children=True, type="nurbsCurve")
    
    return ctrl[0], shape


def get_controllers_from_assets(selection):

    curve_list = []
    ctrl_list = []

    for asset in selection:
        ns = asset.split(":")[0]
        curves_list = cmds.ls("%s:*" % ns, type="nurbsCurve")

        for curve in curves_list:
            transform = cmds.listRelatives(curve, parent=True, type="transform")
            ctrl_list.append(transform[0])
            curve_list.append(curve)

    return ctrl_list, curve_list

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


def switch_attr(selection, attr, value=(0,1)):

    for obj in selection:
        if cmds.getAttr('%s.%s' % (obj, attr)):
            state = value[0]
        else:
            state = value[1]

        try:
            cmds.setAttr('%s.%s' % (obj, attr), state)
        except:
            pass


def switch_viewport_visibility(selection):
    # to get only the shapes
    for asset in selection:
        if cmds.objectType(asset, isType="transform"):
            shapes_list = cmds.listRelatives(asset, shapes=True)
        else:
            shapes_list = [asset]

        # switch visibility
        switch_attr(shapes_list, "visibility")


def activate_override(selection):
    for asset in selection:
        if cmds.getAttr('{0}.overrideEnabled'.format(asset)) is False:
            cmds.setAttr('{0}.overrideEnabled'.format(asset), True)


def switch_selectability(selection):
    switch_attr(selection, "overrideEnabled")
    switch_attr(selection, "overrideDisplayType", value=(0,2))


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
    asset_name = basename.split("-")[0]
    new_filepath = os.path.join(dirpath, "%s-Actor%s.VALID.ma" % (asset_name, actor))

    if not os.path.exists(new_filepath):
        raise Exception("%s does not exist" % new_filepath)

    cmds.file(new_filepath, lr=ref)


def execute_in_maya():
    geo, ctrl = get_selection(all=1)
    print geo
    print ctrl


if __name__ == '__main__':
    execute_in_maya()
