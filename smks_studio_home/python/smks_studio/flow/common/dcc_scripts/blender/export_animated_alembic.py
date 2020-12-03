from maya import cmds
from maya import mel


def export_temp_alembic(tempAbcPath):
    cmds.AbcExport()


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


def select_assets(asset):
    selectionList = []
    for obj in cmds.sets('{0}_BKSN'.format(asset), query=True):
        selectionList.append(obj)

    cmds.select(selectionList, replace=True)


def reset_scene():
    cmds.file(newFile=True, force=True)


def execute_in_maya(asset, cacheDir, cacheName, abcPath, shotIn, shotOut):
    select_assets(asset)
    export_cache(cacheDir, cacheName, shotIn, shotOut)
    reset_scene()
    import_abc_from_path(abcPath)
    select_assets(asset)
    ## TO DO ; EXPORT CACHE


if __name__ == '__main__':
    asset = 'Character_Tech'
    abcPath = 'Q:/RRSpecial/ASSETS/CHARS/Character_Tech/Setup/OUTPUTS/CH_Character_Tech_MeshExport02.abc'
    cacheDir = 'E:/dev_workspace/TEST/ANIM'
    cacheName = 'test_cache.mcx'
    execute_in_maya(asset, cacheDir, cacheName, abcPath, 1, 8)