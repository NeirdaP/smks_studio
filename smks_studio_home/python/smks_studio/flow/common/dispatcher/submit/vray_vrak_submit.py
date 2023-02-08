"""
Submitter for Vrak job using Vrak
for now, but do not use Vrak anymore so it may be obsolete
"""

import os

from kabaret import flow as flow

from smks_studio.flow.common.dispatcher.submit import (
    DispatcherSettingsGroup, SettingValue
)

def get_render_eids_from_vrak(vrak_path, result_flag=None):
    """
    print Render items id of the vrak stage between result_flag
    :param result_flag:
    """
    import sys
    import json

    from slop.app.script_app import ScriptApp
    from vrak import scene as vrak_scene

    title = 'Get Render Eids'

    eids = []
    do_reset = False
    if not vrak_scene.Scene._THE_SCENE:
        slop_app = ScriptApp(title=title, stage_to_open=vrak_path)
        do_reset = True
    else:
        slop_app = vrak_scene.Scene._THE_SCENE._app
    scene = slop_app.session().stage().scene(refreshed=True)

    for item_id, item in scene.items():
        if item.is_active() and item.is_branch_active() and (item.kind() == 'Render'
                                                             or item.kind() == 'RenderMask'
                                                             or item.kind() == 'VrayExporter'):
            eids.append(item_id)
    if result_flag:
        sys.stdout.write(result_flag)
        sys.stdout.write(json.dumps(eids))
        sys.stdout.write(result_flag)

    if do_reset:
        vrak_scene.reset()
        del slop_app
    return eids


class CamNamesValue(SettingValue):

    def get_default_value(self):
        v = ['AnimBake:CAM']
        shot = self.get_dispatcher_group().get_shot()
        if shot is not None:
            v = ' '.join(shot.casting.get_render_camera_names())
        return v


class UpdateEidsFromVrakAction(flow.Action):
    _main_settings = flow.Parent(3)
    _settings = flow.Parent()

    CANCEL = 'Cancel'

    def get_vrak_stage(self):
        return self._main_settings.get_vrak_object()

    def get_eids_value(self):
        return self._settings.vrak_render_eids

    def needs_dialog(self):
        stage = self.get_vrak_stage()
        return stage is None or not os.path.exists(stage.path())

    def run(self, button):
        if button == self.CANCEL:
            return
        from smks_studio.utils.python import get_call_script
        import subprocess
        import sys
        import json

        RESULT_FLAG = "-- Result --"

        stage = self.get_vrak_stage()
        eids_value = self.get_eids_value()

        eids = []
        stage_path = stage.get_valid_filename()
        if os.path.isfile(stage_path):
            try:
                import maya.cmds
            except:
                env = stage.vrak_edit.get_environment_dict('')
                def_script, call_script = get_call_script(get_render_eids_from_vrak, vrak_path=stage_path,
                                                          result_flag=RESULT_FLAG)
                try:
                    result = subprocess.check_output([sys.executable, '-c', def_script + '\n' + call_script], env=env,
                                                     stderr=subprocess.STDOUT)
                    result = str(result).split(RESULT_FLAG)[-2]
                except subprocess.CalledProcessError:
                    sys.stderr.write("Get render eids failed !\n")
                else:
                    eids = json.loads(result)
            else:
                os.environ.update(stage.vrak_edit.get_environment_dict(''))
                eids = get_render_eids_from_vrak(stage_path)
        if eids:
            eids_value.defaults.set(' '.join(set(eids_value.get_default() + eids)))
        eids_value.touch()


class ResetDefaultEidsAction(flow.Action):
    eids_value = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self.eids_value.reset()


class AddEidsValueAction(flow.Action):
    eids_value = flow.Parent()
    node_name = flow.SessionParam()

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
                self.eids_value.add(v)
                self.eids_value.touch()
        return self.get_result()


class VrakRenderEidsValue(flow.values.MultiChoiceValue):
    STRICT_CHOICES = False

    defaults = flow.Param('')
    add_eid = flow.Child(AddEidsValueAction)
    reset_list = flow.Child(ResetDefaultEidsAction)

    @classmethod
    def get_default(cls):
        return ['Renderers/RGB']

    def reset(self):
        self.set([])

    def resolved(self):
        return self.get()

    def choices(self):
        try:
            return [i.strip() for i in self.defaults.get().split(' ')]
        except:
            return ['Error in choice list !']


class VrakRenderLayerValue(flow.values.Value):

    def summary(self):
        return ' (<- You should not have to change that...)'


class VrakSettingsGroup(DispatcherSettingsGroup):
    update_eids_from_vrak = flow.Child(UpdateEidsFromVrakAction)

    vrak_render_eids = flow.Param(
        VrakRenderEidsValue.get_default(), VrakRenderEidsValue
    ).ui(editor='multichoice')
    vrak_render_layer = flow.Param('VRAK', VrakRenderLayerValue)
    cam_names = flow.Param('', CamNamesValue)
