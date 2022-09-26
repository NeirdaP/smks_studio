from kabaret import flow

from smks_studio.flow.burrow.work_files.loookdev import InitializeLookdevAction
from smks_studio.flow.burrow.work_files.maya import MayaWork


class InitializeMayaLookdevAction(InitializeLookdevAction):
    RENDER_SET_TYPE = "maya"


class MayaLookdevWork(MayaWork):
    initialize_action = flow.Child(InitializeMayaLookdevAction).ui(label="Initialize...")
