# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import logging
import os

import kabaret.flow as flow

import smks_studio.flow.common.dcc_scripts.maya.playblast.playblast_manager
import smks_studio.flow.common.dispatcher.jobs
from smks_kabaret.flow import SmksObject
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.action.images import RVPlayerVersions
from smks_studio.flow.common.browsing.browser import FolderBrowser
from smks_studio.flow.common.dispatcher import submit as dispatcher_submit
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, Jobs, RunJobAction
from smks_studio.utils.python import get_call_script


def render_blast(
        worker, log_filename, maya_settings, anim_scene, camera_name, sound_name, first, last,
        width, height, scale, bg_color, display_types, display_options, blast_name, output_folder
):
    import os
    import tempfile
    import glob
    import shutil
    import logging

    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_assets_module
    from smks_studio.flow.common.dcc_scripts.playblast import playblast_manager

    NB_STEPS = 10

    worker.set_log_filename(log_filename)
    logger = logging.getLogger("kabaret.smks_studio.blast")

    _tmp_directory = tempfile.mkdtemp(suffix=os.path.basename(anim_scene.split('.')[0]), prefix='blast_')
    blast_path = os.path.join(_tmp_directory, blast_name)
    os.makedirs(blast_path)

    worker.set_progress(1, NB_STEPS, 'Opening')
    maya_assets_module.open_scene(anim_scene, maya_settings, worker.message)
    try:
        worker.set_progress(2, NB_STEPS, 'Render Blast')
        manager = smks_studio.flow.common.dcc_scripts.maya.playblast.playblast_manager.MayaBlastManager(None, None,
                                                                                                        None, None,
                                                                                                        None, None,
                                                                                                        camera_name,
                                                                                                        blast_path,
                                                                                                        anim_scene)
        blast = manager.blast(type=playblast_manager.SEQ, camera=camera_name, sound=sound_name, start=first, end=last,
                              width=width, height=height,
                              scale=scale, bg_color=bg_color,
                              display_types=display_types, display_options=display_options, hud_options=[])
        blast_path = blast.seq_path()
        file_pattern = blast.seq_pattern()
        meta_file = blast.meta_file if os.path.isfile(blast.meta_file or '') else None
        sound_file = blast.sound_file if os.path.isfile(blast.sound_file or '') else None
    except Exception:
        maya_assets_module.close_current_scene(worker.message)
        shutil.rmtree(_tmp_directory)
        raise
    worker.set_progress(6, NB_STEPS, 'Closing')
    maya_assets_module.close_current_scene(worker.message)

    worker.set_progress(7, NB_STEPS, 'Transfer')
    to_copy = glob.glob1(blast_path, file_pattern)
    for name in to_copy:
        logger.info('Copying %s -> %s' % ('%s/%s' % (blast_path, name), output_folder))
        shutil.copyfile('%s/%s' % (blast_path, name), '%s/%s' % (output_folder, name))
    if meta_file:
        logger.info(
            'Copying %s -> %s' % (blast.meta_file, os.path.join(output_folder, os.path.basename(blast.meta_file))))
        shutil.copyfile(blast.meta_file, os.path.join(output_folder, os.path.basename(blast.meta_file)))
        if sound_file:
            logger.info('Copying %s -> %s' % (
                blast.sound_file, os.path.join(output_folder, os.path.basename(blast.sound_file))))
            shutil.copyfile(blast.sound_file, os.path.join(output_folder, os.path.basename(blast.sound_file)))
    worker.set_progress(9, NB_STEPS, 'Cleaning')
    shutil.rmtree(_tmp_directory)
    worker.set_progress(NB_STEPS, NB_STEPS, 'Ended.')


class ColorChoice(flow.values.ChoiceValue):
    STRICT_CHOICES = False

    CHOICES = {
        'Red': (1.0, 0.0, 0.0),
        'Green': (0.0, 1.0, 0.0),
        'Blue': (0.0, 0.0, 1.0),
        'Black': (0.0, 0.0, 0.0),
        'Dark Grey': (0.4, 0.4, 0.4),
        'Light Grey': (0.6, 0.6, 0.6),
        'White': (1.0, 1.0, 1.0),
    }

    @classmethod
    def get_default(cls):
        return 'Black'

    def reset(self):
        self.set(self.get_default())

    def choices(self):
        return self.CHOICES.keys()

    def get_selected_color(self):
        try:
            iter(self.get())  # is it a tuple or a list ?
        except TypeError:
            if self.get() in self.CHOICES:
                return self.CHOICES[self.get()]
        return self.get()


class JobSettingsGroup(dispatcher_submit.JobSettingsGroup):
    pool = flow.Param(['conversion'], dispatcher_submit.PoolValue)
    paused = flow.Param(False, dispatcher_submit.PausedValue).ui(editor='bool')

    def reset(self):
        super(JobSettingsGroup, self).reset()
        self.paused.reset()


class BlastRenderJob(MayaLocalJob):
    _parent = flow.Parent(3)
    _anim_group = flow.Parent(3)
    _shot = flow.Parent(4)

    NEW_VERSION = ''

    cam_names = flow.Param('').ui(editable=False)
    sound_name = flow.Param('').ui(editable=False)
    first_frame = flow.Param(0).ui(editable=False)
    end_frame = flow.Param(10).ui(editable=False)
    width = flow.Param(1280).ui(editable=False)
    height = flow.Param(720).ui(editable=False)
    scale = flow.Param(1.0).ui(editable=False)
    bg_color = flow.Param(ColorChoice.get_default(), ColorChoice).ui(editable=False)
    display_types = flow.Param('').ui(editable=False)
    display_options = flow.Param('').ui(editable=False)
    publish_message = flow.Param('').ui(editable=False)
    make_prod_ready = flow.Param(False).ui(editor='bool', editable=False)
    version = flow.Param(NEW_VERSION).ui(editable=False)

    def get_shot(self):
        return self._shot

    def set_settings(self, settings_dict):
        self.version.set(settings_dict.get('version', self.version.get()))
        self.first_frame.set(settings_dict.get('first', self.first_frame.get()))
        self.end_frame.set(settings_dict.get('last', self.end_frame.get()))
        self.width.set(settings_dict.get('width', self.width.get()))
        self.height.set(settings_dict.get('height', self.height.get()))
        self.scale.set(settings_dict.get('scale', self.scale.get()))
        self.bg_color.set(settings_dict.get('bg_color', self.bg_color.get()))
        self.cam_names.set(settings_dict.get('cam_names', self.cam_names.get()))
        self.sound_name.set(settings_dict.get('sound_name', self.sound_name.get()))
        self.display_types.set('|'.join(settings_dict.get('display_types', [])) or self.display_types.get())
        self.display_options.set('|'.join(settings_dict.get('display_options', [])) or self.display_options.get())

    def _build_script(self):
        anim_scene = self.get_anim_scene()
        output_folder = self.get_output_folder()
        blast_name = self.get_blast_name()

        maya_settings = self.get_maya_settings()

        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            render_blast,
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            anim_scene=anim_scene.get_prod_ready_file_name(),
            camera_name=self.cam_names.get(),
            sound_name=self.sound_name.get(),
            first=self.first_frame.get(),
            last=self.end_frame.get(),
            width=self.width.get(),
            height=self.height.get(),
            scale=self.scale.get(),
            bg_color=self.bg_color.get_selected_color(),
            display_types=self.display_types.get().split('|'),
            display_options=[(option, True) for option in self.display_options.get().split('|') if option],
            blast_name=blast_name,
            output_folder=output_folder,
        )
        return def_script + '\n' + call_script

    def get_anim_scene(self):
        return self._anim_group.scene

    def get_output_folder(self):
        blast_folder = self._anim_group.blast.folder

        if self.version.get() == self.NEW_VERSION:
            next_version = blast_folder.compute_new_version(default_prefix='B')
        else:
            next_version = self.version.get()

        blast_folder.create_new_versions(['LastBlast', next_version], True)
        return blast_folder.dirname.get()

    def get_blast_name(self):
        scene_path = self._anim_group.scene.filename.get()
        dir, base = os.path.split(scene_path)
        return str(base.split('.', 1)[0]) + '_blasts'

    def get_maya_settings(self):
        return self._anim_group.get_maya_settings_dict()


class BlastRenderJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return BlastRenderJob


class CamNamesValue(dispatcher_submit.SettingValue):

    def get_default_value(self):
        v = ['CAMERA_id*:camera']
        shot = self.get_dispatcher_group().get_shot()
        if shot is not None:
            v = ' '.join(shot.casting.get_blast_camera_names())
        return v


class BlastDisplayOptions(flow.values.MultiChoiceValue):
    # NOTE: See playblast_manager.ALL_DISPLAY_OPTION_TYPES
    CHOICES = [
        'AmbiantOcclusionDisplayOption',
        'MotionBlurDisplayOption',
        'DepthOfFieldDisplayOption',
        'AntiAliasingDisplayOption',
    ]


class BlastFolder(ReviewableFolder):
    blast = flow.Parent()

    def path_basename(self):
        film, seq, shot, dept = self.blast._work.get_film_seq_shot_dept()
        if shot is None:
            return film + '_' + seq + '-' + dept + '-Blast'
        else:
            return film + '_' + seq + '_' + shot + '-' + dept + '-Blast'


class BlastImages(FolderBrowser):
    blast = flow.Parent()

    def get_root_path(self):
        from smks_studio.flow.common.file import versioning

        return self.blast.folder.get_version_path(version=versioning.PROD_READY)


class PublishBlastAction(flow.Action):
    '''
    This action is ment to be called by script (the PlayBlast Manager from maya anim context)
    WARNING: 
        THE ANIM SCENE MUST BE SAVED (BUT NOT PUBLISHED) BEFORE RUNNING THIS ACTION!
    '''

    _blast = flow.Parent()

    def _publish_process(self, blast_info, blast_folder, next_version, dst):
        from smks_studio.utils.file import copy_file, copy_folder
        from smks_studio.utils.python import profiling
        import glob

        log = logging.getLogger('kabaret.smks_studio.maya')

        publish_message = "(Blast version: {}) {}".format(next_version, blast_info["publish_message"])
        shots_by_status = blast_info["shots_by_status"]
        status = blast_info["status"]
        task_type = blast_info["task_type"]
        src_path = blast_info["blast_path"]
        src_pattern = blast_info["blast_pattern"]
        meta_file = blast_info.get("meta_file")
        if meta_file and not os.path.isfile(meta_file):
            meta_file = None
        sounds_files = blast_info.get('sounds_files') or []
        if sounds_files:
            sounds_files = [file for file in sounds_files if os.path.isfile(file)]

        log_info = ['%r=%r' % (key, value) for key, value in blast_info.items()]
        log.debug("Publishing blast:\n\t-" + '\n\t-'.join(log_info))

        log.debug('Creating folder version' + next_version + ':' + blast_folder.dirname.get())
        log.debug('Listing Blast files to copy:')
        log.debug(src_path)
        log.debug(src_pattern)

        # to_copy = [os.path.join(src_path, file) for file in glob.glob1(src_path, src_pattern)] + sounds_files
        # copy_windows(sounds_files, dst)
        copy_folder(src_path, dst)
        for file in sounds_files:
            copy_file(file, dst)

        log.info('Sending blast to server ended\nprogress:100')

        if blast_folder.can_publish()[0]:
            blast_folder.do_publish(publish_message, make_prod_ready=True)
        else:
            blast_folder.make_last_version_prod_ready()

        task_tracker = self._blast.get_task().task_tracker
        task_status = task_tracker.get_tracked_tasks()[0]

        if task_type:
            task_status = task_tracker.get_tracked_task(task_type)
        task_status.set(status)

        # Send to prod tracker
        send_to_prod_tracker = self._blast.send_to_prod_tracker
        if task_type:
            send_to_prod_tracker.anim_type.set(task_type)
        prod_tracker_task_id = send_to_prod_tracker.get_prod_tracker_task_id()

        if prod_tracker_task_id == 0:
            log.info("Sending blast to prod tracker failed, task '{}' is not connected to prod tracker".format(
                self._blast.get_task().name()))
            return

        if shots_by_status:
            send_to_prod_tracker.send_to_prod_tracker_by_status(prod_tracker_task_id,
                                                                status=status.lower(),
                                                                shots_by_status=shots_by_status,
                                                                preset=None,
                                                                comment=publish_message)

        else:
            send_to_prod_tracker.publish_message.set(publish_message)
            send_to_prod_tracker.task_status.set(status)

            if task_type:
                send_to_prod_tracker.anim_type.set(task_type)

            send_to_prod_tracker.run("OK")
        log.info("Publish succeeded !")

    def run(self, blast_info):
        '''
        The button must be a dict like:
            publish_message: <message to use to publish>
            make_prod_ready: <bool, should the blast and the scene be prod ready to trigger pipeline actions>
            blast_path: <path to the local store blast folder>,
            blast_pattern: <pattern to select all the blast files inside blast_path>,
            meta_file: sequence meta data file
        The returned value is a dict like:
            version: the name of the version added to the new blast (and anim scene)
            published_path: the path of the published folder
        '''
        import threading
        import time
        vs_system = self.root().project().versioning_system()

        publish_message = blast_info["publish_message"]
        make_prod_ready = blast_info["make_prod_ready"]

        # Publish the scene with the auto versions
        anim_scene = self._blast.get_scene()
        can_publish = anim_scene.can_publish()[0]

        # Get the blast version
        blast_folder = self._blast.folder
        next_version = blast_folder.compute_new_version(default_prefix='B')

        if can_publish:
            try:
                anim_scene.do_publish(f"(Blast version: {next_version}) {publish_message}", make_prod_ready)
            except Exception as e:
                raise Exception('ERROR WHILE PUBLISHING ANIM SCENE WITH BLAST: %r' % e)

        blast_folder.add_to_versioning()
        blast_folder.create_new_version(next_version, False)
        dst = blast_folder.get_version_path(next_version, in_repo=True)
        vs_system.add_version_to_version(anim_scene, next_version, vs_system.get_hero_version())

        threading.Thread(target=self._publish_process, args=[blast_info, blast_folder, next_version, dst]).start()
        time.sleep(0.5)

        while not os.path.exists(dst) and not os.listdir(dst):
            time.sleep(0.2)

        return {
            'version': next_version,
            'published_path': dst,
        }


class BlastPlayAction(RVPlayerVersions):
    _blast_group = flow.Parent()

    def _get_shot(self):
        return self._blast_group.get_shot()

    def _get_fps(self):
        return self._blast_group.get_shot().get_settings().image.frame_rate.get()

    def _get_versioned_folder(self):
        return self._blast_group.folder


class OpenReviewMirror(ActionMirror):
    ICON = 'krita'

    _blast = flow.Parent()

    def __init__(self, parent, name):
        super(OpenReviewMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._blast.folder.review.open)


class PlayBlastGroup(SmksObject, FolderMixin):
    ICON = 'sequence'

    _task = flow.Parent()

    folder = flow.Child(BlastFolder)
    play = flow.Child(BlastPlayAction).ui(hidden=True)
    review = flow.Child(OpenReviewMirror).ui(hidden=True)

    _publish_blast = flow.Child(PublishBlastAction)

    def get_shot(self):
        return self._task.shot

    def get_scene(self):
        return self._task.scene

    def update_products(self):
        self.folder.update_products_list()

    def on_prod_ready(self, rvs_file, *args, **kwargs):
        import threading
        import time

        threading.Thread(target=self.update_products).start()
        time.sleep(2)

    def summary(self):
        return self.folder.summary()
