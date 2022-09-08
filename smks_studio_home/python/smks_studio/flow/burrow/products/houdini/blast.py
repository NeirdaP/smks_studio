
from kabaret import flow

from smks_studio.flow.burrow.products.houdini import HoudiniProduct
from smks_studio.flow.common.file.blast import BlastPlayAction, PublishBlastAction
from smks_studio.flow.common.file.versioning import Versionable
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.file.video import Video
from smks_studio.flow.burrow.products.images import SendShotToProdTracker


class SendFxBlastToProdTracker(SendShotToProdTracker):

    def get_prod_tracker_task_name(self):

        return self.root().project().admin.production_tracker.fx_task_name.get()


class HoudiniFxBlastProduct(HoudiniProduct):
    """
    Used in the Houdini Blast Manager to crate flipbook from Houdini
    https://www.sidefx.com/docs/houdini/render/flipbook.html
    """
    FAMILY = "Blast"

    ICON = 'sequence'

    _shot = flow.Parent(4)
    _task = flow.Parent(2)

    play = flow.Child(BlastPlayAction)
    _publish_blast = flow.Child(PublishBlastAction)
    send_to_prod_tracker = flow.Child(SendFxBlastToProdTracker)
    generate_action = flow.Child(flow.Object).ui(hidden=True)

    movie = flow.Child(Video)

    with flow.group("settings"):
        auto_send_to_prod_tracker = flow.BoolParam(True)

    def __init__(self, parent, name):
        super(HoudiniFxBlastProduct, self).__init__(parent, name)
        self.folder = self.file

    def _injection_provider(self, slot_name, default_type):
        if default_type is Versionable:
            return ReviewableFolder
        return super(HoudiniFxBlastProduct, self)._injection_provider(slot_name, default_type)

    def get_shot(self):
        return self._shot

    def get_scene(self):
        work = self.main_source.get() or self._task.default_work()
        return work.file

    def update_products(self):
        self.folder.update_products_list()
        try:
            self.get_shot().sequence.update_bab()
        except AttributeError:
            pass

    def update_from_source(self, source, wait_timeout=0):
        return

    def get_task(self):
        return self._task