# lib imports

import os
import logging
import shutil

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksAction

# smks_studio.flow.organ imports
from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.browsing.browser import FolderBrowser
from smks_studio.utils.python import get_call_script
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, Jobs, RunJobAction
from smks_studio.flow.common.action.edit_action import ExtensionBasedEditAction
from smks_studio.flow.common.action.maya_client_actions import MayaContext

from ..shot_task import ShotTask
from .cloth_fx import ClothFXMap
from .hair_fx import HairFXMap
from .crowd_shot_fx import CrowdShotFXMap, CrowdLayoutFX


class FxFileChoice(flow.values.ChoiceValue):
    CHOICES = dict()

    def choices(self):
        return self.CHOICES.keys()

    def get_file_type(self):
        return self.CHOICES.get(self.get())

    @classmethod
    def register(cls, class_object):
        cls.CHOICES[class_object.NAME] = class_object
        return class_object


class FxFile(File):
    NAME = 'Undefined'

    _fxs = flow.Parent(1)
    _shot = flow.Parent(4)

    open = flow.Child(ExtensionBasedEditAction)

    def path_dirname(self):
        # Add an extra folder as requested by Niels:
        d = super(FxFile, self).path_dirname()
        return os.path.join(d, self.name())

    def path_basename(self):
        # use shot id as prefix:
        shot = self._shot.name()
        seq = self._shot.sequence.name()
        film = self._shot.sequence.film.name()

        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''

        return '%s_%s_%s-%s%s' % (film, seq, shot, self.name(), ext)


@FxFileChoice.register
class HouScene(FxFile):
    ICON = 'houdini'
    NAME = 'Houdini'

    def path_extension(self):
        return 'hip'


@FxFileChoice.register
class AEComp(FxFile):
    ICON = 'afterfx'
    NAME = 'After Effect'

    # open = flow.Child(AfterFXEdit)

    def path_extension(self):
        return 'aep'


@FxFileChoice.register
class MayaScene(FxFile):
    ICON = 'maya'
    NAME = 'Maya'

    def path_extension(self):
        return 'ma'


@FxFileChoice.register
class MaxScene(FxFile):
    ICON = '3dsmax'
    NAME = '3DS Max'

    def path_extension(self):
        return 'max'


@FxFileChoice.register
class NukeScript(FxFile):
    ICON = 'nuke'
    NAME = 'Nuke'

    def path_extension(self):
        return 'nk'


@FxFileChoice.register
class BlenderScene(FxFile):
    from smks_studio.flow.common.action.blender import BlenderEdit

    ICON = 'blender'
    NAME = 'Blender'

    blender_edit = flow.Child(BlenderEdit).ui(label='Open in Blender')

    def path_extension(self):
        return 'blend'

    def get_edit_action(self):
        return self.blender_edit

    def get_context_node(self):
        from smks_kabaret.utils import find_attr_in_parents
        get_context_node = find_attr_in_parents(self, "get_context_node")
        if get_context_node:
            return get_context_node()
        return None



def run_mayapy(worker, log_filename, maya_settings, script_path):
    import os, sys

    worker.set_log_filename(log_filename)

    worker.message('Setting up Project Tools Path')
    project_tools_path = worker.action.get_project_tools_path()
    if project_tools_path not in sys.path:
        sys.path.append(project_tools_path)

    worker.message('Importing smks_studio.organ.asset')
    from smks_studio.flow.common.dcc_scripts.maya import utils as assets_module

    worker.message('Importing smks_studio.organ.asset.maya')
    import smks_studio.flow.common.dcc_scripts.maya

    worker.message('Applying Maya Settings')
    assets_module.maya.apply_maya_settings(maya_settings, worker.message)

    worker.message('Executing script %r' % script_path)
    if not os.path.exists(script_path):
        worker.message('Script file does not exists :/ Aborting.')
        raise Exception('Script file %r not found' % (script_path,))
    else:
        namespace = dict(
            __file__=script_path,
            maya_settings=maya_settings,
            smks_studio=smks_studio,
            worker=worker,
            client=worker.client
        )
        worker.message('''NB: script can access those variables:
maya_settings: a dict of settings for maya.
assets_module. a module with pipeline tools.
assets_module.maya: a module with maya pipeline tools.
worker.message: should be used in pipeline tools as the 'messager' argument.
worker.set_progress(current_step_number, nb_total_steps, step_message): to show progress in other clients.
worker.action.get_script_oid(): return the kabaret objectslib id of the executed script.
worker.action.get_anim_casting_info(usable_only=True): return detailed informations about the anim casting of this shot.
client: the kabaret studio client. All commands are in client.cmds.<ActorName>
'''
                       )
        exec(open(script_path).read(), namespace, namespace)


class MayaPyJob(MayaLocalJob):
    _script = flow.Parent(2)

    def get_log_filename(self):
        script_path = self.get_script_path()
        log_path = os.path.normpath(
            script_path + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def _build_script(self):
        script_path = self.get_script_path()

        maya_settings = self.get_maya_settings()

        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            run_mayapy,
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            script_path=script_path,
        )
        return def_script + '\n' + call_script

    def get_script_path(self):
        return self._script.filename.get()

    def get_script_oid(self):
        return self._script.oid()

    def get_anim_casting_info(self, usable_only=True):
        return self._script._shot.casting.get_anim_casting_info(usable_only)

    def get_project_tools_path(self):
        project = self.root().project()
        return project.get_tools_path()

    def get_maya_settings(self):
        settings = self._script._shot.get_settings().get_maya_settings_dict()
        montage = self._script._shot.montage
        first = montage.first.get()
        last = montage.last.get()
        settings["start"] = first
        settings["end"] = last
        return settings


class SubmitMayaPyAction(RunJobAction):

    def __init__(self, *args, **kwargs):
        super(SubmitMayaPyAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        return ["Confirm"]

    def _configure_job(self, job, button):
        pass


class MayaPyJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return MayaPyJob

    def _update_stats(self, message):
        message.set('No Statistics for MayaPyJobs :/')


class MayaPyScript(FxFile):
    ICON = 'mayapy'

    execute = flow.Child(SubmitMayaPyAction)
    jobs = flow.Child(MayaPyJobs).ui(sort_by="Date", sort_order="desc", expanded=True)

    def path_extension(self):
        return 'py'


class AddFxAction(flow.Action):
    _fxs = flow.Parent()
    type = flow.Param(AEComp.NAME, FxFileChoice)
    scene_name = flow.Param('')

    CANCEL, OK = 'Cancel', 'Create'

    def allow_context(self, context):
        return True

    def get_buttons(self):
        self.message.set("Create new FX file:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        scene_name = self.scene_name.get().strip()
        if not scene_name:
            self.message.set('Please enter a scene name.')
            return self.get_result(close=False)

        scene_name = str(scene_name)
        self._fxs.add(scene_name, self.type.get_file_type())
        self._fxs.touch()


class AddHoudiniFxAction(flow.Action):
    _fxs = flow.Parent()
    scene_name = flow.Param('')

    def get_buttons(self):
        return ['Create']

    def run(self, button):
        scene_name = self.scene_name.get().strip()
        if not scene_name:
            self.message.set('Please enter a scene name.')
            return self.get_result(close=False)

        scene_name = str(scene_name)
        self._fxs.add(scene_name, HouScene)
        self._fxs.touch()


class AddAfterEffectAction(flow.Action):
    _fxs = flow.Parent()
    comp_name = flow.Param('')

    def get_buttons(self):
        return ['Create']

    def run(self, button):
        comp_name = self.comp_name.get().strip()
        if not comp_name:
            self.message.set('Please enter a comp name.')
            return self.get_result(close=False)

        comp_name = str(comp_name)
        self._fxs.add(comp_name, AEComp)
        self._fxs.touch()


class AddMayaAction(flow.Action):
    _fxs = flow.Parent()
    scene_name = flow.Param('')

    def get_buttons(self):
        return ['Create']

    def run(self, button):
        scene_name = self.scene_name.get().strip()
        if not scene_name:
            self.message.set('Please enter a scene name.')
            return self.get_result(close=False)

        scene_name = str(scene_name)
        self._fxs.add(scene_name, MayaScene)
        self._fxs.touch()


class AddMaxAction(flow.Action):
    _fxs = flow.Parent()
    scene_name = flow.Param('')

    def get_buttons(self):
        return ['Create']

    def run(self, button):
        scene_name = self.scene_name.get().strip()
        if not scene_name:
            self.message.set('Please enter a scene name.')
            return self.get_result(close=False)

        scene_name = str(scene_name)
        self._fxs.add(scene_name, MaxScene)
        self._fxs.touch()


class AddNukeAction(flow.Action):
    _fxs = flow.Parent()
    script_name = flow.Param('')

    def get_buttons(self):
        return ['Create']

    def run(self, button):
        script_name = self.script_name.get().strip()
        if not script_name:
            self.message.set('Please enter a script name.')
            return self.get_result(close=False)

        script_name = str(script_name)
        self._fxs.add(script_name, NukeScript)
        self._fxs.touch()


class AddMayaPyAction(flow.Action):
    _fxs = flow.Parent()
    script_name = flow.Param('')

    def prepate(self):
        return ['Create']

    def run(self, button):
        script_name = self.script_name.get().strip()
        if not script_name:
            self.message.set('Please enter a script name.')
            return self.get_result(close=False)

        script_name = str(script_name)
        self._fxs.add(script_name, MayaPyScript)
        self._fxs.touch()


class RemoveFx(flow.Action):
    SHOW_IN_PARENT_INLINE = False

    _fxs = flow.Parent()

    confirm = flow.Param(False).ui(editor='bool')

    def get_buttons(self):
        self.confirm.set(False)
        self.message.set('Warning: NO UNDO!')
        return self._fxs.mapped_names()

    def run(self, button):
        if not self.confirm.get():
            self.message.set('Please check the confirm box.')
            return self.get_result(close=False)

        self._fxs.remove(button)
        self.message.set('Fx removed: ' + button)
        self.confirm.set(False)
        self._fxs.touch()
        self.get_result(close=False, refresh=True)


class FxScenes(flow.Map, FolderMixin):
    add_new_fx = flow.Child(AddFxAction)
    remove_fx = flow.Child(RemoveFx)

    @classmethod
    def mapped_type(cls):
        return FxFile

    def columns(self):
        return ['Name', 'Info']

    def _fill_row_style(self, style, item, row):
        style['icon'] = ('icons.flow', item.ICON)

    def _get_row_data(self, name, child):
        exists = os.path.exists(child.path())
        if exists:
            is_reversionned = child.is_versioned()
            if is_reversionned:
                locker, is_me = child.get_lock_info()
                if locker:
                    if is_me:
                        lock_info = 'Locked by You'
                    else:
                        lock_info = 'Locked by ' + locker
                else:
                    lock_info = 'Available'
            else:
                lock_info = 'file is not reversionned :/'
        else:
            lock_info = 'file does not exists :/'

        infos = '%s' % (lock_info,)

        return dict(
            Name=name,
            Info=infos,
        )

    def _fill_row_cells(self, row, item):
        row.update(self._get_row_data(item.name(), item))

    def on_validate(self, file):
        pass


class CreateLocalFxFolderAction(SmksAction):
    _extra_fx = flow.Parent()

    OK = "Create folder please !"
    DEFAULT_MESSAGE = "You are about to create folder's in your local computer \n" \
                      "in the disk E: ."

    def run(self, button):
        if button == self.OK:
            fx_folder = self._extra_fx.path()
            local_fx_folder = fx_folder.replace("P:", "E:")  # Make it work for all disk later

            if os.path.exists(local_fx_folder):
                logging.getLogger('kabaret.organ.file').info("Local folders in E: already exists for this extra fx")
            else:
                # Initialize local folders
                os.makedirs(local_fx_folder)

                # Create local folder
                local_in_files = os.path.join(local_fx_folder, 'in_files')
                local_out_files = os.path.join(local_fx_folder, 'out_files')
                local_scenes = os.path.join(local_fx_folder, 'scenes_folder')

                os.makedirs(local_in_files)
                os.makedirs(local_out_files)
                os.makedirs(local_scenes)

                logging.getLogger('kabaret.organ.file').info("You correctly create local folder \n"
                                                             + local_in_files + "\n"
                                                             + local_out_files + "\n"
                                                             + local_scenes)
            if os.path.exists(fx_folder):
                logging.getLogger('kabaret.organ.file').info("Server folders in P: already exists for this extra fx")
            else:
                # Create server folder
                server_in_files = os.path.join(fx_folder, 'in_files')
                server_out_files = os.path.join(fx_folder, 'out_files')
                server_scenes = os.path.join(fx_folder, 'scenes_folder')

                os.makedirs(server_in_files)
                os.makedirs(server_out_files)
                os.makedirs(server_scenes)

                logging.getLogger('kabaret.organ.file').info("You correctly create server folder \n"
                                                             + server_in_files + "\n"
                                                             + server_out_files + "\n"
                                                             + server_scenes)


class PushLocalFxFolderAction(SmksAction):
    _extra_fx = flow.Parent()

    OK = "Push my folder please !"
    DEFAULT_MESSAGE = "You are about to replace actual folder in P: for your local folder \n" \
                      "from the disk E: ,this action is irreversible."

    push_local_in_files = flow.BoolParam(True)
    push_local_out_files = flow.BoolParam(True)
    push_local_scene = flow.BoolParam(True)

    def run(self, button):
        from smks_studio.flow.common.file import copy_folder, REPLACE_IF_EXISTS
        if button == self.OK:
            fx_folder = self._extra_fx.path()
            local_fx_folder = fx_folder.replace("P:", "E:")

            if not os.path.exists(local_fx_folder):
                logging.getLogger('kabaret.organ.file').warning("Sorry, but you have nothing local to push !")
            else:
                if self.push_local_in_files.get():
                    copy_folder(os.path.join(local_fx_folder, "in_files"), os.path.join(fx_folder, "in_files"),
                                if_exists_behavior=REPLACE_IF_EXISTS)
                if self.push_local_out_files.get():
                    copy_folder(os.path.join(local_fx_folder, 'out_files'), os.path.join(fx_folder, 'out_files'),
                                if_exists_behavior=REPLACE_IF_EXISTS)
                if self.push_local_scene.get():
                    copy_folder(os.path.join(local_fx_folder, 'scenes_folder'), os.path.join(fx_folder, 'scenes_folder'),
                                if_exists_behavior=REPLACE_IF_EXISTS)

                logging.getLogger('kabaret.organ.file').info("Copy of your local folder has been correctly done!")


class PullFxFolderAction(SmksAction):
    _extra_fx = flow.Parent()

    OK = "Pull the folder please !"
    DEFAULT_MESSAGE = "You are about to erase your actual files in E: for the kabaret files \n" \
                      "from the disk P: ,this action is irreversible."

    pull_local_in_files = flow.BoolParam(True)
    pull_local_out_files = flow.BoolParam(True)
    pull_local_scene = flow.BoolParam(True)

    def run(self, button):
        from smks_studio.flow.common.file import copy_folder, REPLACE_IF_EXISTS

        if button == self.CANCEL:
            return

        fx_folder = self._extra_fx.path()
        local_fx_folder = fx_folder.replace("P:", "E:")

        if not os.path.exists(fx_folder):
            logging.getLogger('kabaret.organ.file').warning("Sorry, but you have nothing in remote to push !")
        else:
            if self.pull_local_in_files.get():
                copy_folder(os.path.join(fx_folder, "in_files"), os.path.join(local_fx_folder, "in_files"),
                            if_exists_behavior=REPLACE_IF_EXISTS)
            if self.pull_local_out_files.get():
                copy_folder(os.path.join(fx_folder, 'out_files'), os.path.join(local_fx_folder, 'out_files'),
                            if_exists_behavior=REPLACE_IF_EXISTS)
            if self.pull_local_scene.get():
                copy_folder(os.path.join(fx_folder, 'scenes_folder'), os.path.join(local_fx_folder, 'scenes_folder'),
                            if_exists_behavior=REPLACE_IF_EXISTS)

            logging.getLogger('kabaret.organ.file').info("Copy of remote folder has been correctly done!")


class ExtraFxs(SmksObject, FolderMixin):

    create_local_fx_folder = flow.Child(CreateLocalFxFolderAction)
    push_local_fx_to_kabaret = flow.Child(PushLocalFxFolderAction)
    pull_fx_to_local = flow.Child(PullFxFolderAction)

    in_files = flow.Child(FolderBrowser)
    scenes_folder = flow.Child(FxScenes)
    out_files = flow.Child(FolderBrowser)


class ClothFXGroup(SmksObject, FolderMixin):
    ICON = 'cfx'

    _shot = flow.Parent(2)
    cloth_fx_map = flow.Child(ClothFXMap).ui(label=' ', expanded=True)


class HairFXGroup(SmksObject, FolderMixin):
    ICON = 'hair'

    _shot = flow.Parent(2)
    hair_fx_map = flow.Child(HairFXMap).ui(label=' ', expanded=True)


class CrowdFXGroup(SmksObject, FolderMixin):
    ICON = 'golaem'

    _shot = flow.Parent(2)
    crowd_fx_map = flow.Child(CrowdShotFXMap).ui(label=' ', expanded=True)
    crowd_fx_layout = flow.Child(CrowdLayoutFX)

    def __init__(self, parent, name):
        super(CrowdFXGroup, self).__init__(parent, name)
        self.scene = self.crowd_fx_layout

    def get_shot(self):
        return self._shot

    def get_crowd_caches(self):
        caches = []
        for fx in self.crowd_fx_map.mapped_items():
            caches.append(('%s_%s' % (self._shot.name(), fx.name()), fx.crowd_cache, fx.crowd_layout))
        return caches

    def env_namespace(self):
        return "Crowd"

    def get_settings(self):
        return self._shot.get_settings()


class Fxs(ShotTask, FolderMixin):
    ICON = 'fxs'

    extra_fx = flow.Child(ExtraFxs)
    cloth_fx = flow.Child(ClothFXGroup)
    hair_fx = flow.Child(HairFXGroup)
    crowd_fx = flow.Child(CrowdFXGroup)

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments

        return [UserDepartments.SIMU, UserDepartments.FX]

    def get_work_file(self):
        return None



