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
from . import MakeMayaProductJob, MayaProduct
from smks_kabaret.flow import SmksRelative
from smks_studio.flow.common.action.video import ConvertVideo
from smks_studio.flow.burrow.products.images import SendShotToProdTracker


class SendAnimBlastToProdTracker(SendShotToProdTracker):

    _task = flow.Parent(3)
    _blast = flow.Parent()
    anim_type = SmksRelative()

    # We need to remove this option permanently because the new supa burnin will be use
    # everywhere and anytime without the Artists consent.
    burn_in = flow.BoolParam(False).ui(hidden=True)

    def get_child_relative_oid(self, relation):
        if relation is SendAnimBlastToProdTracker.anim_type:
            return self._task.get_default_work().publish.task.oid()
        return super(SendAnimBlastToProdTracker, self).get_child_relative_oid(relation)

    def get_prod_tracker_task_id(self):
        prod_tracker = self.root().project().production_tracker_client()
        shot = self._task.get_shot()
        sequence = shot.get_sequence()
        film = sequence.get_film()

        task_id = prod_tracker.get_task_by_episode_sequence_shot_name(self.anim_type.get(),
                                                                      film.name(),
                                                                      sequence.name(),
                                                                      shot.name())

        return task_id

    def get_product_images_info(self):
        from smks_studio.utils.image import burn_text, is_image
        from smks_studio.utils.file import get_frame_id, file_modification_date

        source_path, start, duration = super(SendAnimBlastToProdTracker, self).get_product_images_info()
        source_dir, source_pattern = os.path.split(source_path)
        if not self.burn_in.get() or not os.path.isdir(source_dir):
            return source_path, start, duration

        meta_files = glob.glob1(source_dir, "*.meta")
        meta_file = os.path.join(source_dir, meta_files[0]) if meta_files else ''

        logging.getLogger('kabaret.organ.file').debug("Loading meta: %r" % meta_file)
        camera = 'unknown'
        lens = 'unknown'
        user = 'unknown'

        data = dict()
        if os.path.exists(meta_file):
            with open(meta_file) as fp:
                data = json.load(fp)
            camera = data.get("camera", camera)
            lens = data.get("camera_focal", lens)
            user = data.get("user", user)

        frames_info = data.get('frame_data', dict())

        burned_path = tempfile.mkdtemp(suffix="BURNED")
        logger = logging.getLogger("kabaret.smks_studio.images")
        logger.info("Burning metadata\nprogress:0")
        max = len(os.listdir(source_dir))
        for i, file in enumerate(sorted(os.listdir(source_dir))):
            logger.info("Burning metadata\nprogress:%s" % (100 * i / max))
            dst = os.path.join(burned_path, file)
            src = os.path.join(source_dir, file)
            shutil.copyfile(src, dst)
            if is_image(file):
                try:
                    frame = get_frame_id(file)
                except ValueError:
                    continue
                frame_info = frames_info.get(str(frame)) or frames_info.get(frame, dict())
                date = datetime.datetime.fromtimestamp(file_modification_date(src)).strftime('%Y/%m/%d %Hh%M')

                info = [
                    "Shot:%s" % self._blast._shot.name(), "Start:%s" % start,
                    "Frame:%s" % frame, "End:%s" % (start+duration-1),
                    "Camera:%s" % frame_info.get('camera', camera),
                    "Lens:%s" % frame_info.get('camera_focal', lens), 'User:%s' % user
                ]
                burn_text(dst, '\n'.join(info), dst, align_x='right', size_font=18)
        logger.info("Burning metadata\nprogress:100")

        return os.path.join(burned_path, source_pattern), start, duration

    def get_task(self):
        return self._task


class SendLayoutBlastToProdTracker(SendShotToProdTracker):

    """
    Sends layout blast to prod tracker
    TODO: Split sequence's blast to related shots in prod tracker
    """
    def get_prod_tracker_task_id(self):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        shot_name = self.root().project().admin.production_tracker.sequence_name.get()
        sequence = self._task.get_shot()
        film = sequence.get_film()

        return prod_tracker.get_task_by_episode_sequence_shot_name(self._task.name(),
                                                                   film.name(),
                                                                   sequence.name(),
                                                                   shot_name)

    def send_sequence_to_split_to_prod_tracker(self, task_name, film_name, sequence_name, preset=None):
        """
        Not used anymore, but we might need to split the sequence's blast in the future, so we keep it here.
        Will need some refacto tho.
        """
        import glob
        import json
        import tempfile
        import os
        import logging
        # Get all relative shots name and start/end frame and loop over it

        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        preset = self.conversion_preset.get_preset()
        fps = project.get_settings().image.frame_rate.get()
        source_path = self.get_product_images_info()[0]
        start_sequence = self.get_product_images_info()[1]  # Or get it from shots_start_frame from film settings

        directory = os.path.dirname(source_path)
        meta_files = glob.glob1(directory, "*.meta")
        meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''

        for shot in self._shot.shots.mapped_items():

            shot_name = shot.name()
            start = shot.montage.first.get() + start_sequence - 1  # Ex: 1 + 1001 - 1 = 1001
            last = shot.montage.last.get() + start_sequence - 1
            duration = (last - start) + 1  # Take in count the first frame

            prod_tracker_id = self._get_prod_tracker_shot_task_id_by_name(task_name, film_name, sequence_name,
                                                                          shot_name)
            if not prod_tracker_id:
                logging.getLogger('kabaret.smks_studio.settings').warning(
                    "Any {} has been found for {}_{}_{}".format(task_name, film_name, sequence_name, shot_name))

            movie_path = ''

            data = {}
            logging.getLogger('kabaret.organ.file').debug("Loading meta: %r" % meta_file)
            if os.path.exists(meta_file):
                with open(meta_file) as fp:
                    data = json.load(fp)
                fps = data.get("frame_rate", fps)
            if data:
                duration = min(data.get('frame_count'), duration)

            format = 'mp4'
            if preset:
                parameters = preset.get_parameters()
                if parameters.get('output_video_format'):
                    format = parameters['output_video_format']
                    del parameters['output_video_format']
                if parameters.get('frame_rate'):
                    del parameters['frame_rate']
            else:
                parameters = dict()
                if movie_path.endswith('.mov'):
                    parameters["output_video_format"] = "mov"
                    parameters["output_pixel_format"] = "yuv422p"
                    parameters["output_video_codec"] = "prores"
                    parameters["output_encode_mode"] = "veryslow"
                else:
                    parameters["output_pixel_format"] = "yuv420p"
                    parameters["output_video_codec"] = "libx264"

            ext = source_path.split(".")[-1]
            if ext == "exr":
                parameters["layer"] = ""
                parameters["gamma"] = 2.2

            movie_path = tempfile.NamedTemporaryFile(suffix='.%s' % format, delete=False).name
            sounds = self.get_sounds()
            ConvertVideo.convert_sequence(source_path, start, duration, fps, movie_path, format,
                                          sounds=sounds, **parameters)

            status_name = self.task_status.get()

            prod_tracker.add_preview(prod_tracker_id, movie_path, task_status=status_name)


class BlastVideo(Video):

    _product = flow.Parent()

    def path_basename(self):
        basename = self._parent.name()
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''
        return basename + ext


class MakeBlastProductJob(MakeMayaProductJob):

    update_prod_tracker = flow.BoolParam(True)


class MayaAnimBlastProduct(MayaProduct):
    FAMILY = "Blast"

    ICON = 'sequence'

    _shot = flow.Parent(4)
    _task = flow.Parent(2)

    play = flow.Child(BlastPlayAction)
    _publish_blast = flow.Child(PublishBlastAction)
    send_to_prod_tracker = flow.Child(SendAnimBlastToProdTracker)

    movie = flow.Child(BlastVideo)

    with flow.group("settings"):
        auto_send_to_prod_tracker = flow.BoolParam(True)

    def __init__(self, parent, name):
        super(MayaAnimBlastProduct, self).__init__(parent, name)
        self.folder = self.file

    def get_main_exr_layer(self):
        return ""

    def get_make_product_job_type(self, for_source):
        return MakeBlastProductJob

    def _injection_provider(self, slot_name, default_type):
        if default_type is Versionable:
            return ReviewableFolder
        return super(MayaAnimBlastProduct, self)._injection_provider(slot_name, default_type)

    def get_shot(self):
        return self._shot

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
        return

    def _blast(self, job, worker, camera, sounds, blast_path, scene_path, start, end, width, height):
        from smks_studio.flow.common.dcc_scripts.maya.playblast import playblast_manager
        manager = playblast_manager.PlayBlastManager(None, None, None, None,
                                                     camera, blast_path, scene_path)

        display_types = ('NURBSSurfaces', 'PolyMeshes', 'HUD')
        display_options = [('AmbiantOcclusionDisplayOption', True), ('MotionBlurDisplayOption', False),
                                 ('DepthOfFieldDisplayOption', False), ('AntiAliasingDisplayOption', False)]
        hud_options = {'blockSize': u'small', 'text_color': (0.6, 0.6, 0.6), 'text_background': None,
                             'labelFontSize': u'large'}
        return manager.blast(type=playblast_manager.SEQ, camera=camera, sounds=sounds, start=start, end=end,
                      width=width, height=height, scale=1, bg_color=None, supa_distord_compatible=False,
                      display_types=display_types, display_options=display_options, hud_options=hud_options)

    def load_shot_sounds(self):
        self._shot.load_shot_sounds_in_maya()

    def build(self, job, worker):
        import tempfile
        import time
        import shutil
        import glob
        import math

        import maya.cmds as cmds

        from smks_studio.utils.file import make_smart_path, get_frame_id

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.project.asset.actors import MayaGPUActor, MayaGPUCacheActor, MayaLayoutActor

        source = self.main_source.get() or self.get_scene()
        product_file = self.file.path()

        STEPS = 4

        worker.set_progress(0, STEPS, 'Initializing Scene.')

        # GPU loading before blast
        cmds.optionVar(iv=('gpuCacheBackgroundReading', False))
        cmds.optionVar(iv=('gpuCacheBackgroundReadingAuto', False))

        if source:
            maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        else:
            maya_utils.open_new_scene(product_file, self.get_maya_settings(), worker.message)
        cmds.optionVar(iv=('gpuCacheBackgroundReading', False))
        cmds.optionVar(iv=('gpuCacheBackgroundReadingAuto', False))

        blast_folder = self.folder
        # Publish the scene with the auto versions
        try:
            anim_scene = source.get_work_file()
        except AttributeError:
            anim_scene = source

        worker.set_progress(2, STEPS, 'Processing Scene.')

        # update sounds
        self.load_shot_sounds()

        # set hardware rendering settings
        cmds.setAttr("defaultRenderGlobals.currentRenderer", "mayaHardware2", type="string")
        cmds.setAttr("hardwareRenderingGlobals.lightingMode", 0)
        try:
            cmds.setAttr("hardwareRenderingGlobals.textureMaxResMode", 1)
        except RuntimeError as e:  # compatibility with maya2018
            print(e)
        cmds.setAttr("hardwareRenderingGlobals.textureMaxResolution", 512)
        cmds.setAttr("hardwareRenderingGlobals.enableTextureMaxRes", 1)

        # add lights
        worker.message("Auto Lights")
        cmds.ambientLight(intensity=0.8)
        cmds.directionalLight(intensity=1.0, rotation=[-75, 0, 0])
        # cmds.directionalLight(intensity=0.3, rotation=[45, 0, 45])
        cmds.directionalLight(intensity=0.1, rotation=[0, 0, -45])
        cmds.directionalLight(intensity=0.1, rotation=[0, -45, 0])

        light = cmds.createNode("transform")
        light = cmds.createNode("areaLight", p=light)
        cmds.setAttr("%s.intensity" % light, 0.1)
        light = cmds.createNode("transform")
        light = cmds.createNode("volumeLight", p=light)
        cmds.setAttr("%s.intensity" % light, 0.1)

        # ensure gpu cache loaded
        sleep_time = 10 + 25*math.log(len(self._task.inputs))
        worker.message("Sleeping to ensure asset loading %s" % sleep_time)
        time.sleep(sleep_time)

        camera = ''
        cameras = cmds.ls(self._shot.get_cameras(), cameras=True)
        if cameras:
            camera = cmds.listRelatives(cameras[0], parent=True)[0]
        first, last = self._shot.montage.get_scene_range()
        width, height = maya_utils.get_render_resolution()
        all_sounds = maya_utils.get_all_audios(first, last)
        sounds = [sound for sound in all_sounds if 'Humans_Rabbids' in sound]
        if not sounds:
            sounds = all_sounds

        local_path = os.path.join(tempfile.mkdtemp(), os.path.basename(anim_scene.path()).split('.', 1)[0])
        os.makedirs(local_path)
        worker.message("Blast into %s" % local_path)
        worker.message("\tRange: {} {}".format(first, last))
        worker.message("\tCamera: %s, Sounds: %r" % (camera, sounds))
        self._blast(job, worker, camera, sounds, local_path, source.get_direct_read_path(), first-2, first+5, width*0.5, height*0.5)
        blast = self._blast(job, worker, camera, sounds, local_path, source.get_direct_read_path(), first-5, last, width, height)
        blast.start = first
        blast.end = last

        worker.message("Blast path: {}".format(blast.path))

        # Create Folder in server + version it
        vs_system = self.root().project().versioning_system()
        next_version = blast_folder.compute_new_version(default_prefix='B')

        worker.message('Creating folder version' + next_version + ':' + blast_folder.dirname.get())
        blast_folder.add_to_versioning()
        blast_folder.create_new_version(next_version, False)
        dst = blast_folder.get_version_path(next_version, in_repo=True)
        vs_system.add_version_to_version(anim_scene, next_version, "HEAD")

        # check all files to send to server
        src_path = blast.seq_path()
        src_pattern = blast.seq_pattern()
        meta_file = blast.meta_file

        sounds_files = blast.sounds_files or []
        if sounds_files:
            sounds_files = [file for file in sounds_files if os.path.isfile(file)]

        worker.message('Listing Blast files to copy:')
        worker.message(src_path)
        worker.message(src_pattern)
        if meta_file:
            worker.message(meta_file)
            if sounds_files:
                worker.message(sounds_files)

        # COPY
        to_copy = []
        for file in glob.glob1(src_path, src_pattern):
            try:
                frame_id = get_frame_id(file)
            except ValueError:
                frame_id = 0
            if first <= frame_id <= last:
                to_copy.append(os.path.join(src_path, file))
        to_copy += sounds_files

        for copy_file in to_copy:
            worker.message('Copying %s -> %s' % (copy_file, dst))
            shutil.copy(copy_file, dst)
        if meta_file:
            worker.message('Copying %s -> %s' % (meta_file, dst))
            shutil.copy(meta_file, dst)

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
        try:
            update_prod_tracker = job.update_prod_tracker.get()
        except AttributeError:
            update_prod_tracker = True

        if update_prod_tracker:
            self._task.add_comment("Auto Blast %s" % next_version, status="Supervisor review")

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()

    def on_validate(self, rvs_file):
        import threading
        import time

        if rvs_file is self.folder:
            time.sleep(2)
            threading.Thread(target=self.update_products).start()
            time.sleep(2)
            super(MayaAnimBlastProduct, self).on_validate(rvs_file)


class MayaLayoutBlastProduct(MayaAnimBlastProduct):

    send_to_prod_tracker = flow.Child(SendLayoutBlastToProdTracker)

