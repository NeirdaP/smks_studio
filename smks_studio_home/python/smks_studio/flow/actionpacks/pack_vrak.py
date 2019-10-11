


from kabaret import flow



from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.file.vrak import VrakStage


class MasterVrak(VrakStage):
    pass


class CloseFramingVrak(VrakStage):
    pass


class PackVrak(flow.Object, FolderMixin):

    master_vrak = flow.Child(MasterVrak)
    close_framing_vrak = flow.Child(CloseFramingVrak)

