from kabaret import flow
from smks_studio.flow.burrow.work_files.lookdev import InitializeLookdevAction
from smks_studio.flow.burrow.work_files.maya import MayaWork


class InitializeMayaLookdevAction(InitializeLookdevAction):
    RENDER_SET_TYPE = "maya"


class MayaLookdevWork(MayaWork):
    initialize_action = flow.Child(InitializeMayaLookdevAction).ui(label="Initialize...")

    def get_environment_namespace(self):
        return "Lighting"


    def get_valid_versions(self):
        return self.file.get_valid_versions()


