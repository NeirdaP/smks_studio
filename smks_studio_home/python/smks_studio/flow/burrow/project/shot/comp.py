# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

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


class CompTaskStatusChoice(SmksTaskStatusChoice):

    def prod_tracker_task_dict(self):

        task_name = self.root().project().admin.production_tracker.compositing_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class CompRenderTaskStatusChoice(SmksTaskStatusChoice):

    def prod_tracker_task_dict(self):

        task_name = self.root().project().admin.production_tracker.compositing_render_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class CompTask(ShotProductTask):
    TYPENAME = 'Compositing'
    ICON = 'compo'
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/compositing"
    status = indexed_relation(flow.Param("", CompTaskStatusChoice).ui(label="Compositing", hidden=True), 1)
    render_status = indexed_relation(flow.Param("", CompRenderTaskStatusChoice).ui(label="Render", hidden=True), 1)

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
        from smks_studio.utils import color

        muster = self.root().project().muster
        MClientAPI, session = muster.install_muster_api()
        job = MClientAPI.MJob()
        MClientAPI.GetJob(session, job, job_id)
        task_statuses = self.root().project().admin.task_statuses
        frame_ranges = job.GetFrameRanges()
        total_frames = 0
        chunk_list = MClientAPI.MChunks()
        MClientAPI.GetChunks(session, job_id, 0, chunk_list)
        chunks_statuses = []
        message = ""
        for chunk in chunk_list:
            status = chunk.getStatus()
            chunks_statuses.append(status)
        completed_int = 4
        warning_int = 8
        error_int = 16
        completed_count = chunks_statuses.count(completed_int)
        warning_count = chunks_statuses.count(warning_int)
        error_count = chunks_statuses.count(error_int)
        if completed_count:
            message += "- {} chunks <font color={}> <b> Successful <b/> <font/> <br/>".format(completed_count,
                                                                                              color.VALID_COLOR)
        if warning_count:
            message += "- {} chunks <font color={}> <b> Completed with warnings </b> <font/> <br/>".format(
                warning_count, color.WARNING_COLOR)
        if error_count:
            message += "- {} chunks <font color={}> <b> Completed with errors <b/> <font/> <br/>".format(error_count,
                                                                                                         color.ERROR_COLOR)

        for frame_range in frame_ranges:
            start_frame = int(frame_range.GetStartFrame())
            end_frame = int(frame_range.GetEndFrame())
            total = end_frame - start_frame + 1
            total_frames += total

        render_folder = self.outputs.get_product_of_type(CompRenderProduct, create=True)
        output_file = render_folder.get_direct_read_path()
        basename = os.path.splitext(output_file)[0]
        folder_output = job.attributeGetString("output_folder")
        rendered_frame_count = len([i for i in os.listdir(folder_output) if i.startswith(basename)])

        if rendered_frame_count == 0:
            status = task_statuses.error.get()
        elif rendered_frame_count % total_frames == 0:
            status = task_statuses.to_check.get()
        else:
            status = task_statuses.error.get()

        send_render_action = self.outputs.get_product_of_type(CompRenderProduct,
                                                              create=True).send_to_prod_tracker

        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        task_name = project.admin.production_tracker.compositing_render_task_name.get()
        shot = self.get_shot()
        sequence = shot.get_sequence()
        film = sequence.get_film()
        prod_tracker_task_id = prod_tracker.get_task_by_episode_sequence_shot_name(task_name,
                                                                                   film.name(),
                                                                                   sequence.name(),
                                                                                   shot.name())

        send_render_action.send_to_prod_tracker(prod_tracker_task_id=prod_tracker_task_id,
                                                status=status,
                                                comment=message)
