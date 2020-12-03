# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction

from smks_studio.flow.supa_nexus.dpa.file.input import VersionableInput, Inputs
from smks_studio.flow.supa_nexus.dpa.file.product import Product

from smks_studio.flow.common.file.maya import MayaBinaryScene
from smks_studio.flow.common.file.file import File

from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked

from smks_studio.flow.burrow.work_files.maya import BuildMayaWorkJob

from .asset_task import AssetProductTask
from ...work_files.maya.setup import MayaSetupWork


class MayaModAlembic(MayaAlembicBaked):
    FAMILY = 'MeshExport'


class SetupProduct(MayaProduct):
    pass


class ForSetupInput(VersionableInput):

    source = flow.Connection(Product)

    def _injection_provider(cls, slot_name, default_type):
        return MayaBinaryScene

    def get_build_input_job_type(self):
        return BuildMayaWorkJob

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()

    def update_from_source(self, source):
        self.initialize(do_publish=True, do_validate=True)

    def _ingest_source(self, worker, source, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        input_path = source.get_direct_read_path()
        ext = os.path.splitext(input_path)[1]

        if ext in ('.mb', '.ma', '.fbx', '.abc'):
            maya_utils.import_file(input_path, preserve_references=False)
        maya_utils.conform_objects_names(messager=worker.message)

    def configure_scene(self, job, worker):
        pass

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        super(ForSetupInput, self).build(job, worker)

        is_update = job.update.get()
        source = self.source.get()
        if not source:
            raise RuntimeError("No source found for building this input !")

        self._ingest_source(worker, source, is_update)
        self.configure_scene(job, worker)

        maya_utils.save_scene(self.file.working_path(), worker.message)
        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())


class AddForSetupInput(SmksAction):

    _inputs = flow.Parent()
    _tasks = flow.Parent(3)

    source = flow.Connection(Product)

    DEFAULT_MESSAGE = "Add ForSetup Input:"
    OK = "Add"

    def allow_context(self, context):
        from .lookdev import LookdevTask
        from smks_studio.flow.burrow.products.blender.modelling import BlenderModellingFBX
        lookdev = self._tasks.get_task_of_type(LookdevTask)
        if lookdev:
            fbx = lookdev.get_product_of_type(BlenderModellingFBX)
            if fbx:
                self.source.set(fbx)
        return super(AddForSetupInput, self).allow_context(context)

    def run(self, button):
        if button is self.CANCEL:
            return
        if not self.source.get():
            self.set_error_message("Please set a valid source !")
            return
        input = self._inputs.add("ForSetup", ForSetupInput)
        input.source.set(self.source.get())
        input.initialize(do_publish=True, do_validate=True)
        self._inputs.touch()


class SetupInputs(Inputs):
    add_for_setup_input = flow.Child(AddForSetupInput)


class JsonFile(File):

    def path_extension(self):
        return "json"


class AttributesJsonProduct(MayaProduct):

    FAMILY = 'Attributes'

    def _injection_provider(self, slot_name, default_type):
        return JsonFile

    @classmethod
    def type_name(cls):
        return "Attributes Json"

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya.export_attributes_from_maya import execute_in_maya
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        source = self.main_source.get()
        product_file = self.file.path()

        maya_utils.open_scene(source.get_direct_read_path())

        meshes = maya_utils.list_set_content(get_bksn_name(self._asset.name()))
        execute_in_maya(meshes, product_file)

        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.do_validate.get())


class SetupTask(AssetProductTask):
    TYPENAME = 'Setup'
    ICON = 'setup'

    _asset = flow.Parent()
    inputs = copy_child(AssetProductTask.inputs, SetupInputs)

    def available_work_types(self):
        return [MayaSetupWork]

    def get_default_work_type(self, for_basename=''):
        return MayaSetupWork

    def available_product_types(self):
        return [SetupProduct, MayaModAlembic, AttributesJsonProduct]

    def get_default_product_type(self):
        return SetupProduct
