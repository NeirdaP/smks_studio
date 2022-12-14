from kabaret import flow
from smks_studio.flow.burrow.work_files.shading import InitializeShadingAction
from smks_studio.flow.burrow.work_files.maya import MayaWork


class InitializeMayaShadingAction(InitializeShadingAction):
    RENDER_SET_TYPE = "maya"


class MayaShadingWork(MayaWork):
    initialize_action = flow.Child(InitializeMayaShadingAction).ui(label="Initialize...")

    def get_environment_namespace(self):
        return "Lighting"


    def get_valid_versions(self):
        return self.file.get_valid_versions()


