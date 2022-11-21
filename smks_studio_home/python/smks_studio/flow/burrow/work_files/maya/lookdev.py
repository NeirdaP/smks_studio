from kabaret import flow

from smks_studio.flow.burrow.work_files.maya import MayaWork


class MayaLookdevWork(MayaWork):

    def get_valid_versions(self):
        return self.file.get_valid_versions()


