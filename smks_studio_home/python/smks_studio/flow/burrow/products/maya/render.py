from kabaret import flow

from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.file.versioning import Versionable


class RibProduct(MayaProduct):
    ICON = "renderman"

    _asset = flow.Parent(6)

    def _injection_provider(self, slot_name, default_type):
        """
        This is a reviewable folder
        """
        if default_type == Versionable:
            return ReviewableFolder
        return super(RibProduct, self)._injection_provider(slot_name, default_type)

    def get_environment_namespace(self):
        return "Lighting"

    def force_generate(self, job_id):
        """Used on the farm to generate .rib files before rendering"""
        job = self.generate(True)
        job._process.wait()

    def build(self, job, worker):
        import os
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset import Asset

        self.file.add_to_versioning()
        maya_utils.open_scene(self.main_source.get().path())

        output_path_base = os.path.join(self.file.get_direct_write_path(), self.name())
        renderable_cameras = [cam for cam in cmds.ls(type="camera") if cmds.getAttr("{}.renderable".format(cam))]
        renderable_camera = renderable_cameras[0]
        start_frame = int(cmds.playbackOptions(q=True, animationStartTime=True))
        end_frame = int(cmds.playbackOptions(q=True, animationEndTime=True))
        step = self._asset.get_turn_step() if isinstance(self._asset, Asset) else 1
        n_frames = len(range(start_frame, end_frame + 1, step))

        worker.set_progress(0, 100, 'Exporting RIB sequence {}-{} to {}'.format(start_frame, end_frame,
                                                                                self.file.get_direct_write_path()))

        for frame in range(start_frame, end_frame + 1, step):
            rib_path = "{}.{}.rib".format(output_path_base, str(frame).zfill(4))

            if os.path.exists(rib_path):
                worker.set_progress(frame, n_frames,
                                    'Skipping frame because already exist {} / {}'.format(frame, end_frame))
                continue

            rman_options_dict = {
                "rmanExportRIBFormat": 1,  # binary format
                "rmanExportMultipleFrames": 1,
                "rmanExportStartFrame": frame,
                "rmanExportEndFrame": frame,
                "rmanExportByFrame": 1,  # step
                "rmanExportRIBArchive": 0,
                "rmanExportRIBOmitDefaultedAttributes": 0,
                "rmanExportRIBCamera": renderable_camera
            }

            rman_options = ";".join(["{}={}".format(k, v) for k, v in rman_options_dict.items()])

            cmds.file(
                "{}.rib".format(output_path_base),
                type="RIB",
                force=True,
                preserveReferences=True,
                exportAll=True,
                options=rman_options
            )

            worker.set_progress(frame, n_frames, 'Exported RIB for frame {} / {}'.format(frame, end_frame))

        # Validate
        self.file.do_validate_last_version()
