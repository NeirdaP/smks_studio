# lib imports

import os, sys
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports

from ...action.maya import MayaEnv2015

from ...file.path import FolderMixin
from ...file.reversion_file import ReversionFolder
from ...file.browsing.browser import FolderBrowser, MrViewerBABs, PDPlayerVersions
from ...muster import submit as muster_submit
from ...action.local_job import MayaLocalJob, Jobs
from ...utils.python import get_call_script


def render_blast(
        worker, log_filename, maya_settings, anim_scene, camera_name, first, last,
        width, height, scale, bg_color, output_folder
):
    import os
    import tempfile
    import glob, shutil

    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    from smks_studio.flow.organ.organ_procs.assets.maya import playblast_manager

    NB_STEPS = 10

    worker.set_log_filename(log_filename)

    # maya_assets_module.set_range(first, last, worker.message)
    _tmp_directory = tempfile.mkdtemp(suffix=os.path.basename(anim_scene.split('.')[0]), prefix='blast_')
    blast_path = os.path.join(_tmp_directory, os.path.basename(output_folder))
    os.makedirs(blast_path)

    worker.set_progress(1, NB_STEPS, 'Opening')
    maya_assets_module.open_scene(anim_scene, maya_settings, worker.message)
    try:
        worker.set_progress(2, NB_STEPS, 'Render Blast')
        with maya_assets_module.solo_renderable(camera_name, 'camera'):
            manager = playblast_manager.PlayBlastManager(None, None, None, None, None, None, blast_path, anim_scene)
            blast = manager.blast(type=playblast_manager.SEQ, start=first, end=last, width=width, height=height,
                                  scale=scale, bg_color=bg_color,
                                  supa_distord_compatible=False, display_types='', display_options=[])
            blast_path = blast.seq_path()
            file_pattern = blast.seq_pattern()
            # maya_assets_module.render_blast(os.path.join(blast_path, os.path.basename(anim_scene)), camera_name)
            # file_pattern = os.path.basename(anim_scene) + '.*.png'
    except Exception:
        maya_assets_module.close_current_scene(worker.message)
        shutil.rmtree(_tmp_directory)
        raise
    worker.set_progress(6, NB_STEPS, 'Closing')
    maya_assets_module.close_current_scene(worker.message)

    worker.set_progress(7, NB_STEPS, 'Transfer')
    to_copy = glob.glob1(blast_path, file_pattern)
    for name in to_copy:
        print('Copying %s -> %s' % ('%s/%s' % (blast_path, name), output_folder))
        shutil.copy('%s/%s' % (blast_path, name), output_folder)

    worker.set_progress(9, NB_STEPS, 'Cleaning')
    shutil.rmtree(_tmp_directory)
    worker.set_progress(NB_STEPS, NB_STEPS, 'Ended.')


class ColorChoice(flow.values.ChoiceValue):
    STRICT_CHOICES = True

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

    def choices(self):
        return self.CHOICES.keys()

    def get_selected_color(self):
        return self.CHOICES[self.get()]


class JobSettingsGroup(muster_submit.JobSettingsGroup):

    paused = flow.Param(True, muster_submit.PausedValue).ui(editor='bool')

    def reset(self):
        super(JobSettingsGroup, self).reset()
        self.paused.reset()

    def as_dict(self, namespace=None):
        if namespace is None:
            namespace = 'job'
        settings = self._with_namespace(namespace, dict(
            paused=self.paused.resolved(),
        ))
        settings.update(super(JobSettingsGroup, self).as_dict(namespace))
        return settings


class BlastSettings(muster_submit.MusterSubmitSettings):

    _parent = flow.Parent()

    cam_names = flow.Param('', muster_submit.CamNamesValue)
    first = flow.Param(None, muster_submit.FirstFrameValue)
    last = flow.Param(None, muster_submit.LastFrameValue)
    width = flow.Param(1280)
    height = flow.Param(720)
    scale = flow.Param(1.0)
    bg_color = flow.Param(ColorChoice.get_default(), ColorChoice)

    def __init__(self, parent, name):
        super(BlastSettings, self).__init__(parent, name)
        if self.first.get() is None:
            self.first.do_set_default()
        if self.last.get() is None:
            self.last.do_set_default()

    def get_muster_group(self):
        return self._parent.get_muster_group()

    def reset(self):
        self.cam_names.reset()
        self.first.reset()
        self.width.reset()
        self.height.reset()
        self.scale.reset()
        self.bg_color.reset()

    def as_dict(self):
        ret = dict(
            cam_names=self.cam_names.resolved(),
            first=self.first.get(),
            last=self.last.get(),
            width=self.width.get(),
            height=self.height.get(),
            scale=self.scale.get(),
            bg_color=self.bg_color.get(),
        )
        return ret


class BlastRenderJob(MayaLocalJob):

    _anim_group = flow.Parent(3)
    _shot = flow.Parent(4)

    NEW_VERSION = '<New>'

    cam_names = flow.Param('').ui(editable=False)
    first_frame = flow.Param(0).ui(editable=False)
    end_frame = flow.Param(10).ui(editable=False)
    width = flow.Param(1280).ui(editable=False)
    height = flow.Param(720).ui(editable=False)
    scale = flow.Param(1.0).ui(editable=False)
    bg_color = flow.Param(ColorChoice.get_default(), ColorChoice).ui(editable=False)
    publish_message = flow.Param('').ui(editable=False)
    validate = flow.Param(False).ui(editor='bool', editable=False)
    version = flow.Param(NEW_VERSION).ui(editable=False)

    def get_log_filename(self):
        anim_path = self._anim_group.path()
        log_path = os.path.normpath(
            anim_path + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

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

    def _build_script(self):
        anim_scene = self.get_anim_scene()
        output_folder = self.get_output_folder()

        project = self.root().project()
        maya_settings = project.settings.maya.get_maya_settings()

        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            render_blast,
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            anim_scene=anim_scene.get_valid_filename(),
            camera_name=self.cam_names.get(),
            first=self.first_frame.get(),
            last=self.end_frame.get(),
            width=self.width.get(),
            height=self.height.get(),
            scale=self.scale.get(),
            bg_color=self.bg_color.get_selected_color(),
            output_folder=output_folder,
        )
        return def_script + '\n' + call_script

    def get_anim_scene(self):
        return self._anim_group.scene

    def get_output_folder(self):
        import smks_studio.flow.organ.organ_procs.utils as utils

        def _void_(message):
            pass

        blast_folder = self._anim_group.blast.folder

        if self.version.get() == self.NEW_VERSION:
            versions = blast_folder.get_incremental_versions()
            next_version = blast_folder.get_next_version(versions, default_prefix='B', forced_prefix='B')
        else:
            next_version = self.version.get()
        dst = blast_folder.get_version_path(next_version, in_repo=True)

        publish_message_with_version = self.publish_message.get()+' \nversion:LastBlast\nversion:'+next_version

        utils.ensure_folder_version_exists(
            blast_folder.dirname.get(),
            publish_message_with_version+(self.validate.get() and '\nVALIDATE' or ''),
            messager=_void_
        )
        return dst


class BlastSubmitSettings(muster_submit.MusterSubmitSettings):

    # version = flow.Param(BlastRenderJob.NEW_VERSION)  # muster_submit.SubmitVersion too long to load

    # blast_settings = flow.Child(BlastSettings)
    job_settings = flow.Child(JobSettingsGroup)

    def reset(self):
        self.job_settings.reset()

    def as_dict(self):
        ret = dict(
            version=self.version.get(),
            paused=self.paused.resolved() and True or False,
        )
        ret.update(self.blast_settings.as_dict())
        ret.update(self.job_settings.as_dict('job'))

        return ret


class BlastRenderJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return BlastRenderJob


class SubmitAction(flow.Action):

    _muster_group = flow.Parent()

    # reset_all_settings = flow.Child(muster_submit.ResetAllSettingsAction)

    def get_muster_group(self):
        return self._muster_group

    def reset(self):
        '''
        Must be implemented to make all setting value use the default.
        '''
        raise NotImplementedError()

    def as_dict(self):
        '''
        Must be implemented to return a dict with all settings.
        '''
        raise NotImplementedError()


class SubmitMusterAction(SubmitAction):

    _blast_submit_group = flow.Parent()
    _anim = flow.Parent(2)

    # with flow.group('Blast'):
    cam_names = flow.Param('', muster_submit.CamNamesValue)
    first = flow.Param(None, muster_submit.FirstFrameValue)
    last = flow.Param(None, muster_submit.LastFrameValue)
    width = flow.Param(1280, muster_submit.WidthValue)
    height = flow.Param(720, muster_submit.HeightValue)
    scale = flow.Param(1.0)
    bg_color = flow.Param(ColorChoice.get_default(), ColorChoice)

    # sep = flow.Separator()
    # with flow.group('Publish'):
    version = flow.Param(BlastRenderJob.NEW_VERSION)  # muster_submit.SubmitVersion too long to load
    publish_message = flow.SessionParam('')
    validate = flow.SessionParam(False).ui(editor='bool')

    job_settings = flow.Child(JobSettingsGroup).ui(hidden=True)

    ICON = 'muster8'
    CANCEL, OK = 'Cancel', 'Submit'

    def __init__(self, parent, name):
        super(SubmitMusterAction, self).__init__(parent, name)
        if self.first.get() is None:
            self.first.do_set_default()
        if self.last.get() is None:
            self.last.do_set_default()

    def get_buttons(self):
        self.message.set('Submit a blast job to Muster:')
        return [self.CANCEL, self.OK]

    def needs_dialog(self):
        return True

    def run(self, button):
        self._muster_group.do_submit()
        self._muster_group.jobs.touch()
        self._blast_submit_group.maya_jobs.touch()

    def get_shot(self):
        return self._anim.shot

    def get_montage(self):
        return self.get_shot().montage

    def reset(self):
        self.cam_names.reset()
        self.first.reset()
        self.last.reset()
        self.width.reset()
        self.height.reset()
        self.scale.reset()
        self.bg_color.reset()
        self.job_settings.reset()

    def as_dict(self):
        settings = dict(
            cam_names=self.cam_names.get(),
            first=self.first.get(),
            last=self.last.get(),
            width=self.width.get(),
            height=self.height.get(),
            scale=self.scale.get(),
            bg_color=self.bg_color.get(),
        )
        settings.update(self.job_settings.as_dict())
        return settings


class BlastMusterSubmit(muster_submit.MusterSubmitGroup):

    _anim = flow.Parent()

    submit = flow.Child(SubmitMusterAction)
    maya_jobs = flow.Child(BlastRenderJobs)

    def get_settings(self):
        return self.submit

    def get_setting_names_for_job_row(self):
        return ['version']

    def get_shot(self):
        return self._anim.shot

    def get_montage(self):
        return self.get_shot().montage

    def get_render_file_object(self):
        return self._anim.blast.folder

    def get_output_path(self):
        return self._anim.blast.folder.path()

    def get_dept(self):
        return 'Anim'

    def get_default_extension(self):
        return 'png'

    def get_env(self):
        maya_env = MayaEnv2015(os.environ.copy())

        env = maya_env.get_env()
        keys_to_remove = []
        for key, value in env.iteritems():
            if ('D:' in value or 'C:' in value) and 'MAYA' in key.upper():
                keys_to_remove.append(key)
        for key in keys_to_remove:
            del env[key]
        return env

    def _submit_job(
            self, muster, project_name, project_tools_path, dept,
            scene_object, vrak_object, output_path, maya_project_path,
            settings_dict
    ):
        import smks_studio.flow.organ.run_mayapy  # check module

        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']

        job = self.maya_jobs.create_job()
        job.publish_message.set(self.submit.publish_message.get())
        job.validate.set(self.submit.validate.get())
        job.set_settings(settings_dict)

        worker_module_name = "smks_studio.flow.organ.run_mayapy"
        args = ' '.join([
            '-m',
            worker_module_name,
            job.oid()
        ])
        env = self.get_env()

        job_ids = muster.submit_script_job(
            "I:/bin/Python273_KBR/python.exe", args, dept, scene_object, env=env, pools=pools,
            priority=priority, packet_size=packet_size, paused=paused
        )
        return job_ids


class BlastFolder(ReversionFolder):
    
    blast = flow.Parent()
    
    def path_basename(self):
        film, seq, shot, dept = self.blast._task.get_film_seq_shot_dept()
        if shot is None:
            return film+'_'+seq+'-'+dept+'-Blast'
        else:
            return film+'_'+seq+'_'+shot+'-'+dept+'-Blast'


class BlastImages(FolderBrowser):
    
    blast = flow.Parent()
    
    def get_root_path(self):
        return self.blast.folder.get_version_path(version='VALID')


class PublishBlastAction(flow.Action):
    '''
    This action is ment to be called by script (the PlayBlast Manager from maya anim context)
    WARNING: 
        THE ANIM SCENE MUST BE SAVED (BUT NOT PUBLISHED) BEFORE RUNNING THIS ACTION!
    '''
    
    _blast = flow.Parent()
    
    def run(self, blast_infos):
        '''
        The button must be a dict like:
            publish_message: <message to use to publish>
            validate: <bool, should the blast and the scene be validated to trigger pipeline actions>
            blast_path: <path to the local store blast folder>,
            blast_pattern: <pattern to select all the blast files inside blast_path>,
            
        The returned value is a dict like:
            version: the name of the version added to the new blast (and anim scene)
            published_path: the path of the published folder
        '''
        log = logging.getLogger('kabaret.smks_studio.blast')
        handler = logging.FileHandler(os.path.join(os.path.dirname(self._blast.get_scene().filename.get()), 'blast_log.txt'))
        stream_formatter = logging.Formatter("%(asctime)s: %(name)s - %(levelname)s: %(message)s",
                                             datefmt='%m/%d/%Y %I:%M:%S %p')
        handler.setFormatter(stream_formatter)
        log.addHandler(handler)

        publish_message = blast_infos['publish_message']
        validate = blast_infos['validate']
        src_path = blast_infos['blast_path']
        src_pattern = blast_infos['blast_pattern']

        blast_folder = self._blast.folder
        versions = blast_folder.get_incremental_versions()
        next_version = blast_folder.get_next_version(versions, default_prefix='B', forced_prefix='B')
        publish_message_with_version = publish_message+' \nversion:LastBlast\nversion:'+next_version

        log_info = ['%r=%r' % (key, value) for key, value in blast_infos.iteritems()]
        log.info("Publishing blast:\n\t-" + '\n\t-'.join(log_info))

        # Publish the scene with the auto versions
        anim_scene = self._blast.get_scene()
        if not anim_scene.is_reversioned.get() or not anim_scene.can_publish():
            raise Exception('Cannot Publish Anim Scene %r' % (anim_scene.filename.get(),))
        try:
            anim_scene.do_publish(publish_message_with_version, validate)
        except:
            import traceback
            log.error('ERROR WHILE PUBLISHING ANIM SCENE WITH BLAST:')
            log.error('Anim Scene:' + anim_scene.filename.get())
            log.error('>>>TRACE:')
            log.error(traceback.format_exc())
            log.error('<<<TRACE.')
            raise
        else:
            anim_scene.history.touch()

        # Create the blast folder revision and copy files to it:
        if not blast_folder.is_reversioned.get():
            blast_folder.do_add_to_reversion()

        log.info('Creating folder version' + next_version + ':' + blast_folder.dirname.get())
        def printer(text):
            log.info(text)
        import smks_studio.flow.organ.organ_procs.utils as utils
        utils.ensure_folder_version_exists(
            blast_folder.dirname.get(), 
            publish_message_with_version+(validate and '\nVALIDATE' or ''), 
            messager=printer
        )
        log.info('Listing Blast files to copy:')
        log.info(src_path)
        log.info(src_pattern)

        dst = blast_folder.get_version_path(next_version, in_repo=True)
        import glob, shutil
        to_copy = glob.glob1(src_path, src_pattern)
        for name in to_copy:
            print('Copying %s -> %s' % ('%s/%s' % (src_path, name), dst))
            shutil.copy('%s/%s' % (src_path, name), dst)

        # trigger validation pipeline if needed:
        if validate:
            anim_scene.trigger_on_validate()
            blast_folder.trigger_on_validate()

        return {
            'version': next_version,
            'published_path':dst,
        }

class ShotBABAction(MrViewerBABs):

    shot = flow.Parent(3)
    
    def _get_bab_center_shot(self):
        return self.shot

    def _get_shot_valid_blast_path(self, shot):
        blast_folder = shot.anim.blast.folder.dirname.get()
        d,b = os.path.split(blast_folder)
        return os.path.normpath(
            os.path.join(
                d,
                'VALID='+b,
                b.split('-', 1)[0]+'-anim_blasts.#.png'
            )
        )

    def _get_shot_sound(self, shot):
        return None # no sound in organ shots...
    
    def _get_blast_seq_path(self, blast_path):
        # not in blast manager, just use the last valid:
        return self._get_shot_valid_blast_path(self.shot)
            
    def _get_reel_folder(self, path):
        project = self.root().project()
        work_path = os.path.dirname(self.shot.anim.blast.folder.dirname.get())
        repo, sub = project.get_repo_path(work_path)
        path = repo+sub
        reels = os.path.join(path, 'REELS')
        if not os.path.exists(reels):
            os.makedirs(reels)
        return reels

class BlastPlayAction(PDPlayerVersions):
    
    _blast_group = flow.Parent()
    
    def _get_shot(self):
        return self._blast_group.get_shot()
    
    def _get_versioned_folder(self):
        return self._blast_group.folder

class PlayBlastGroup(flow.Object, FolderMixin):
    
    _task = flow.Parent()
    
    bab = flow.Child(ShotBABAction).ui(label='BAB')

    folder = flow.Child(BlastFolder)
    images = flow.Child(BlastImages)
    play = flow.Child(BlastPlayAction)
    
    _publish_blast = flow.Child(PublishBlastAction)
    
    def get_shot(self):
        return self._task.shot
    
    def get_scene(self):
        return self._task.scene
    
    def on_validate(self, rvs_file):
        print('Fuck the BAB')
    
    def summary(self):
        return self.folder.summary()
