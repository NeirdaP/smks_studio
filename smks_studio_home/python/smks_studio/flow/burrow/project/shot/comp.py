# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow

from smks_kabaret.flow import indexed_relation
from smks_studio.flow.burrow.products.images import SendShotToProdTracker
from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.shot.shot_task import ShotDispatcherTask
from smks_studio.flow.burrow.work_files.nuke import NukeWork
from smks_studio.flow.common.task.status import TaskTracker


class SendCompToProdTracker(SendShotToProdTracker):
    _task = flow.Parent(3)
    _shot = flow.Parent(5)

    def get_sounds(self, source_path="", start=1, duration=100):
        return [dict(path=sound) for sound in self._shot.get_sounds()]


class CompRenderProduct(RenderProduct):
    send_to_prod_tracker = flow.Child(SendCompToProdTracker)

    def on_validate(self, file):
        if file is self.file:
            self.movie.type.set('mp4')
        if not file.path().endswith('EXR') and '_Output' in file.path():
            super(CompRenderProduct, self).on_validate(file)

    def get_color_space(self):
        return self.get_task().get_color_space_of_render_product(self)


class CompTaskTracker(TaskTracker):

    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        comp = prod_tracker.compositing_task_name.get()
        comp_render = prod_tracker.compositing_render_task_name.get()

        return [comp, comp_render]


class CompTask(ShotDispatcherTask):
    TYPENAME = 'Compositing'
    TASK_SHORT_TYPE = "CMP"
    ICON = 'compo'
    HELP_LINK = "https://supadocs.supamonks.com/books/burrow/page/task-compositing"
    task_tracker = indexed_relation(flow.Child(CompTaskTracker), 1)

    write_nodes = flow.Param(dict()).ui(editable=False).ui(hidden=True)

    def update_flow_data_from_dcc(self):
        from smks_studio.flow.common.dcc_scripts.nuke import utils

        nodes_info = dict()

        for write in utils.all_nodes("Write"):
            nodes_info[write.name()] = dict(
                name=write.name(),
                extension=write["file_type"].getValue(),
                colorspace=write["colorspace"].getValue(),
            )

        print(nodes_info)

        self.write_nodes.set(nodes_info)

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
        from smks_kabaret.flow.user import UserDepartments
        return [UserDepartments.FX]

    def make_folder_name(self, scene_basename, render_name):
        basename = scene_basename.split('.', 1)[0].split('=', 1)[-1] + '-Render_' + render_name
        return basename

    def render_name_from_folder_name(self, folder_name):
        return folder_name.split("-Render_", 1)[-1]

    def get_color_space_of_render_product(self, product):
        """
        determine colorspace from registered info
        """
        basename = product.basename.get()
        render_name = self.render_name_from_folder_name(basename)
        write_nodes = self.write_nodes.get()
        info = write_nodes.get(render_name)
        if not info:
            return ""
        return info["color_space"]

    def allow_bab(self):
        return True

    def on_render_start(self, job_id):
        """
        Function called when dispatcher starts rendering
        :param int job_id: dispatcher's job id
        """
        tracker_task = self.task_tracker.get_tracked_tasks()[-1]
        tracker_task.publish_status(
            self.root().project().admin.task_statuses.rendering.get().upper()
        )

    def get_output_basename(self, job):
        basename = job.attributeGetString("NUKE_OUTPUT_BASENAME")
        return basename

    def get_prod_tracker_render_task_name(self):
        return self.root().project().admin.production_tracker.compositing_render_task_name.get()
