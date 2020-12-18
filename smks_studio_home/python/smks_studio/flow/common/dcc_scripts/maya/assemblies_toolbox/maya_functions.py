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


def switch_assembly_to_gpu(selection):
    pass


def execute_in_maya():
    selection = get_selection()
    # cmds.select(selection, replace=True)


if __name__ == '__main__':
    execute_in_maya()