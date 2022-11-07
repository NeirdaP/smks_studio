"""
Compositing section
This section has been built around Nuke
"""

# lib imports

import os
import logging
import contextlib

import kabaret.flow as flow

from smks_kabaret.values.choices import SmksMultiChoice, FilterChoices, ClearChoices, \
    SelectAllChoices
from smks_kabaret.flow import SmksAction, SmksRelative

from .shot_task import ShotTask
from .render import RenderFolders, RenderFolder, RenderChoice, LayerChoice
from smks_studio.flow.common.event_log import EventLog
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.file.nuke import NukeScript
from smks_studio.flow.muster import submit as muster_submit
from ..settings import CompExtensionValue

# smks_studio.flow.organ imports
from smks_studio.flow.common.jobs.local_job import NukeLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.flow.common.action.nuke_client_actions import NukeContextTools, \
    NukeToolActionScript
from smks_studio.utils.flow_utils import OnValidateOptions, ActionMirror
from smks_studio.flow.common.file.versioning import PublishAll, VersionChoice


class CompInputChoices(flow.values.MultiChoiceValue):
    _nuke_script = flow.Parent(2)
    clear_selection = flow.Child(ClearChoices)
    select_all = flow.Child(SelectAllChoices)
    filter = flow.Child(FilterChoices).ui(label='Filter...')
    _filter = flow.SessionParam('')

    def __init__(self, parent, name):
        super(CompInputChoices, self).__init__(parent, name)
        self._choices = {}

    def clear(self):
        self.set([])
        self._choices = {}

    def choices(self):
        if not self._choices:
            self._choices.update(self._nuke_script.available_inputs())
        filter = str(self._filter.get())
        return sorted(key for key in self._choices.keys() if filter in key)

    def set(self, value):
        if self.STRICT_CHOICES:
            if not isinstance(value, list):
                value = [value]
            if not self._choices:
                self._choices.update(self._nuke_script.available_inputs())
            for v in value:
                if v not in self._choices:
                    raise ValueError(
                        'Invalid value %r. Should be one of %r' % (v, self._choices))
        super(flow.values.ChoiceValue, self).set(value)

    def get_inputs(self):
        if not self._choices:
            self.choices()
        return [self._choices[key] for key in self.get()]


class NukeWriteNodesChoices(SmksMultiChoice):
    """
    List of Write nodes to render
    """
    STRICT_CHOICES = False

    def __init__(self, *args, **kwargs):
        super(NukeWriteNodesChoices, self).__init__(*args, **kwargs)
        self._choices = []

    def reset(self):
        self.set([])

    def get_comp_scene(self):
        raise NotImplementedError()

    def update_choices_from_scene(self):
        script = self.get_comp_scene().get_direct_read_path()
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

    def unfiltered_choices(self):
        try:
            import nuke
        except ImportError:
            if not self._choices:
                self.update_choices_from_scene()
            choices = self._choices
        else:
            choices = [node.name() for node in nuke.allNodes("Write")]
        return choices


class CompTemplateChoices(flow.values.ChoiceValue):

    def choices(self):

        choices = ["None"]
        for t in self.root().project().nuke_templates.mapped_names():
            choices.append(t)

        return choices

    def get_template(self):
        name = self.get()
        if name == "None":
            return None

        return self.root().project().nuke_templates.get_mapped(name)


class CompSubmitRenderChoice(flow.values.ChoiceValue):

    NONE, MUSTER, LOCAL = "Do Not Submit", "Muster", "LOCAL"
    CHOICES = [MUSTER, LOCAL, NONE]
    DEFAULT = MUSTER


class OnValidateParams(OnValidateOptions):
    ICON = 'rvs_valid'

    submit_render = flow.Param(CompSubmitRenderChoice.DEFAULT, CompSubmitRenderChoice)


class CompRenderedSequences(Browser):
    comp = flow.Parent()

    def get_root_path(self):
        mapped_items = self.comp.layers.mapped_items()
        if mapped_items:
            return mapped_items[0].get_version_path(version='VALID')
        return self.comp.layers.path()


class CompRenderFolder(RenderFolder):

    _comp = flow.Parent(2)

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

    def get_render_source(self):
        return self._comp.script


class ImportVersion(flow.Action):
    """
    Utils for transition from Rerversionned Layers folder to Rerversionned Layer
    """
    comp = flow.Parent(2)
    layers = flow.Parent()

    CANCEL, OK, CONFIRM = "Cancel", 'Run', "Shut'up ! I know what I'm doing, Bitch !"

    def __init__(self, parent, name):
        super(ImportVersion, self).__init__(parent, name)
        raise DeprecationWarning("No more valid.")


class ImportLastValid(ImportVersion):

    def __init__(self, parent, name):
        super(ImportLastValid, self).__init__(parent, name)
        raise DeprecationWarning("No more valid.")


class ImportLastVersion(ImportVersion):

    def __init__(self, parent, name):
        super(ImportLastVersion, self).__init__(parent, name)
        raise DeprecationWarning("No more valid.")


class CompRenderFolders(RenderFolders):
    _comp = flow.Parent()

    # import_last_valid = flow.Child(ImportLastValid).ui(label="Import Last Validated Render")
    # import_last_version = flow.Child(ImportLastVersion).ui(label="Import Last Render Version")

    @classmethod
    def mapped_type(cls):
        return CompRenderFolder

    def get_working_file(self):
        return self._comp.script

    def update_products(self, render_layer_folder):
        logging.getLogger("kabaret.smks_studio.comp").debug(
            "Updating products data of %s" % render_layer_folder.name())
        render_layer_folder.update_products_list()
        logging.getLogger("kabaret.smks_studio.comp").debug(
            "Updating BAB with %s" % render_layer_folder.oid())
        self._comp.shot.sequence.update_bab()

    def on_validate(self, render_layer_folder):
        import threading
        import time

        threading.Thread(target=self.update_products, args=(render_layer_folder,)).start()
        time.sleep(2)


class UpdateNukeRenderNodeNamesAction(flow.Action):
    _node_names_value = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._node_names_value.update_choices()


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


class NukeRenderNodeNamesSettingsValue(NukeWriteNodesChoices):
    _comp_task = flow.Parent(4)
    
    def get_comp_scene(self):
        return self._comp_task.script


class NukeRenderSettingsGroup(muster_submit.SettingsGroup):
    render_node_names = flow.Param(
        [],
        NukeRenderNodeNamesSettingsValue
    )
    
    def __init__(self, parent, name):
        super(NukeRenderSettingsGroup, self).__init__(parent, name)
        if not self.render_node_names.get():
            self.render_node_names.set(self.render_node_names.unfiltered_choices())

    def reset(self):
        self.render_node_names.set(self.render_node_names.unfiltered_choices())

    def as_dict(self, namespace=None):
        if namespace is None:
            namespace = 'render'
        return self._with_namespace(namespace, dict(
            render_node_names=[str(i) for i in self.render_node_names.get()],  # avoid unicodes !!!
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


class ImageSettingsGroup(muster_submit.ImageSettingsGroup):
    frame_rate = flow.Param('', muster_submit.ImageSettingsGroup.frame_rate.related_type).ui(
        hidden=True
    )


class CompExtensionSettingsValue(muster_submit.SettingValue, CompExtensionValue):

    def choices(self):
        return [''] + super(CompExtensionSettingsValue, self).choices()

    def get_default_value(self):
        return self.get_muster_group().get_default_extension()


class CompSequenceSettings(muster_submit.SequenceSettingsGroup):
    extension = flow.Param('', CompExtensionSettingsValue).ui(
        placeholder='Film settings by default'
    )

    set_default = flow.Child(muster_submit.SetDefaultValueAction)

    def parameters(self):
        return dict([
            (self.first.name(), self.first),
            (self.last.name(), self.last),
            (self.step.name(), self.step),
            (self.extension.name(), self.extension),
        ])


class CompVersionChoice(VersionChoice):
    _comp = flow.Parent(3)

    def get_muster_group(self):
        return self._parent.get_muster_group()

    def set_new_version(self):
        self.reset()

    def resolved(self):
        version = self.get_version()
        if version not in self._versions:
            # if new version it will be added with the submission
            self._versions.insert(0, version)
        return version

    def choices(self):
        render_folders = self._comp.layers
        versions = set()
        for folder in render_folders.mapped_items():
            versions.update(folder.get_versions())
        return [self.get_default_value()] + sorted(versions, reverse=True)

    def compute_new_version(self):
        import re

        render_folders = self._comp.layers
        versions = set()
        for folder in render_folders.mapped_items():
            versions.update(folder.get_versions())

        if versions:
            matcher = re.compile(r'(\d+)')
            for version in sorted(versions, reverse=True):
                try:
                    version_number = int(matcher.findall(version)[0])
                except:
                    continue
                else:
                    return matcher.sub("%03d" % (version_number+1), version)
        return "V001"

    def get_version(self):
        if not self._versions:
            self._get_versions()
        value = self.get()

        if value not in self._versions:
            if self.ALLOW_NEW_VERSION:
                value = self.compute_new_version()
            else:
                value = self._versions[0]

        if '(' in value:
            return value.split('(', 1)[0].strip()
        return value

    def get_versionable(self):
        return self._comp.layers


class CompSubmitAction(muster_submit.SubmitAction):
    """
This action send a Muster Job configured for running a Nuke Rendering
You can change the following Job parameters:
 * Muster Job Generic Parameters such as priority or Packet Size
 * Nuke Render Parameters, you can define which outputs must be rendered
 * Sequence Settings which override the shot info such as start and end frame
 * Image Settings which  override the sequence format such as the resolution
    """

    job_settings = flow.Child(NukeJobSettingsGroup)
    render_settings = flow.Child(NukeRenderSettingsGroup)

    sequence_settings = flow.Child(CompSequenceSettings)
    image_settings = flow.Child(ImageSettingsGroup)

    sep = flow.Separator()
    version = flow.Param(muster_submit.SubmitVersion.get_default_value(), CompVersionChoice)

    def __init__(self, parent, name):
        super(CompSubmitAction, self).__init__(parent, name)
        self.version.set_new_version()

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

    @contextlib.contextmanager
    def configure_draft(self):
        """
        Context which override render settings for configuring a draft render
        for instance, it configure steps to render only 1/10 frames
        The context should restore the configuration before quitting
        """
        current_job = self.job_settings.values()
        current_seq = self.sequence_settings.values()
        self.sequence_settings.step.set(max(int(self.sequence_settings.duration() * 0.1), 1))
        self.job_settings.packet_size.set(1)
        error = None
        try:
            yield
        except Exception as e:
            error = e
        finally:
            self.job_settings.set_dict(current_job)
            self.sequence_settings.set_dict(current_seq)
        if error:
            raise error


class CompMusterSubmit(muster_submit.MusterSubmitGroup):
    comp = flow.Parent()

    goto_settings = flow.Child(GoToRenderSettingsAction)
    submit = flow.Child(CompSubmitAction)

    def get_settings(self):
        return self.submit

    def get_image_settings(self):
        return self.comp.shot.sequence.film.get_settings().image

    def get_settings_summary(self, settings_dict):
        if not settings_dict.get('render.render_node_names'):
            return '<font color=red>!!! MISSING WRITE NODE NAME !!!</font>'

    def get_setting_names_for_job_row(self):
        return ['version', 'render.render_node_names']

    def get_shot(self):
        return self.comp.shot

    def get_render_file_object(self):
        return self.comp.script

    def get_render_folders(self):
        return self.comp.layers

    def get_dept(self):
        return 'Comp'

    def get_default_extension(self):
        return self.get_shot().get_settings().compo_render.extension.get()

    def get_environment(self, scene_object):
        return scene_object.nuke_edit.get_environment()

    def get_project_path(self):
        return ''

    def _submit_job(
            self, muster, project_name, project_tools_path, dept,
            script_object, vrak_object, render_folders, project_path,
            settings_dict, environment, muster_template_params, inherit_previous_render
    ):
        from smks_studio.flow.muster import Muster

        version = settings_dict['version']
        render_node_names = settings_dict['render.render_node_names']
        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']
        image_extension = settings_dict['sequence.extension']
        width = settings_dict['image.width']
        height = settings_dict['image.height']
        color_space = settings_dict['image.color_space']
        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']

        template_id = int(environment.muster_template.get_template_id())

        job_ids = muster.submit_nuke_job(
            template_id, dept, project_tools_path,
            script_object, render_folders, version,
            render_node_names=render_node_names,
            first=first, last=last, step=step, image_extension=image_extension,
            width=width, height=height, color_space=color_space, environment=environment,
            template_params=muster_template_params,
            pools=pools, priority=priority, packet_size=packet_size, paused=paused, all_in_one=False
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


class InitializeCompAction(RunJobAction):
    ICON = 'init-file'
    CANCEL, FORCE = 'Sorry Dee and Steeve...', 'Nobody care ! Override !'

    inputs = flow.Param([], CompInputChoices)
    templates = flow.Param("None", CompTemplateChoices)
    _scene = flow.Parent()
    _comp = flow.Parent(2)

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        if os.path.exists(self._comp.script.path()):
            self.set_warning_message('Compo Scene Already exists !', "Override ?")
        return True

    def _get_jobs(self, button):
        return self._comp.init_jobs

    def get_buttons(self):
        if os.path.exists(self._comp.script.path()):
            return [self.CANCEL, self.FORCE]
        else:
            return super(InitializeCompAction, self).get_buttons()

    def _configure_job(self, job, button):
        job.inputs.set(self.inputs.get())
        job.templates.set(self.templates.get())
        job.reset.set(True)
        self._get_jobs(button)._added_layers.set(self.inputs.get())

    def run(self, button):
        if button is self.CANCEL:
            return
        super(InitializeCompAction, self).run(button)


class AddInputChoices(CompInputChoices):
    _run_action = flow.Parent()

    _show_existing = flow.Param(False)

    def choices(self):
        choices = super(AddInputChoices, self).choices()
        if not self._show_existing.get():
            jobs = self._run_action._get_jobs('')
            for layer in jobs._added_layers.get():
                if layer in choices:
                    choices.remove(layer)
        return choices


class AddInputInCompAction(InitializeCompAction):
    inputs = flow.Param([], AddInputChoices)

    CANCEL, OK = 'Cancel', 'Add Inputs'
    templates = flow.Param().ui(hidden=True)

    def get_buttons(self):
        result = super(AddInputInCompAction, self).get_buttons()

        self.message.set("Add new read nodes:")
        return result

    def _configure_job(self, job, button):
        job.inputs.set(self.inputs.get())
        job.reset.set(False)
        added_layers = self._get_jobs(button)._added_layers.get()
        added_layers = added_layers + self.inputs.get()
        self._get_jobs(button)._added_layers.set(added_layers)


class NukeShotTaskScript(NukeScript):
    _shot_task = flow.Parent()

    initialize = flow.Child(InitializeCompAction)
    add_input = flow.Child(AddInputInCompAction)

    def get_on_validate_options(self):
        return self._shot_task.on_validate_options

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''

        task_name = self._shot_task.name()

        shot = self._shot_task.shot
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()
        return film_name + '_' + seq_name + '_' + shot_name + '-' + task_name + ext

    def local_dependencies_path(self):
        dirname = os.path.dirname(self.local_file.get())
        dirname = os.path.dirname(dirname)
        return os.path.join(os.path.dirname(dirname), "__dependencies__")

    def available_inputs(self):
        shot = self._shot_task.shot
        return shot.lighting.layers.products(update=True)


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
    from smks_studio.flow.common.dcc_scripts.nuke import read_manager
    read_manager.show_panel()


class ShowReadManagerAction(NukeToolActionScript):

    def needs_dialog(self):
        return False

    def run(self, button):
        logger = logging.getLogger('kabaret.smks_studio.nuke')
        try:
            show_read_manager()
        except Exception as e:
            logger.error(str(e))
        return self.get_result(close=True)


class NukeLocalRenderFromNukeGUIAction(SmksAction):
    """
    Create a new version of the render folder and render all frames in this nuke instance.
    You can choose the Write nodes to render. It will publish the nuke file before
    rendering if possible.
    """

    _comp = flow.Parent(2)

    validate_scene = flow.BoolParam(True)  # type: flow.values.BoolValue

    nodes = flow.Param([], NukeWriteNodesChoices)  # type: NukeWriteNodesChoices
    version = flow.Param(CompVersionChoice.get_default_value(), CompVersionChoice)  # type: CompVersionChoice

    DEFAULT_MESSAGE = "Create or use a version of the render folder and render " \
                      "all frames in this nuke instance. It will publish" \
                      "the nuke script too."

    OK = "Render"
    
    def get_buttons(self):
        if not self.nodes.get():
            self.nodes.set(self.nodes.unfiltered_choices())
        return super(NukeLocalRenderFromNukeGUIAction, self).get_buttons()

    def run(self, button):
        import nuke
        if button == self.CANCEL:
            return

        script_object = self._comp.script  # type: NukeScript

        if nuke.root().modified():
            nuke.scriptSave()

        # Set the version on the files we render:
        if script_object.can_publish()[0]:
            script_object.do_publish("Publish before rendering", self.validate_scene.get())

        start, end = self._comp.get_shot().get_montage().get_range()

        script_object.render_local(
            self._comp.layers, self.nodes.get(), start, end, self.version.get_version()
        )


class NukeRenderLocalJob(NukeLocalJob):
    """
    Run a nuke process to render images in the user machine rather than submitting
    a job in dispatcher
    """

    _comp = flow.Parent(2)

    nodes = flow.Param([], NukeWriteNodesChoices)  # type: NukeWriteNodesChoices
    version = flow.Param("")

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.nuke import utils
        worker.set_log_filename(self.get_log_filename())

        script_object = self._comp.script  # type: NukeScript

        read_path = script_object.get_direct_read_path()

        worker.message("Opening {}".format(read_path))
        utils.open_scene(script_object.get_direct_read_path())

        start, end = self._comp.get_shot().get_montage().get_range()

        def progress_visitor(step, max_steps):
            worker.set_progress(step, max_steps, "Rendering...")

        script_object.render_local(
            self._comp.layers, self.nodes.get(), start, end, self.version.get(),
            progression_visitor=progress_visitor
        )


class RenderJobWriteNodesChoices(NukeWriteNodesChoices):
    """
    List of Write nodes to render
    """
    _comp_task = flow.Parent(3)

    def get_comp_scene(self):
        return self._comp_task.script


class SubmitNukeLocalRenderJob(RunJobAction):
    """
    Submit a nuke job which render images in the user machine rather than submitting
    a job in dispatcher
    """

    _comp = flow.Parent(2)
    _jobs = flow.Parent()

    nodes = flow.Param([], RenderJobWriteNodesChoices)  # type: RenderJobWriteNodesChoices
    version = flow.Param(CompVersionChoice.get_default_value(), CompVersionChoice)  # type: CompVersionChoice

    DEFAULT_MESSAGE = "Submit a local render:"

    def _configure_job(self, job, button):
        job.nodes.set(self.nodes.get())
        job.version.set(self.version.get_version())

    def _get_jobs(self, button):
        return self._jobs

    def get_buttons(self):
        if not self.nodes.get():
            self.nodes.set(self.nodes.unfiltered_choices())
        return super(SubmitNukeLocalRenderJob, self).get_buttons()


class NukeRenderLocalJobs(SingleRunningJobs):

    submit = flow.Child(SubmitNukeLocalRenderJob)  # type: SubmitNukeLocalRenderJob

    @classmethod
    def mapped_type(cls):
        return NukeRenderLocalJob


class CompContextTools(NukeContextTools):
    update_range = flow.Child(UpdateRangeAction)
    read_manager = flow.Child(ShowReadManagerAction)
    local_render = flow.Child(NukeLocalRenderFromNukeGUIAction)\
        .ui(label="Render...")  # type: NukeLocalRenderFromNukeGUIAction


class InitCompJob(NukeLocalJob):
    """
    Initialize Nuke Scene
    """
    inputs = flow.Param([], CompInputChoices).ui(editable=False)
    templates = flow.Param("None", CompTemplateChoices)
    reset = flow.Param(False).ui(editor='bool', editable=False)

    _comp = flow.Parent(2)
    _shot = flow.Parent(3)
    _sequence = flow.Parent(5)
    _film = flow.Parent(7)

    def set_ocio_config(self, worker, nuke, image_settings):
        color_config = image_settings.get("ocio_config_file")
        if not color_config or not os.path.exists(color_config):
            return

        nuke.root()["colorManagement"].setValue("OCIO")
        if not os.getenv("OCIO"):
            nuke.root()["OCIO_config"].setValue("custom")
            nuke.root()["customOCIOConfigPath"].setValue(color_config.replace('\\', '/'))

        worker.message("OCIO Config: %r %r" %
                       (image_settings.get("rendering_color_space"),
                        image_settings.get("monitor_color_space")))
        nuke.root()["workingSpaceLUT"].setValue(
            "ACES/" + image_settings.get("rendering_color_space"))
        nuke.root()["monitorLut"].setValue("ACES/" + image_settings.get("monitor_color_space"))
        nuke.root()["int8Lut"].setValue("Utility - sRGB - Texture")
        nuke.root()["int16Lut"].setValue("ACES/" + image_settings.get("rendering_color_space"))
        nuke.root()["floatLut"].setValue("ACES/" + image_settings.get("rendering_color_space"))

    def create_read_nodes(self, worker, nuke, nodes, group_label, x, y, width, height, margins,
                          group_color=None, font_size=None):
        from smks_studio.utils import color

        backdrop = nuke.createNode('BackdropNode')
        backdrop['label'].setValue(group_label)
        backdrop['xpos'].setValue(x - margins[0] * 2)
        backdrop['ypos'].setValue(y)
        if font_size:
            backdrop['note_font_size'].setValue(font_size)
        if group_color:
            backdrop['tile_color'].setValue(color.hex_from_rgb(group_color))

        w = margins[0] * 4
        h = 0
        y = y + margins[1] + font_size
        for node in nodes:
            node['xpos'].setValue(x)
            node['ypos'].setValue(y)
            offset = (node.screenWidth() or width) + margins[0]
            x = x + offset
            w = w + offset
            h = max(height, (node.screenHeight() or height))
        backdrop['bdwidth'].setValue(w)
        backdrop['bdheight'].setValue(h + margins[1] * 2 + font_size)
        y = backdrop.ypos() + backdrop['bdheight'].getValue() + margins[1]
        return x, y

    def run_job(self, worker):
        # do what you want to get the value of parameters:
        import nuke  # @UnresolvedImport
        import os

        from smks_studio.flow.common.dcc_scripts.nuke.smks_nodes import configure_write_node
        from smks_studio.flow.common.dcc_scripts.nuke import utils

        comp = self._comp.script
        comp_script = comp.path().replace('\\', '/')

        template = self.templates.get_template()
        read_file_patterns = self.get_read_file_patterns()
        image_settings = self.get_image_settings()
        reset = self.reset.get()
        first = int(self._shot.montage.first.get())
        last = int(self._shot.montage.last.get())

        NB_STEPS = 4
        default_width = 80  # cannot get real width due to batch mode
        default_height = 80  # cannot get real height due to batch mode

        worker.set_progress(0, NB_STEPS, 'Initializing Compo.')

        if os.path.exists(comp_script) and not reset:
            nuke.scriptOpen(comp_script)
        else:
            try:
                os.makedirs(os.path.dirname(comp_script))
            except OSError:
                pass
            nuke.scriptSave(comp_script)
            comp.add_to_versioning()

        self.set_ocio_config(worker, nuke, image_settings)

        project_format = '%d %d project_format' % (
        image_settings.get("width"), image_settings.get("height"))
        nuke.addFormat(project_format)
        nuke.root()["format"].setValue("project_format")

        nodes = dict()
        all_nodes = nuke.allNodes("Read")

        origin_x, origin_y = 0, 0
        shots_start_frame = self._comp.get_settings().global_settings.shots_start_frame.get()
        if all_nodes:
            origin_x = min(node['xpos'].getValue() for node in all_nodes) + default_width
            origin_y = max(node['ypos'].getValue() for node in all_nodes) + default_height * 2

        if shots_start_frame:
            last = shots_start_frame + last - first
            first = shots_start_frame

        nuke.root()["first_frame"].setValue(first)
        nuke.root()["last_frame"].setValue(last)
        if read_file_patterns:
            for key, patterns in read_file_patterns.items():
                created_nodes = []
                for pattern in patterns:
                    worker.message("Add Read Node %r" % pattern)
                    r = nuke.nodes.Read(file=pattern)
                    r['first'].setValue(first)
                    r['last'].setValue(last)
                    created_nodes.append(r)
                nodes[key] = created_nodes
            x, y = origin_x, origin_y
            margins = (10, 20)

            font_size = 32
            for i, item in enumerate(nodes.items()):
                key, nodes_list = item
                x = origin_x
                key = key.replace('_', ' ')
                r, g, b = 20, 30, 125
                if len(key) > 3:
                    r, g, b = 30 + ord(key[-1]) * 2 % 150, \
                              60 + ord(key[i - 4]) * 3 % 150, \
                              90 + ord(key[i - 6]) * 4 % 150

                x, y = self.create_read_nodes(worker, nuke, nodes_list, key, x, y,
                                              default_width, default_height, margins,
                                              (r, g, b), font_size)

            if not nuke.toNode("Out"):
                w = nuke.nodes.Write(name="Out")
                configure_write_node(w)
                v = nuke.nodes.Viewer(name="Viewer")
                v.setInput(0, w)
                w.setInput(0, list(nodes.values())[-1][-1])
                w['ypos'].setValue(y + margins[0] * 4)
                v['ypos'].setValue(y + margins[1] * 8)
        else:
            worker.message("No valid layer found")
            if not nuke.toNode("Out"):
                w = nuke.nodes.Write(name="Out")
                configure_write_node(w)
                nuke.nodes.Viewer(name="Viewer")

        worker.set_progress(1, NB_STEPS, 'Importing Template.')
        if template:
            if template.path_exists():
                utils.import_template(template_path=template.path(),
                                      shot=self._shot,
                                      sequence=self._sequence,
                                      film=self._film)

        worker.set_progress(2, NB_STEPS, 'Save Compo %r' % comp_script)
        nuke.scriptSave(comp_script.replace('\\', '/'))
        worker.set_progress(3, NB_STEPS, 'Publishing Compo {}'.format(comp_script))
        self._comp.script.do_publish('Nuke Comp Initialized')
        worker.set_progress(4, NB_STEPS, 'Done.')
        worker.action.handle_job_ended()

    def handle_job_ended(self):
        self._comp.touch()

    def get_comp_script(self):
        return self._comp.script.path()

    def get_image_settings(self):
        return self._comp.get_image_settings().as_dict()

    def get_read_file_patterns(self):
        result = dict()
        for info in self.inputs.get_inputs():
            frame_path = info[1]
            image = frame_path.rsplit('.', 3)
            if len(image) < 3:
                continue
            base = '.'.join(image[:-2])
            pattern = '.'.join([base, '#' * len(image[-2]), image[-1]]).replace('\\', '/')
            name = info[0].split('.', 1)[0]
            result[name] = result.get(name, []) + [pattern]
        return result


class InitializeJobs(SingleRunningJobs):
    _comp = flow.Parent()
    _added_layers = flow.Param([])

    @classmethod
    def mapped_type(cls):
        return InitCompJob

    def available_inputs(self):
        return self._comp.script.available_inputs()


class OpenNukeScriptAction(flow.Action):
    ICON = "nuke"
    SHOW_IN_PARENT_INLINE = True

    _comp_parent = flow.Parent()

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return self._comp_parent.script.nuke_edit.needs_dialog()

    def get_buttons(self):
        buttons = self._comp_parent.script.nuke_edit.get_buttons()
        self.message.set(self._comp_parent.script.nuke_edit.message.get())
        return buttons

    def run(self, button):
        return self._comp_parent.script.nuke_edit.run(button)


class OpenRenderShortcut(ActionMirror):
    ICON = 'pdplayer'

    _comp = flow.Parent()

    folder = flow.Param("", RenderChoice).watched(True)
    layer = flow.Param("", LayerChoice)

    def __init__(self, parent, name):
        super(OpenRenderShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._comp.layers.open_render)

    def get_buttons(self):
        buttons = super(OpenRenderShortcut, self).get_buttons()
        self.folder.set(self._mirrored.folder.get())
        self.layer.set(self._mirrored.layer.get())
        return buttons

    def child_value_changed(self, child_value):
        if child_value is self.folder:
            self.layer.refresh()
            self.layer.touch()
        else:
            super(OpenRenderShortcut, self).child_value_changed(child_value)

    def get_layers(self):
        return self._comp.layers

    def run(self, button):
        self._mirrored.folder.set(self.folder.get())
        self._mirrored.layer.set(self.layer.get())
        return super(OpenRenderShortcut, self).run(button)


class SubmitMusterShortcut(ActionMirror):
    ICON = 'muster8'

    _comp = flow.Parent()

    def __init__(self, parent, name):
        super(SubmitMusterShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._comp.muster_render_jobs.submit)


class ChoicesMirror(flow.values.MultiChoiceValue):
    _comp = flow.Parent(2)

    def __init__(self, parent, name):
        super(ChoicesMirror, self).__init__(parent, name)
        self._mirrored = self._comp.script.initialize.inputs
        self.set(self._comp.script.initialize.inputs.get())

    def choices(self):
        return self._mirrored.choices()


class TemplateChoicesMirror(flow.values.ChoiceValue):
    _comp = flow.Parent(2)

    def __init__(self, parent, name):
        super(TemplateChoicesMirror, self).__init__(parent, name)
        self._mirrored = self._comp.script.initialize.templates
        self.set(self._comp.script.initialize.templates.get())

    def choices(self):
        return self._mirrored.choices()


class InitNukeScriptShortcut(ActionMirror):
    ICON = 'nuke'

    _comp = flow.Parent()

    inputs = flow.Param([], ChoicesMirror)
    templates = flow.Param("None", TemplateChoicesMirror)

    def __init__(self, parent, name):
        super(InitNukeScriptShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._comp.script.initialize)

    def needs_dialog(self):
        return True


class Comp(ShotTask):
    """
    The Comp section manage Nuke Script file.
    You can initialize the script with the action Initialize which will make an empty script
    """

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/compositing"
    ICON = 'compo'

    init_comp = flow.Child(InitNukeScriptShortcut).ui(hidden=True)
    open_comp = flow.Child(OpenNukeScriptAction).ui(hidden=True)
    open_render = flow.Child(OpenRenderShortcut).ui(hidden=True)

    script = flow.Child(NukeShotTaskScript)
    init_jobs = flow.Child(InitializeJobs).ui(hidden=True)

    # You can activate the automatic muster submit on validation
    on_validate_options = flow.Child(OnValidateParams)  # type: OnValidateParams

    layers = flow.Child(CompRenderFolders).ui(expanded=False)
    publish = flow.Child(PublishAll)

    submit = SmksRelative(default_type=flow.Action).ui(label="Submit Muster...")
    submit_local = SmksRelative(default_type=flow.Action).ui(label="Submit Local...")

    muster_render_jobs = flow.Child(CompMusterSubmit)  # type: CompMusterSubmit
    local_render_jobs = flow.Child(NukeRenderLocalJobs)  # type: NukeRenderLocalJobs

    tools = flow.Child(CompContextTools).ui(hidden=True)

    def get_nuke_context(self):
        return self.tools

    def get_child_relative_oid(self, relation):
        if relation is Comp.submit:
            return self.muster_render_jobs.submit.oid()
        if relation is Comp.submit_local:
            return self.local_render_jobs.submit.oid()
        # return super(Comp, self).get_child_relative_oid(relation)

    def on_validate(self, rvs_file):
        if rvs_file is self.script:
            submit_type = self.on_validate_options.submit_render.get()
            if submit_type == CompSubmitRenderChoice.MUSTER:
                return flow.Action.get_result(next_action=self.muster_render_jobs.submit.oid())
            if submit_type == CompSubmitRenderChoice.LOCAL:
                return flow.Action.get_result(next_action=self.local_render_jobs.submit.oid())

    def summary(self):
        summary = self.script.summary()
        jobs_summary = self.init_jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary

    def _sync_with_disk(self, logger, recursive=False):
        self.muster_render_jobs._sync_from_last_job(logger)

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.FX]

    def get_work_file(self):
        return self.script

    def products_names(self):
        return self.layers.products_names()

    def products(self, update=False):
        return self.layers.products(update=update)
