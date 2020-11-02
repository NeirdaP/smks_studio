import bpy

"""
Create Lookdev scene by importing the alembic and reorganizing it properly.
Import the alembic
Create the collection and put the alembic inside
Reset all transforms
Add the "initial_name" a "smooth" extra attribute on every obj and obj.data
Save the scene
"""


def create_collection(collectionName, parent=None):
    """
    Create a collection if doesn't exists

    Args:
        collectionName (str): the collection name to create.
        parent (blender object): a collection to link inside
    Returns:
        blender object: the collection
    """
    if not collectionName in [col.name for col in bpy.data.collections]:
        collection = bpy.data.collections.new(collectionName)
        if parent:
            parent.children.link(collection)
        else:
            bpy.context.scene.collection.children.link(collection)
    else:
        # get the collection if it existed
        collection = bpy.data.collections[collectionName]

    return collection.name


def find_layer_collection(col_name, layer_col=None):
    """find recursively layer collection by collection

    Args:
        col_name (str): collection name
        layer_col (layerCollection, optional): the layer collection to start
            research. Defaults to None.
    Returns:
        layerCollection: the layer collection found
    """
    if not layer_col:
        layer_col = bpy.context.view_layer.layer_collection

    if layer_col.name == col_name:
        return layer_col

    for layer in layer_col.children:
        col = find_layer_collection(col_name, layer_col=layer)
        if col:
            return col


def set_active_collection(col_name):
    """Set active collection

    Args:
        col_name (str): the collection name to set active.
    Returns:
        blender object: the collection or None if failed.
    """
    if col_name not in [col.name for col in bpy.data.collections]:
        return None

    col = find_layer_collection(col_name)
    bpy.context.view_layer.active_layer_collection = col
    return col


def link_obj_to_collection(objName, collectionName):
    """
    simply link object [objName] to collection [collectionName]

    Args:
        objName (str): object name
        collectionName (str) : collection name
    """
    collectionName.objects.link(objName)


def list_all_meshes():
    """
    List all meshes in scene to meshList, except the ones from the lookdev base scene
    """
    meshList = []

    for asset in bpy.context.scene.objects:
        if asset.type == 'MESH':
            if 'CAM_LOOKDEV_TURN' in str(asset):
                continue

            meshList.append(asset)

        if asset.name == 'WORLD':
            meshList.append(asset)

    return meshList


def import_asset(abcPath):
    """
    import alembic asset from assetPath
    """
    bpy.ops.wm.alembic_import(filepath=abcPath, relative_path=False)


def rename_root(asset):
    rootName = bpy.data.objects['{0}_MODEL'.format(asset)]
    rootName.name = '{0}_ROOT'.format(asset)


def rename_object(asset, obj, isObjectData=False):
    if obj.name == ('WORLD'):
        newObjectName = '{0}:CTRL_WORLD.001'.format(asset)
        obj.name = newObjectName
        return obj.name

    if 'tpl_world' in obj.name:
        objectTypeName = 'CTRL'
        objectDescription = 'WORLD'
        isObjectData = True
        objectSide = ''

    if obj.name.startswith('msh_') or '_msh_' in obj.name:
        objectTypeName = 'MSH'
        objectType = obj.name.split('_')[0]
        objectDescription = obj.name.split('_')[1]

        if obj.name.split('_')[-1] == objectDescription:
            objectSide = ''
        else:
            objectSide = '_{0}'.format(obj.name.split('_')[-1])

    if isObjectData is True:
        shapeName = '.shape'
    else:
        shapeName = ''

    newObjectName = '{0}:{1}_{2}{3}{4}.001'.format(
        asset,
        objectTypeName,
        objectDescription,
        objectSide,
        shapeName
    )

    obj.name = newObjectName

    return obj.name


def rename_object_data(obj, objectName):
    objName, increment = objectName.split('.')
    objDataName = '{0}.shape.{1}'.format(objName, increment)

    obj.data.name = objDataName

    return obj.data.name


def save_scene(filePath):
    """
    save scene as new version.
    save as .v000 if does not exists
    """
    bpy.ops.wm.save_as_mainfile(filepath=filePath)


def set_object_as_current(obj):
    """
    set current object as active and force its selection
    """
    activeObject = bpy.context.view_layer.objects.active = obj
    activeObject.select_set(state=True)


def reset_transforms():
    """
    reset selected object translate, rotate and scale transforms
    """
    bpy.ops.object.location_clear(clear_delta=False)
    bpy.ops.object.rotation_clear(clear_delta=False)
    bpy.ops.object.scale_clear(clear_delta=False)


def add_initial_name_attribute(obj):
    """
    Add all extra attributes needed on [selected] obj
    attribute list = [attribute_list]
    """
    bpy.context.object["initial_name"] = obj.name
    bpy.context.object.data["initial_name"] = obj.data.name


def add_smooth_value_attribute(smoothValue):
    """
    Add the smooth value [smoothValue] to every object

    Args:
        smoothValue (int) : smooth to apply to the object
    """
    bpy.context.object["smooth"] = smoothValue
    bpy.context.object.data["smooth"] = smoothValue


def execute_in_blender(asset, abcPath=None, savePath=None, smoothValue=1):
    """
    Need to be executed in a blender lookdev scene. (open default light set before execution)

    Args:
        asset (str): '[ASSET_NAME]'
        abcPath (str): '[path_to_abc_file]'
        savePath (str): '[path_to_asset_lookdev]'
        smoothValue (int): obj smooth value
    """
    # asset = 'RABBID'
    collectionName = '{0}:MODEL'.format(asset)

    colName = create_collection(collectionName, parent=None)
    set_active_collection(colName)

    # assetPath = "M:/KABARET_PROJECTS/RRSPECIAL/[template]/[project_name]/asset/CH/RABBID/rig/OUTPUT/CH_RABBID-meshExport.v000.abc"
    import_asset(abcPath)

    rename_root(asset)

    meshList = list_all_meshes()

    for mesh in meshList:
        set_object_as_current(mesh)
        reset_transforms()
        add_initial_name_attribute(mesh)
        add_smooth_value_attribute(smoothValue)
        objectName = rename_object(asset, mesh)
        objectDataName = rename_object_data(mesh, objectName)

    save_scene(savePath)


if __name__ == "__main__":
    asset = "RABBID"
    abcPath = "M:/KABARET_PROJECTS/RRSPECIAL/[template]/[project_name]/asset/CH/RABBID/rig/OUTPUT/CH_RABBID-meshExport.v000.abc"
    savePath = "E:/dev_workspace/TEST/CH_RABBID-lookdev.v003.blend"
    execute_in_blender(asset, abcPath, savePath)
