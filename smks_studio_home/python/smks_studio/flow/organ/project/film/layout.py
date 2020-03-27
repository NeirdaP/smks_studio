import logging

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksAction

from smks_studio.flow.organ.jobs.local_job import RunJobAction

from .anim import BaseMayaContextTools, Anim, AnimMayaShotTaskScene, EventLog
from .anim_bake import RumbaInputs
from .shot import Casting, Montage
from .layout_split import SplitGroup
from ...action.maya_client_actions import MayaToolActionScript
from .shot_task import ShotTask, MayaShotTaskScene

from .blast import PlayBlastGroup, BlastSubmitJobs


class OnValidateParams(SmksObject):
    ICON = 'rvs_valid'

    do_split = flow.Param(False).ui(editor='bool')


class LayoutScene(AnimMayaShotTaskScene):
    _task = flow.Parent()
    sequence = flow.Parent(2)

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''

        task_name = self._task.name()

        seq = self.sequence
        film = seq.film

        seq_name = seq.name()
        film_name = film.name()

        return film_name + '_' + seq_name + '-' + task_name + ext


def edit_shots(layout, smks_studio_import_path):
    from ...organ_procs.maya import layout_gui as maya_layout_gui
    import sys

    if smks_studio_import_path not in sys.path:
        sys.path.append(smks_studio_import_path)

    maya_layout_gui.show_panel(layout)


class EditShotsMayaClientAction(flow.Action):
    _layout = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        import smks_studio
        import os
        smks_studio_import_path = os.path.dirname(os.path.dirname(smks_studio.__file__))
        edit_shots(self._layout, smks_studio_import_path)
        return self.get_result(close=True)


class EditShotsStandaloneAction(EditShotsMayaClientAction):
    _layout = flow.Parent()


class CameraChoice(flow.values.ChoiceValue):

    def choices(self):
        try:
            import maya.cmds as cmds
        except ImportError:
            return []
        return cmds.ls(cameras=True, long=True)


class ExportMayaCamAction(SmksAction):

    _layout = flow.Parent(2)
    camera = flow.Param('', CameraChoice)

    OK = 'Export Camera and Publish'

    def __init__(self, parent, name):
        super(ExportMayaCamAction, self).__init__(parent, name)

    def allow_context(self, context):
        try:
            self._layout.rumba_inputs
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
        maya_utils.export_alembic_cache(self._layout.rumba_inputs.cam.filename.get(), [self.camera.get()], print_message)
        self._layout.rumba_inputs.cam.do_publish("Exported from layout", True)


class ExportMayaActorsAction(SmksAction):
    _layout = flow.Parent(2)

    OK = 'Export Selection and Publish!'

    def __init__(self, parent, name):
        super(ExportMayaActorsAction, self).__init__(parent, name)

    def allow_context(self, context):
        try:
            self._layout.rumba_inputs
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
        maya_utils.export_alembic_cache(self._layout.rumba_inputs.actors.filename.get(), [], print_message)
        self._layout.rumba_inputs.actors.do_publish("Exported from layout", True)


class ExportMayaDecorsAction(SmksAction):
    _layout = flow.Parent(2)
    animated = flow.BoolParam(False)

    OK = 'Export Selection and Publish!'

    def __init__(self, parent, name):
        super(ExportMayaDecorsAction, self).__init__(parent, name)

    def allow_context(self, context):
        try:
            self._layout.rumba_inputs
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
        maya_utils.export_alembic_cache(self._layout.rumba_inputs.decors.filename.get(), [], print_message,
                                        start=start, end=end)
        self._layout.rumba_inputs.decors.do_publish("Exported from layout", True)


class MayaContextTools(BaseMayaContextTools):
    edit_shots = flow.Child(EditShotsMayaClientAction)
    export_cam = flow.Child(ExportMayaCamAction)
    export_actors = flow.Child(ExportMayaActorsAction)
    export_decors = flow.Child(ExportMayaDecorsAction)
    # check_scene = flow.Child(CheckSceneClientAction)


class LayoutPlayBlastGroup(PlayBlastGroup):
    _layout = flow.Parent()

    def get_shot(self):
        return self._layout


class LayoutBlastSubmitJobs(BlastSubmitJobs):
    _layout = flow.Parent()

    def get_shot(self):
        return self._layout


class SubmitInitializeAction(RunJobAction):

    ICON = 'init-file'

    _layout = flow.Parent()

    validate_after_init = flow.Param(False).ui(editor='bool')
    CANCEL, OK, FORCE = 'Cancel', 'Initialize', 'Reset !'

    def _get_jobs(self, button):
        return self._layout.init_jobs

    def get_buttons(self):
        scene = self._layout.scene
        if scene.is_reversionned.get():
            locker, has_lock = scene.get_lock_infos()
            if locker is not None:
                if not has_lock:
                    self.message.set('You cannot initialize the Anim scene, %s has the lock.' % (locker,))
                    return [self.OK]

        if not scene.exists.get():
            self.message.set('This will create the Anim scene.')
        else:
            self.message.set('<font color="orange">The scene already exists.<font/> This will reset it !')
            return [self.CANCEL, self.FORCE]
        return [self.CANCEL, self.OK]

    def _configure_job(self, job, button):
        job.validate.set(self.validate_after_init.get())
        
    def run(self, button):
        if button == self.CANCEL:
            return 
        return super(SubmitInitializeAction, self).run(button)


class EmptyObject(SmksObject):
    pass


class Layout(Anim):
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/animation/layout"

    sequence = flow.Parent().ui(hidden=True)
    montage = flow.Child(Montage)
    initialize = flow.Child(SubmitInitializeAction).ui(hidden=True)

    scene = flow.Child(LayoutScene)
    tools = flow.Child(MayaContextTools).ui(hidden=True)

    submit_blast = flow.Child(Anim.submit_blast.related_type)
    blast = flow.Child(Anim.blast.related_type)

    casting = flow.Child(Casting)

    on_validate_options = flow.Child(OnValidateParams).ui(hidden=True)

    split = flow.Child(SplitGroup)
    edit_shots = flow.Child(EditShotsStandaloneAction)

    log = flow.Child(EventLog).ui(hidden=True)
    bab = flow.Child(EmptyObject).ui(hidden=True)

    def get_film_seq_shot_dept(self):
        seq = self.sequence
        film = seq.film

        shot_name = None
        seq_name = seq.name()
        film_name = film.name()

        return film_name, seq_name, shot_name, 'Layout'

    def is_workcase(self):
        return False

    def get_case_asset(self):
        return None

    def get_montage(self):
        return self.montage

    def get_casting(self):
        return self.casting

    def get_maya_context(self):
        return self.tools

    def get_settings(self):
        return self.sequence.film.get_settings()

    def get_maya_settings(self):
        return self.get_settings().maya

    def get_image_settings(self):
        return self.get_settings().image

    def get_casting_infos(self):
        '''
        Return a list of:
            [bank, asset_type, name, index, namespace, for_anim]

        Used by some clients with client.cmds.Projects.call()
        '''
        return self.get_casting().get_anim_casting_infos(usable_only=False)

    def get_shot_infos(self):
        '''
        Returns a list of:
            {'name': str, 'first': int, 'last': int, 'casting': <casting_infos>, 'anim_scene':str}
        where <casting_infos> is the same format as returned by self.get_casting_infos()

        Used by some clients with client.cmds.Projects.call()
        '''
        shots = self.sequence.shots
        ret = []
        for name in shots.mapped_names():
            shot = shots.get_mapped(name)
            ret.append(
                {
                    'name': name,
                    'first': shot.montage.first.get(),
                    'last': shot.montage.last.get(),
                    'casting': shot.casting.get_anim_casting_infos(usable_only=False),
                    'anim_scene': shot.anim.scene.filename.get(),
                }
            )
        return ret

    def set_shot_infos(self, infos):
        '''
        Update some Montage objectslib.
        the 'infos' argument must match the return value of self.get_shot_infos()
        (the anim_scene key is not used and can be missing)
        '''
        seq = self.sequence
        lo_montage = self.get_montage()
        min = lo_montage.first.get()
        max = lo_montage.last.get()
        logger = logging.getLogger('kabaret.organ')
        errors = []
        for info in infos:
            shot_name = info.get('name')
            try:
                shot = seq.shots.get_mapped(shot_name)
            except flow.MissingChildError:
                shot = seq.shots.add(shot_name)
            montage = shot.montage
            if 'first' in info:
                montage.first.set(info['first'])
            if 'last' in info:
                montage.last.set(info['last'])

            first = montage.first.get()
            if first < min:
                min = first
            last = montage.last.get()
            if last > max:
                max = last

            project = self.root().project()
            casting = shot.casting
            current_casting_namespaces = casting.mapped_names()
            casted_infos = info.get('casting', [])
            for bank_name, asset_type, asset_name, cast_id, namespace, for_anim_scene in casted_infos:
                if namespace not in current_casting_namespaces:
                    asset = None
                    try:
                        asset = project.banks.get_mapped(bank_name).assets.get_mapped(asset_name)
                    except:
                        try:
                            asset = self.sequence.film.bank.assets.get_mapped(asset_name)
                        except:
                            pass
                    if asset:
                        casting.add_asset(asset, cast_id)
                    else:
                        errors.append('Error Gettting %s asset %s/%s' % (asset_type, bank_name, asset_name))

            namespaces = [i[4] for i in casted_infos]
            for ns in current_casting_namespaces:
                if ns not in namespaces:
                    casting.remove(ns)

            casting.touch()

        lo_montage.first.set(min)
        lo_montage.last.set(max)
        if errors:
            logger.error("Following errors occurred:\n - " + '\n - '.join(errors))

    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            if self.on_validate_options.do_split.get():
                self.log.add_entry('Validate Scene', 'Submitting split job [NOT YET IMPLEMENTED]')
                self.split.submit.run(self.split.submit.OK)
            else:
                self.log.add_entry('Validate Scene', 'Configured to not submit split...')

    def _sync_with_disk(self, logger, recursive=False):
        self.casting._sync_with_disk(logger, self.scene.path())
        logger('Done syncing', self.oid(), '(recursive=%r)' % (recursive,))

    def summary(self):
        summary = self.scene.summary()
        jobs_summary = self.split.jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.ANIM]


class RumbaLayout(Layout):
    rumba_inputs = flow.Child(RumbaInputs)
