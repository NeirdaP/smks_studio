import os
from maya import cmds
from smks_studio.utils.file import make_smart_path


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
        references = cmds.file(query=True, reference=True)
        return [cmds.referenceQuery(i, referenceNode=True) for i in references]
    references = []
    for asset in cmds.ls(sl=True):
        try:
            references.append(cmds.referenceQuery(asset, referenceNode=True))
        except RuntimeError:
            pass
    if not references:
        raise Exception("no reference found for %s" % cmds.ls(sl=True))
    references = list(set(references))
    return references


def replace_reference(ref, actor=''):
    filepath = cmds.referenceQuery(ref, filename=True)

    dirpath = os.path.dirname(filepath)
    basename = os.path.basename(filepath)
    asset_name = basename.split("-")[0]
    new_filepath = os.path.join(dirpath, "%s-Actor%s.PROD_READY.ma" % (asset_name, actor))
    new_filepath = make_smart_path(new_filepath)

    if not os.path.exists(new_filepath):
        raise Exception("%s does not exist" % new_filepath)

    cmds.file(new_filepath, lr=ref)


def error_message_box(title, message):
    cmds.confirmDialog(title=title, message=message, icon="warning",
                       button=['Ok'], defaultButton='Ok', dismissString='Ok')


def info_message_box(title, message):
    cmds.confirmDialog(title=title, message=message,
                       button=['Ok'], defaultButton='Ok', dismissString='Ok')


def find_main_window():
    try:
        from shiboken import wrapInstance
    except ImportError:
        from shiboken2 import wrapInstance

    import maya.OpenMayaUI as omui
    from qtpy import QtWidgets

    main_window_ptr = omui.MQtUtil.mainWindow()
    try:
        main_window = wrapInstance(long(main_window_ptr), QtWidgets.QMainWindow)
    except NameError:
        main_window = wrapInstance(int(main_window_ptr), QtWidgets.QMainWindow)
    return main_window
