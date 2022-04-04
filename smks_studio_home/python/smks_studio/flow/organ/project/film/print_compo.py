"""
Compositing section
This section has been built around Nuke
"""

# lib imports

import os

import kabaret.flow as flow

from smks_kabaret.values.choices import FilterChoices, ClearChoices, SelectAllChoices

from .shot_task import ShotTask
from .render import RenderFolders, RenderFolder, RenderChoice, LayerChoice
from smks_studio.flow.common.event_log import EventLog
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.file.photoshop import PhotoshopDocument

from smks_studio.flow.common.jobs.local_job import PythonLocalJob, SingleRunningJobs, RunJobAction

# smks_studio.flow.organ imports
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.file.versioning import PublishAll


class CompInputChoices(flow.values.MultiChoiceValue):

    _document = flow.Parent(2)
    clear_selection = flow.Child(ClearChoices)  # type: ClearChoices
    select_all = flow.Child(SelectAllChoices)  # type: SelectAllChoices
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
            self._choices.update(self._document.available_inputs())
        filter = str(self._filter.get())
        return sorted(key for key in self._choices.keys() if filter in key)

    def set(self, value):
        if self.STRICT_CHOICES:
            if not isinstance(value, list):
                value = [value]
            if not self._choices:
                self._choices.update(self._document.available_inputs())
            for v in value:
                if v not in self._choices:
                    raise ValueError(
                        'Invalid value %r. Should be one of %r' % (v, self._choices))
        super(flow.values.ChoiceValue, self).set(value)

    def get_inputs(self):
        if not self._choices:
            self.choices()
        return [self._choices[key] for key in self.get()]


class CompRenderedSequences(Browser):

    comp = flow.Parent()

    def get_root_path(self):
        mapped_items = self.comp.layers.mapped_items()
        if mapped_items:
            return mapped_items[0].get_version_path(version='VALID')
        return self.comp.layers.path()


class CompRenderFolder(RenderFolder):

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


class CompRenderFolders(RenderFolders):

    @classmethod
    def mapped_type(cls):
        return CompRenderFolder


class GoToRenderSettingsAction(flow.Action):

    render = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self.render.submit.oid())


class InitializeCompAction(RunJobAction):
    ICON = 'init-file'
    CANCEL, FORCE = 'Sorry Dee and Steeve...', 'Nobody care ! Override !'

    inputs = flow.Param([], CompInputChoices)
    keep_open = flow.BoolParam(True)

    _comp = flow.Parent(2)

    def allow_context(self, context):
        return True

    def _get_jobs(self, button):
        return self._comp.document.init_jobs

    def needs_dialog(self):
        if os.path.exists(self._comp.document.path()):
            self.message.set('Compo Scene Already exists...<br/>dummy...')
        return True

    def get_buttons(self):
        if os.path.exists(self._comp.document.path()):
            self.set_warning_message("The file %s already exists !" % self._comp.document.path())
            return [self.CANCEL, self.FORCE]
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.FORCE or not os.path.exists(self._comp.document.path()):
            self._comp.log.add_entry('Initialize', 'Running Compo scene initialization.')
            self._comp.document.add_to_versioning()
            self._comp.document.touch()
            super(InitializeCompAction, self).run(button)

    def _configure_job(self, job, button):
        job.inputs.set(self.inputs.get())
        job.keep_open.set(self.keep_open.get())
        job.reset.set(True)
        self._get_jobs(button)._added_layers.set(self.inputs.get())


class InitializePrintCompAction(InitializeCompAction):
    background_color = flow.Param([0, 0, 0])

    def _configure_job(self, job, button):
        super(InitializePrintCompAction, self)._configure_job(job, button)
        job.background_color.set(self.background_color.get())


class ShowExistingInputsAction(flow.Action):

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def _fill_ui(self, ui):
        ui["label"] = "Show Existing" if self._parent._show_existing.get() else "Hide Existing"

    def run(self, button):
        self._parent._show_existing.set(not self._parent._show_existing.get())
        return self.get_result(next_action=self._parent._run_action.oid())


class AddInputChoices(CompInputChoices):

    _run_action = flow.Parent()

    _show_existing = flow.Param(False)
    show_existing = flow.Child(ShowExistingInputsAction)  # type: ShowExistingInputsAction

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

    def get_buttons(self):
        result = super(AddInputInCompAction, self).get_buttons()
        self.message.set("Add new read nodes:")
        return result

    def _configure_job(self, job, button):
        job.inputs.set(self.inputs.get())
        job.keep_open.set(self.keep_open.get())
        job.reset.set(False)
        added_layers = self._get_jobs(button)._added_layers.get()
        added_layers = added_layers + self.inputs.get()
        self._get_jobs(button)._added_layers.set(added_layers)
        self.inputs.set([])


class InitCompJob(PythonLocalJob):
    inputs = flow.Param([], CompInputChoices).ui(editable=False)
    keep_open = flow.Param(False).ui(editor='bool', editable=False)
    reset = flow.Param(False).ui(editor='bool', editable=False)
    background_color = flow.Param([169, 210, 228]).ui(editable=False)

    _task = flow.Parent(3)
    _document = flow.Parent(2)

    def get_log_filename(self):
        comp_path = self._document.path()
        log_path = os.path.normpath(
            comp_path + '/.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def run_job(self, worker):
        if self.reset.get():
            self._document.do_init(self.get_settings(), self.inputs.get_inputs())

        else:
            self._document.add_inputs(self.inputs.get_inputs())

    def get_settings(self):
        image_settings = self._task.get_settings().image
        return dict(
            duration=self._task.get_duration(),
            width=image_settings.width.get(),
            height=image_settings.height.get(),
            frame_rate=image_settings.frame_rate.get(),
            background_color=self.background_color.get(),
        )


class InitializeJobs(SingleRunningJobs):

    _document = flow.Parent()
    _added_layers = flow.Param([])

    @classmethod
    def mapped_type(cls):
        return InitCompJob

    def available_inputs(self):
        return self._document.available_inputs()


class OpenPSDocument(ActionMirror):

    _comp_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenPSDocument, self).__init__(parent, name)
        self.set_mirrored_action(self._comp_parent.document.edit)


class OpenRenderShortcut(ActionMirror):

    ICON = 'pdplayer'

    _comp = flow.Parent()

    folder = flow.Param("", RenderChoice).watched(True)
    layer = flow.Param("", LayerChoice)

    def __init__(self, parent, name):
        super(OpenRenderShortcut, self).__init__(parent, name)
        # self.set_mirrored_action(self._comp.layers.open_render)

    def child_value_changed(self, child_value):
        if child_value is self.folder:
            self.layer.refresh()
            self.layer.touch()
        else:
            super(OpenRenderShortcut, self).child_value_changed(child_value)

    def get_layers(self):
        return self._comp.layers


class ShotTaskPSDocument(PhotoshopDocument):
    _shot_task = flow.Parent()

    initialize = flow.Child(InitializePrintCompAction).ui(hidden=True)
    add_input = flow.Child(AddInputInCompAction).ui(hidden=True)
    init_jobs = flow.Child(InitializeJobs)  # type: InitializeJobs

    def get_on_validate_options(self):
        return self._shot_task.on_validate_options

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

    def local_dependencies_path(self):
        dirname = os.path.dirname(self.local_file.get())
        dirname = os.path.dirname(dirname)
        return os.path.join(os.path.dirname(dirname), "__dependencies__")

    def available_inputs(self):
        from smks_studio.utils.file import get_sequence_pattern
        shot = self._shot_task.shot

        result = dict()

        products = dict()
        products.update(shot.lighting.layers.products(update=True))
        products.update(shot.pre_comp.layers.products(update=True))

        for key, value in products.items():
            if value[2] < value[3]:
                path_pattern = get_sequence_pattern(value[1])
                for i in range(value[2], value[3]+1):
                    new_key = "%s_%d" % (key, i)
                    new_path = path_pattern % i
                    result[new_key] = [new_key, new_path, i, i] + list(value[4:])
            else:
                result[key] = value
        return result


class PrintComp(ShotTask):
    """
    The Comp section manage Nuke Script file.
    You can initialize the script with the action Initialize which will make an empty script
    """

    ICON = 'photoshop'

    open_comp = flow.Child(OpenPSDocument).ui(default=True, hidden=True)
    open_render = flow.Child(OpenRenderShortcut).ui(hidden=True)

    document = flow.Child(ShotTaskPSDocument)  # type: ShotTaskPSDocument

    layers = flow.Child(CompRenderFolders).ui(expanded=False)
    publish = flow.Child(PublishAll)  # type: PublishAll

    log = flow.Child(EventLog).ui(hidden=True)
    
    def on_validate(self, rvs_file):
        return flow.Action.get_result()

    def summary(self):
        summary = self.document.summary()
        jobs_summary = self.document.init_jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.FX, UserDepartments.LIGHTING]
