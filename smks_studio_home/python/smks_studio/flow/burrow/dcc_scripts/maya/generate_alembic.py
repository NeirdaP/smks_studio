from maya import cmds

def errorWarning(message='', raiseError=False):

    if raiseError is True:
        raise RuntimeError(message)
    else:
        cmds.warning(message)


def createAssetGroup():
    assetName = getAssetNameFromPath()
    cmds.select(clear=True)

    newName = '%s_MODEL' % assetName

    if not cmds.ls(newName):
        cmds.group(name=newName, empty=True, world=True)
    else:
        errorWarning('Asset already created')

    return newName


def findWorldGroupInScene():

    worldGroup = cmds.ls('WORLD')

    if not worldGroup:
        errorWarning('No WORLD group to copy', raiseError=True)
    else:
        return worldGroup[0]

def getAssetNameFromPath():

    path = cmds.file(query=True, sceneName=True)
    assetName = path.split('/')[7]

    return assetName

def createNewHierarchy(assetGroup):
    worldGroup = findWorldGroupInScene()
    newWorldGroup = cmds.duplicate(worldGroup)[0]
    for asset in cmds.listRelatives(newWorldGroup, children=True, fullPath=True, noIntermediate=True):
        if asset.endswith('Shape'):
            continue

        cmds.delete(asset)

    cmds.parent(newWorldGroup, assetGroup)
    newWorldGroup = cmds.rename(newWorldGroup, 'WORLD')

    return cmds.ls(newWorldGroup, long=True)[0]

def cleanAssetFromList(assetList):
    for asset in assetList:
        cmds.delete(asset, constructionHistory=True)
        cmds.xform(asset, pivots=[0, 0, 0], worldSpace=True)
        cmds.makeIdentity(
            asset,
            apply=True,
            translate=True,
            rotate=True,
            scale=True
        )

def listAllMsh():
    assetList = []

    for shape in cmds.ls(type='mesh'):
        transformList = cmds.listRelatives(shape, parent=True)
        for rel in transformList:
            if not rel.startswith('msh_'):
                continue
            if '_shape' in rel:
                continue

            if not rel in assetList:
                assetList.append(rel)

    return assetList


def moveGeo(parentGroup):
    for asset in listAllMsh():
        cmds.parent(asset, parentGroup)


def generateAlembic():
    meshList = listAllMsh()
    cleanAssetFromList(meshList)

    assetGroup = createAssetGroup()
    createNewHierarchy(assetGroup)
    moveGeo(assetGroup)



