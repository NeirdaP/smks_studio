

from kabaret import flow

'''

NOTES:

create a script that executes at scene opening:
    string $mel = "confirmDialog -m \"You've loaded the scene!\";evalDeferred(\"OutlinerWindow\")";
    string $SN = `scriptNode -scriptType 2 -bs $mel`;
->use this to generate blast/render scenes that automatically apply anim and framing ?


'''


class StudioLibraryTools(flow.Object):


    def _get_maya_cmds_and_studiolibrary_mutil(self):
        try:
            import maya.cmds
            import studiolibrary # This is needed to import mutils (UUUUGGGGLLLLYYYY!!!!)
            import mutils
        except ImportError:
            raise Exception("You must be in maya, with studiolibrary available for that!")
        return maya.cmds, mutils

    def load_anim(self, asset_namespace, lib_path):
        print 'LOAD ANIM', asset_namespace, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        dst_objects = cmds.ls(asset_namespace+':*')

        anim = mutils.Animation.fromPath(lib_path)
        anim.load(dst_objects)

    def save_anim(self, backup_first, asset_namespace, lib_path):
        print 'SAVE ANIM', backup_first, asset_namespace, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        src_objects = cmds.ls(asset_namespace+':*')
        anim = mutils.Animation.fromObjects(src_objects)
        anim.save(lib_path)

    def load_framing(self, cam_namespace, lib_path):
        print 'LOAD FRAMING', cam_namespace, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        dst_objects = cmds.ls(cam_namespace+':*')

        anim = mutils.Animation.fromPath(lib_path)
        anim.load(dst_objects)

    def save_framing(self, backup_first, cam_namespace, lib_path):
        print 'SAVE FRAMING', backup_first, cam_namespace, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        src_objects = cmds.ls(cam_namespace+':*')
        anim = mutils.Animation.fromObjects(src_objects)
        anim.save(lib_path)

