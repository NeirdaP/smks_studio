# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import os
import kabaret.flow as flow

# smks_studio.flow.organ imports
from smks_kabaret.flow import SmksMap
from smks_studio.flow.common.action.nuke import NukeEdit
from smks_studio.flow.common.file.file import File
from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.jobs.local_job import RunJobAction, NukeLocalJob, SingleRunningJobs


class NukeScript(File):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/compositing"

    ICON = 'nuke'

    nuke_edit = flow.Child(NukeEdit).ui(label='Open in Nuke')

    def path_extension(self):
        return 'nk'

    def get_edit_action(self):
        return self.nuke_edit

    @classmethod
    def type_name(cls):
        from smks_studio.utils.python.string import titlelized
        return titlelized(cls.__name__)


class AddTemplateAction(SmksAction):

    ICON = 'add'
    _map = flow.Parent()
    template_name = flow.SessionParam("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.template_name.set("%s%03d" % (self._map.mapped_type().__name__, len(self._map) + 1))
        return super(AddTemplateAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.template_name.get())
        self._map.touch()


class NukeTemplates(SmksMap, FolderMixin):
    ICON = 'nuke'
    add_template = flow.Child(AddTemplateAction)
    """
    _group = flow.Parent()

    _add_set_and_content = flow.Child(AddSetAndContentToCasting)
    _add_asset = flow.Child(AddAssetToCasting)
    _remove_asset = flow.Child(RemoveAssetFromCasting)
    _add_missing = flow.Child(AddMissingAssetToCasting)

    clean_casting = flow.Child(CleanCastingAction)
    remove_assets_action = flow.Child(RemoveAssetsAction).ui(hidden=True, label='Remove many assets')
    clear_casting = flow.Child(ClearCastingAction).ui(hidden=True)
    force_usable = flow.Param(False).ui(editor='bool')
    """

    def path_dirname(self):
        return os.path.join(super(NukeTemplates, self).path_dirname(), "COMMON_RESSOURCES")

    def columns(self):
        return ['Name', 'Type', 'Summary']

    def _fill_row_cells(self, row, item):
        from smks_studio.utils.python.string import titlelized
        print("SAUCISSE")
        print(item)
        try:
            row['Name'] = os.path.relpath(item.file.path(), self.path())
        except:
            row['Name'] = os.path.relpath(item.path(), self.path())
        row['Type'] = item.type_name()
        row['Summary'] = item.summary()

    @classmethod
    def mapped_type(cls):
        return NukeTemplate


class InitNukeTemplateJob(NukeLocalJob):

    _jobs = flow.Parent()
    _action = flow.Parent(2)
    _scene = flow.Parent(3)

    def get_environment_namespace(self):
        return "Nuke", self.name()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.nuke import utils

        self._scene.add_to_versioning()
        scene_path = self._scene.path().replace("\\", "/")
        NB_STEPS = 1

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Nuke Template Scene.')
        utils.save_file(scene_path)
        self._scene.do_publish("Publishing Nuke Template")
        self._scene.touch()


class InitNukeTemplateJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitNukeTemplateJob


class InitializeTemplateAction(RunJobAction):
    ICON = 'init-file'
    CANCEL, FORCE = 'Sorry Dee and Steeve...', 'Nobody care ! Override !'

    _file = flow.Parent()
    _init_jobs = flow.Child(InitNukeTemplateJobs)

    def allow_context(self, context):
        return True

    def _get_jobs(self, button):
        return self._init_jobs

    def needs_dialog(self):
        if os.path.exists(self._file.path()):
            self.message.set('Compo Scene Already exists...<br/>dummy...')
        return True

    def get_buttons(self):

        if os.path.exists(self._file.path()):
            self.set_warning_message("The file %s already exists !" % self._file.path())
            return [self.CANCEL, self.FORCE]
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.FORCE or not os.path.exists(self._file.path()):
            self._file.touch()
            super(InitializeTemplateAction, self).run(button)

    def _configure_job(self, job, button):

        pass


class NukeTemplate(NukeScript):
    scene = flow.Parent()
    initialize = flow.Child(InitializeTemplateAction)
