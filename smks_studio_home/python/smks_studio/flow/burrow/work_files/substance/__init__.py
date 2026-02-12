# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.file.substance import SubstanceProject as _SubstanceProject
from smks_studio.flow.common.action.substance import SubstanceContext
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


class SubstanceProject(_SubstanceProject):

    _work = flow.Parent()

    def get_context_node(self):
        return self._work.get_context_node()


class SubstanceWorkContext(SubstanceContext):
    _work = flow.Parent()
    _task = flow.Parent(3)

    def install_context(self, env):
        """
        :param SubstanceEnvironment env: pass
        """
        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        project = self.root().project()
        textures_product = self._task.get_product_of_type(TexturesFolderProduct, create=True)
        textures_path = textures_product.file.get_direct_write_path()
        if not os.path.isdir(textures_path):
            textures_product.file.add_to_versioning()
        self.install_plugin(env, os.path.join(os.path.dirname(__file__), "supa_maps_export"), dict(
            export_path=textures_path,
            project=project.name()
        ))


class SubstanceWork(Work):

    _substance_context = flow.Child(SubstanceWorkContext)

    def _injection_provider(self, slot_name, default_type):
        return SubstanceProject

    def get_context_node(self):
        return self._substance_context

    def build(self, job, worker):
        import shutil

        super(SubstanceWork, self).build(job, worker)
        project = self.root().project()
        base_file = project.common_resources.texturing_base_file.get_direct_read_path()
        if not base_file:
            raise FileNotFoundError("No Texturing base file found in common resources")
        else:
            shutil.copyfile(base_file, self.file.working_path())
            if job.do_publish.get():
                self.file.do_publish("Initialize", job.make_prod_ready.get())

