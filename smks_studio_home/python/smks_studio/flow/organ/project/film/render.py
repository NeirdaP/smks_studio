# lib imports

import os
import subprocess

import kabaret.flow as flow

# smks_studio.flow.organ imports
from ...file.path import FolderMixin
from ...file.reversion_file import ReversionFolder
from ...file.browsing.browser import PDPlayer
from ...smedge.maya_render import MayaRenderSettings, ReadOnlyMayaRenderSettings
from ...action.edit_action import ExploreEditAction
from ...action.local_job import LocalJob, Jobs, RunJobAction
from ...event_log import EventLog

from .shot_task import ShotTask

from ...muster import submit as muster_submit


class MayaSubmitJobSettings(ReadOnlyMayaRenderSettings):
    job = flow.Parent()

    def get_scene(self):
        return self.job._jobs._shot.lighting.scene

    def get_shot(self):
        return self.job._jobs._shot

    def get_render_folders(self):
        return self.job._jobs.render.layers.get_all_layers()


class MayaSubmitJob(LocalJob):
    '''
    This local job only submits to Smedge. There is no communication once the
    submition is done, and the status represent the submition state.
    '''

    ICON = 'smedge'

    _jobs = flow.Parent()

    settings = flow.Child(MayaSubmitJobSettings)

    # images = flow.Child(RenderSequenceList)

    def get_scene_filename(self):
        scene = self._jobs._task_job.render.shot.lighting.scene
        return scene.get_valid_filename().replace('\\', '/')

    def get_vrak_filename(self):
        return self._jobs._task_job.render.shot.lighting.stage.filename.get().replace('\\', '/')

    def get_output_path(self):
        # ugly and duplicated... should be handled by an Ojbect somewhere
        return self._jobs._task_job.render.layers.path().replace('\\', '/').replace('/WORK/', '/SYSTEM/RVS/REPO/')

    def get_log_filename(self):
        '''
        We use the log as a bat file to exetute submit commands...
        '''
        scene_filename = self.get_scene_filename()
        log_path = os.path.normpath(
            scene_filename + '/../.log_files/.' + self.name() + '.bat')  # use leading '.' to avoid versioning
        return log_path

    def _get_worker_client_executable(self):
        raise AttributeError('MayaSubmitJob does not use a client....')

    def _get_submitter(self):
        project = self.root().project()
        project_name = project.name()
        project_python_path = project.get_tools_path()

        scene_path = self.get_scene_filename()

        vrak_path = self.get_vrak_filename()

        repo_write_path = self.get_output_path()

        smedge_log_dir = os.path.normpath(
            repo_write_path + '/../.log_files/.' + self.name() + '_smedge_log')  # use leading '.' to avoid versioning
        # smedge_log_dir = smedge_log_dir.replace('\\', '/').replace('/WORK/', '/SYSTEM/RVS/REPO/')
        if not os.path.exists(smedge_log_dir):
            os.makedirs(smedge_log_dir)

        return self.settings.get_submitter(
            project_name, project_python_path, scene_path,
            vrak_path, repo_write_path, smedge_log_dir,
        )

    def get_submit_cmds(self):
        submitter = self._get_submitter()
        cmds = submitter.get_submit_cmds()
        # print('GOT %s VRAK SUBMIT CMDS:' % (len(cmds),))
        # for cmd in cmds:
        #     print('--->', cmd)
        return cmds

    def get_output_sequences(self):
        '''
        Returns a list of strings like:
            (
                ('seq_name', 'path/to/seq.#.exr [1->99]'),
                ('another_name', path/to/another/seq.#.exr [1->99]'),
            )
        '''
        submitter = self._get_submitter()
        seqs = submitter.get_output_sequences()
        return seqs

    def _prepare_render_folders(self, submitter):
        import smks_studio.flow.organ.organ_procs.utils as utils

        import sys
        messager = lambda x: sys.stderr.write('%s\n' % (x,))

        version = submitter.version

        scene_path = submitter.get_scene_path_no_version()
        utils.set_version_on_version(scene_path, to_set=version, on_version='VALID', messager=messager)

        vrak_path = submitter.get_vrak_path_no_version()
        utils.set_version_on_version(vrak_path, to_set=version, on_version='VALID', messager=messager)

        output_sequences = submitter.get_output_sequences()
        for render_eid, output_sequence in output_sequences:
            print(output_sequence)
            parent = os.path.dirname(output_sequence)
            dir, base = os.path.split(parent)
            try:
                version, base = base.split('=')
            except ValueError:
                base = base
            rvs_output = os.path.join(dir, base)
            # ugly and duplicated... should be handled by someone else :
            rvs_output = rvs_output.replace('/SYSTEM/RVS/REPO/', '/WORK/')
            print('----PREPARING RENDER FOLDER--->', version)
            print(' ', rvs_output)
            utils.ensure_folder_version_exists(rvs_output, version, messager)

    def submit(self):
        self.set_progress(1, 4, 'Computing Submit Commands')

        submitter = self._get_submitter()
        cmds = submitter.get_vrak_submit_cmds()

        bat_filename = self.get_log_filename()
        dir = os.path.dirname(bat_filename)
        if not os.path.exists(dir):
            os.makedirs(dir)
        with open(bat_filename, 'w') as fh:
            for cmd in cmds:
                fh.write(' '.join(cmd) + '\n')

        self.set_progress(2, 4, 'Preparing Render Folder')
        self._prepare_render_folders(submitter)

        self.set_progress(3, 4, 'Executing Batch File')

        bat_run_cmd = ('start', 'cmd', '/C', bat_filename)  # use /K instead of /C to keep shell open
        try:
            retcode = subprocess.call(bat_run_cmd, shell=True)
            if retcode < 0:
                msg = 'Error submiting render (return code %r)' % (retcode,)
                self.on_error(msg)
                raise Exception('msg')
        except OSError as e:
            msg = "Execution failed: %r" % (e,)
            self.on_error(msg)
            raise Exception(msg)

        self.set_progress(4, 4, 'Submit done.')


class RenderJobs(Jobs):
    render = flow.Parent(2)
    shot = flow.Parent(3)

    @classmethod
    def mapped_type(cls):
        return MayaSubmitJob

    def columns(self):
        return ['Date', 'User', 'Status', 'Progress', 'Version', 'Render Eids', 'Message']

    def rows(self):
        rows = super(RenderJobs, self).rows()  # use super to have correct ordering
        ret = []
        for oid, infos in rows:
            ret.append((oid, infos))
            name = oid.rsplit('/', 1)[-1]  # UGGLY!!!! we should not assume that!
            job = self.get_mapped(name)
            infos['Version'] = job.settings.get_version()
            infos['Render Eids'] = str(job.settings.vrak_render_eids.get())
        return ret


class SubmitRenderActionSettings(MayaRenderSettings):
    _action = flow.Parent()

    def get_scene(self):
        return self._action._parent.render.shot.lighting.scene

    def get_shot(self):
        return self._action._parent.render.shot

    def get_render_folders(self):
        return self._action._parent.render.layers.get_all_layers()


class SubmitRenderAction(RunJobAction):
    settings = flow.Child(SubmitRenderActionSettings)

    def _configure_job(self, job, button):
        job.settings.update(self.settings)

    def _get_jobs(self, button):
        return self._parent.jobs

    def submit_from_lighting_validate(self):
        self.settings.version.set_new_version()
        self.run('any_button')


class RenderJobsGroup(flow.Object):
    ICON = 'smedge'

    render = flow.Parent()

    submit = flow.Child(SubmitRenderAction)
    jobs = flow.Child(RenderJobs).ui(sort_by="Date", sort_order="desc")


class ValidateLastVersion(flow.Action):

    _reversionned_object = flow.Parent()

    ICON = 'rvs_valid'

    def needs_dialog(self):
        return False

    def run(self, button):
        revision_name = self._reversionned_object.history.mapped_items()[0]._revision.get()
        try:
            self._reversionned_object.do_validate(revision_name)
        except Exception as err:
            self.message.set('ERROR: '+str(err))
            raise
        else:
            self.message.set('Revision Validated.')
            self._reversionned_object.touch()



class RenderLayer(ReversionFolder):

    render = flow.Parent(2)
    open = flow.Child(PDPlayer)
    validate_last_version = flow.Child(ValidateLastVersion)

    DEFAULT_PASS = ('rgb', 'rgba')
    
    @classmethod
    def get_layer_folder_prefix_for_layers(cls, layers):
        shot = layers.render.shot
        return cls.get_layer_folder_prefix_for_shot(shot)

    @classmethod
    def get_layer_folder_prefix_for_shot(cls, shot):
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()

        return film_name+'_'+seq_name+'_'+shot_name+'-render-'

    @classmethod
    def find_sequence_folders(cls, path, extension):
        import os
        import fnmatch

        result = set()
        for file in os.listdir(path):
            if fnmatch.fnmatch(file, '*.%s' % extension):
                result.add('.')
            else:
                subfolder = os.path.join(path, file)
                if os.path.isdir(subfolder):
                    for subfile in os.listdir(os.path.join(path, file)):
                        if fnmatch.fnmatch(subfile, '*.%s' % extension):
                            result.add(file)
                            break
        return list(result)

    def get_first_frame_full_path(self):
        folders = self.find_sequence_folders(self.path(), self.get_extension())
        if folders:
            for pass_folder in self.DEFAULT_PASS:
                if pass_folder in folders:
                    return os.path.join(self.path(), pass_folder)
            return os.path.join(self.path(), folders[0])
        return self.path()

    def get_extension(self):
        return self.render.render.settings.sequence_settings.extension.resolved()

    def path_basename(self):
        shot = self.render.shot
        return self.get_layer_folder_prefix_for_shot(shot) + self.name()


class ExploreRenderLayersAction(ExploreEditAction):

    def _get_edited_path(self, button):
        render_layers = self._file
        path = self._get_longest_existing_dir_path(
            render_layers.path().replace('//', '/')
        )
        return path


class RefreshRenderLayersAction(flow.Action):
    # SHOW_IN_PARENT_INLINE = False
    _render_layers = flow.Parent()

    def needs_dialog(self):
        return True

    def run(self, button):
        self.message.set('Refreshing')
        self._render_layers._refresh(self._progress)
        self.message.set('')
        return self.get_result()

    def _progress(self, nb_step, curr_step, msg):
        self.message.set('Reading Folder: %s (%s/%s' % (nb_step, curr_step, msg))


class RenderLayers(flow.DynamicMap, FolderMixin):
    render = flow.Parent()

    explore = flow.Child(ExploreRenderLayersAction)

    @classmethod
    def mapped_type(cls):
        return RenderLayer

    def __init__(self, parent, name):
        super(RenderLayers, self).__init__(parent, name)
        self._cache = None

    def __len__(self):
        """
        avoid refresh cache while we just asking number of items
        """
        self.ensure_cache_is_updated()
        return len(self._cache)

    def ensure_cache_is_updated(self):
        if self._cache is None:
            self.refresh_cache()

    def clear(self):
        if self._cache:
            for name in self._cache:
                try:
                    self._mng.destroy_child(name)
                except flow.MissingChildError:
                    # was not yet instantiated, nothing to destroy
                    pass
            self._cache = None

    def refresh_cache(self):
        self.clear()
        path = self.path()
        if not os.path.isdir(path):
            self._cache = []
            return self._cache

        prefix = self.mapped_type().get_layer_folder_prefix_for_layers(self)
        prefix_len = len(prefix)
        lsd = [i for i in os.listdir(path) if os.path.isdir(os.path.join(path, i))]
        self._cache = [str(n)[prefix_len:] for n in lsd if n.startswith(prefix)]
        return self._cache

    def mapped_names(self, page_num=0, page_size=None):
        self.ensure_cache_is_updated()
        return self._cache

    def has_mapped_name(self, name):
        self.ensure_cache_is_updated()
        return name in self._cache

    def mapped_items(self, page_num=0, page_size=None):
        self.refresh_cache()
        return super(RenderLayers, self).mapped_items(page_num, page_size)

    def columns(self):
        return ['Layer Name', 'Validated']

    def _fill_row_cells(self, row, item):
        summary = item.summary()
        row.update(
            {
                'Layer Name': item.name(),
                'Validated': not item.is_validated() and 'X' or '',
                '_summary': summary,
            }
        )

    def get_all_layers(self):
        return [self.get_mapped(name) for name in self.mapped_names()]


class RenderSettings(muster_submit.VrakSettingsGroup):

    cam_names = flow.Param('', muster_submit.CamNamesValue)

    def reset(self):
        super(RenderSettings, self).reset()
        self.cam_names.reset()

    def as_dict(self, namespace=None):
        settings = super(RenderSettings, self).as_dict(namespace)
        settings.update(self._with_namespace(namespace, dict(
            cam_names=self.cam_names.resolved(),
        )))
        return settings


class GoToRenderSettingsAction(flow.Action):

    render = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self.render.submit.oid())


class RenderSubmitAction(muster_submit.SubmitAction):

    job_settings = flow.Child(muster_submit.JobSettingsGroup)
    render_settings = flow.Child(RenderSettings)

    sequence_settings = flow.Child(muster_submit.SequenceSettingsGroup)
    image_settings = flow.Child(muster_submit.ImageSettingsGroup)

    version = flow.Param(muster_submit.SubmitVersion.DEFAULT, muster_submit.SubmitVersion)

    def __init__(self, parent, name):
        super(RenderSubmitAction, self).__init__(parent, name)
        self.version.set_new_version()

    def get_buttons(self):
        self.message.set('Submit a render job to Muster:')
        return [self.CANCEL, self.OK]

    def get_shot(self):
        return self._muster_group.render.shot

    def get_montage(self):
        return self.get_shot().montage

    def reset(self):
        self.job_settings.reset()
        self.render_settings.reset()
        self.sequence_settings.reset()
        self.image_settings.reset()
        self.version.reset()

    def as_dict(self):
        settings = dict(
            version=self.version.resolved()
        )
        settings.update(self.job_settings.as_dict('job'))
        settings.update(self.render_settings.as_dict('render'))
        settings.update(self.sequence_settings.as_dict('sequence'))
        settings.update(self.image_settings.as_dict('image'))
        return settings



class LightingMusterSubmit(muster_submit.MusterSubmitGroup):

    render = flow.Parent()

    goto_settings = flow.Child(GoToRenderSettingsAction)
    submit = flow.Child(RenderSubmitAction)

    def get_settings(self):
        return self.submit

    def get_image_settings(self):
        return self.render.shot.sequence.film.get_settings().image

    def get_settings_summary(self, settings_dict):
        if not settings_dict.get('render.cam_names'):
            return '<font color=red>!!! MISSING CAMERA NAME !!!</font><br>(do you even have a CAM in the casting ?!?)<br>'

    def get_setting_names_for_job_row(self):
        return ['version', 'render.vrak_render_eids']

    def get_shot(self):
        return self.render.shot

    def get_render_file_object(self):
        return self.get_shot().lighting.scene

    def get_vrak_object(self):
        return self.get_shot().lighting.stage

    def get_output_path(self):
        return self.render.layers.path()

    def get_dept(self):
        return 'Lighting'

    def get_default_extension(self):
        return self.get_shot().get_settings().lighting_render.extension.get()

    def _submit_job(
            self, muster, project_name, project_tools_path, dept,
            scene_object, vrak_object, output_path, maya_project_path,
            settings_dict
    ):
        version = settings_dict['version']
        render_eids = settings_dict['render.vrak_render_eids']
        cam_names = settings_dict['render.cam_names'].split(' ')
        vrak_render_layer = settings_dict['render.vrak_render_layer']
        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']
        image_extension = settings_dict['sequence.extension']
        image_width = settings_dict['image.width']
        image_height = settings_dict['image.height']
        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']

        env = scene_object.maya_edit.get_render_env()

        job_id = muster.submit_vray_job(
            dept, project_tools_path,
            scene_object, vrak_object, output_path, version, maya_project_path,
            render_eids, cam_names=cam_names, vrak_render_layer=vrak_render_layer,
            first=first, last=last, step=step, image_extension=image_extension,
            image_width=image_width, image_height=image_height, env=env,
            pools=pools, priority=priority, packet_size=packet_size, paused=paused
        )
        return job_id

    def _sync_from_last_job(self, logger):
        if self.jobs.mapped_names():
            last_job = self.jobs.mapped_items()[-1]
            settings = last_job.settings.get()

            if not settings or 'render.cam_names' not in settings:
                logger('Sync of ', self.oid(), ' failed, cannot find settings')
                return

            cam_names = settings['render.cam_names']
            vrak_render_eids = settings['render.vrak_render_eids']

            extension = settings.get('sequence.extension')
            pools = settings.get('job.pool')
            priority = settings.get('job.priority')
            packet_size = settings.get('job.packet_size')
            paused = settings.get('job.paused')

            self.submit.job_settings.pool.set(pools)
            self.submit.job_settings.priority.set(priority)
            self.submit.job_settings.packet_size.set(packet_size)
            self.submit.job_settings.paused.set(paused)

            self.submit.render_settings.cam_names.set(cam_names)
            self.submit.render_settings.vrak_render_eids.set(vrak_render_eids)
            self.submit.sequence_settings.extension.set(extension)

            logger('Sync', self.oid(), 'done')
