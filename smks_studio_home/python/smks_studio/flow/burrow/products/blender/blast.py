# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import tempfile
import shutil
import glob
import json
import datetime
import logging

from kabaret import flow

from smks_studio.flow.common.file.reviewable import ReviewableFolder

from smks_studio.flow.common.file.blast import BlastPlayAction, PublishBlastAction
from smks_studio.flow.common.file.versioning import Versionable
from smks_studio.flow.common.file.video import Video

from ..images import SendToProdTracker
from . import MakeBlenderProductJob, BlenderProduct


class SendBlastToProdTracker(SendToProdTracker):

    _blast = flow.Parent()
    burn_in = flow.BoolParam(True)

    def get_product_images_info(self):
        from smks_studio.utils.image import burn_text_blender_rendered, is_image

        source_path, start, duration = super(SendBlastToProdTracker, self).get_product_images_info()
        source_dir, source_pattern = os.path.split(source_path)
        if not self.burn_in.get() or not os.path.isdir(source_dir):
            return source_path, start, duration

        extra = dict()
        version = self._blast.folder.get_valid_version_entry()
        extra["rendered by"] = version[2]
        extra["rendered at"] = datetime.datetime.fromtimestamp(version[1]).strftime('%Y/%m/%d %Hh%M')
                    
        burned_path = tempfile.mkdtemp(suffix="BURNED")
        logger = logging.getLogger("kabaret.smks_studio.images")
        logger.info("Burning metadata\nprogress:0")
        max = len(os.listdir(source_dir))
        burn_text_blender_rendered(source_dir, burned_path, extra=extra)
        logger.info("Burning metadata\nprogress:100")

        return os.path.join(burned_path, source_pattern), start, duration


class BlastFolder(ReviewableFolder):
    pass


class BlastVideo(Video):

    _product = flow.Parent()

    def path_basename(self):
        basename = self._parent.name()
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''
        return basename + ext


class MakeBlastProductJob(MakeBlenderProductJob):
    update_prod_tracker = flow.BoolParam(False)
    prod_tracker_status = flow.Param("Rendering")

    def submit(self):
        from smks_studio.flow.common.jobs.worker import blender_worker

        command_args = [self.get_blender_exe()]
        # command_args.append("-b")
        command_args = command_args + ["--python", blender_worker.__file__.replace(".pyc", ".py"), "--", self.oid()]

        return self._create_process(command_args)


class BlenderBlastProduct(BlenderProduct):
    FAMILY = "Blast"

    ICON = 'sequence'

    _shot = flow.Parent(4)
    _task = flow.Parent(2)

    play = flow.Child(BlastPlayAction)  # type: BlastPlayAction
    _publish_blast = flow.Child(PublishBlastAction)  # type: PublishBlastAction
    send_to_prod_tracker = flow.Child(SendBlastToProdTracker)  # type: SendBlastToProdTracker

    movie = flow.Child(BlastVideo)  # type: BlastVideo



    def __init__(self, parent, name):
        super(BlenderBlastProduct, self).__init__(parent, name)
        self.folder = self.file
        self.send_to_prod_tracker.burn_in.set(False)

    def get_main_exr_layer(self):
        return ""

    def get_make_product_job_type(self, for_source):
        return MakeBlastProductJob

    def _injection_provider(self, slot_name, default_type):
        if default_type is Versionable:
            return ReviewableFolder
        return super(BlenderBlastProduct, self)._injection_provider(slot_name, default_type)

    def get_shot(self):
        return self._shot

    def pre_make_product(self):
        pass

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
        """
        :param source: can be a BaseProduct or work_file.BaseWork, it will be used as
        the main source of this product
        :param wait_timeout: if different to 0, wait for the job for the given time in seconds,
        if wait_timeout is negative, it will wait until the job end
        :return:
        """
        return

    def _blast(self, job, worker, blast_path, start, end, width, height):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        worker.message("Blasting %s -> %s (%sx%s)" % (start, end, width, height))

        bpy.context.scene.render.resolution_x = width
        bpy.context.scene.render.resolution_y = height
        bpy.context.scene.frame_start = start
        bpy.context.scene.frame_end = end

        bpy.context.scene.render.filepath = blast_path

        bpy.context.scene.render.image_settings.file_format = 'PNG'
        bpy.context.scene.render.image_settings.color_mode = 'RGB'
        bpy.context.scene.render.image_settings.compression = 0

        bpy.context.scene.render.use_stamp_frame_range = True
        bpy.context.scene.render.use_stamp_memory = True
        bpy.context.scene.render.use_stamp_hostname = True
        bpy.context.scene.render.use_stamp_lens = True
        bpy.context.scene.render.use_stamp_marker = True

        bpy.context.scene.eevee.taa_render_samples = 2
        bpy.context.scene.eevee.taa_samples = 2
        bpy.context.scene.render.simplify_subdivision_render = 2

        def render_handler(scene):
            try:
                worker.set_progress(1.01 * (scene.frame_current - start + 1) * 0.9, (end - start + 1),
                             "Rendering %s" % scene.frame_current)
            except Exception as e:
                worker.message(str(e))
                scene.frame_current = end
        bpy.app.handlers.render_write.append(render_handler)
        camera = utils.get_camera([bpy.data.cameras[0].name])
        print("CAMERA", camera, bpy.data.cameras[0].name)

        for scene in bpy.data.scenes:
            scene.camera = camera

        for window in bpy.context.window_manager.windows:
            screen = window.screen
            for area in screen.areas:
                if area.type == 'VIEW_3D':
                    utils.select([camera])

                    for space in area.spaces:
                        space.shading.type = 'RENDERED'
                        space.show_gizmo = False
                        space.overlay.show_overlays = False
                        space.shading.use_scene_lights = False
                        space.shading.use_scene_world = False
                        space.shading.use_scene_lights_render = False
                        space.shading.use_scene_world_render = False
                        space.region_3d.view_perspective = 'CAMERA'
                        space.camera = camera

                    override = {'window': window, 'screen': screen,
                                'area': area, 'camera': camera}
                    print(override, camera)
                    bpy.ops.render.opengl(override, animation=True, view_context=True)
                    break

    def load_shot_sounds(self):
        # self._shot.load_shot_sounds_in_blender()
        pass

    def render_ended(self, worker, job, local_path):
        blast_folder = self.folder

        # Create Folder in server + version it
        next_version = blast_folder.compute_new_version(default_prefix='B')

        worker.message('Creating folder version ' + next_version + ':' + blast_folder.dirname.get())
        blast_folder.add_to_versioning()
        blast_folder.create_new_version(next_version, False)
        dst = blast_folder.get_version_path(next_version, in_repo=True)

        # COPY
        worker.set_progress(9, 10, 'Copying Blast to Server')
        to_copy = [os.path.join(local_path, file) for file in glob.glob1(local_path, "*.png")]
        for copy_file in to_copy:
            worker.message('Copying %s -> %s' % (copy_file, dst))
            shutil.copy(copy_file, dst)

        # PUBLISH
        if job.do_publish.get():
            worker.message("Publishing Blast")
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product"
            if blast_folder.can_publish()[0]:
                blast_folder.do_publish(message, also_validate=True)
            else:
                blast_folder.do_validate_last_version()
            blast_folder.touch()

        if job.update_prod_tracker.get():
            self._task.add_comment("Auto Blast %s" % next_version, status=job.prod_tracker_status.get())

    def build(self, job, worker):
        import tempfile
        import functools
        import bpy
        import glob
        import math
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

        source = self.get_scene()

        STEPS = 10

        # Publish the scene with the auto versions
        try:
            blender_scene = source.get_work_file()
        except AttributeError:
            blender_scene = source

        blender_utils.open_scene(blender_scene.path())
        worker.set_progress(0, STEPS, 'Processing Scene.')

        # update sounds
        self.load_shot_sounds()

        camera = ''
        first, last = self._shot.montage.get_scene_range()
        width, height = self._shot.get_resolution()
        sounds = []

        name = os.path.basename(blender_scene.path()).split('.', 1)[0]
        local_path = tempfile.mkdtemp(prefix=name)
        worker.message("Blast into %s" % os.path.join(local_path, "%s.####" % name))
        worker.message("Camera: %s, Sounds: %r" % (camera, sounds))

        bpy.app.handlers.render_complete.append(functools.partial(self.render_ended, worker, job, local_path))
        self._blast(job, worker, os.path.join(local_path, "%s.####" % name), first, last, width, height)
        self.render_ended(worker, job, local_path)

    def on_validate(self, rvs_file):
        import threading
        import time
        prod_settings = self.root().project().admin.production_tracker

        if rvs_file is self.folder and prod_settings.auto_send_blender_blast_to_prod_tracker.get():
            # self._task.status.update_from_prod_tracker()
            if self._task.status.get() == 'RND':  # Todo: Maybe add a param to change this status
                self.send_to_prod_tracker.task_status.set('wts')
            self.send_to_prod_tracker.force_conversion.set(True)
            self.send_to_prod_tracker.run('')
            time.sleep(2)
            threading.Thread(target=self.update_products).start()
            time.sleep(2)
            super(BlenderBlastProduct, self).on_validate(rvs_file)
