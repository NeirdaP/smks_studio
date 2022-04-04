# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.burrow.products.maya.blast import MayaBlastProduct, SendBlastToProdTracker


class SendAnimaBlastToProdTracker(SendBlastToProdTracker):
    _shot = flow.Parent(5)

    def _get_prod_tracker_id(self):
        #self._shot.update_from_prod_tracker()
        try:
            anima_deliver = self._shot.get_task("Anima_Delivery")
        except flow.MappedNameError:
            raise RuntimeError("Cannot find Anima Delivery task")
        else:
            return anima_deliver._prod_tracker_id.get()


class AnimaBlastProduct(MayaBlastProduct):
    """
    Send blast to Anima_Delivery
    """
    FAMILY = "AnimaBlast"

    send_to_prod_tracker = flow.Child(SendAnimaBlastToProdTracker)  # type: SendAnimaBlastToProdTracker
