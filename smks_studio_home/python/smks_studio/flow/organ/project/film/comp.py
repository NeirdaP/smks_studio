

# lib imports

import os
import subprocess
import logging


import kabaret.flow as flow
from .shot_task import ShotTask
from .render import RenderLayers, RenderLayer
from ...action.local_job import LocalJob, Jobs, RunJobAction
from ...event_log import EventLog
from ...file.browsing.browser import Browser
from ...file.nuke import NukeScript
from ...file.reversion_file import ReversionFolder
from ...muster import submit as muster_submit
from ...smedge.nuke_render import NukeRenderSettings, ReadOnlyNukeRenderSettings
# smks_studio.flow.organ imports
from ...utils.python import get_call_script


class NukeSubmitJobSettings(ReadOnlyNukeRenderSettings):

    job = flow.Parent()

    def get_scene(self):
        return self.job._jobs.comp.script

    def get_shot(self):
        return self.job._jobs.comp


class NukeSubmitJob(LocalJob):
    '''
    This local job only submits to Smedge. There is no communication once the
    submition is done, and the status represent the submition state.
    '''

    ICON = 'smedge'

    _jobs = flow.Parent()

    settings = flow.Child(NukeSubmitJobSettings)

    def get_script_filename(self):
        script = self._jobs._task_job.comp.script
        return script.get_valid_filename().replace('\\', '/')

    def get_render_node_name(self):
        return self.settings.render_node_name.get()

    def get_output_path(self):
        return self._jobs._task_job.comp.layers.path()

    def get_log_filename(self):
        '''
        We use the log as a bat file to exetute submit commands...
        '''
        script_filename = self.get_script_filename()
        # leading '.' avoid versioning
        log_path = os.path.normpath(script_filename+'/../.log_files/.'+self.name()+'.bat')
        return log_path

    def _get_worker_client_executable(self):
        raise AttributeError('NukeSubmitJob does not use a client....')

    def _get_submitter(self):
        project = self.root().project()
        project_name = project.name()
        project_python_path = project.get_tools_path()

        script_path = self.get_script_filename()

        render_node_name = self.get_render_node_name()

        repo_write_path = self.get_output_path()

        # leading '.' avoid versioning
        smedge_log_dir = os.path.normpath(repo_write_path+'/../.log_files/.'+self.name()+'_smedge_log')
        if not os.path.exists(smedge_log_dir):
            logging.getLogger('kabaret.smks_studio.comp').debug('CREATING SMEDGE LOG FILES FOLDER:')
            logging.getLogger('kabaret.smks_studio.comp').debug(smedge_log_dir)
            os.makedirs(smedge_log_dir)

        return self.settings.get_submitter(
            project_name, project_python_path, script_path,
            render_node_name, repo_write_path, smedge_log_dir,
        )

    def get_submit_cmds(self):
        submitter = self._get_submitter()
        cmds = submitter.get_submit_cmds()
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
        import sys
        from smks_studio.flow.organ.organ_procs import utils as utils

        def messager(x):
            sys.stderr.write('%s\n' % (' '.join([str(i) for i in x]),))

        version = submitter.version

        script_path = submitter.get_script_path_no_version()
        utils.set_version_on_version(script_path, to_set=version, on_version='VALID', messager=messager)

        output_sequences = submitter.get_output_sequences()
        logger = logging.getLogger('kabaret.smks_studio.comp')
        for out_name, output_sequence in output_sequences:
            logger.debug(output_sequence)
            parent = os.path.dirname(output_sequence)
            dir, base = os.path.split(parent)
            try:
                _version, base = base.split('=')
            except ValueError:
                base = base
            rvs_output = os.path.join(dir, base)
            # ugly and duplicated... should be handled by someone else :
            rvs_output = rvs_output.replace('\\', '/').replace('//', '/').replace('/SYSTEM/RVS/REPO/', '/WORK/')
            logger.info('----PREPARING RENDER FOLDER--->', version)
            logger.info(' ', rvs_output)
            utils.ensure_folder_version_exists(rvs_output, version, messager)

    def submit(self):
        self.set_progress(1, 4, 'Computing Submit Commands')

        submitter = self._get_submitter()
        cmds = submitter.get_submit_cmds()

        bat_filename = self.get_log_filename()
        dir = os.path.dirname(bat_filename)
        if not os.path.exists(dir):
            os.makedirs(dir)
        with open(bat_filename, 'w') as fh:
            for cmd in cmds:
                fh.write(' '.join(cmd)+'\n')

        self.set_progress(2, 4, 'Preparing Render Folder')
        self._prepare_render_folders(submitter)

        self.set_progress(3, 4, 'Executing Batch File')

        bat_run_cmd = ('start', 'cmd', '/C', bat_filename) # use /K instead of /C to keep shell open
        try:
            retcode = subprocess.call(bat_run_cmd, shell=True)
            if retcode < 0:
                msg = 'Error submiting render (return code %r)' % (retcode,)
                self.on_error(msg)
                raise Exception('msg')
        except OSError as e:
            msg = "Execution failed: %r"%(e,)
            self.on_error(msg)
            raise Exception(msg)

        self.set_progress(4, 4, 'Submit done.')


class RenderJobs(Jobs):

    shot = flow.Parent(3)
    comp = flow.Parent(2)

    @classmethod
    def mapped_type(cls):
        return NukeSubmitJob

    def columns(self):
        return ['Date', 'User', 'Status', 'Progress', 'Version', 'Message']

    def rows(self):
        rows = super(RenderJobs, self).rows() # use super to have correct ordering
        ret = []
        for oid, infos in rows:
            ret.append((oid, infos))
            name = oid.rsplit('/',1)[-1] # UGGLY!!!! we should not assume that!
            job = self.get_mapped(name)
            infos['Version'] = job.settings.get_version()
        return ret


class SubmitNukeRenderActionSettings(NukeRenderSettings):

    _action = flow.Parent()

    def get_script(self):
        return self._action._parent.comp.script

    def get_shot(self):
        return self._action._parent.comp.shot


class SubmitRenderAction(RunJobAction):

    settings = flow.Child(SubmitNukeRenderActionSettings)

    def _configure_job(self, job, button):
        job.settings.update(self.settings)

    def _get_jobs(self, button):
        return self._parent.jobs

    def run_after_script_validation(self):
        self.settings.version.set_new_version()
        self.run('Script Validated')


class RenderChoices(flow.values.ChoiceValue):

    _comp = flow.Parent(2)

    def __init__(self, name, parent):
        super(RenderChoices, self).__init__(name, parent)
        self.folders = {}

    def choices(self):
        if not self.folders:
            self.folders.clear()
            renders = self._comp.render.history.mapped_names()
            if renders:
                first_render = self._comp.render.history.get_mapped(renders[0])
                content = first_render.content.mapped_names()
                for entry in content:
                    self.folders[first_render.content.get_mapped(entry).basename.get()] \
                        = first_render.content.get_mapped(entry)
        return self.folders.keys()

    def get_folder_to_open(self):
        try:
            return self.folders[self.get()]
        except KeyError:
            return None


class OpenRender(flow.Action):

    _comp = flow.Parent()
    folder = flow.Param("", RenderChoices)

    CANCEL_BTN = 'Cancel'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        content = self.folder.choices()
        if content:
            self.message.set("Choose a folder:")
            return [self.CANCEL_BTN, 'PDPlayer']
        self.message.set("No folder to open :(...")
        return [self.CANCEL_BTN]

    def run(self, button):
        if button == self.CANCEL_BTN:
            return self.get_result()
        folder_to_open = self.folder.get_folder_to_open()
        if folder_to_open:
            return folder_to_open.pd_player.run("")
        else:
            self.message.set("Please choose a folder")
            return self.get_result(close=False)

class RenderJobsGroup(flow.Object):

    ICON = 'smedge'

    comp = flow.Parent()

    submit = flow.Child(SubmitRenderAction)
    jobs = flow.Child(RenderJobs).ui(sort_by="Date", sort_order="desc")


class OnValidateParams(flow.Object):

    ICON = 'rvs_valid'

    submit_render = flow.Param(True).ui(editor='bool')


class CompRenderedSequences(Browser):

    comp = flow.Parent()

    def get_root_path(self):
        mapped_items = self.comp.layers.mapped_items()
        if mapped_items:
            return mapped_items[0].get_version_path(version='VALID')
        return self.comp.layers.path()


class CompRenderLayer(RenderLayer):

    @classmethod
    def get_layer_folder_prefix_for_shot(cls, shot):
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()

        return film_name + '_' + seq_name + '_' + shot_name + '-comp-Render_'

    def get_extension(self):
        return self.render.muster_render_jobs.submit.sequence_settings.extension.resolved()


class ImportVersion(flow.Action):
    comp = flow.Parent(2)
    layers = flow.Parent()

    CANCEL, OK, CONFIRM = "Cancel", 'Run', "Shut'up ! I know what I'm doing, Bitch !"

    def __init__(self, parent, name):
        super(ImportVersion, self).__init__(parent, name)
        self.locked_layer = ''

    def version_path(self):
        raise NotImplementedError

    def needs_dialog(self):
        self.locked_layer = ''
        last_version = self.version_path()
        if not last_version or not os.path.exists(last_version):
            return True
        for layer in os.listdir(last_version):
            try:
                layer = self.layers.get_mapped(layer)
                if self.layers.get_mapped(layer).locked_by.get():
                    self.locked_layer = self.layers.get_mapped(layer).name()
                    return True
            except flow.MappedNameError:
                pass
        return False

    def get_buttons(self):
        last_version = self.version_path()
        if not last_version or not os.path.exists(last_version):
            self.message.set("Cannot find a valid version.")
            return [self.CANCEL]
        if self.locked_layer:
            self.message.set("%r is locked, the work will be overwritten. Continue anyway ?")
            return [self.CANCEL, self.CONFIRM]
        return [self.CANCEL,self.OK]

    def run(self, button):
        if button != self.CANCEL:
            import shutil

            version_path = self.version_path()
            prefix = CompRenderLayer.get_layer_folder_prefix_for_layers(self.layers)
            for layer in os.listdir(version_path):
                old_layer_path = os.path.join(version_path, layer)
                new_layer_path = os.path.join(self.layers.path(), prefix + 'Render_' + layer)
                try:
                    os.makedirs(new_layer_path)
                except OSError:
                    pass
                for file in os.listdir(old_layer_path):
                    src = os.path.join(old_layer_path, file)
                    if os.path.isfile(src):
                        dst = os.path.join(new_layer_path, os.path.basename(src))
                        shutil.copyfile(src, dst)
            self.layers.touch()


class ImportLastValid(ImportVersion):

    def version_path(self):
        path = self.comp.layers.get_mapped('Render').get_valid_filename()
        return path


class ImportLastVersion(ImportVersion):

    def __init__(self, parent, name):
        super(ImportLastVersion, self).__init__(parent, name)
        self.versions_cache = []
        self._version_path = ''

    def update_version_cache(self):
        render = self.comp.layers.get_mapped('Render')
        self.versions_cache = render.get_client().get_entries(True, None)
        if self.versions_cache:
            self._version_path = render._get_at(self.versions_cache[0].vers[-1], None)
        else:
            self._version_path = ''

    def version_path(self):
        if not self.versions_cache:
            self.update_version_cache()
        return self._version_path


class CompRenderLayers(RenderLayers):

    shot = flow.Parent(2)
    comp = flow.Parent()

    # import_last_valid = flow.Child(ImportLastValid).ui(label="Import Last Validated Render")
    # import_last_version = flow.Child(ImportLastVersion).ui(label="Import Last Render Version")

    @classmethod
    def mapped_type(cls):
        return CompRenderLayer

    def mapped_names(self, page_num=0, page_size=None):
        path = self.path()
        if not os.path.isdir(path):
            return []

        prefix = CompRenderLayer.get_layer_folder_prefix_for_layers(self)
        prefix_len = len(prefix)
        lsd = [i for i in os.listdir(path) if os.path.isdir(os.path.join(path, i))]
        return [str(n)[prefix_len:] for n in lsd if n.startswith(prefix)]


class UpdateNukeRenderNodeNamesAction(flow.Action):

    _nrnnsv = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._nrnnsv.update_choices()

class ResetNukeRenderNodeNamesAction(flow.Action):

    _nrnnsv = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._nrnnsv.reset()


class AddNukeRenderNodeNameAction(flow.Action):

    _nrnnsv = flow.Parent()
    node_name = flow.SessionParam('')

    CANCEL = 'Cancel'
    ADD = 'Add'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.ADD]

    def run(self, button):
        if button == self.ADD:
            v = self.node_name.get().strip()
            if v:
                self._nrnnsv.add(v)
                self._nrnnsv.touch()
        return self.get_result()


class NukeRenderNodeNamesSettingsValue(flow.values.MultiChoiceValue):

    STRICT_CHOICES = False

    _comp_task = flow.Parent(4)

    update_list = flow.Child(UpdateNukeRenderNodeNamesAction)
    reset_list = flow.Child(ResetNukeRenderNodeNamesAction).ui(label='Use Default')
    add_node_name = flow.Child(AddNukeRenderNodeNameAction)

    @classmethod
    def get_default(cls):
        return ['Out']

    def __init__(self, *args, **kwargs):
        super(NukeRenderNodeNamesSettingsValue, self).__init__(*args, **kwargs)
        self._choices = None

    def reset(self):
        self.set([])

    def choices(self):
        if self._choices is None:
            self.update_choices()
        return self._choices

    def update_choices(self):
        try:
            script = self._comp_task.script.filename.get()
        except AttributeError:
            return
        if os.path.isfile(script):
            with open(script, 'r') as fh:
                lines = fh.readlines()
            names = []
            store = False
            for line in lines:
                stripped = line.strip()
                if stripped.startswith('Write {'):
                    store = True
                    continue
                if stripped.startswith('name '):
                    if store:
                        names.append(stripped.split(' ', 1)[-1].strip())
                    store = False
            self._choices = names
        else:
            self._choices = []
        self.touch()


class NukeRenderSettingsGroup(muster_submit.SettingsGroup):

    render_node_names = flow.Param(
        NukeRenderNodeNamesSettingsValue.get_default(),
        NukeRenderNodeNamesSettingsValue
    )

    def reset(self):
        self.render_node_names.set(NukeRenderNodeNamesSettingsValue.get_default())

    def as_dict(self, namespace=None):
        if namespace is None:
            namespace = 'render'
        return self._with_namespace(namespace, dict(
            render_node_names=[ str(i) for i in self.render_node_names.get() ], # avoid unicodes !!!
        ))


class NukeJobSettingsGroup(muster_submit.JobSettingsGroup):

    pool = flow.Param('NUKE', muster_submit.PoolValue)

    def reset(self):
        super(NukeJobSettingsGroup, self).reset()
        self.pool.set('NUKE')


class GoToRenderSettingsAction(flow.Action):

    render = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self.render.submit.oid())


class CompSubmitAction(muster_submit.SubmitAction):

    job_settings = flow.Child(NukeJobSettingsGroup)
    render_settings = flow.Child(NukeRenderSettingsGroup)

    sequence_settings = flow.Child(muster_submit.SequenceSettingsGroup)

    sep = flow.Separator()
    version = flow.Param(muster_submit.SubmitVersion.DEFAULT, muster_submit.SubmitVersion)

    def __init__(self, parent, name):
        super(CompSubmitAction, self).__init__(parent, name)
        self.version.set_new_version()

    def get_buttons(self):
        self.message.set('Submit a compo job to Muster:')
        return [self.CANCEL, self.OK]

    def get_shot(self):
        return self._muster_group.render.shot

    def get_montage(self):
        return self.get_shot().montage

    def reset(self):
        self.job_settings.reset()
        self.render_settings.reset()
        self.sequence_settings.reset()
        self.version.reset()

    def as_dict(self):
        settings = dict(
            version=self.version.resolved()
        )
        settings.update(self.job_settings.as_dict('job'))
        settings.update(self.render_settings.as_dict('render'))
        settings.update(self.sequence_settings.as_dict('sequence'))
        return settings


class SubmitMusterAction(muster_submit.SubmitMusterAction):

    _muster_group = flow.Parent()

    def get_buttons(self):
        buttons = super(SubmitMusterAction, self).get_buttons()
        if 'render' in os.listdir(self._muster_group.comp.path()):
            self.message.set(self.message.get() + '\n<br><font color="orange">Warning a "render" folder exists, '
                                                  'this new render will be stored in</font> '
                                                  '<font color="#2085A2">"layers/&lt;shot_name&gt;-Render_&lt;layer_name&gt;"</font>'
                                                  '<font color="orange">, '
                                                  '<b>think to update references of polish or edith</b></font>')
        return buttons

    def run(self, button):
        if button == 'Submit':
            comp_path = self._muster_group.comp.path()
            if 'render' in os.listdir(comp_path):
                os.renames(os.path.join(comp_path, 'render'),
                           os.path.join(comp_path, 'OBSOLETE_render_please_use_the_layers_folder'))
        return super(SubmitMusterAction, self).run(button)


class CompMusterSubmit(muster_submit.MusterSubmitGroup):

    comp = flow.Parent()

    goto_settings = flow.Child(GoToRenderSettingsAction)
    submit = flow.Child(CompSubmitAction)

    def get_settings(self):
        return self.submit

    def get_settings_summary(self, settings_dict):
        if not settings_dict.get('render.render_node_names'):
            return '<font color=red>!!! MISSING WRITE NODE NAME !!!</font>'

    def get_setting_names_for_job_row(self):
        return ['version', 'render.render_node_names']

    def get_shot(self):
        return self.comp.shot

    def get_render_file_object(self):
        return self.comp.script

    def get_output_path(self):
        return self.comp.layers.path()

    def get_dept(self):
        return 'Comp'

    def get_default_extension(self):
        return self.get_shot().get_settings().compo_render.extension.get()

    def _submit_job(
            self, muster, project_name, project_tools_path, dept,
            script_object, vrak_object, output_path, maya_project_path,
            settings_dict
        ):
        version = settings_dict['version']
        render_node_names = settings_dict['render.render_node_names']
        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']
        image_extension = settings_dict['sequence.extension']
        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']

        env = script_object.nuke_edit.get_render_env()

        job_ids = muster.submit_nuke_job(
            dept, project_tools_path,
            script_object, output_path, version,
            render_node_names=render_node_names,
            first=first, last=last, step=step, image_extension=image_extension,
            env=env,
            pools=pools, priority=priority, packet_size=packet_size, paused=paused
        )
        self.comp.layers.touch()
        return job_ids

    def _sync_from_last_job(self, logger):
        if self.jobs.mapped_names():
            last_job = self.jobs.mapped_items()[-1]
            settings = last_job.settings.get()

            if not settings or 'render.render_node_names' not in settings:
                logger('Sync of ', self.oid(), ' failed, cannot find settings')
                return

            render_node_names = settings['render.render_node_names']

            extension = settings.get('sequence.extension')
            pools = settings.get('job.pool')
            priority = settings.get('job.priority')
            packet_size = settings.get('job.packet_size')
            paused = settings.get('job.paused')

            self.submit.job_settings.pool.set(pools)
            self.submit.job_settings.priority.set(priority)
            self.submit.job_settings.packet_size.set(packet_size)
            self.submit.job_settings.paused.set(paused)

            self.submit.render_settings.render_node_names.set(render_node_names)
            self.submit.sequence_settings.extension.set(extension)

            logger('Sync', self.oid(), 'Done')


class NukeShotTaskScript(NukeScript):

    _shot_task = flow.Parent()

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''

        task_name = self._shot_task.name()

        shot = self._shot_task.shot
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()
        return film_name+'_'+seq_name+'_'+shot_name+'-'+task_name+ext


class NukeToolActionScript(flow.Action):

    _comp = flow.Parent(2)

    def needs_dialog(self):
        return False

    def get_pyscript(self, func, *args, **kwargs):
        def_script, call_script = get_call_script(
            func,
            [], None, None,
            *args,
            **kwargs
        )
        return def_script+'\n'+call_script


def update_range(first, last):
    try:
        import nuke  # @UnresolvedImport
    except ImportError:
        raise
    nuke.root()['first_frame'].setValue(first)
    nuke.root()['last_frame'].setValue(last)


class UpdateRangeAction(NukeToolActionScript):

    def needs_dialog(self):
        return False

    def run(self, button):
        montage = self._comp.shot.montage
        try:
            update_range(montage.first.get(), montage.last.get())
        except ImportError:
            self.message.set("Please run it in nuke")
        return self.get_result(close=True)


def show_read_manager():
    from smks_studio.flow.organ.organ_procs.nuke import read_manager
    read_manager.show_panel()


class ShowReadManagerAction(NukeToolActionScript):

    def needs_dialog(self):
        return False

    def run(self, button):
        logger = logging.getLogger('kabaret.smks_studio.nuke')
        try:
            show_read_manager()
        except Exception, e:
            import traceback
            logger.error(traceback.format_exc())
        return self.get_result(close=True)


def nuke_supa_save(publish_action, publish_message_value, also_validate):
    try:
        import nuke  # @UnresolvedImport
    except ImportError:
        import traceback
        print 'Please run this in Nuke\nError:\n'
        traceback.print_exc()
        return

    try:
       nuke.scriptSave()
    except Exception as err:
        nuke.critical(
            'Something went wrong while saving:\n   %s\n\nPublish aborted. ' %err
        )
        return

    publish_message = publish_action.publish_message
    validate = publish_action.validate
    publish_message.set(publish_message_value)
    validate.set(also_validate)

    publish_action.run('Publish')


class SupaSaveAction(NukeToolActionScript):
    _comp_parent = flow.Parent(2)

    publish_message = flow.Param('').ui(editor='textarea', wrap=True, editable=True)
    validate = flow.Param(False).ui(editor='bool', editable=True)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Save you work!\nClick "Validate" to trigger pipeline actions.')
        return ['Run', 'Close']

    def _get_publish_action(self, ):
        return self._comp_parent.script.publish

    def run(self, button):
        if button == 'Close':
            return self.get_result(close=True)

        if button == 'Run':
            publish_action = self._get_publish_action()
            nuke_supa_save(publish_action, self.publish_message.get(), self.validate.get())
            return self.get_result(close=True)


class NukeContextTools(flow.Object):

    update_range = flow.Child(UpdateRangeAction)
    read_manager = flow.Child(ShowReadManagerAction)
    supa_save = flow.Child(SupaSaveAction)


class InitializeCompAction(flow.Action):
    SHOW_IN_PARENT_INLINE = False
    CANCEL_BTN = 'Cancel'

    _comp = flow.Parent()

    def get_buttons(self):
        return ['Sorry Dee...']

    def needs_dialog(self):
        if self._comp.script.exists.get():
            self.message.set('Compo Scene Already exists...\ndummy...')
            return True
        else:
            return False

    def run(self, button):
        if not self._comp.script.exists.get():
            self._comp.log.add_entry('Initialize', 'Running Compo scene initialization.')
            self._comp.script.add_to_reversion.run("")
            self._comp.script.touch()


class OpenNukeScriptAction(flow.Action):

    ICON = "nuke"
    SHOW_IN_PARENT_INLINE = True

    _comp_parent = flow.Parent()

    def needs_dialog(self):
        return self._comp_parent.script.nuke_edit.needs_dialog()

    def get_buttons(self):
        buttons = self._comp_parent.script.nuke_edit.get_buttons()
        self.message.set(self._comp_parent.script.nuke_edit.message.get())
        return buttons

    def run(self, button):
        return self._comp_parent.script.nuke_edit.run(button)


class Comp(ShotTask):

    open_comp = flow.Child(OpenNukeScriptAction).ui(default=True)

    script = flow.Child(NukeShotTaskScript)
    initialize = flow.Child(InitializeCompAction)
    on_validate_options = flow.Child(OnValidateParams)

    open_render = flow.Child(OpenRender)
    layers = flow.Child(CompRenderLayers)
    images = flow.Child(CompRenderedSequences)
    render_jobs = flow.Child(RenderJobsGroup).ui(hidden=True)
    muster_render_jobs = flow.Child(CompMusterSubmit).ui(hidden=False)

    tools = flow.Child(NukeContextTools).ui(hidden=True)

    log = flow.Child(EventLog).ui(hidden=True)

    def get_nuke_context(self):
        return self.tools
    
    def on_validate(self, rvs_file):
        if rvs_file == self.script:
            if self.on_validate_options.submit_render.get():
                self.log.add_entry('Validate Comp Script', 'Submitting Render')
            else:
                self.log.add_entry('Validate Comp Script', 'Submit not requested in on_validate_options, nothing to do...')
                return
            self.muster_render_jobs.do_submit()

    def summary(self):
        return self.script.summary()

    def _sync_with_disk(self, logger, recursive=False):
        self.muster_render_jobs._sync_from_last_job(logger)
