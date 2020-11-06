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


def rename_root(asset_type, asset_name):
    root = bpy.data.objects['{0}_MODEL'.format(asset_name)]
    root.name = '{0}_{1}_ROOT.001'.format(asset_type, asset_name)
    return root


def rename_object(obj, asset_type, asset_name):
    objectTypeName = ''
    objectDescription = ''
    objectSide = ''

    if obj.name == 'WORLD':
        newObjectName = '{0}_{1}:CTRL_WORLD.001'.format(asset_type, asset_name)
        obj.name = newObjectName
        return obj.name
    elif 'tpl_world' in obj.name:
        objectTypeName = 'CTRL'
        objectDescription = 'WORLD'
        objectSide = ''
    elif obj.name.startswith('msh_') or '_msh_' in obj.name:
        objectTypeName = 'MSH'
        objectDescription = obj.name.split('_')[1]

        if obj.name.split('_')[-1] == objectDescription:
            objectSide = ''
        else:
            objectSide = '_{0}'.format(obj.name.split('_')[-1])

    if objectTypeName and objectDescription:
        obj.name = '{0}_{1}:{2}_{3}{4}.001'.format(
            asset_type, asset_name,
            objectTypeName,
            objectDescription,
            objectSide
        )
        try:
            obj.data.name = '{0}_{1}:{2}_{3}{4}_data.001'.format(
                asset_type, asset_name,
                objectTypeName,
                objectDescription,
                objectSide
                )
        except AttributeError as e:
            print(e)

    return obj.name


def add_initial_name_attribute(obj):
    """
    Add all extra attributes needed on [selected] obj
    attribute list = [attribute_list]
    """
    obj["initial_name"] = obj.name

    try:
        obj.data["initial_name"] = obj.data.name
    except AttributeError:
        pass


def clean_n_configure_meshes(meshes, asset_type, asset_name):
    for mesh in meshes:
        utils.set_object_as_current(mesh)
        utils.reset_transforms()
        add_initial_name_attribute(mesh)
        rename_object(mesh, asset_type, asset_name)

