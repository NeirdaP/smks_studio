# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow
import os

# Work file
from smks_studio.flow.burrow.work_files.nuke import NukeWork

# Product
from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask


class CompTask(ShotProductTask):
    TYPENAME = 'Compositing'
    ICON = 'compo'
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/compositing"

    # muster = flow.Child(CompMusterGroup)
    # rescale_jobs = flow.Child(RescaleJobsGroup).ui(hidden=True)
    #
    # with flow.group("More Actions"):
    #     muster_submit = flow.Child(SubmitBlenderRenderMirror)

    def available_work_types(self):
        return [NukeWork]

    def get_default_work_type(self, for_basename=''):
        return NukeWork

    def available_product_types(self):
        return [RenderProduct]

    def on_validate(self, product):
        super(Comp, self).on_validate(product)

        if isinstance(product, NukeWork):
            new_product = self.get_product_of_type(RenderProduct, create=True)
            new_product.main_source.set(product)

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.FX]
