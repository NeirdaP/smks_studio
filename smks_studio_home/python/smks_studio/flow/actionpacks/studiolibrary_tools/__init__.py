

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

    def _list_selection_set_content(self, selection_set_name):
        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()
        return cmds.sets(selection_set_name, q=True)

    def load_anim(self, selection_set, lib_path):
        print 'LOAD ANIM', selection_set, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        dst_objects = self._list_selection_set_content(selection_set)

        anim = mutils.Animation.fromPath(lib_path)
        anim.load(dst_objects)

    def save_anim(self, backup_first, selection_set, lib_path):
        print 'SAVE ANIM', backup_first, selection_set, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        src_objects = self._list_selection_set_content(selection_set)
        anim = mutils.Animation.fromObjects(src_objects)
        anim.save(lib_path, bakeConnected=False)

    def load_framing(self, cam_selection_set, lib_path):
        print 'LOAD FRAMING', cam_selection_set, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        dst_objects = self._list_selection_set_content(cam_selection_set)
        anim = mutils.Animation.fromPath(lib_path)
        anim.load(dst_objects)

    def save_framing(self, backup_first, cam_selection_set, lib_path):
        print 'SAVE FRAMING', backup_first, cam_selection_set, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        src_objects = self._list_selection_set_content(cam_selection_set)
        anim = mutils.Animation.fromObjects(src_objects)
        anim.save(lib_path)

