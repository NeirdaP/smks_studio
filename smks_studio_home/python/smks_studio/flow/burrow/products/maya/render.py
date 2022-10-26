from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.file.versioning import Versionable


class RibProduct(MayaProduct):
    def _injection_provider(self, slot_name, default_type):
        """
        This is a reviewable folder
        """
        if default_type == Versionable:
            return ReviewableFolder
        return super(RibProduct, self)._injection_provider(slot_name, default_type)

    def get_environment_namespace(self):
        return "Lighting"

    def build(self, job, worker):
        import os
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        maya_utils.open_scene(self.main_source.get().path())

        output_path = os.path.join(self.file.get_direct_write_path(), self.name()) + ".rib"
        renderable_camera = [cam for cam in cmds.ls(type="camera") if cmds.getAttr("{}.renderable".format(cam))][0]
        start_frame = int(cmds.playbackOptions(q=True, animationStartTime=True))
        end_frame = int(cmds.playbackOptions(q=True, animationEndTime=True))

        print("RIB output: {}\ncamera: {}\nstart frame: {}\nend frame: {}".format(output_path, renderable_camera,
                                                                                  start_frame, end_frame))

        rman_options_dict = {
            "rmanExportRIBFormat": 1,  # binary format
            "rmanExportMultipleFrames": 1,
            "rmanExportStartFrame": start_frame,
            "rmanExportEndFrame": end_frame,
            "rmanExportByFrame": 1,  # step
            "rmanExportRIBArchive": 0,
            "rmanExportRIBOmitDefaultedAttributes": 0,
            "rmanExportRIBCamera": renderable_camera
        }

        rman_options = ";".join(["{}={}".format(k, v) for k, v in rman_options_dict.items()])

        cmds.file(
            output_path,
            type="RIB",
            force=True,
            preserveReferences=True,
            exportAll=True,
            options=rman_options
        )

        # Validate
        self.file.do_validate_last_version()
