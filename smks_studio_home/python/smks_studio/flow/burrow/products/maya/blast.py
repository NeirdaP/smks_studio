# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import time
from datetime import datetime

from kabaret import flow

import smks_studio.flow.common.dcc_scripts.maya.playblast.playblast_manager
from smks_kabaret.flow import SmksRelative
from smks_studio.flow.burrow.products.images import SendShotToProdTracker
from smks_studio.flow.common.action.video import ConvertVideo
from smks_studio.flow.common.file.blast import BlastPlayAction, PublishBlastAction
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.file.versioning import Versionable
from smks_studio.flow.common.file import versioning

from smks_studio.flow.common.file.video import Video
from smks_studio.utils.file import file_modification_date
from . import MakeMayaProductJob, MayaProduct


class SendAnimBlastToProdTracker(SendShotToProdTracker):
    _task = flow.Parent(3)
    _blast = flow.Parent()
    anim_type = SmksRelative()

    def get_child_relative_oid(self, relation):
        if relation is SendAnimBlastToProdTracker.anim_type:
            try:
                return self._task.get_default_work().publish.task.oid()
            except AttributeError:
                return None  # publish action has no task parameter
        return super(SendAnimBlastToProdTracker, self).get_child_relative_oid(relation)

    def get_prod_tracker_task_id(self):
        task_tracker = self._task.task_tracker
        task_status = task_tracker.get_tracked_task(self.anim_type.get())
        task_id = task_status.get_prod_tracker_id()

        return task_id

    def get_task(self):
        return self._task


class SendLayoutBlastToProdTracker(SendShotToProdTracker):
    """
    Sends layout blast to prod tracker
    """

    def send_to_prod_tracker(
            self, prod_tracker_task_id, preset=None,
            status=None, comment="", render_version=versioning.PROD_READY
    ):

        super(SendLayoutBlastToProdTracker, self).send_to_prod_tracker(prod_tracker_task_id,
                                                                       preset,
                                                                       status,
                                                                       comment)
        sequence = self._task.get_shot()
        film = sequence.get_film()
        shots_names = sequence.shots.mapped_names()
        shots_by_status = dict()
        shots_by_status[status] = shots_names
        self.send_sequence_to_split_to_prod_tracker(self._task.name(),
                                                    film.name(),
                                                    sequence.name(),
                                                    shots_by_status,
                                                    preset)

    def send_to_prod_tracker_by_status(self,
                                       prod_tracker_task_id,
                                       status,
                                       shots_by_status,
                                       preset=None,
                                       comment=""):
        """
        Sends layout to prod tracker, then splits it and sends it to prod tracker
        from a dict of statuses containing shots
        :param dict or str prod_tracker_task_id: prod tracker task id from kitsu
        :param str status: status of the layout
        :param dict shots_by_status: {status: [shots])}
        :param preset: conversion preset
        :param comment: Comment to add to the layout
        """

        sequence = self._task.get_shot()
        film = sequence.get_film()
        prod_tracker_task_id = self.get_prod_tracker_task_id()
        super(SendLayoutBlastToProdTracker, self).send_to_prod_tracker(prod_tracker_task_id,
                                                                       preset,
                                                                       status,
                                                                       comment)

        self.send_sequence_to_split_to_prod_tracker(self._task.name(),
                                                    film.name(),
                                                    sequence.name(),
                                                    shots_by_status=shots_by_status,
                                                    preset=preset)

    def send_sequence_to_split_to_prod_tracker(self,
                                               task_name,
                                               film_name,
                                               sequence_name,
                                               shots_by_status,
                                               preset=None):

        """
        Splits to prod tracker with a dict of statuses containing shots
        :param str task_name: name of the task
        :param str film_name: name of the film
        :param str sequence_name: name of the sequence
        :param dict shots_by_status: {status: [shots])}
        :param preset: conversion preset
        """

        import glob
        import json
        import tempfile
        import os
        import logging
        import gazu
        from time import strftime, gmtime
        # Get all relative shots name and start/end frame and loop over it

        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        if not preset:
            preset = self.conversion_preset.get_preset()
        fps = project.get_settings().image.frame_rate.get()

        # Or get it from shots_start_frame from film settings
        source_path, start_sequence, duration_sequence = self.get_product_images_info()

        directory = os.path.dirname(source_path)
        meta_files = glob.glob1(directory, "*.meta")
        meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''
        logger = logging.getLogger("kabaret.smks_studio")
        layout_task_name = project.admin.production_tracker.layout_task_name.get()
        shots_map = self._shot.shots
        for status, shots in shots_by_status.items():
            for shot in shots:
                if not shots_map.has_mapped_name(shot):
                    continue
                shot = shots_map.get_mapped(shot)

                shot_name = shot.name()
                start = int(shot.montage.first.get()) + start_sequence - 1  # Ex: 1 + 1001 - 1 = 1001
                last = int(shot.montage.last.get()) + start_sequence - 1
                duration = (last - start) + 1  # Take in count the first frame

                shot_id = shot.get_prod_tracker_id()
                task_type = gazu.task.get_task_type_by_name(layout_task_name)
                try:
                    prod_tracker_id = gazu.task.get_task_by_name(shot_id, task_type)["id"]
                except Exception as e:
                    logger.warning("'{}' was not found for '{} - {} - {}'".format(task_name,
                                                                                  film_name,
                                                                                  sequence_name,
                                                                                  shot_name))
                    continue
                movie_path = ""

                data = {}
                logger.debug("Loading meta: %r" % meta_file)
                if os.path.exists(meta_file):
                    with open(meta_file) as fp:
                        data = json.load(fp)
                    fps = data.get("frame_rate", fps)
                if data:
                    duration = min(data.get('frame_count'), duration)

                format = 'mp4'
                if preset:
                    parameters = preset.get_parameters()
                    if parameters.get("output_video_format"):
                        format = parameters["output_video_format"]
                        del parameters["output_video_format"]
                    if parameters.get("frame_rate"):
                        del parameters["frame_rate"]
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

                folder = os.path.dirname(source_path)

                ext = source_path.split(".")[-1]
                if ext == "exr":
                    parameters["layer"] = ""
                    parameters["gamma"] = 2.2

                movie_path = tempfile.NamedTemporaryFile(suffix='.%s' % format, delete=False).name
                sounds = self.get_sounds(source_path, start, duration)

                try:
                    version = self._product.get_prod_ready_versions()[1]
                except IndexError:
                    version = self._product.get_prod_ready_versions()[0]

                version_entry = self._product.get_version_entry(version)
                try:
                    user = self.root().session().cmds.Flow.find_user(login=version_entry[2])
                    if not user:
                        raise RuntimeError("Cannot find user for {}".format(version_entry[2]))
                except Exception as e:
                    print(e)
                    user_name = version_entry[2]
                else:
                    print(user)
                    user_name = user["full_name"]

                try:
                    version = version_entry[3].lower().split("render of ", 1)[1]
                except IndexError:
                    pass
                else:
                    version = version.replace('\n', ' ').rsplit(' ', 1)[0].rsplit('.', 1)[-1]

                date = time.strftime("%a, %d %b %Y %H:%M:%S", time.localtime(file_modification_date(folder)))
                supa_burnin, extra_width, extra_height = self.generate_supa_burnin_command(
                    date=date,
                    version=version,
                    user=user_name,
                    fps=fps,
                    start_frame=start,
                    end_frame=start+duration-1
                )
                ConvertVideo.convert_sequence(
                    source_path, start, duration, fps, movie_path, format,
                    sounds=sounds, supa_burnin=supa_burnin, **parameters
                )

                if status:
                    task_status = status
                else:
                    # Get the current smks task status if no status is given
                    task_status = self.task_status.get_status()

                prod_tracker.add_preview(prod_tracker_id, movie_path, task_status=task_status)

    def get_prod_tracker_task_id(self):
        prod_tracker = self.root().project().admin.production_tracker
        task_tracker = self._task.task_tracker
        task_status = task_tracker.get_tracked_task(prod_tracker.layout_task_name.get())
        return task_status.get_prod_tracker_id()


class BlastVideo(Video):
    _product = flow.Parent()

    def path_basename(self):
        basename = self._parent.name()
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''
        return basename + ext


class MakeBlastProductJob(MakeMayaProductJob):
    update_prod_tracker = flow.BoolParam(True).ui(editable=False)


class MayaAnimBlastProduct(MayaProduct):
    TYPENAME = "Blast"

    ICON = 'sequence'

    _shot = flow.Parent(4)
    _task = flow.Parent(2)

    play = flow.Child(BlastPlayAction).ui(hidden=True)
    _publish_blast = flow.Child(PublishBlastAction)
    send_to_prod_tracker = flow.Child(SendAnimBlastToProdTracker).ui(hidden=True)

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

    def get_color_space(self):
        return "sRGB"

    def _injection_provider(self, slot_name, default_type):
        if default_type is Versionable:
            return ReviewableFolder
        return super(MayaAnimBlastProduct, self)._injection_provider(slot_name, default_type)

    def get_shot(self):
        return self._shot

    def get_task(self):
        return self._task

    def get_scene(self):
        work = self.main_source.get() or self._task.default_work()
        return work.file

    def update_products(self):
        self.folder.update_products_list()

    def update_from_source(self, source, wait_timeout=0):
        return

    def _blast(self, job, worker, camera, sounds, blast_path, scene_path, start, end, width, height):
        from smks_studio.flow.common.dcc_scripts.playblast import playblast_manager
        manager = smks_studio.flow.common.dcc_scripts.maya.playblast.playblast_manager.MayaBlastManager(None, None,
                                                                                                        None, None,
                                                                                                        camera,
                                                                                                        blast_path,
                                                                                                        scene_path)

        display_types = ('NURBSSurfaces', 'PolyMeshes', 'HUD')
        display_options = [('AmbiantOcclusionDisplayOption', True), ('MotionBlurDisplayOption', False),
                           ('DepthOfFieldDisplayOption', False), ('AntiAliasingDisplayOption', False)]
        hud_options = {'blockSize': u'small', 'text_color': (0.6, 0.6, 0.6), 'text_background': None,
                             'labelFontSize': u'large'}
        return manager.blast(blast_type=playblast_manager.SEQ, camera=camera, sounds=sounds, start=start, end=end,
                             width=width, height=height, scale=1, bg_color=None,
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

        from smks_studio.utils.file import get_frame_id

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        source = self.main_source.get() or self.get_scene()
        destination_path = self.file.path()

        STEPS = 4

        worker.set_progress(0, STEPS, 'Initializing Scene.')

        # GPU loading before blast
        cmds.optionVar(iv=('gpuCacheBackgroundReading', False))
        cmds.optionVar(iv=('gpuCacheBackgroundReadingAuto', False))

        source_path = source.get_direct_read_path()

        if source:
            maya_utils.open_scene(source_path, self.get_maya_settings(), worker.message)
        else:
            maya_utils.open_new_scene(destination_path, self.get_maya_settings(), worker.message)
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
        sleep_time = 10 + 25 * math.log(len(self._task.inputs))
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
        self._blast(job, worker, camera, sounds, local_path, source.get_direct_read_path(), first - 2, first + 5,
                    width * 0.5, height * 0.5)
        blast = self._blast(job, worker, camera, sounds, local_path, source.get_direct_read_path(), first - 5, last,
                            width, height)
        blast.start = first
        blast.end = last

        worker.message("Blast path: {}".format(blast.path))

        # Create Folder in server + version it
        vs_system = self.root().project().versioning_system()  # type: smks_studio.flow.common.file.versioning.VersioningSystem

        next_version = blast_folder.compute_new_version(default_prefix="B")

        worker.message('Creating folder version' + next_version + ':' + blast_folder.dirname.get())
        blast_folder.add_to_versioning()
        blast_folder.create_new_version(next_version, False)
        dst = blast_folder.get_version_path(next_version, in_repo=True)
        vs_system.add_version_to_version(anim_scene, next_version, vs_system.get_hero_version())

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
                blast_folder.do_publish(message, make_prod_ready=True)
            else:
                blast_folder.make_last_version_prod_ready()
            blast_folder.touch()
        try:
            update_prod_tracker = job.update_prod_tracker.get()
        except AttributeError:
            update_prod_tracker = True

        if update_prod_tracker:
            self._task.add_comment("Auto Blast %s" % next_version, status="Supervisor review")

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()

    def on_prod_ready(self, rvs_file, *args, **kwargs):
        import threading
        import time

        if rvs_file is self.folder:
            time.sleep(2)
            threading.Thread(target=self.update_products).start()
            time.sleep(2)
            super(MayaAnimBlastProduct, self).on_prod_ready(rvs_file)


class MayaLayoutBlastProduct(MayaAnimBlastProduct):
    send_to_prod_tracker = flow.Child(SendLayoutBlastToProdTracker)
