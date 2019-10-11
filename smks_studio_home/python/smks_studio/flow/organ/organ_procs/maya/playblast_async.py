def run(blast_info_path, scene, type):
    import maya.standalone

    maya.standalone.initialize()

    import maya.cmds as cmds
    import smks_studio.flow.organ.organ_procs.assets.maya.playblast_manager as playblast_manager
    import os

    blast = playblast_manager.BlastInfos()
    blast.load(os.path.dirname(blast_info_path))
    try:
        manager = playblast_manager.PlayBlastManager(None, None, None, None, None, None,
                                                     blast.camera, blast.path, scene)
        cmds.file(scene, open=True, force=True, type="mayaAscii")
        manager._do_blast(type, blast)
    except:
        cmds.file(new=True, force=True)
        os.remove(scene)
        raise
    cmds.file(new=True, force=True)
    os.remove(scene)


if __name__ == '__main__':
    import sys

    try:
        blast_info_path = sys.argv[1]
        scene = sys.argv[2].replace('\\', '/')
        type = sys.argv[3]

        print blast_info_path, scene, type

        run(blast_info_path, scene, type)
    except Exception, e:
        import traceback
        traceback.print_exc()
        raw_input("Error occurred: %r...." % e.args)
        exit(-1)
