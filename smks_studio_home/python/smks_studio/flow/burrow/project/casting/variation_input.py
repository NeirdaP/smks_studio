from kabaret import flow
from smks_studio.flow.burrow.project.casting import Casting
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetInput


class VariationInput(AssetInput):

    """
    Variation Inputs handles the behavior of casting items that have a variation
    They point on the Work of the asset, depending on the task the VariationInput is in
    Based on it's casting, it will remove all references in the scene
    that are not present compared to the original asset's casting.
    TODO: Make a product in all tasks of asset, to copy the work and import all references,
          then here point on this product and make it a ref (instead of importing Work)
    """
    casting = flow.Child(Casting)

    def path(self):
        task_type = type(self._task)
        asset = self.asset.get()
        if not asset:
            return ""
        task = asset.get_task_of_type(task_type)
        if not task:
            return ""

        work = task.get_default_work()
        if not work:
            return ""

        return work.file.get_direct_read_path()
