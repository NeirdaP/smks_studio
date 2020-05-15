# lib imports

import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksAction

# smks_studio.flow.organ imports
from .shot_task import ShotTask, MayaShotTaskScene
from ...event_log import EventLog
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction, OrganLocalJob
from ...utils.python import get_call_script
from ...utils.flow_utils import OnValidateOptions, ActionMirror, PublishAll

from ...action.edit_action import ExploreEditAction
from ...file.browsing.browser import PDPlayer, VLC, MrViewerBABs, BABPDPlayer
from ...file.rumba import RumbaScene
from ...action.maya_client_actions import MayaContext, MayaToolActionScript
from ...action.rumba import RumbaEdit

from .blast import PlayBlastGroup, BlastSubmitJobs
from .anim_bake import AnimBake, RumbaBake, RumbaInputs


class InitRumbaSceneJob(OrganLocalJob):
    _anim = flow.Parent(2)
    validate = flow.Param(False).ui(editor="bool", editable=False)
    override = flow.Param(False)

    def get_environment_namespace(self):
        return "Maya", self._anim.scene.get_environment_namespace()

    def get_log_filename(self):
        scene_filename = self.get_anim_scene()
        log_path = os.path.normpath(
            scene_filename + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def run_job(self, worker):
        import subprocess
        import smks_studio
        import json
        import sys

        from smks_studio.flow.organ.organ_procs.rumba import init_scene
        worker.set_log_filename(self.get_log_filename())
        env = dict()
        env["PROJECT_ASSETS_PATH"] = self.root().project().banks.get_default_bank().path()
        env["PROJECT_FILM_PATH"] = self._anim.shot.sequence.film.repo_path()

        anim_scene = self.get_anim_scene()
        first, last = self.get_anim_first_last()
        asset_infos = self.get_casting_asset_infos(env)
        alembics = self.get_alembics(env)

        maya_settings = self.get_maya_settings()

        rumba = self._anim.rumba_scene.rumba_edit
        env.update(rumba.get_environment_dict(''))
        env["PYTHONPATH"] = ';'.join([os.path.dirname(init_scene.__file__), os.path.dirname(smks_studio.__file__)])

        param_dict = {
            "override": self.override.get(),
            "montage_range": [first, last],
            "assets": asset_infos,
            "alembics_input": alembics,
            "settings": maya_settings
        }

        self._anim.rumba_scene.do_add_to_reversion()
        command = [rumba._get_executable('')]
        command += ["-l", "trace", '--script', os.path.join(os.path.dirname(init_scene.__file__), 'worker.py'),
                    '--', 'init_scene', '-%s-' % anim_scene, json.dumps(param_dict)]
        if not self.override.get() and os.path.exists(anim_scene):
            command.append(anim_scene)
        worker.message("Execute %s" % ' '.join(command))
        subprocess.check_call(command, env=env, stdout=worker._stdout, stderr=worker._stdout)

    def final(self):
        self._anim.rumba_scene.touch()
        self._anim.touch()
        super(InitRumbaSceneJob, self).final()

    def get_anim_scene(self):
        scene_path = self._anim.rumba_scene.filename.get()
        try:
            os.makedirs(os.path.dirname(scene_path))
        except OSError:
            pass
        return scene_path

    def get_alembics(self, environment):
        _inputs = [self._anim.rumba_inputs.actors.get_direct_read_path(),
                self._anim.rumba_inputs.decors.get_direct_read_path(),
                self._anim.rumba_inputs.cam.get_direct_read_path()]
        result = []
        for input in _inputs:
            input = os.path.realpath(input)
            for key, value in environment.items():
                if os.path.isdir(value):
                    value = os.path.realpath(value)
                    if value in input:
                        input = input.replace(value, "$(%s)" % key)
            result.append(input)
        return result

    def get_anim_first_last(self):
        montage = self._anim.get_montage()
        first = montage.first.get()
        last = montage.last.get()
        return first, last

    def get_casting_asset_infos(self, environment):
        casting = self._anim.get_casting()
        force_usable = casting.force_usable.get()

        result = []
        for casting_item in casting.mapped_items():
            if not force_usable and not casting_item.get_usable():
                continue
            input = casting_item.asset.get().shad_anim.rumba_node.get_valid_filename()
            input = os.path.realpath(input)
            for key, value in environment.items():
                if os.path.isdir(value):
                    value = os.path.realpath(value)
                    if value in input:
                        input = input.replace(value, "$(%s)" % key)
            result.append(list(casting_item.get_anim_casting_infos()) + [input])
        return result

    def get_maya_settings(self):
        return self._anim.get_maya_settings_dict()

    def on_validated_anim(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._anim.scene.trigger_on_validate()


class InitRumbaSceneJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitRumbaSceneJob

    def _update_stats(self, message):
        message.set('No Statistic for Anim init :/')


class SubmitInitializeRumbaAction(RunJobAction):
    ICON = 'rumba'

    validate_after_init = flow.Param(False).ui(editor='bool')

    OK = 'Init'

    _anim = flow.Parent()

    def _get_jobs(self, button):
        return self._anim.init_rumba_scene_jobs

    def get_buttons(self):
        buttons = super(SubmitInitializeRumbaAction, self).get_buttons()
        scene = self._anim.rumba_scene
        if scene.is_reversionned.get():
            locker, has_lock = scene.get_lock_infos()
            if locker is not None and not has_lock:
                self.message.set('You cannot initialize the scene, %s has the lock.' % (locker,))
                return ['Cancel']

        if not scene.exists.get():
            self.message.set('This will create the scene.')
        else:
            self.message.set('This will reset the scene and validate it if requested')
        return buttons

    def run(self, button):
        if button == self.CANCEL:
            return
        return super(SubmitInitializeRumbaAction, self).run(button)

    def _configure_job(self, job, button):
        job.validate.set(self.validate_after_init.get())
        job.override.set(True)

    def submit_for_workcase(self):
        pass


class SubmitUpdateRumbaAction(SubmitInitializeRumbaAction):
    OK = 'Update'

    _anim = flow.Parent(2)

    def _get_jobs(self, button):
        return self._anim.init_rumba_scene_jobs

    def _configure_job(self, job, button):
        job.validate.set(self.validate_after_init.get())
        job.override.set(False)


class InitAnimJob(MayaLocalJob):
    _anim = flow.Parent(2)

    start_frame = flow.Param(None)
    validate = flow.Param(False).ui(editor="bool", editable=False)

    def get_environment_namespace(self):
        return "Maya", self._anim.scene.get_environment_namespace()

    def run_job(self, worker):
        import smks_studio.flow.organ.organ_procs.assets as assets_module
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
        from smks_studio.flow.organ.organ_procs import utils

        anim_scene = self.get_anim_scene()
        first, last = self.get_anim_first_last()
        asset_infos = self.get_casting_asset_infos()

        maya_settings = self.get_maya_settings()
        also_validate = self.validate.get()

        nb_steps = len(asset_infos) + 1 + 2
        step = 1
        worker.set_progress(step, nb_steps, 'Initializing Anim.')
        maya_assets_module.open_new_scene(anim_scene, maya_settings, worker.message)

        maya_assets_module.set_range(first, last, worker.message)
        worker.message('Saving scene because zwib.')
        maya_assets_module.save_scene(worker.message)

        for bank, asset_type, asset_name, ref_index, ref_namespace, for_anim_scene in asset_infos:
            step += 1
            worker.set_progress(step, nb_steps, 'Adding Asset %r' % (asset_name,))

            try:
                assets_module.ensure_is_casted(
                    bank, asset_type, asset_name, ref_index,
                    ref_namespace, for_anim_scene,
                    worker.message
                )
            except Exception as err:
                worker.message('Error adding %s %r: %s' % (asset_type, asset_name, err))

        step += 1
        worker.set_progress(step, nb_steps, 'Saving Scene')
        maya_assets_module.save_scene(worker.message)

        utils.publish_file(anim_scene, 'Initialized.', also_validate, worker.message)

        if also_validate:
            # This must be called to trigger next jobs in the pipeline:
            step += 1
            worker.set_progress(step, nb_steps, 'Triggering Validation Pipeline.')
            worker.action.on_validated_anim()

    def final(self):
        self._anim.scene.touch()
        self._anim.touch()
        super(InitAnimJob, self).final()

    def get_anim_scene(self):
        scene_path = self._anim.scene.filename.get()
        try:
            os.makedirs(os.path.dirname(scene_path))
        except OSError:
            pass
        return scene_path

    def get_anim_first_last(self):
        montage = self._anim.get_montage()
        first = self._anim.get_settings().global_settings.shots_start_frame.get()
        if first is None:
            first = montage.first.get()
            last = montage.last.get()
        else:
            last = first + montage.nb_frames.get()
        return first, last

    def get_casting_asset_infos(self):
        casting = self._anim.get_casting()
        return casting.get_anim_casting_infos()

    def get_maya_settings(self):
        return self._anim.get_maya_settings_dict()

    def on_validated_anim(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._anim.scene.trigger_on_validate()


class SubmitInitializeAction(RunJobAction):

    start_frame = flow.Param('').ui(placeholder='If empty, Kabaret defined it')
    validate_after_init = flow.Param(False).ui(editor='bool')

    INIT_FROM_LAYOUT = 'Init From Layout (Split this shot)'
    INIT_NO_ANIM = 'Init Empty'

    _anim = flow.Parent()

    def _get_jobs(self, button):
        return self._anim.init_jobs

    def get_buttons(self):
        scene = self._anim.scene
        if scene.is_reversionned.get():
            locker, has_lock = scene.get_lock_infos()
            if locker is not None:
                if not has_lock:
                    self.message.set('You cannot initialize the scene, %s has the lock.' % (locker,))
                    return ['Cancel']

        if not scene.exists.get():
            self.message.set('This will create the scene.')
        else:
            self.message.set('This will reset the scene and validate it if requested')

        film, seq, shot, dept = self._anim.get_film_seq_shot_dept()
        if shot is not None:
            return [self.INIT_FROM_LAYOUT, self.INIT_NO_ANIM]
        else:
            return [self.INIT_NO_ANIM]

    def run(self, button):
        if button == self.INIT_FROM_LAYOUT:
            shot = self._anim.shot
            shot.sequence.layout.split.submit.run(shot.name())
            return
        return super(SubmitInitializeAction, self).run(button)

    def _configure_job(self, job, button):
        if self.start_frame.get():
            try:
                job.start_frame.set(int(self.start_frame.get()))
            except ValueError:
                pass
        job.validate.set(self.validate_after_init.get())

    def submit_for_workcase(self):
        old_state = self.validate_after_init.get()
        if not old_state:
            self.validate_after_init.set(True)
        result = super(SubmitInitializeAction, self).run(None)
        if not old_state:
            self.validate_after_init.set(False)
        return result


class InitializeJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitAnimJob

    def _update_stats(self, message):
        message.set('No Statistic for Anim init :/')


class OnValidateParams(OnValidateOptions):
    ICON = 'rvs_valid'

    do_bake = flow.Param(True).ui(editor='bool')
    do_blast = flow.Param(False).ui(editor='bool', hidden=True)


def apply_casting(message, status, asset_infos):
    log_lines = []

    def log(txt): log_lines.append(txt)

    def step(txt):
        log('### ' + txt)
        status.set('WIP: ' + txt)

    def fail(why):
        log('#> Oops, Failed:\n' + str(why))
        status.set('RTK: ' + str(why))

    def success():
        log('#> Success!')
        status.set('DONE with success')

    step('Importing modules')
    try:
        import maya.cmds  # @UnresolvedImport
    except ImportError:
        fail('Cannot run outside Maya :/')
        raise

    import smks_studio.flow.organ.organ_procs.assets as assets_module

    errors = []

    for bank, asset_type, asset_name, ref_index, ref_namespace, for_anim_scene in asset_infos:
        step('Checking %r' % (asset_name,))

        try:
            assets_module.ensure_is_casted(
                bank, asset_type, asset_name, ref_index,
                ref_namespace, for_anim_scene,
                log
            )
        except Exception as err:
            errors.append('Error Checking Asset ref: %s' % (err,))

        if errors:
            fail('\n' + '\n'.join(errors))
        else:
            success()
    message.set('\n'.join(log_lines))


class EditCastingAction(MayaToolActionScript):
    ICON = 'casting'

    _anim = flow.Parent(2)

    def __init__(self, *args, **kwargs):
        super(EditCastingAction, self).__init__(*args, **kwargs)

    def needs_dialog(self):
        return False

    def run(self, button):
        self.message.set("<font color='#F05656'>This function is not yet implemented.\nContact support if needed.<font>")
        return self.get_result(close=False)
        # casting_oid = self._anim.get_casting()._mng.parent.oid()
        # banks_oid = self.root().project().banks.oid()
        # _do_show_casting_views(banks_oid, casting_oid)
        # return self.get_result(close=True)


class ApplyCastingAction(MayaToolActionScript):
    ICON = 'casting'
    _anim = flow.Parent(2)

    status = flow.Param('_').ui(editable=False)

    def get_buttons(self):
        self.message.set('Will add the missing reference to assets in casting.')
        return ['Run', 'Close']

    def run(self, button):
        if button == 'Close':
            return self.get_result(close=True)

        if button == 'Run':
            self.status.set('WIP')
            apply_casting(self.message, self.status, self.get_casting_asset_infos())
            return self.get_result(close=False)

    def get_casting_asset_infos(self):
        casting = self._anim.get_casting()
        return casting.get_anim_casting_infos()


def _do_update_range(first, last):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.set_range(first, last, lambda x: sys.stderr.write('%s\n' % (x,)))


class UpdateRangeClientAction(MayaToolActionScript):
    _anim = flow.Parent(2)

    def get_buttons(self):
        self.message.set('This will conform the scene playback range to the Montage range.')
        return ['Confirm', 'Cancel']

    def run(self, button):
        if button == 'Confirm':
            montage = self._anim.get_montage()
            _do_update_range(montage.first.get(), montage.last.get())
            return self.get_result(close=True)


def _do_save_range(first, last):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    first_value, last_value = maya_assets_module.get_range(lambda x: sys.stderr.write('%s\n' % (x,)))

    first.set(first_value)
    last.set(last_value)


class SaveRangeClientAction(MayaToolActionScript):
    _OK_BUTT = 'Save Ranges to Montage'

    _anim = flow.Parent(2)

    def get_buttons(self):
        self.message.set('This will update the Montage range to match the scene playback range.')
        return [self._OK_BUTT, 'Cancel']

    def run(self, button):
        if button != self._OK_BUTT:
            return
        montage = self._anim.get_montage()
        _do_save_range(montage.first, montage.last)
        return self.get_result(close=True)


def _do_create_additional_bksn():
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.create_additional_bksn(lambda x: sys.stderr.write('%s\n' % (x,)))


class CreateAdditionalBksnClientAction(MayaToolActionScript):
    ICON = 'selection_set'

    def get_buttons(self):
        self.message.set('This will create the ADDITIONAL_BKSN selection set if needed.')
        return ['Go']

    def run(self, button):
        _do_create_additional_bksn()
        return self.get_result(close=True)


def show_playblast_manager(montage_range_value, play_seq_action, play_movie_action,
                           play_bab_action, explore_action, publish_blast_action,
                           default_camera, local_path, scene_path):
    from smks_studio.flow.organ.organ_procs.maya import playblast_gui as maya_playblast_gui

    maya_playblast_gui.show_panel(
        montage_range_value,
        play_seq_action, play_movie_action, play_bab_action,
        explore_action,
        publish_blast_action,
        default_camera, local_path, scene_path
    )


class PlayBlastPlaySeqAction(PDPlayer):

    def _get_edited_path(self, button):
        path = button.replace('/', '\\')
        return path


class PlayBlastPlayMovAction(VLC):

    def _get_edited_path(self, button):
        path = button.replace('/', '\\')
        return path


class PlayBABAction(MrViewerBABs):

    def _get_bab_center_shot(self):
        return self._item._anim.shot

    def _get_shot_valid_blast_path(self, shot):
        blast_folder = shot.anim.blast.folder.dirname.get()
        d, b = os.path.split(blast_folder)
        return os.path.normpath(
            os.path.join(
                d,
                'VALID=' + b,
                b.split('-', 1)[0] + '-anim_blasts.#.png'
            )
        )

    def _get_shot_sound(self, shot):
        return None

    def _get_blast_seq_path(self, blast_path):
        name = os.path.basename(
            os.path.normpath(
                os.path.join(
                    blast_path, '..', '..'
                )
            )
        )
        return os.path.join(blast_path, name + '.#.png')

    def _get_reel_folder(self, path):
        if not os.path.isdir(path):
            # when it's a movie....
            path = os.path.dirname(path)
        reels = os.path.join(os.path.dirname(path), 'REELS')
        if not os.path.exists(reels):
            os.makedirs(reels)
        return reels


class PlayBlastExploreAction(ExploreEditAction):

    def _get_edited_path(self, button):
        path = button.replace('/', '\\')
        return path


class ShowPlayBlastManager(MayaToolActionScript):
    _anim = flow.Parent(2)

    montage_range = flow.Computed([-1, -1])

    _play_blast_sequence = flow.Child(PlayBlastPlaySeqAction)
    _play_blast_movie = flow.Child(PlayBlastPlayMovAction)
    _play_bab = flow.Child(PlayBABAction)
    _explore_blast = flow.Child(PlayBlastExploreAction)

    def compute_child_value(self, child_value):
        if child_value == self.montage_range:
            montage = self._anim.get_montage()
            first = montage.first.get()
            last = montage.last.get()
            self.montage_range.set([first, last])
        else:
            super(ShowPlayBlastManager, self).compute_child_value(child_value)

    def get_publish_blast_action(self):
        return self._anim.blast._publish_blast

    def needs_dialog(self):
        return False

    def get_scene(self):
        return self._anim.scene

    def run(self, button):
        self.message.set(
            "<font colot='yellow'>This function is not yet implemented.\nContact support if needed.</font>")
        scene_path = self.get_scene().path()
        dir, base = os.path.split(scene_path)
        local_path = 'E:\\LOCAL_STORE_P' + os.path.splitdrive(dir)[-1] + '\\' + str(base.split('.', 1)[0]) + '_blasts'

        default_camera = ''
        cameras = self._anim.get_casting().get_blast_camera_names()
        if cameras:
            default_camera = cameras[0]

        montage_range_value = self.montage_range
        play_seq_action = self._play_blast_sequence
        play_movie_action = self._play_blast_movie
        play_bab_action = self._play_bab
        explore_action = self._explore_blast
        publish_blast_action = self.get_publish_blast_action()

        show_playblast_manager(
            montage_range_value,
            play_seq_action, play_movie_action, play_bab_action,
            explore_action,
            publish_blast_action,
            default_camera, local_path, scene_path
        )
        return self.get_result(close=True)


def _do_create_cfx_export_sets(cfx_asset_namespaces):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.create_cfx_export_sets(cfx_asset_namespaces, lambda x: sys.stderr.write('%s\n' % (x,)))


class CreateCFXExportSetsAction(MayaToolActionScript):
    ICON = 'selection_set'

    _anim_task = flow.Parent(3)

    def get_buttons(self):
        self.message.set('This will create all the missing CFX EXPORT SET with default content.')
        return ['Go']

    def run(self, button):
        cfx_asset_namespaces = self._anim_task.shot.casting.get_asset_namespaces()
        _do_create_cfx_export_sets(cfx_asset_namespaces)
        return self.get_result(close=True)


class ExportToAssetMod(flow.Action):

    _anim = flow.Parent(2)

    CANCEL, OK = 'Cancel', 'Export !'

    def allow_context(self, context):
        try:
            import maya.cmds
        except ImportError:
            return False
        return self._anim.is_workcase()

    def get_buttons(self):
        from ...organ_procs import utils

        try:
            destination = self._anim.get_case_asset()
        except Exception:
            destination = None
        if destination:
            destination = destination.mod.scene.path()
            ok, why = utils.can_write(destination, True, lambda x: None)
            if ok:
                self.message.set("You are about to export the current scene into %r" % destination)
                return [self.CANCEL, self.OK]
            self.message.set('Cannot save %s: %s' % (destination, why))
        else:
            self.message.set("Cannot find corresponding asset !")
        return [self.CANCEL]

    def run(self, button):
        import tempfile
        import os

        import maya.cmds as cmds
        from ...organ_procs.assets.maya import add_selection_to_set

        if button == self.CANCEL:
            return
        current_scene = cmds.file(q=True, sn=True)
        tmp_file = tempfile.NamedTemporaryFile(suffix='.ma', delete=False).name

        asset = self._anim.get_case_asset()
        destination = asset.mod.scene.path()

        cmds.file(rename=tmp_file)
        cmds.file(save=True)

        parents = []
        bksn_content = []
        to_remove = set()
        for reference in cmds.ls(type='reference'):
            try:
                nodes = cmds.referenceQuery(reference, nodes=True)
            except RuntimeError:
                continue
            nodes = cmds.ls(nodes, long=True)
            sets = cmds.ls(nodes, type='objectSet') or []
            for object_set in sets:
                if not cmds.sets(object_set, q=True, renderable=True):
                    content = cmds.sets(object_set, q=True, nodesOnly=True) or []
                    bksn_content += cmds.ls(content, visible=True) or []
            parents.append(nodes[0])

        cmds.select(cmds.ls(visible=True))
        cmds.file(destination, exportSelected=True, constructionHistory=False, constraints=False, force=True, type='mayaAscii')
        cmds.file(destination, ignoreVersion=True, open=True, options="v=0;", force=True, type="mayaAscii")

        to_select = []
        for object in bksn_content:
            if cmds.ls(object):
                to_select.append(object)
        cmds.select(to_select)
        add_selection_to_set(asset.asset_config.bksn_set_name.get(), lambda x: None)

        exported = []
        for obj in parents:
            parent = cmds.listRelatives(obj, parent=True, fullPath=True)
            if parent:
                obj = cmds.parent(obj, world=True)
                exported += obj
                to_remove.add(parent[0])

        asset_group = cmds.group(n='asset_group')
        exported = cmds.parent(exported, asset_group)

        for obj in (exported + cmds.listRelatives(exported, allDescendents=True)):
            try:
                namespace = cmds.ls(obj, showNamespace=True)[1]
            except IndexError:
                continue
            if namespace:
                try:
                    cmds.rename(obj, obj.rsplit(':', 1)[-1])
                except RuntimeError:  # Read-Only
                    pass

        for obj in to_remove:
            if not cmds.ls(obj):
                continue
            parents = [obj]
            while cmds.listRelatives(parents[-1], parent=True):
                parents = parents + cmds.listRelatives(parents[-1], parent=True, fullPath=True)
            for parent in parents:
                try:
                    cmds.delete(parent)
                except (ValueError, RuntimeError):
                    pass
        cmds.file(save=True)
        asset.mod.scene.maya_edit.run('')

        cmds.file(tmp_file, open=True, options="v=0;", force=True, type="mayaAscii")
        cmds.file(rename=current_scene)

        os.remove(tmp_file)



class BaseMayaContextTools(MayaContext):
    ICON = 'maya_tools'

    update_range = flow.Child(UpdateRangeClientAction)
    save_range = flow.Child(SaveRangeClientAction)
    create_additional_bksn = flow.Child(CreateAdditionalBksnClientAction)
    edit_casting = flow.Child(EditCastingAction)
    apply_casting = flow.Child(ApplyCastingAction)
    playblast_manager = flow.Child(ShowPlayBlastManager).ui(label='PlayBlast Manager')
    export_to_asset_mod = flow.Child(ExportToAssetMod)


class CFXHelpAction(flow.Action):
    ICON = 'help'

    def needs_dialog(self):
        return False

    def run(self, button):
        os.startfile("https://sites.google.com/supamonks.com/workflows/cfx?authuser=0")


class CFXContextTools(flow.Object):
    ICON = 'cfx'

    create_cfx_export_sets = flow.Child(CreateCFXExportSetsAction).ui(label='Make CFX Set')
    help = flow.Child(CFXHelpAction)


class CameraChoice(flow.values.ChoiceValue):

    def choices(self):
        try:
            import maya.cmds as cmds
        except ImportError:
            return []
        return cmds.ls(cameras=True, long=True)


class ExportMayaCamAction(SmksAction):

    ICON = 'alembic'

    _shot = flow.Parent(3)
    _anim = flow.Parent(2)
    camera = flow.Param('', CameraChoice)

    OK = 'Export Camera and Publish'

    def __init__(self, parent, name):
        super(ExportMayaCamAction, self).__init__(parent, name)

    def allow_context(self, context):
        try:
            self._anim.rumba_inputs
        except AttributeError:
            return False
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return super(ExportMayaCamAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_utils
        from smks_studio.flow.organ.organ_procs.assets import print_message
        exported = maya_utils.export_alembic_cache(self._anim.rumba_inputs.cam.filename.get(), [self.camera.get()], print_message)
        self._anim.rumba_inputs.cam.do_publish("Exported from layout", True)


class ExportMayaActorsAction(SmksAction):

    ICON = 'alembic'

    _shot = flow.Parent(3)
    _anim = flow.Parent(2)

    OK = 'Export Selection and Publish!'

    def __init__(self, parent, name):
        super(ExportMayaActorsAction, self).__init__(parent, name)

    def allow_context(self, context):
        try:
            self._anim.rumba_inputs
        except AttributeError:
            return False
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Export selection as actors")
        return super(ExportMayaActorsAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_utils
        from smks_studio.flow.organ.organ_procs.assets import print_message
        exported = maya_utils.export_alembic_cache(self._anim.rumba_inputs.actors.filename.get(), [], print_message,
                                        selection_set=['*:*_BKSN', 'ADDITIONAL_BKSN'])
        self._anim.rumba_inputs.actors._exported.set(exported)
        self._anim.rumba_inputs.actors.do_publish("Exported from layout", True)



class ExportMayaDecorsAction(SmksAction):
    ICON = 'alembic'

    _shot = flow.Parent(3)
    _anim = flow.Parent(2)
    animated = flow.BoolParam(False)

    OK = 'Export Selection and Publish!'

    def __init__(self, parent, name):
        super(ExportMayaDecorsAction, self).__init__(parent, name)

    def allow_context(self, context):
        try:
            self._anim.rumba_inputs
        except AttributeError:
            return False
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Export selection as decors")
        return super(ExportMayaDecorsAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_utils
        from smks_studio.flow.organ.organ_procs.assets import print_message
        start, end = -1, -1
        if not self.animated.get():
            start, end = 1, 1
        exported = maya_utils.export_alembic_cache(self._anim.rumba_inputs.decors.filename.get(), [], print_message,
                                        start=start, end=end, selection_set=['*:*_BKSN', 'ADDITIONAL_BKSN'])
        self._anim.rumba_inputs.decors._exported.set(exported)
        self._anim.rumba_inputs.decors.do_publish("Exported from layout", True)


class MayaContextTools(BaseMayaContextTools):
    cfx = flow.Child(CFXContextTools)
    export_cam = flow.Child(ExportMayaCamAction)
    export_actors = flow.Child(ExportMayaActorsAction)
    export_decors = flow.Child(ExportMayaDecorsAction)


class OpenSceneAction(ActionMirror):
    ICON = 'maya_anim'

    SHOW_IN_PARENT_INLINE = True

    _anim_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self._mirrored = self._anim_parent.scene.maya_edit


class OpenBlastAction(flow.Action):
    ICON = "pdplayer"
    SHOW_IN_PARENT_INLINE = True

    _anim_parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._anim_parent.blast.play.run(button)


class InitializeAnimAction(ActionMirror):

    ICON = 'init-file'

    _scene = flow.Parent()
    _anim = flow.Parent(2)

    def __init__(self, parent, name):
        super(InitializeAnimAction, self).__init__(parent, name)
        self._mirrored = self._anim.initialize

    def run(self, button):
        super(InitializeAnimAction, self).run(button)


class AnimMayaShotTaskScene(MayaShotTaskScene):
    ICON = 'maya_anim'

    initialize = flow.Child(InitializeAnimAction)


class ShotBABPDPlayer(BABPDPlayer):

    _anim = flow.Parent()
    nb_shots = flow.SessionParam(3).ui(label="Shots count in BAB")

    OK = 'Run PDPlayer'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.OK]

    def _get_edited_path(self, button):
        current_shot = self._anim.shot
        return current_shot.anim.blast.folder.get_valid_dirname()

    def _get_edited_paths(self, button):
        current_shot = self._anim.shot
        current_index = current_shot.montage.index.get()
        shots = current_shot.sequence.shots
        shots = shots.mapped_items()
        bab_shots = list()
        range = int((self.nb_shots.get()-1) / 2)
        for shot in shots:
            shot_index = shot.montage.index.get()
            if shot_index >= current_index - range and shot_index <= current_index + range:
                bab_shots.append((shot_index, shot.anim.blast.folder.get_valid_dirname()))
        return [x[1] for x in sorted(bab_shots, key=lambda x: x[0])]


class GoToLastJobAction(flow.Action):

    _anim = flow.Parent()

    def allow_context(self, context):
        return len(self._anim.init_jobs.mapped_names())

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._anim.init_jobs.get_mapped(self._anim.init_jobs.mapped_names()[-1]).oid())


class Anim(ShotTask):
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/animation/anim"
    ICON = 'anim'

    initialize = flow.Child(SubmitInitializeAction).ui(hidden=True)
    init_jobs = flow.Child(InitializeJobs).ui(hidden=True)

    open_anim = flow.Child(OpenSceneAction).ui(hidden=True)
    open_blast = flow.Child(OpenBlastAction).ui(hidden=True)

    scene = flow.Child(AnimMayaShotTaskScene)

    submit_blast = flow.Child(BlastSubmitJobs).ui(hidden=True)
    blast = flow.Child(PlayBlastGroup)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    on_validate_options = flow.Child(OnValidateParams)
    publish = flow.Child(PublishAll).ui(hidden=True)

    bab = flow.Child(ShotBABPDPlayer)

    last_job = flow.Child(GoToLastJobAction).ui(hidden=True)
    log = flow.Child(EventLog).ui(hidden=True)

    def get_casting(self):
        return self.shot.casting

    def get_maya_context(self):
        return self.tools

    def on_validate(self, rvs_file):
        if rvs_file == self.scene:

            # OBSOLETE
            # if self.on_validate_options.do_blast.get():
            #     self.log.add_entry('Validate Scene', 'Submitting blast job.')
            #     self.shot.anim.submit_blast.submit.reset()
            #     self.shot.anim.submit_blast.submit.publish_message.set('<MAYAPY> Blast after anim validation')
            #     self.shot.anim.submit_blast.submit.run(self.shot.anim.submit_blast.submit.WITH_LAST_PARAM)

            if self.on_validate_options.do_bake.get():
                self.log.add_entry('Validate Scene', 'Submitting bake job.')
                self.shot.bake.update_archive.submit.submit_from_anim_validation()
            else:
                self.log.add_entry('Validate Scene', 'Configured to not submit bake...')

    def summary(self):
        summary = self.scene.summary()
        jobs_summary = self.init_jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary

    def products_names(self):
        return self.blast.folder.products().keys()

    def products(self):
        return self.blast.folder.products()


class RumbaSubmitInitializeAction(SubmitInitializeAction):
    """
    Keep this action available but hide it for users
    """
    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.TECH):
            return False
        return True


class GoToLastRumbaJobAction(flow.Action):

    _anim = flow.Parent()

    def allow_context(self, context):
        return len(self._anim.init_jobs.mapped_names())

    def needs_dialog(self):
        return False

    def run(self, button):
        jobs = self._anim.init_rumba_scene_jobs
        return self.get_result(goto=jobs.get_mapped(jobs.mapped_names()[-1]).oid())


class RumbaAnimEdit(RumbaEdit):
    _anim = flow.Parent(2)

    def get_environment_dict(self, button, for_rendering=False):
        env = super(RumbaAnimEdit, self).get_environment_dict(button, for_rendering)
        env["PROJECT_ASSETS_PATH"] = self.root().project().banks.get_default_bank().path()
        env["PROJECT_FILM_PATH"] = self._anim.shot.sequence.film.repo_path()
        return env


class RumbaAnimScene(RumbaScene):
    _shot_task = flow.Parent()
    rumba_edit = flow.Child(RumbaAnimEdit).ui(label='Open in Rumba').ui(hidden=True)
    update_rumba = flow.Child(SubmitUpdateRumbaAction).ui(hidden=True)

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


class RumbaAnim(Anim):
    ICON = 'rumba'

    initialize = flow.Child(RumbaSubmitInitializeAction)
    initialize_rumba = flow.Child(SubmitInitializeRumbaAction).ui(hidden=True)
    init_rumba_scene_jobs = flow.Child(InitRumbaSceneJobs).ui(hidden=True)
    scene = flow.Child(Anim.scene.related_type)
    rumba_inputs = flow.Child(RumbaInputs)
    rumba_scene = flow.Child(RumbaAnimScene)
    last_job = flow.Child(GoToLastRumbaJobAction)

    def get_film_seq_shot_dept(self):
        shot = self.shot
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()

        return film_name, seq_name, shot_name, Anim.__name__

    def summary(self):
        summary = self.rumba_scene.summary()
        jobs_summary = self.init_rumba_scene_jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary

    def on_validate(self, rvs_file):
        if rvs_file == self.rumba_scene:
            if self.on_validate_options.do_bake.get():
                self.log.add_entry('Validate Scene', 'Submitting bake job.')
                self.shot.bake.update_archive_from_rumba.submit.submit_from_anim_validation()

    @classmethod
    def departments(cls):
        return [Anim.__name__.title()]
