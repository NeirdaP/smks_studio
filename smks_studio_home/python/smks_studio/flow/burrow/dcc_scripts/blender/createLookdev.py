import bpy

"""

"""


def _listAllMeshes():
    """
    List all meshes in scene to meshList, except the ones from the lookdev base scene
    """
    meshList = []

    for asset in bpy.context.scene.objects:
        if asset.type == 'MESH':
            if 'CAM_LOOKDEV_TURN' in str(asset):
                continue

            meshList.append(asset)

    return meshList


def importAsset(assetPath):
    """
    import alembic asset from assetPath
    """
    bpy.ops.wm.alembic_import(filepath=assetPath, relative_path=False, as_background_job=True)


def saveScene(fileDirectory, fileName):
    """
    save scene as new version.
    save as .v000 if does not exists
    """
    bpy.context.space_data.params.directory = fileDirectory
    bpy.context.space_data.params.filename = fileName


def setObjectAsCurrent(obj):
    """
    set current object as active and force its selection
    """
    activeObject = bpy.context.view_layer.objects.active = obj
    activeObject.select_set(state=True)


def resetTransforms():
    """
    reset selected object translate, rotate and scale transforms
    """
    bpy.ops.object.location_clear(clear_delta=False)
    bpy.ops.object.rotation_clear(clear_delta=False)
    bpy.ops.object.scale_clear(clear_delta=False)


def addExtraAttributes(obj):
    """
    Add all extra attributes needed on [selected] obj
    attribute list = [attribute_list]
    """
    initialName = obj.name

    bpy.ops.wm.properties_edit(
        data_path="object",
        property="initial_name",
        value='toto'
    )


def executeInBlender():
    '''
    assetPath = "M:/KABARET_PROJECTS/RRSPECIAL/[template]/[project_name]/asset/CH/RABBID/rig/OUTPUT/CH_RABBID-meshExport.v000.abc"
    importAsset(assetPath)

    fileDirectory = "M:/KABARET_PROJECTS/RRSPECIAL/[template]/[project_name]/asset/CH/RABBID/lookdev/VERSIONS"
    fileName = "test"

    saveScene(fileDirectory, fileName)
    '''

    meshList = _listAllMeshes()
    for mesh in meshList:
        setObjectAsCurrent(mesh)
        resetTransforms()
        addExtraAttributes(mesh)


if __name__ == "__main__":
    executeInBlender()