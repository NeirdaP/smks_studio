import os
import re
from contextlib import contextmanager


@contextmanager
def path_not_found(logs, path):
    try:
        yield
    except WindowsError:
        logs.append('Path not found: ' + path)


def normpath(path):
    """Fix some problems with Maya evals or some file commands needing double escaped anti-slash '\\\\' in the path in Windows"""
    return os.path.normpath(path).replace('\\', '/')


def pathjoin(*args):
    path = os.path.join(*args)
    return normpath(path)


def validate_delivery(rootpath, check_shots=True, check_assets=True):
    """This will parse all the folders in the destination folder of the delivery to check for errors:
    - Each sequence and shots will be checked accordingly
    """
    logs = []
    shots_path = pathjoin(rootpath, 'SHOTS', 'shots')
    if check_shots:
        for shot in os.listdir(shots_path):
            shot = pathjoin(shots_path, shot)
            if re.match('.*_Sh\\d*$', shot):  # This is an Anim shot:
                logs += validate_animshot(shot)
            else:
                logs += validate_shot(shot)

    if check_assets:
        types_path = pathjoin(rootpath, 'ASSETS')
        for typ in os.listdir(types_path):
            if not typ.endswith('CAMS'):
                assets_path = pathjoin(types_path, typ)
                for asset in os.listdir(assets_path):
                    logs += validate_asset_actors(pathjoin(assets_path, asset))  # 4 Actors
    logs.sort()
    logs += validate_txfiles(rootpath)
    return logs


def validate_animshot(folderpath):
    """Do the checks done in Layout then check:
    - the Maya .ma scene is less than 300ko,
    - if the camera is present
    - if there are 4 .wav files in the shot
    """
    logs = validate_shot(folderpath)
    path = pathjoin(folderpath, 'Animation', 'WORKS')  # Animation scenes
    with path_not_found(logs, path):
        mas = [pathjoin(path, fn) for fn in os.listdir(path) if fn.endswith('-Animation.ma')]
        for ma in mas:
            if os.path.getsize(ma) < 300000:
                logs.append('This Maya animation scene is below 300ko: ' + ma)
        if not mas:
            logs.append('No Maya animation scene detected in shot: ' + path)

    camerapath = pathjoin(folderpath, 'Camera', 'OUTPUTS', 'VERSIONS')
    with path_not_found(logs, camerapath):
        camera = [fn for fn in os.listdir(camerapath) if fn.endswith('-Maya.VALID.ma')]
        if not camera:
            logs.append('There is no camera for the shot: ' + camerapath)

    soundpath = pathjoin(folderpath, 'Extra_Resources', 'ANIM_SOUNDS')
    with path_not_found(logs, soundpath):
        wavs = len([fn for fn in os.listdir(soundpath) if fn.endswith('.wav')])
        if wavs != 4:
            text = "less" if wavs < 4 else "more"
            logs.append('There is {} than 4 .wav files in this folder: {}'.format(text, soundpath))
    return logs


def validate_shot(folderpath):
    """Check for Layout and Animation tasks if:
    - there is a Layout blast movie,
    - there is any Reference_s movie
    """
    logs = []
    path = pathjoin(folderpath, 'Layout', 'OUTPUTS', 'VERSIONS')
    with path_not_found(logs, path):
        mp4 = [fn for fn in os.listdir(path) if fn.endswith('-Blast.mp4')]
        if not mp4:
            logs.append('No Blast movies in folder: ' + path)

    path = pathjoin(folderpath, 'Reference_S', 'inputs')
    with path_not_found(logs, path):
        mp4 = [fn for fn in os.listdir(path) if fn.endswith('.mp4')]
        if not mp4:
            logs.append('No reference_s movies in folder: ' + path)
    return logs


def validate_asset_actors(folderpath):
    """Check if there is all 4 actors for the asset"""
    logs = []
    actors = ['ActorAnim.VALID.ma', 'ActorGPU.VALID.ma', 'ActorGPUCache.VALID.abc', 'ActorLayout.VALID.ma']
    actorspath = pathjoin(folderpath, 'Actorize', 'OUTPUTS', 'VERSIONS')
    with path_not_found(logs, actorspath):
        for actor in actors:
            valid = [fn for fn in os.listdir(actorspath) if fn.endswith(actor)]
            if not valid:
                logs.append('The actor "{}" not found for asset: {}'.format(actor, actorspath))
    return logs


def validate_txfiles(folderpath):
    """Check if any .tx file is present in all the subfolders"""
    txfiles = []
    for (dirpath, dirnames, filenames) in os.walk(folderpath):
        txfiles += [pathjoin(dirpath, file) for file in filenames if file.endswith('.tx')]
    if txfiles:
        return ['There are some .tx files: ' + str(txfiles)]
    else:
        return []
