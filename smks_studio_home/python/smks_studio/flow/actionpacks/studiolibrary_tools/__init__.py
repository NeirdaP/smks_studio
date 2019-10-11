

from kabaret import flow

'''

NOTES:

create a script that executes at scene opening:
    string $mel = "confirmDialog -m \"You've loaded the scene!\";evalDeferred(\"OutlinerWindow\")";
    string $SN = `scriptNode -scriptType 2 -bs $mel`;
->use this to generate blast/render scenes that automatically apply anim and framing on scene open ?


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

        # this does not recursively list content :/
        #return cmds.sets(selection_set_name, q=True)

        old_sel = cmds.ls(sl=True)
        cmds.select(selection_set_name)
        content = cmds.ls(sl=True)
        cmds.select(old_sel)
        return content

    def load_anim(self, selection_set, lib_path):
        print 'LOAD ANIM (replace all)', selection_set, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        dst_objects = self._list_selection_set_content(selection_set)

        anim = mutils.Animation.fromPath(lib_path)
        import mutils.animation
        option = mutils.animation.PasteOption.ReplaceCompletely
        anim.load(dst_objects, option=option)

    def save_anim(self, backup_first, selection_set, lib_path):
        print 'SAVE ANIM', backup_first, selection_set, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        src_objects = self._list_selection_set_content(selection_set)
        anim = mutils.Animation.fromObjects(src_objects)
        anim.save(lib_path, bakeConnected=False)

    def load_framing(self, cam_selection_set, lib_path):
        print 'LOAD FRAMING POSE ->', cam_selection_set, lib_path
        self.load_pose(cam_selection_set, lib_path)

    def save_framing(self, backup_first, cam_selection_set, lib_path):
        print 'SAVE FRAMING POSE ->', backup_first, cam_selection_set, lib_path
        self.save_pose(backup_first, cam_selection_set, lib_path)

    def load_pose(self, cam_selection_set, lib_path):
        print 'LOAD POSE', cam_selection_set, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        dst_objects = self._list_selection_set_content(cam_selection_set)
        pose = mutils.Pose.fromPath(lib_path)
        pose.load(dst_objects)

    def save_pose(self, backup_first, cam_selection_set, lib_path):
        print 'SAVE POSE', backup_first, cam_selection_set, lib_path

        cmds, mutils = self._get_maya_cmds_and_studiolibrary_mutil()

        src_objects = self._list_selection_set_content(cam_selection_set)
        pose = mutils.Pose.fromObjects(src_objects)
        pose.save(lib_path)
