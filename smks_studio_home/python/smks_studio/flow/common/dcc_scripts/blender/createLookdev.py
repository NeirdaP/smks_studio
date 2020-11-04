"""
Create Lookdev scene by importing the alembic and reorganizing it properly.
Import the alembic
Create the collection and put the alembic inside
Reset all transforms
Add the "initial_name" a "smooth" extra attribute on every obj and obj.data
Save the scene
"""
import bpy

from . import utils


def import_asset(abcPath):
    """
    import alembic asset from assetPath
    """
    bpy.ops.wm.alembic_import(filepath=abcPath, relative_path=False)


def rename_root(asset):
    root = bpy.data.objects['{0}_MODEL'.format(asset)]
    root.name = '{0}_ROOT'.format(asset)
    return root


def rename_object(asset, obj, isObjectData=False):
    objectTypeName = 'MSH'
    objectDescription = ''
    objectSide = ''
    isObjectData = False

    if obj.name == 'WORLD':
        newObjectName = '{0}:CTRL_WORLD.001'.format(asset)
        obj.name = newObjectName
        return obj.name
    elif 'tpl_world' in obj.name:
        objectTypeName = 'CTRL'
        objectDescription = 'WORLD'
        isObjectData = True
        objectSide = ''
    elif obj.name.startswith('msh_') or '_msh_' in obj.name:
        objectTypeName = 'MSH'
        objectType = obj.name.split('_')[0]
        objectDescription = obj.name.split('_')[1]

        if obj.name.split('_')[-1] == objectDescription:
            objectSide = ''
        else:
            objectSide = '_{0}'.format(obj.name.split('_')[-1])

    if isObjectData:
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


def add_initial_name_attribute(obj):
    """
    Add all extra attributes needed on [selected] obj
    attribute list = [attribute_list]
    """
    bpy.context.object["initial_name"] = obj.name
    bpy.context.object.data["initial_name"] = obj.data.name


def clean_n_configure_meshes(meshes, asset_name):
    for mesh in meshes:
        utils.set_object_as_current(mesh)
        utils.reset_transforms()
        add_initial_name_attribute(mesh)
        objectName = rename_object(asset_name, mesh)
        objectDataName = rename_object_data(mesh, objectName)


if __name__ == "__main__":
    asset = "RABBID"
    abcPath = "M:/KABARET_PROJECTS/RRSPECIAL/[template]/[project_name]/asset/CH/RABBID/rig/OUTPUT/CH_RABBID-meshExport.v000.abc"
    savePath = "E:/dev_workspace/TEST/CH_RABBID-lookdev.v003.blend"

    collectionName = '{0}:MODEL'.format(asset)
    meshList = utils.list_all_meshes()
    rename_root(asset)
    clean_n_configure_meshes(meshList, asset)
    utils.create_collection(collectionName, objects=meshList)
