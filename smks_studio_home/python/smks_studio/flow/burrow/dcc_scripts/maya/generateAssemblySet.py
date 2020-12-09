from maya import cmds, mel
import re


def get_selection():

    selection = cmds.ls(selection=True)

    return selection


def get_asset_name(asset):

    pattern = '_\d+_geo'

    name = asset.split(':')[-1]
    result = re.findall(pattern, name)

    name = name.split(result[0])[0]

    return name


def get_all_geo_from_selection(selected_asset):
    geoList = []

    for rel in cmds.listRelatives(selected_asset, allDescendents=True, type='transform', fullPath=True):
        if not rel.endswith('_geo'):
            continue
        geoList.append(rel)

    return geoList


def create_assembly_root(groupName):
    assembly_root = cmds.group(name='%s_AD' % groupName, empty=True, world=True)

    return assembly_root


def get_asset_position(asset):
    assetPosition = cmds.xform(asset, query=True, worldSpace=True, matrix=True)

    return assetPosition


def move_asset_to_position(asset, asset_matrix):

    cmds.xform(asset, matrix=asset_matrix, worldSpace=True)


def parent_asset_to_root(asset, root):
    test = cmds.parent(asset, root)


def reset_asset_transforms(asset):
    cmds.xform(asset, matrix=[1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], worldSpace=True)


def export_asset_to_abc(asset, asset_short_name):
    assetFullName = cmds.ls(asset, long=True)[0]
    mel.eval('AbcExport - j "-frameRange 1 1 -uvWrite -worldSpace -dataFormat ogawa -root {0} -file E:/dev_workspace/TEST/AD/abc/{1}.abc";'.format(assetFullName, asset_short_name))


def export_asset_to_mb(asset, asset_short_name, isAD=False):
    assetFullName = cmds.ls(asset, long=True)[0]
    filePath = cmds.file(query=True, sceneName=True)

    cmds.select(asset, replace=True)
    if isAD is False:
        savePath = cmds.file(rename=r'E:\dev_workspace\TEST\AD\mb\%s.mb' % asset_short_name)
    else:
        savePath = cmds.file(rename=r'E:\dev_workspace\TEST\AD\ad\%s_AD.mb' % asset_short_name)
    cmds.file(exportSelected=True, type='mayaBinary', force=True)

    cmds.file(rename=filePath)

    return savePath


def get_abc_path(assetShortName):
    path = r'E:\dev_workspace\TEST\AD\abc\%s.abc' % assetShortName
    return path


def get_mb_path(assetShortName):
    path = r'E:\dev_workspace\TEST\AD\mb\%s.mb' % assetShortName
    return path


def set_assembly_definition(assetAD, abcPath=None, mbPath=None):
    cmds.assembly(assetAD, edit=True, createRepresentation='Locator')

    if abcPath is not None:
        cmds.assembly(assetAD, edit=True, createRepresentation='Cache', input=abcPath)
        cmds.setAttr('%s.representations[1].repLabel' % assetAD, 'Cache', type='string')

    if mbPath is not None:
        cmds.assembly(assetAD, edit=True, createRepresentation='Scene', input=mbPath)
        cmds.setAttr('%s.representations[2].repLabel' % assetAD, 'Model', type='string')


def create_assembly_reference(assetAD, pathToAD):
    assRef = cmds.assembly(name='%s_AR' % assetAD, type='assemblyReference')
    cmds.setAttr('%s.definition' % assRef, pathToAD, type='string')

    return assRef


def execute_in_maya():
    selection = get_selection()

    exportList = []

    for ass in selection:

        root_name = ass
        geoList = get_all_geo_from_selection(root_name)

        assembly_root = create_assembly_root(ass)

        for asset in geoList:

            name = get_asset_name(asset)
            asset_matrix = get_asset_position(asset)

            if name not in exportList:
                reset_asset_transforms(asset)
                export_asset_to_abc(asset, name)
                export_asset_to_mb(asset, name)
                exportList.append(name)
                move_asset_to_position(asset, asset_matrix)

                assetAD = cmds.assembly(name='%s_AD' % asset, type='assemblyDefinition')
                abcPath = get_abc_path(name)
                mbPath = get_mb_path(name)
                set_assembly_definition(assetAD, abcPath, mbPath)

                pathToAD = export_asset_to_mb(assetAD, name, isAD=True)

                cmds.delete(assetAD)

            assRef = create_assembly_reference(assetAD, pathToAD)
            move_asset_to_position(assRef, asset_matrix)

            parent_asset_to_root(assRef, assembly_root)

            cmds.delete(asset)

    cmds.file(rename=r'E:\dev_workspace\TEST\AD\test_assemblies.mb')
    cmds.file(save=True, type='mayaBinary', force=True)


def execute_in_maya_py():
    cmds.file(r'E:\dev_workspace\TEST\AD\EP478_SH142_ANI_remapped_LIGHT.mb', open=True)

    cmds.loadPlugin('AbcExport.mll')
    cmds.loadPlugin('AbcImport.mll')
    cmds.loadPlugin('sceneAssembly.mll')

    cmds.select([u'CAVE_PREHISTORY_EXT_1:ALL', u'CS_CAVE_PREHISTORY_VEGETATION_1:ALL',
                 u'CS_CAVE_PREHISTORY_VEGETATION_BACKGROUND_1:ALL'], replace=True)

    execute_in_maya()


if __name__ is "__main__":
    execute_in_maya()
