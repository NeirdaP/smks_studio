# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.burrow.work_files.nuke import NukeWork
from smks_studio.flow.burrow.products.images.render import SendRenderToProdTracker
from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
from smks_kabaret.flow import indexed_relation
from smks_studio.flow.common.task.status import SmksTaskStatusChoice


class SendCompToProdTracker(SendRenderToProdTracker):
    _task = flow.Parent(3)
    _shot = flow.Parent(5)

    burn_in = flow.Param(False).ui(hidden=True)

    def get_sounds(self):
        return [dict(path=sound) for sound in self._shot.get_sounds()]


class CompRenderProduct(RenderProduct):
    send_to_prod_tracker = flow.Child(SendCompToProdTracker)

    def on_validate(self, file):
        if file is self.file:
            self.movie.type.set('mp4')
        if not file.path().endswith('EXR') and '_Output' in file.path():
            super(CompRenderProduct, self).on_validate(file)


class LightingTaskStatusChoice(SmksTaskStatusChoice):

    def prod_tracker_task_dict(self):

        task_name = self.root().project().admin.production_tracker.compositing_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class LightingRenderTaskStatusChoice(SmksTaskStatusChoice):

    def prod_tracker_task_dict(self):

        task_name = self.root().project().admin.production_tracker.compositing_render_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class CompTask(ShotProductTask):
    TYPENAME = 'Compositing'
    ICON = 'compo'
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/compositing"
    status = indexed_relation(flow.Param("", LightingTaskStatusChoice).ui(label="Compositing", hidden=True), 1)
    render_status = indexed_relation(flow.Param("", LightingRenderTaskStatusChoice).ui(label="Render", hidden=True), 1)

    def available_work_types(self):
        return [NukeWork]

    def get_default_work_type(self, for_basename=''):
        return NukeWork

    def available_product_types(self):
        return [CompRenderProduct]

    def default_product(self):
        for product in self.products.mapped_items():
            if '_Output' in product.name() and 'EXR' not in product.name():
                return product
        return super(CompTask, self).default_product()

    def default_images_product(self):
        for product in self.products.mapped_items():
            if '_Output' in product.name() and 'EXR' not in product.name():
                return product
        return super(CompTask, self).default_images_product()

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.FX]

    def make_folder_key(self, name):
        return name.replace('.', '').replace('-', '_')

    def get_folder(self, basename, create=True):
        """
        For Comp Muster, create a folder for the given pass
        :param basename:
        :param create:
        :return:
        """
        name = self.make_folder_key(basename)
        try:
            render = self.products.get_mapped(name)
        except flow.MappedNameError:
            if create:
                render = self.products.direct_add_product(name, CompRenderProduct)
            else:
                raise KeyError("There is no folder with name %r" % basename)
        return render.folder

    def allow_bab(self):
        return True

    def on_render_start(self, job_id):
        return self.render_status.publish_status(self.root().project().admin.task_statuses.rendering.get().upper())

    def on_render_end(self, job_id):
        muster = self.root().project().muster
        MClientAPI, session = muster.install_muster_api()
        from smks_studio.flow.muster.worker.utils import get_job_path
        job = MClientAPI.MJob()
        err = MClientAPI.GetJob(session, job, job_id)
        error_code = err.getErrorCode()
        task_statuses = self.root().project().admin.task_statuses
        if error_code == 0:
            self.render_status.publish_status(task_statuses.to_check.get().upper())
        else:
            self.render_status.publish_status(task_statuses.to_check.get().upper())
