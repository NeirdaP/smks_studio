"""
The Asset Module list all steps for asset creation
"""
import os
import logging

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksMap, SmksAction


# smks_studio.flow.organ imports
from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.file.versioning import PublishFilesAction
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.action.edit_action import ExtensionBasedEditAction
from smks_studio.flow.common.jobs.local_job import SingleRunningJobs, MayaLocalJob, RunJobAction
from smks_studio.flow.common.browsing.browser import FolderBrowser

from smks_studio.flow.common.file.cloning import CloneAction
from smks_studio.utils.flow_utils import ActionMirror

from .mod import Mod
from .facial import Facial
from .setup import Setup
from .cfx import CFXSetup
from .crowd_setup import CrowdSetup
from .hair import Hair
from .shad_anim import ShadAnim
from .shad_render import ShadRender
from .for_crowd import ForCrowd
from .crowd_anim import CrowdAnims
from .crowd_asset_sim_map import CrowdAssetSimMap


class RemoveAssetAction(SmksAction):

    ICON = 'delete'

    SHOW_IN_PARENT_INLINE = False # to avoid it on the "Go back to Asset" buttons...

    _asset = flow.Parent()

    password = flow.Param().ui(editor='password')

    def get_buttons(self):
        self.message.set('')
        self.password.set('')
        return ['Remove this Asset']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button != 'Remove this Asset':
            return
        if self.password.get() != 'FUCKIT':
            self.message.set('Sorry, wrong password.')
            return

        self.message.set('Removing Asset.')
        asset_name = self._asset.name()
        bank = self._asset.bank
        bank.assets.remove(asset_name)
        return self.get_result(goto=bank.oid())


class AssetSourcesFolder(Browser):

    asset = flow.Parent()

    def get_root_path(self):
        return self.asset.path()+'/'+self.name()


class RemoveExtraFileAction(SmksAction):
    ICON = 'delete'

    _extra_file = flow.Parent()
    _extras = flow.Parent(2)
    _asset = flow.Parent(3)

    password = flow.Param().ui(editor='password')

    OK = 'Remove'

    def get_buttons(self):
        self.message.set('Remove %r' % self._extra_file.name())
        self.password.set('')
        return [self.CANCEL, self.OK]

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.password.get() != 'FUCKIT':
            self.message.set('Sorry, wrong password.')
            return self.get_result(close=False)

        asset = self._asset
        self._extras.remove(self._extra_file.name())
        return self.get_result(goto=asset.oid())


class EditExtraFileAction(ExtensionBasedEditAction):

    _file = flow.Parent()
    EDITOR_NAME = 'Extra File Editor'

    def _get_edited_object(self):
        return self._file


class DepartmentsChoices(flow.values.MultiChoiceValue):

    ANIM, LIGHTING, FX = 'Anim', 'Lighting', 'Compo'
    CHOICES = [
        ANIM,
        LIGHTING,
        FX
    ]

    @classmethod
    def default(cls):
        return cls.CHOICES


class ExtraFile(File):

    ICON = 'file'

    basename = flow.Param('').ui(editable=False)
    extension = flow.Param('').ui(editable=False)

    departments = flow.Param([], DepartmentsChoices)

    open = flow.Child(EditExtraFileAction)  # type: EditExtraFileAction

    remove = flow.Child(RemoveExtraFileAction).ui(hidden=True)

    def path_extension(self):
        return self.extension.get()

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''
        return self.basename.get() + ext

    def _fill_ui(self, ui):
        if self.extension.get() in ('ma', 'mb', ):
            ui['icon'] = 'maya'
        elif self.extension.get() in ('jpeg', 'png', 'tiff', 'exr', 'jpg', 'gif'):
            ui['icon'] = 'image'


class ImportExtraFileAction(SmksAction):

    _asset = flow.Parent(2)
    _extras = flow.Parent()

    file = flow.SessionParam('').ui(editor='path')
    destination_name = flow.SessionParam('').ui(placeholder='Original filename by default')

    OK = 'Import'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Import an extra resources to %s" % self._asset.name())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not os.path.isfile(self.file.get()):
            self.message.set("<font color='orange'>This file is not valid</font>")
            return self.get_result(close=False)
        self._extras.import_file(self.file.get(), self.destination_name.get())


class ExtraSourcesFolder(SmksMap, FolderMixin):

    ICON = 'file'

    _asset = flow.Parent()
    _next_id = flow.IntParam(1)

    add_extra = flow.Child(ImportExtraFileAction)  # type: ImportExtraFileAction

    @classmethod
    def mapped_type(cls):
        return ExtraFile

    def columns(self):
        return ["Name"]

    def _fill_row_cells(self, row, item):
        ext = ('.' + item.extension.get()) if item.extension.get() else ''
        row["Name"] = item.basename.get() + ext

    def _fill_row_style(self, style, item, row):
        if item.extension.get() in ('ma', 'mb'):
            style["icon"] = 'maya'

    def _get_next_id(self):
        new_id = self._next_id.get()
        self._next_id.incr()
        return new_id

    def import_file(self, file_path, destination_name=''):
        import shutil
        import time

        file_id = self._get_next_id()
        if not destination_name:
            destination_name=os.path.basename(file_path)
        else:
            if '.' not in destination_name and '.' in os.path.basename(file_path):
                destination_name += os.path.splitext(file_path)[-1]
        file = self.add('E%s_%i' % (destination_name.replace('-', '').replace(' ', '_').split('.', 1)[0], file_id,))
        basename, ext = os.path.splitext(destination_name)
        file.basename.set(basename)
        file.extension.set(ext[1:])
        file.add_to_versioning()
        time.sleep(1)
        with open(file.path(), 'w') as fp:
            fp.write('\n')

        shutil.copyfile(file_path, file.path())
        self.touch()
        return file


class PublishAllAction(PublishFilesAction):

    _asset = flow.Parent()

    def files(self):
        return [
            self._asset.mod.scene,
            self._asset.setup.scene,
            self._asset.fx_setup.hair.scene,
            self._asset.fx_setup.cfx_setup.scene,
            self._asset.fx_setup.facial.scene,
            self._asset.shad_anim.for_anim_scene,
            self._asset.shad_anim.static_cache,
            self._asset.shad_render.stage,
            self._asset.shad_render.vsl,
        ]


class GrabAction(CloneAction):

    _asset = flow.Parent()
    from_asset = flow.Connection()
    with_cases = flow.Param(True).ui(editor='bool')
    with_maps = flow.Param(True).ui(editor='bool')

    def files(self, asset):
        sources = [
            asset.mod.scene,
            asset.setup.scene,
            asset.fx_setup.hair.scene,
            asset.fx_setup.facial.scene,
            asset.fx_setup.cfx_setup.scene,
            asset.shad_render.stage,
            asset.shad_render.vsl,
            asset.shad_anim.for_anim_scene,
            asset.shad_anim.static_cache,
        ]
        return sources

    def sources(self):
        from_asset = self.from_asset.get()
        sources = self.files(from_asset)
        if self.with_cases.get():
            cases = [from_asset.shad_render.goto_work_case.get_existing_case(),
                     from_asset.shad_render.goto_use_case.get_existing_case()]
            for case in cases:
                if case:
                    case.grab_from_shot.from_shot.set(case)
                    sources = sources + [case.lighting.stage, case.lighting.scene]
        return sources

    def destinations(self):
        to_asset = self._asset

        destinations = self.files(to_asset)
        if self.with_cases.get():
            for case in self.ensure_cases_exists():
                if case:
                    destinations = destinations + [case.lighting.stage, case.lighting.scene]
        return destinations

    def replacements(self):
        """
        :return: list of tuple (original_text, replacing_text) which define which replacements should be processed
        """
        from_asset = self.from_asset.get()
        # \\\\\\\\ = \\\\ as regex string then = \\ when interpreted in regex
        replacements = [(from_asset.path_dirname().replace('\\','(\\\\\\\\|/)'),
                         self._asset.path_dirname().replace('\\', '/')),
                        ("(?<![a-zA-Z])" + from_asset.name() + "(?![a-zA-Z])", self._asset.name())]

        if self.with_cases.get():
            dst_cases = self.ensure_cases_exists()
            src_cases = [from_asset.shad_render.goto_work_case.get_existing_case(),
                         from_asset.shad_render.goto_use_case.get_existing_case()]
            for i, dst_case in enumerate(dst_cases):
                src_case = src_cases[i]
                if src_case and dst_case:
                    replacements.insert(0, (src_case.lighting.path().replace('\\','(\\\\\\\\|/)'),
                                         dst_case.lighting.path().replace('\\', '/'),))

        if self.from_asset.get().root().project() != self._asset.root().project():
            replacements.append(("(?<![a-zA-Z])" + from_asset.root().project().name() + "(?![a-zA-Z])",
                                self._asset.root().project().name()))
        return replacements

    def paths(self):
        import re
        paths = super(GrabAction, self).paths()

        if self.with_maps.get():
            from_asset = self.from_asset.get()
            to_asset = self._asset

            source_name = from_asset.name()
            dst_name = to_asset.name()
            replacer = re.compile(re.escape(source_name), re.IGNORECASE)

            src_maps_path = from_asset.shad_render.maps.rvs_path()
            dst_maps_path = to_asset.shad_render.maps.rvs_path()
            for root, dirs, files in os.walk(src_maps_path):
                for file in files:
                    basename = os.path.basename(file)
                    if 'autosave' in basename:
                        continue
                    if basename.startswith('.'):
                        continue
                    if os.path.splitext(basename)[-1] in ('.db', ):
                        continue
                    dirname = os.path.basename(os.path.dirname(file))
                    if 'WIP' in dirname:
                        continue
                    if dirname.startswith('.'):
                        continue
                    file_path = os.path.join(root, file)
                    rel_path = replacer.sub(dst_name, os.path.relpath(file_path, src_maps_path))
                    paths.append((file_path, os.path.join(dst_maps_path, rel_path)))
        return paths

    def ensure_cases_exists(self):
        from_asset = self.from_asset.get()
        to_asset = self._asset

        cases = [(from_asset.shad_render.goto_work_case, to_asset.shad_render.goto_work_case),
                 (from_asset.shad_render.goto_use_case, to_asset.shad_render.goto_use_case)]
        d_cases =[]
        for s_case, d_case in cases:
            if s_case.get_existing_case():
                d_cases.append(d_case.create_case())
        return d_cases

    def run(self, button):
        if button != self.CANCEL:
            if not self.from_asset.get():
                self.status.set("Status:\n" + "<font color='orange'>Please set a asset from which we should grab</font>")
                return self.get_result(close=False)
        return super(GrabAction, self).run(button)


class FxFile(File):
    NAME = 'Undefined'

    _fxs = flow.Parent(1)
    _shot = flow.Parent(4)

    open = flow.Child(ExtensionBasedEditAction)  # type: ExtensionBasedEditAction

    def path_dirname(self):
        # Add an extra folder as requested by Niels:
        d = super(FxFile, self).path_dirname()
        return os.path.join(d, self.name())

    def path_basename(self):
        # use shot id as prefix:
        shot = self._shot.name()

        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''

        return '%s-%s%s' % (shot, self.name(), ext)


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


@FxFileChoice.register
class AEComp(FxFile):
    ICON = 'after_effects'
    NAME = 'After Effect'

    # open = flow.Child(AfterEffectsEdit)  # type: AfterEffectsEdit

    def path_extension(self):
        return 'aep'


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
    add_new_fx = flow.Child(AddFxAction)  # type: AddFxAction
    remove_fx = flow.Child(RemoveFx)  # type: RemoveFx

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
                locker, is_me = child.get_lock_infos()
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

    push_local_in_files = flow.BoolParam(True)
    push_local_out_files = flow.BoolParam(True)
    push_local_scene = flow.BoolParam(True)

    def run(self, button):
        from smks_studio.flow.common.file import copy_folder, REPLACE_IF_EXISTS

        if button == self.CANCEL:
            return

        fx_folder = self._extra_fx.path()
        local_fx_folder = fx_folder.replace("P:", "E:")

        if not os.path.exists(fx_folder):
            logging.getLogger('kabaret.organ.file').warning("Sorry, but you have nothing in remote to push !")
        else:
            if self.push_local_in_files.get():
                copy_folder(os.path.join(fx_folder, "in_files"), os.path.join(local_fx_folder, "in_files"),
                            if_exists_behavior=REPLACE_IF_EXISTS)
            if self.push_local_out_files.get():
                copy_folder(os.path.join(fx_folder, 'out_files'), os.path.join(local_fx_folder, 'out_files'),
                            if_exists_behavior=REPLACE_IF_EXISTS)
            if self.push_local_scene.get():
                copy_folder(os.path.join(fx_folder, 'scenes_folder'), os.path.join(local_fx_folder, 'scenes_folder'),
                            if_exists_behavior=REPLACE_IF_EXISTS)

            logging.getLogger('kabaret.organ.file').info("Copy of remote folder has been correctly done!")


class ExtraFxs(SmksObject, FolderMixin):

    create_local_fx_folder = flow.Child(CreateLocalFxFolderAction)  # type: CreateLocalFxFolderAction
    push_local_fx_to_kabaret = flow.Child(PushLocalFxFolderAction)  # type: PushLocalFxFolderAction
    pull_fx_to_local = flow.Child(PullFxFolderAction)  # type: PullFxFolderAction

    in_files = flow.Child(FolderBrowser)  # type: FolderBrowser
    scenes = flow.Child(FxScenes)  # type: FxScenes
    out_files = flow.Child(FolderBrowser)  # type: FolderBrowser


class FXSetup(SmksObject, FolderMixin):
    ICON = 'fx'

    extra_fx = flow.Child(ExtraFxs)  # type: ExtraFxs
    facial = flow.Child(Facial)  # type: Facial
    hair = flow.Child(Hair)  # type: Hair
    cfx_setup = flow.Child(CFXSetup)  # type: CFXSetup


class Crowd(SmksObject, FolderMixin):

    """
    Crowd Object
    Contains:
    - Crowd Setup (smks_studio.flow.organ.project.bank.crowd_setup.CrowdSetup)
    - Crowd Anims (smks_studio.flow.organ.project.bank.crowd_anim.CrowdAnims)
    - Crowd Simulations (smks_studio.flow.organ.project.bank.crowd_asset_fx_map.CrowdAssetFXMap)
    """
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd?authuser=1"
    ICON = "golaem"
    asset = flow.Parent().ui(hidden=True)

    crowd_setup = flow.Child(CrowdSetup)  # type: CrowdSetup
    crowd_anims = flow.Child(CrowdAnims)  # type: CrowdAnims
    crowd_simulations = flow.Child(CrowdAssetSimMap)  # type: CrowdAssetSimMap

    def _fill_ui(self, ui):
        ui["hidden"] = type(self.asset) not in (Char, Set)

    def get_crowd_caches_infos(self):
        """
        Gets the crowd caches info of the asset
        returns a list, with a dict for each caches found
        :return: list(
                    dict(
                    "namespace": str, names of the asset where the cache is coming from
                    "cache": GolaemCacheFolder,
                    "layout": GolaemLayout))
        """
        caches = []
        for sim in self.crowd_simulations.mapped_items():
            caches.append({"namespace": self.asset.name(),
                           "cache": sim.crowd_cache,
                           "layout": sim.crowd_layout
                           })
        return caches

    def get_gcha(self):
        """
        Gets Golaem Character of the asset
        :return: Golaem Character (flow.common.file.golaem.GolaemChar)
        """
        return self.crowd_setup.get_gcha()

    def get_gcha_path(self):
        return self.get_gcha().path().replace("\\", "/")

    def get_valid_gcha_path(self):
        return self.get_gcha().get_valid_filename().replace("\\", "/")

    def get_gcg(self):
        """
        Gets Golaem Model of the asset
        :return: Golaem Model (flow.common.file.golaem.GolaemMod)
        """
        return self.crowd_setup.get_gcg()

    def get_gcg_path(self):
        """
        Gets the file path of the Golaem Model (gcg)
        :return: Golaem Model file path (str)
        """
        return self.get_gcg().path().replace("\\", "/")

    def get_crowd_anim(self):
        """
        Gets Crowd Anims map of the asset
        :return: Crowd Anims (flow.organ.project.bank.crowd_anim.CrowdAnims)
        """
        return self.crowd_anim

    def get_gmm(self):
        """
        Gets Golaem Motion Mapping of the asset
        :return: Golaem Motion Mapping (flow.common.file.golaem.GolaemMotionMapping)
        """
        return self.crowd_setup.get_gmm()

    def get_valid_for_crowd_scene(self):
        """
        Gets For Crowd valid file path of the asset
        :return: For Crowd valid file path (str)
        """
        return self.crowd_setup.get_valid_for_crowd_scene()

    def is_background(self):
        return self.asset.asset_type_name() == "SET"


class OpenModMirrorAction(ActionMirror):
    _asset = flow.Parent()

    def __init__(self, parent, name):
        super(OpenModMirrorAction, self).__init__(parent, name)
        self.set_mirrored_action(self._asset.mod.open_mod)


class OpenSetupMirrorAction(ActionMirror):
    _asset = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSetupMirrorAction, self).__init__(parent, name)
        self.set_mirrored_action(self._asset.setup.open_setup)


class Asset(SmksObject, FolderMixin):
    """
    Asset Object
    """

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/assets"

    ICON = 'asset'

    bank = flow.Parent(2)

    thumbnail = flow.Computed().ui(label='').ui(editor='thumbnail', editable=True, height=100)
    animated_asset = flow.Param(False).ui(editor='bool')
    comment = flow.Param('')

    mod = flow.Child(Mod)  # type: Mod
    setup = flow.Child(Setup)  # type: Setup
    fx_setup = flow.Child(FXSetup)  # type: FXSetup
    crowd = flow.Child(Crowd)  # type: Crowd

    # Maybe create an "Open scene group" by using with flow.group
    open_mod = flow.Child(OpenModMirrorAction).ui(hidden=True, label="Open Modelisation")
    open_setup = flow.Child(OpenSetupMirrorAction).ui(hidden=True, label="Open Setup")

    with flow.group("Actors"):
        shad_anim = flow.Child(ShadAnim)  # type: ShadAnim
        shad_render = flow.Child(ShadRender)  # type: ShadRender

    extras = flow.Child(ExtraSourcesFolder).ui(hidden=True)
    asset_config = flow.Child(flow.Object).ui(hidden=True)  # overriden

    sources = flow.Child(AssetSourcesFolder)  # type: AssetSourcesFolder

    grab_from_asset = flow.Child(GrabAction).ui(hidden=True)
    publish_all = flow.Child(PublishAllAction).ui(hidden=True)
    remove_asset = flow.Child(RemoveAssetAction).ui(hidden=True)

    def get_bksn_set_name(self):
        return self.asset_config.get_bksn_set_name()

    def compute_child_value(self, child_value):
        if child_value == self.thumbnail:
            self.thumbnail.set(self._get_thumbnail_path())
            return

        return super(Asset, self).compute_child_value(child_value)

    def _get_thumbnail_path(self):
        return os.path.join(self.path(), 'thumbnails', self.name()+'_thumbnail.png')

    def asset_type_name(self):
        return self.__class__.__name__.upper()

    def path_dirname(self):
        dirname = super(Asset, self).path_dirname()
        return os.path.join(dirname, self.asset_type_name()+'S')

    def get_for_anim_path(self):
        return self.shad_anim.for_anim_scene.get_valid_filename()

    def get_settings(self):
        return self.bank.settings

    def get_maya_settings(self):
        return self.get_settings().maya

    def get_maya_settings_dict(self):
        return self.get_settings().get_maya_settings_dict()

    def get_image_settings(self):
        return self.get_settings().image

    def _sync_with_disk(self, logger, recursive=False):
        self._sync_bank_settings(logger)
        logger('   Synced', self.oid())

    def _sync_bank_settings(self, logger):
        import re
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_maya_frame_rate

        resolution_pattern = re.compile("defaultResolution;\s+setAttr \".w\" (\d+);\s+setAttr \".h\" (\d+)")
        frame_rate_pattern = re.compile("currentUnit -l centimeter -a degree -t (\w+)")

        if os.path.exists(self.shad_anim.for_anim_scene.path()):
            with open(self.shad_anim.for_anim_scene.path()) as fd:
                content = fd.read()
                match = resolution_pattern.search(content)
                if not match:
                    logger("Cannot find resolution info in maya for %r" % self.name())
                    return
                self.bank.settings.image.width.set(int(match.group(1)))
                self.bank.settings.image.height.set(int(match.group(2)))
                match = frame_rate_pattern.search(content)
                if not match:
                    logger("Cannot find frame_rate info in maya for %r" % self.name())
                    return
                self.bank.settings.image.frame_rate.set(get_maya_frame_rate(match.group(1)))

        try:
            self.asset_config
        except AttributeError:
            pass
        else:
            self.asset_config.has_hair.set(os.path.exists(self.fx_setup.hair.scene.path()))

        logger(" Sync Settings of", self.oid(), "done")

    def get_extra_files(self, department=None):
        result = self.extras.mapped_items()
        if department:
            result=[extra for extra in result if department in extra.departments.get()]
        return [extra.path() for extra in result]

    def is_renderable(self):
        return isinstance(self, Char) or isinstance(self, Set) or isinstance(self, Prop)

    def get_vray_user_attributes_str(self):
        return ';'.join("%s=%s" % (key, value) for key, value in self.get_vray_user_attributes().items())

    def get_vray_user_attributes(self):
        return {
            'TYPENAME': self.asset_type_name()+'S',
            self.asset_type_name() + 'S': "sel",
            'ASSETNAME': self.name(),
        }

    def unit_test(self):
        # self.mod.unit_test()
        print(self.name())

    def is_animated(self):
        return self.animated_asset.get()


class _CrossProjectAssetRef_(Asset.ref_type()):

    def _assert_source_compatible(self, object):
        pass

    def _validate_source_object(self, source_object):
        import inspect
        if self.SOURCE_TYPE.__name__ in [_class.__name__ for _class in inspect.getmro(source_object.__class__)]:
            return source_object
        raise flow.values.RefSourceTypeError(
            'This is not a %s' % (self.SOURCE_TYPE.__name__,))

    def set(self, new_source_object):
        source_object = self.get()
        if source_object:
            source_object._mng.remove_ref(self)
        super(flow.values.Ref, self).set(None)
        super(_CrossProjectAssetRef_, self).set(new_source_object)

    def get(self):
        if self.source_object is None:
            source_oid = self.get_source_oid()
            if source_oid is None:
                return None
            try:
                self.source_object = self.root().session().get_actor('Flow').get_object(source_oid)
            except (AttributeError, KeyError) as e:
                logging.getLogger("kabaret.smks_studio").debug("Error when getting %s: %s" % (source_oid, e))
        return self.source_object


GrabAction.from_asset.related_type = _CrossProjectAssetRef_


class AssetConfig(SmksObject):

    ICON = 'settings'

    asset = flow.Parent()
    sum_up = flow.Computed(cached=False).ui(editor='label', label='')

    has_hair = flow.Param(False).ui(editor='bool')
    has_cfx = flow.Param(False).ui(editor='bool')

    hair_set_name = flow.Computed().ui(hidden=True)
    scalp_set_name = flow.Computed().ui(hidden=True)

    def compute_child_value(self, child_value):
        if child_value == self.hair_set_name:
            self.hair_set_name.set(
                '%s_HAIR' % (self.asset.name(),)
            )
        elif child_value == self.scalp_set_name:
            self.scalp_set_name.set(
                '%s_SCALP' % (self.asset.name(),)
            )
        elif child_value is self.sum_up:
            self.sum_up.set("<h3>Set names:</h3><ul>"
                            "<li>Hair:\t<b>%s</b></li>"
                            "<li>Scalp:\t<b>%s</b></li>"
                            "<li>BKSN:\t<b>%s</b></li>"
                            "<li>Static BKSN:\t<b>%s</b></li></ul>" % (self.hair_set_name.get(), self.scalp_set_name.get(),
                                                         self.get_bksn_set_name(), self.get_static_bksn_set_name()))
        else:
            return super(AssetConfig, self).compute_child_value(child_value)

    def get_bksn_set_name(self):
        return None

    def get_static_bksn_set_name(self):
        return None

    def get_hair_set_name(self):
        return self.hair_set_name.get()

    def get_render_camera_name(self):
        return None


class BakableAssetConfig(AssetConfig):

    bksn_set_name = flow.Computed().ui(label='BKSN Set Name').ui(hidden=False)
    bksn_static_set_name = flow.Computed().ui(label='BKSN Static Set Name').ui(hidden=False)

    is_static = flow.BoolParam(False).ui(label='Static', tooltip='If checked the asset will be baked in one frame')
    use_shading_scene = flow.BoolParam(False).ui(tooltip='If checked the asset will import shading scene in lighting')

    def compute_child_value(self, child_value):
        if child_value == self.bksn_set_name:
            self._update_bksn_set_name()
        elif child_value == self.bksn_static_set_name:
            self._update_bksn_static_set_name()
        else:
            return super(BakableAssetConfig, self).compute_child_value(child_value)

    def _update_bksn_set_name(self):
        self.bksn_set_name.set(
            '%s_BKSN' % (self.asset.name(),)
        )

    def _update_bksn_static_set_name(self):
        self.bksn_static_set_name.set(
            '%s_BKSN_STATIC' % self.asset.name()
        )

    def get_bksn_set_name(self):
        return self.bksn_set_name.get()

    def get_static_bksn_set_name(self):
        return self.bksn_static_set_name.get()


class CharAssetConfig(BakableAssetConfig):

    has_cfx = flow.Param(True).ui(editor='bool').ui(editable=True)


class SetAssetConfig(BakableAssetConfig):

    is_static = flow.BoolParam(True).ui(**BakableAssetConfig.is_static.get_ui())


class Char(Asset):

    asset_config = flow.Child(CharAssetConfig)  # type: CharAssetConfig


class Prop(Asset):

    asset_config = flow.Child(BakableAssetConfig)  # type: BakableAssetConfig


class Set(Asset):

    asset_config = flow.Child(SetAssetConfig)  # type: SetAssetConfig


class NoHairAssetConfig(AssetConfig):

    has_hair = flow.Param(False).ui(editor='bool').ui(editable=False)
    has_cfx = flow.Param(False).ui(editor='bool').ui(editable=False)


class LightSet(Asset):

    asset_config = flow.Child(NoHairAssetConfig)  # type: NoHairAssetConfig


class ResetRenderCamName(flow.Action):

    SHOW_IN_PARENT_INLINE = False

    HELP = '''
This will reset the render cam name.
This name must match the name of the camera inside the maya scene (with the namespace!!!).
You can use some special tokens:
    %(AssetName)s -> the asset's name
    %(BankName)s -> the bank's name
    %(AssetType)s -> the asset's type 
'''
    _cam = flow.Parent()

    def get_buttons(self):
        self.message.set(self.HELP.strip())
        return ['Reset']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button != 'Reset':
            return
        self._cam.render_cam_name.set(self._cam.get_default_render_camera_name())


class CamAssetConfig(BakableAssetConfig):

    render_cam_name = flow.Param('AnimBake:%(AssetName)s')
    reset_render_cam_name = flow.Child(ResetRenderCamName)  # type: ResetRenderCamName

    has_hair = flow.Param(False).ui(editor='bool').ui(editable=False)
    has_cfx = flow.Param(False).ui(editor='bool').ui(editable=False)

    def get_default_render_camera_name(self):
        return 'AnimBake:%(AssetName)s'

    def get_render_camera_name(self):
        tokens = dict(
            AssetName=self.asset.name(),
            AssetType=self.asset.asset_type_name(),
            BankName=self.asset.bank.name()
        )
        return self.render_cam_name.get() % tokens


class MakeCameraJob(MayaLocalJob):

    _cam = flow.Parent(2)

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim
        from third_party.smks_core.rigging import cam as cam_rigging
        from third_party.smks_core.utils.maya import cameras

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(0, 5, "Init Scene")

        setup_scene = self._cam.setup.scene
        maya_settings = self.get_maya_settings()
        cam_name = "camera"

        setup_scene.add_to_versioning()
        utils.open_new_scene(setup_scene.path(), maya_settings)
        worker.set_progress(2, 5, "Create Camera")
        cam, cam_shape = cameras.create_default_camera(cam_name)
        cam_rigging.rig_cam(self._cam, cam_name)
        rigging_anim.add_to_bksn([cam], self._cam.asset_config.get_bksn_set_name())

        worker.set_progress(4, 5, "Save & Publish")
        utils.save_scene(setup_scene.path())
        setup_scene.do_publish("Init Cam", True)
        self._cam.asset_config.render_cam_name.set("AnimBake:%s" % cam_name)
        worker.set_progress(5, 5, "End")

    def get_maya_settings(self):
        return self._cam.get_maya_settings_dict()

    def get_image_settings(self):
        return self._cam.get_image_settings()


class MakeCameraJobs(SingleRunningJobs):

    def mapped_type(cls):
        return MakeCameraJob


class SubmitMakeCameraJob(RunJobAction):

    _cam = flow.Parent()

    def _configure_job(self, job, button):
        pass

    def _get_jobs(self, button):
        return self._cam.make_cam_jobs


class Cam(Asset):

    make_cam_jobs = flow.Child(MakeCameraJobs).ui(hidden=True)
    make_cam_action = flow.Child(SubmitMakeCameraJob).ui(label="Initialise Camera")
    asset_config = flow.Child(CamAssetConfig)  # type: CamAssetConfig
