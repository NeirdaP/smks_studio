from maya import cmds
from maya import mel
import os


def export_alembic(abcPath, temp=False):
    rootList = ''
    for asset in cmds.ls(sl=True):
        rootList = '-root {0} {1}'.format(asset, rootList)
    if temp:
        command = '-frameRange {0} {1} -uvWrite -worldSpace {2} -file {3}'.format(1, 1, rootList, abcPath)
    else:
        command = '-frameRange {0} {1} -uvWrite -worldSpace {2} -file {3}'.format(1, 8, rootList, abcPath)

    cmds.AbcExport(jobArg=command)


def import_abc_from_path(abcPath):
    cmds.AbcImport(abcPath)


def export_cache(cacheDir, cacheName, startFrame=1, endFrame=100, useTimeline=False, filePerFrame=False,
                 cachePerGeo=False, forceExport=True):
    '''
    :param cacheDir: Output file name
    :type cacheName: str
    :param startFrame: Start frame for cache output
    :type startFrame: int
    :param endFrame: End frame for cache output
    :type endFrame: int
    :param useTimeline: Get start and end from from the timeline
    :type useTimeline: bool
    :param filePerFrame: Write file per frame or single file
    :type filePerFrame: bool
    :param cachePerGeo: Write file per shape or single file
    :type cachePerGeo: bool
    :param forceExport: Force export even if it overwrites existing files
    :type forceExport: bool
    '''
    # Constant value args
    version = 5  # 2010
    refresh = 1  # Refresh during caching
    usePrefix = 0  # Name as prefix
    cacheAction = 'export'  # Cache action "add", "replace", "merge", "mergeDelete" or "export"
    simRate = 1  # Sim frame rate (steps per frame - ?)

    # Frame range
    if useTimeline:
        startFrame = cmds.playbackOptions(query=True, animationStartTime=True)
        endFrame = cmds.playbackOptions(query=True, animationEndTime=True)

    baseName = cacheName.split('.')[0]

    # Cache file distribution
    if filePerFrame:
        cacheDist = 'OneFilePerFrame'
    else:
        cacheDist = 'OneFile'

    # Export cache
    command = 'doCreateGeometryCache ' + str(version) + ' {"0","' + str(startFrame) + '","' + str(
        endFrame) + '","' + cacheDist + '","' + str(refresh) + '","' + cacheDir + '","' + str(
        int(cachePerGeo)) + '","' + baseName + '","' + str(usePrefix) + '","' + cacheAction + '","' + str(
        int(forceExport)) + '","1","1","0","0","mcc" };'

    mel.eval(command)


def select_assets(ns, asset):
    selectionList = []
    for obj in cmds.sets('{0}:{1}_BKSN'.format(ns, asset), query=True):
        selectionList.append(obj)

    cmds.select(selectionList, replace=True)


def reset_scene():
    cmds.file(newFile=True, force=True)


def select_export_assets(ns, asset, useBKSN=True):
    selectionList = []
    if useBKSN:
        for ass in cmds.listRelatives('{0}:{1}_MODEL'.format(ns, asset), children=True, type='transform'):
            selectionList.append(ass)
    else:
        for ass in cmds.ls('{0}:*'.format(ns)):
            selectionList.append(ass)

    cmds.select(selectionList, replace=True)


def import_anim_cache(cachePath):
    for asset in cmds.ls(type='transform'):
        if asset.startswith('msh_'):
            command = 'doImportCacheFile "' + cachePath + '" "" {"' + asset + '"} {}'
            mel.eval(command)


def freeze_and_reset_transforms():
    for asset in cmds.ls(type='transform'):
        if asset.startswith('msh_'):
            cmds.makeIdentity(asset, apply=True, translate=True, rotate=True, scale=True)
            cmds.xform(asset, zeroTransformPivots=True, worldSpace=True)


def execute_in_maya(ns, asset, cacheDir, cacheName, abcPath, shotIn, shotOut, tempAbcPath, animAbcPath):
    select_assets(ns, asset)
    export_alembic(tempAbcPath, temp=True)
    export_cache(cacheDir, cacheName, shotIn, shotOut)
    reset_scene()
    import_abc_from_path(tempAbcPath)

    select_export_assets(ns, asset, useBKSN=False)
    import_anim_cache('{0}/{1}'.format(cacheDir, cacheName))
    freeze_and_reset_transforms()
    export_alembic(animAbcPath)


if __name__ == '__main__':
    from smks_core.utils.file import get_user_disk
    user_disk = get_user_disk()
    ns = 'CH_Character_Tech_Setup'
    asset = 'Character_Tech'
    abcPath = 'Q:/RRSpecial/ASSETS/CHARS/Character_Tech/Setup/OUTPUTS/CH_Character_Tech_MeshExport02.abc'
    tempAbcPath = os.path.join(user_disk, '/dev_workspace/TEST/ANIM/temp_test.abc')
    animAbcPath = os.path.join(user_disk, '/dev_workspace/TEST/ANIM/anim_test.abc')
    cacheDir = os.path.join(user_disk, '/dev_workspace/TEST/ANIM')
    cacheName = 'test_cache.mcx'
    execute_in_maya(ns, asset, cacheDir, cacheName, abcPath, 1, 8, tempAbcPath, animAbcPath)
