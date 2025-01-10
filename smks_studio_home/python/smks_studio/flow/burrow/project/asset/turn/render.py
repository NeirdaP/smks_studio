from kabaret import flow

from smks_kabaret.utils import find_closest_parent_of_type
from smks_studio.flow.common.dispatcher.jobs import RenderJobs
from smks_studio.flow.common.dispatcher.submit import (
    DispatcherSubmitGroup, SubmitAction, DispatcherSettingsGroup, SubmitVersion
)
from smks_studio.flow.common.dispatcher.submit import ImageSettingsGroup
from smks_studio.flow.common.dispatcher.submit import JobSettingsGroup
from smks_studio.flow.common.dispatcher.submit import MontageValue
from smks_studio.flow.common.dispatcher.submit import SequenceSettingsGroup


class TurnRenderSettingsGroup(DispatcherSettingsGroup):
    _main_settings = flow.Parent()

    def default_namespace(self):
        return "render"


class TurnStepFrameValue(MontageValue):
    _parent = flow.Parent()
    _turn = flow.Parent(4)  # type: AssetTurn

    def __init__(self, parent, name):
        super(TurnStepFrameValue, self).__init__(parent, name)
        from smks_studio.flow.burrow.project.asset import Asset
        self._asset = find_closest_parent_of_type(self, Asset)
        print(self.get())

    def compute_frame_step_from_asset_role(self):
        try:
            render_set = self._turn.render_set.get()
            duration = render_set.duration.get()
        except AttributeError:
            return 1
        step = int((duration + 1) / self._asset.get_turn_frames_count())
        return max(step, 1)

    def get_montage_value(self, montage):
        return self.compute_frame_step_from_asset_role()


class TurnFirstFrameValue(MontageValue):
    _turn = flow.Parent(4)  # type: AssetTurn

    def get_montage(self):
        return None

    def get_montage_value(self, montage):
        try:
            render_set = self._turn.render_set.get()
            return int(render_set.first_frame.get())
        except AttributeError as e:
            print(e)
        return 1


class TurnLastFrameValue(MontageValue):
    _turn = flow.Parent(4)  # type: AssetTurn

    def get_montage(self):
        return None

    def get_montage_value(self, montage):
        try:
            render_set = self._turn.render_set.get()
            return int(render_set.last_frame.get())
        except AttributeError as e:
            print(e)
        return 100


class TurnSequenceSettingsGroup(SequenceSettingsGroup):
    first = flow.Param("", TurnFirstFrameValue)
    last = flow.Param("", TurnLastFrameValue)
    step = flow.Param("", TurnStepFrameValue).ui(
        tooltip="Default step is determined from the asset role,"
                " you can configure it in the project settings"
    )


class SubmitTurnAction(SubmitAction):
    _turn = flow.Parent(2)

    job_settings = flow.Child(JobSettingsGroup)  # type: JobSettingsGroup
    render_settings = flow.Child(TurnRenderSettingsGroup)
    sequence_settings = flow.Child(TurnSequenceSettingsGroup).ui(expanded=True)
    image_settings = flow.Child(ImageSettingsGroup)

    version = flow.Param(SubmitVersion.get_default_value(),
                         SubmitVersion)

    def as_dict(self):
        settings = self.job_settings.as_dict('job')
        settings.update(self.sequence_settings.as_dict('sequence'))
        settings.update(self.image_settings.as_dict('image'))
        settings.update(self.render_settings.as_dict('render'))
        settings['version'] = self.version.resolved()
        settings['use_scene_settings'] = True
        return settings


class MayaSubmitTurnAction(SubmitTurnAction):
    render_settings = flow.Child(TurnRenderSettingsGroup)

