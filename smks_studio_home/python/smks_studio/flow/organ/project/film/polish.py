# lib imports

import os

import kabaret.flow as flow

from smks_kabaret.values.choices import FilterChoices, ClearChoices, SelectAllChoices
# smks_studio.flow.organ imports
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.file.after_effects import AfterEffectsScript, InitializeScriptAction

from smks_studio.utils.flow_utils import ActionMirror, OnValidateOptions
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.file.render_folder import RenderFolder

from .shot_task import ShotTask
from smks_studio.flow.common.event_log import EventLog


class OnValidateParams(OnValidateOptions):

    ICON = 'rvs_valid'

    create_new_render_version = flow.Param(True).ui(editor='bool')


class PolishRenderedSequences(Browser):
    
    polish = flow.Parent()
    
    def get_root_path(self):
        return self.polish.render.get_version_path(version='VALID')


class ShowPathAction(flow.Action):
    
    _folder = flow.Parent()

    def allow_context(self, context):
        work_path = self._folder.polish.get_output_sequence()
        return os.path.isdir(os.path.dirname(os.path.dirname(work_path)))

    def get_buttons(self):
        path = self._folder.get_folder_path()
        self.message.set(path)
        return ['Ok']
        
    def run(self, button):
        pass


class RenderVersion(flow.values.ChoiceValue):
    DEFAULT = '<New Version>'

    _create_action = flow.Parent()

    def __init__(self, parent, name):
        super(RenderVersion, self).__init__(parent, name)
        self._versions = []

    def choices(self):
        script = self._create_action._polish.script
        self._versions = script.get_versions()
        return [self.DEFAULT] + self._versions

    def set_new_version(self):
        self.set(self.choices()[0])

    def get(self):
        v = super(RenderVersion, self).get()
        choices = self.choices()
        if v not in choices:
            v = choices[0]
        return v

    def set(self, value):
        choices = self.choices()
        if value not in choices:
            value = choices[0]
        super(RenderVersion, self).set(value)

    def resolve_version(self):
        if not self._versions:
            self.choices()
        value = self.get()

        if value not in self._versions:
            value = self._create_action._polish.script.compute_new_version()
            self._versions.insert(0, value)

        if '(' in value:
            return value.split('(', 1)[0].strip()
        return value


class CreateNewRenderVersionAction(flow.Action):

    _polish = flow.Parent(2)

    version_to_create = flow.Param(RenderVersion.DEFAULT, RenderVersion)

    CANCEL, OK, NEW_VERSION = 'Cancel', 'Ok', '_new_version_'

    def get_script_path_no_version(self):
        return self._polish.script.filename.get()

    def run(self, button):
        if button == self.NEW_VERSION:
            self.version_to_create.set_new_version()

        version = self.version_to_create.resolve_version()

        output_folder = self._polish.create_new_render_folder(version)
        self._polish.script.create_render(output_folder)

        self._polish.render.touch()


class PolishRenderFolder(RenderFolder):
    
    polish = flow.Parent()
    create_new_version_action = flow.Child(CreateNewRenderVersionAction).ui(hidden=True)

    show_path = flow.Child(ShowPathAction)  # type: ShowPathAction
    
    def path_dirname(self):
        return os.path.join(super(PolishRenderFolder, self).path_dirname(), 'render')
    
    def path_basename(self):
        shot = self.polish.shot
        seq = shot.sequence
        film = seq.film
        
        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()
        
        return film_name+'_'+seq_name+'_'+shot_name+'-Polish-Render'

    def get_folder_path(self):
        work_path = self.polish.get_output_sequence()
        sys_path = work_path.replace('\\WORK\\', '\\SYSTEM\\RVS\\REPO\\')
        return sys_path.rsplit('.', 2)[0] + '.####.png'


class PolishInputChoices(flow.values.MultiChoiceValue):

    _ae_script = flow.Parent(2)
    clear_selection = flow.Child(ClearChoices)  # type: ClearChoices
    select_all = flow.Child(SelectAllChoices)  # type: SelectAllChoices
    filter = flow.Child(FilterChoices).ui(label='Filter...')
    _filter = flow.SessionParam('')

    def __init__(self, parent, name):
        super(PolishInputChoices, self).__init__(parent, name)
        self._choices = {}

    def clear(self):
        self.set([])
        self._choices = {}

    def choices(self):
        if not self._choices:
            self._choices.update(self._ae_script.available_inputs())
        filter = str(self._filter.get())
        return sorted(key for key in self._choices.keys() if filter in key)

    def get_inputs(self):
        return [self._choices[key] for key in self.get()]


class InitializePolishAction(InitializeScriptAction):
    inputs = flow.Param([], PolishInputChoices)

    def get_buttons(self):
        return ['Initialize']

    def run(self, button):
        _inputs = self.inputs.get_inputs()
        inputs = []
        for name, path, i_start, i_end, oid in _inputs:
            inputs.append((name, path, i_start, i_end, 0))
        self._file.do_init(self.get_settings(), inputs)


class AddPolishInputsAction(InitializeScriptAction):
    inputs = flow.Param([], PolishInputChoices)

    def allow_context(self, context):
        return os.path.exists(self._file.path())

    def get_buttons(self):
        return ['Add']

    def run(self, button):
        _inputs = self.inputs.get_inputs()
        inputs = []
        for name, path, i_start, i_end, oid in _inputs:
            inputs.append((name, path, i_start, i_end, 0))
        self._file.do_init(self.get_settings(), inputs)


class PolishTaskScript(AfterEffectsScript):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/polish"

    initialize = flow.Child(InitializePolishAction)  # type: InitializePolishAction
    add_input = flow.Child(AddPolishInputsAction)  # type: AddPolishInputsAction

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''

        shot = self.task.shot
        seq = shot.sequence
        film = seq.film
        
        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()
        
        return film_name+'_'+seq_name+'_'+shot_name+'-Polish'+ext

    def available_inputs(self):
        shot = self.task.shot

        products = dict()
        products.update(shot.lighting.layers.products(update=True))
        products.update(shot.comp.layers.products(update=True))
        return products


class OpenAEScriptAction(ActionMirror):

    ICON = "after_effects"
    SHOW_IN_PARENT_INLINE = True

    _polish_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenAEScriptAction, self).__init__(parent, name)
        self.set_mirrored_action(self._polish_parent.script.edit)


class OpenRenderShortcut(ActionMirror):

    ICON = 'pdplayer'

    _comp = flow.Parent()

    def __init__(self, parent, name):
        super(OpenRenderShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._comp.render.open)

    def run(self, button):
        return super(OpenRenderShortcut, self).run(button)


class Polish(ShotTask):

    ICON = "polish"
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/polish"

    open_polish = flow.Child(OpenAEScriptAction).ui(default="True", hidden=True)
    open_render = flow.Child(OpenRenderShortcut)  # type: OpenRenderShortcut

    script = flow.Child(PolishTaskScript)  # type: PolishTaskScript
    on_validate_options = flow.Child(OnValidateParams)  # type: OnValidateParams

    publish = flow.Child(PublishAll)  # type: PublishAll
    render = flow.Child(PolishRenderFolder).ui(label='Render Folder')

    log = flow.Child(EventLog).ui(hidden=True)

    def on_validate(self, rvs_file):
        if rvs_file == self.script:
            if self.on_validate_options.create_new_render_version.get():
                self.log.add_entry('Validate Polish Script', 'Creating New Render Version')
            else:
                self.log.add_entry('Validate Polish Script', 'New Render Version not requested in on_validate_options, nothing to do...')
                return
            self.create_new_render_folder()

    def get_output_sequence(self):
        first_frame = self.shot.montage.first.get()
        return os.path.join(
            self.render.dirname.get(),
            '%s.%04i.png' % (self.render.path_basename(), first_frame)
        )

    def create_new_render_folder(self, version=None):
        import logging

        if not version:
            version = self.script.compute_new_version()

        logger = logging.getLogger('kabaret.smks_studio.polish')

        vs_system = self.root().project().versioning_system()

        try:
            vs_system.add_version_to_version(self.script, version, 'VALID')
        except TypeError:
            import traceback
            logger.error("Cannot set the version %s to the script %s\n\nTraceback:\n%s" %
                         (version, self.script.path(), traceback.format_exc()))

        first_frame = self.shot.montage.first.get()

        self.render.create_new_version(version, False)
        path = vs_system.get_path(self.render, version=version, in_repo=False)

        first_frame = os.path.join(path, '%s.%04i.png' % (os.path.basename(path), first_frame))
        with open(first_frame, 'w') as fh:
            fh.write('#\n# Template file name done by Kabaret\n#\n\n')
        logger.info("The new render folder has been created, here is the path to use:\n%s"
                    % self.render.get_folder_path())
        return path

    def summary(self):
        summary = self.script.summary()
        return summary

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.FX]

    def get_work_file(self):
        return self.script
