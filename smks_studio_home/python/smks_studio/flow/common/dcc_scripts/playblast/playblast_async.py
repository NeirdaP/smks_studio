"""
Based on https://github.com/mottosso/maya-capture/blob/master/capture.py
"""
import smks_studio.flow.common.dcc_scripts.maya.playblast.playblast_manager


def run(blast_info_path, scene, blast_type, auto_framing):
    """
    Open the given scene and run a playblast with the parameters described in blast_info file
    :param blast_info_path:
    :param scene: Path to the scene. Can be a Maya scene, a FBX or an OBJ
    :param blast_type: 'MOV' or 'SEQ'
    :param auto_framing: If true, the camera will be set automatically
    according to the scene bounding box
    """
    import maya.standalone
    maya.standalone.initialize()

    import maya.cmds as cmds
    from . import playblast_manager
    import os

    try:
        if scene.endswith('.fbx'):
            cmds.loadPlugin('fbxmaya.mll')
            nodes = cmds.file(scene, open=True, options='fbx', type='FBX', returnNewNodes=True)
        elif scene.endswith('.obj'):
            nodes = cmds.file(scene, open=True, type='OBJ', returnNewNodes=True)
        elif scene.endswith('.ma'):
            nodes = cmds.file(scene, open=True, type='mayaAscii', returnNewNodes=True)
        else:
            raise RuntimeError("Cannot read this scene: %r !" % scene)

        blast = playblast_manager.BlastInfo()
        blast.load(os.path.dirname(blast_info_path))

        if auto_framing:
            box = cmds.exactWorldBoundingBox(cmds.ls(nodes, geometry=True))
            if not box:
                raise RuntimeError("Cannot find any object in the scene !")
            cmds.setAttr("%s.translateX" % blast.camera, box[3] * 1.5)
            cmds.setAttr("%s.translateY" % blast.camera, box[4] * 1.5)
            cmds.setAttr("%s.translateZ" % blast.camera, box[5] * 1.5)
            cmds.viewLookAt(blast.camera,
                            pos=((box[0] + box[3]) * 0.5, (box[1] + box[4]) * 0.5, (box[2] + box[5]) * 0.5))

        manager = smks_studio.flow.common.dcc_scripts.maya.playblast.playblast_manager.MayaBlastManager(None, None,
                                                                                                        None, None,
                                                                                                        blast.camera,
                                                                                                        blast.path,
                                                                                                        scene)
        manager.do_blast(blast_type, blast)
    except Exception as e:
        import traceback
        print('%r\n%s' % (e, traceback.format_exc()))
    cmds.file(new=True, force=True)


def _run_blast(blast, blast_type, auto_framing, on_blast_ended, timeout=-1, mayapy=None):
    """
    This function run a Mayapy with a watcher which catch maya errors and run a callback when blast end.
    See run for more information.
    :param blast: BlastInfo type which store blast parameters
    :param blast_type: 'MOV' or 'SEQ'
    :param auto_framing: If true, the camera will be set automatically
    according to the scene bounding box
    :param on_blast_ended: Callback which will be called when blast end
    :param timeout: If defined, the process will be killed after a certain time (in seconds)
    :param mayapy: the path to Mayapy executable
    """
    import os
    import subprocess
    import threading

    if not mayapy:
        mayapy = os.getenv('MAYAPY', "mayapy")

    blast_info_path = os.path.join(blast.path, blast.info_name())

    cmd = [mayapy, '-u', '-m', 'smks_studio.flow.common.dcc_scripts.maya.playblast.playblast_async',
           blast_info_path, blast.scene_path, blast_type]
    if auto_framing:
        cmd += ['True']

    process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    watcher = threading.Thread(target=watch_process,
                               args=(process, lambda success, _blast=blast: on_blast_ended(success, _blast), timeout))
    watcher.start()


def launch_playblast(scene_path, blast_type, camera, sound, start, end, width, height, scale, bg_color,
                     display_types, display_options, hud_options, on_blast_ended, blast_folder='',
                     copy_scene=True, timeout=-1, display_grid=False):
    """
    Prepare a blast with the given parameters
    """
    import tempfile
    import shutil
    import os

    from smks_studio.flow.common.dcc_scripts.playblast import playblast_manager

    if not blast_folder:
        blast_folder = tempfile.mkdtemp()
    if copy_scene:
        original_path = scene_path
        scene_path = os.path.join(blast_folder, os.path.basename(original_path))
        shutil.copyfile(original_path, scene_path)

    blast = playblast_manager.BlastInfo.create(blast_folder, scene_path, camera,
                                               sound, start, end, width, height, scale,
                                               bg_color,
                                               display_types, display_options, hud_options, display_grid=display_grid,
                                               frame_rate=None, hud_options=None)
    _run_blast(
        blast, blast_type, False, on_blast_ended, timeout
    )
    return blast


def launch_playblast_from_maya(scene_path, blast_type, camera, sound, start, end, width, height,
                               scale, bg_color, display_types, display_options,
                               hud_options, on_blast_ended, blast_folder='', copy_scene=True, timeout=-1,
                               display_grid=False):
    """
    Prepare a blast with the given parameters from a Maya instance
    """
    import tempfile
    import maya.cmds as cmds
    import os

    from smks_studio.flow.common.dcc_scripts.playblast import playblast_manager

    if not blast_folder:
        blast_folder = tempfile.mkdtemp()
    if copy_scene:
        tmp_file = os.path.join(blast_folder, os.path.basename(scene_path))

        current_selection = cmds.ls(selection=True)
        cmds.select(cmds.ls(textures=True, transforms=True))

        cmds.file(tmp_file, exportSelected=True, force=True, type='mayaAscii')
        cmds.select(current_selection)
        scene_path = tmp_file

    blast = playblast_manager.BlastInfo.create(blast_folder, scene_path, camera,
                                               sound, start, end, width, height, scale,
                                               bg_color,
                                               display_types, display_options, hud_options,
                                               display_grid=display_grid,
                                               frame_rate=None, hud_options=None)
    _run_blast(
        blast, blast_type, False, on_blast_ended, timeout
    )
    return blast


def watch_process(process, on_process_ended, timeout=-1):
    import time
    import sys

    try:
        start = time.time()
        while process and process.returncode is None:
            time.sleep(2)
            for stream in [process.stdout]:
                line = stream.readline()
                while line:
                    line = line.decode("latin1")
                    if 'FATAL' in line.upper():
                        raise RuntimeError(line)
                    sys.stdout.write(line)
                    line = stream.readline()
            process.stdin.write(' \n')  # check if process is yet available
            if (time.time() - start) > timeout > 0:
                raise RuntimeError('Timeout reached: playblast aborted')
    except (OSError, IOError, RuntimeError):
        import traceback
        traceback.print_exc()
        on_process_ended(False)
        if process and process.returncode is None:
            try:
                process.terminate()
            except OSError:
                pass
        raise
    on_process_ended(True)


if __name__ == '__main__':
    import sys
    import time

    time.sleep(2)
    try:
        blast_info_path = sys.argv[1]
        scene = sys.argv[2].replace('\\', '/')
        blast_type = sys.argv[3]
        auto_framing = bool(sys.argv[4]) if (len(sys.argv) > 4) else False

        print("BLAST:", blast_info_path, scene, blast_type)
        run(blast_info_path, scene, blast_type, auto_framing)
    except Exception as e:
        import traceback

        traceback.print_exc()
        sys.stdout.write("Error occurred: %r...." % e.args)
        sys.stdin.readline()
        exit(-1)
