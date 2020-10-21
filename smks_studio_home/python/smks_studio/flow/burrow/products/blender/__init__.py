# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.jobs.blender_job import BlenderJob


class MakeBlenderProductJob(BlenderJob):

    _product = flow.Parent(2)

    def run_job(self, worker):
        self._product.make_product(self, worker)
