from kabaret import flow

from smks_studio.flow.burrow.work_files.maya import MayaWork


class MayaLightingWork(MayaWork):
    asset = flow.Parent(4).ui(hidden=True)

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import renderman
        super(MayaLightingWork, self).build(job, worker)
        maya_utils.cmds.loadPlugin("RenderMan_for_Maya")

        renderman.set_as_current_renderer()

        displays = {"UTILITIES": ["z", "curvature", "__Pworld", "__Nworld", "__depth", "__st"],
                    "MOTION": ["motionFore", "motionBack", "dPdtime", "P"],
                    "LPE": ["emissive", "directDiffuse", "directSpecular", "indirectDiffuse", "indirectSpecular",
                            "subsurface", "transmissiveGlassLobe", "transmissiveSingleScatterLobe"]
                    }
        for display, display_channels in displays.items():

            renderman.add_display(display, display_channels)

        maya_utils.save_scene()
        if job.do_publish.get():
            self.file.do_publish("", job.do_validate.get())
