import os

from kabaret import flow

from smks_kabaret.flow import SmksObject
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.burrow.project.asset.role import AssetRoleSettings
from smks_studio.flow.burrow.work_files.lookdev import RenderSetChoicesMeta
from smks_studio.flow.common.settings import BaseSettings
from smks_studio.flow.common.settings.image import (
    ImageSettings, ImageExtensionValue, BlenderEngineValue, RenderDeviceValue
)
from smks_studio.utils.flow_utils import convert_dict_to_flow_tree


class BlenderRenderingSettings(SmksObject):
    engine = flow.Param(BlenderEngineValue.default_value(), BlenderEngineValue)
    device = flow.Param(RenderDeviceValue.default_value(), RenderDeviceValue)


class RenderSoftwareChoice(SmksChoiceValue):
    MAYA = "Maya"
    BLENDER = "Blender"
    CHOICES = [MAYA, BLENDER]


class RenderEngineChoice(SmksChoiceValue):
    RENDERMAN = "Renderman"
    ARNOLD = "Arnold"
    CHOICES = [RENDERMAN, ARNOLD]


class RenderingSettings(SmksObject):
    ICON = 'settings'
    render_software = flow.Param(RenderSoftwareChoice.MAYA, RenderSoftwareChoice)
    format = flow.Param('exr (multichannel)', ImageExtensionValue)
    maya_engine = flow.Param(RenderEngineChoice.ARNOLD, RenderEngineChoice)
    blender_local = flow.Child(BlenderRenderingSettings).ui(expanded=True)
    blender_farm = flow.Child(BlenderRenderingSettings).ui(expanded=True)

    render_ranch_threshold = flow.IntParam(50)

    def reset(self):
        self.format.set('png')

    def as_dict(self):
        from smks_studio.flow.common.action.environment import Environment
        if os.getenv(Environment.SMKS_RENDER_ENV):
            blender_settings = self.blender_farm
        else:
            blender_settings = self.blender_local
        ret = dict(
            render_engine=blender_settings.engine.get(),
            render_format=self.format.get(),
            render_device=blender_settings.device.get(),
        )
        return ret

    def set_settings(self, lighting_render_settings):
        self.format.set(lighting_render_settings.extension.get())


class CompExtensionValue(flow.values.ChoiceValue):
    STRICT_CHOICES = False

    def choices(self):
        import smks_studio.flow.common.dcc_scripts.nuke.py_render.out_config as out_config
        return [''] + out_config.get_config_names()


class CompositingSettings(SmksObject):
    ICON = 'settings'
    format = flow.Param('', CompExtensionValue)

    def as_dict(self):
        ret = dict(
            format=self.format.get(),
        )
        return ret


class LookdevSettings(SmksObject):
    ICON = "settings"

    MAYA_TURN = RenderSetChoicesMeta("MAYA")
    BLENDER_TURN = RenderSetChoicesMeta("BLENDER")

    SETTINGS = {
        "maya": {
            "client": MAYA_TURN,
            "intern": MAYA_TURN,
        },
        "blender": {
            "client": BLENDER_TURN,
            "intern": BLENDER_TURN,
        }
    }

    default_render_set = convert_dict_to_flow_tree("RenderSetSettings", SETTINGS)

    def get_render_set_for(self, name, dcc=None, inherit_from_project=False):
        """
        Returns the appropriate turn scene
        Using project settings, if "client" or "intern"
        """
        if inherit_from_project:
            dcc = self.root().project().settings.global_settings.main_dcc.get().lower()

        dcc_render_sets = getattr(self.default_render_set, dcc)

        if hasattr(dcc_render_sets, name):
            return getattr(dcc_render_sets, name).get()
        else:
            # Return intern render set
            return dcc_render_sets.intern.get()


class MayaSettings(SmksObject):
    _main_settings = flow.Parent()

    ICON = 'settings'

    def __init__(self, parent, name):
        super(MayaSettings, self).__init__(parent, name)
        self.project_path = self.get_maya_project_path()
        self.user_away_path = self.get_user_away_path()

    def as_dict(self):
        ret = dict(
            maya_project_path=self.project_path,
            user_away_path=self.user_away_path,
            height=self._main_settings.image.height.get(),
            width=self._main_settings.image.width.get(),
            frame_rate=self._main_settings.image.frame_rate.get()
        )
        return ret

    def get_maya_project_path(self):
        return os.path.join(self.root().project().get_away_path(), 'MayaProjects').replace('\\', '/')

    def get_user_away_path(self):
        return os.path.join(self.root().project().get_away_path(), 'Users', os.environ['USERNAME'])

    def set_settings(self, settings):
        pass


class BurrowImageSettings(ImageSettings):
    pass


class AssetSettings(SmksObject):
    ICON = "settings"
    turn = convert_dict_to_flow_tree("AssetTurnSettings", {"duration": {"default": 100, "char": 126}})
    roles = convert_dict_to_flow_tree("AssetRoleSettings", AssetRoleSettings)


class NamingConventionChoices(flow.values.ChoiceValue):

    def choices(self):
        from smks_core import naming_conventions
        conventions = naming_conventions.get_convention_names()

        return conventions


class DCCChoice(flow.values.ChoiceValue):
    def choices(self):
        return ["BLENDER", "MAYA"]


class GlobalSettings(SmksObject):
    """
    * Shots Start Frame: First frame of all shots, if None (not set), shots starts at the frame defined in montage
    * Bake Start Frame: Start frame of bake, if None (not set), the bake use the shot actual range
    * Simulation Pre-roll: Frames count for the pre-roll, if set, the bake will take count the this number of frame before
    the actual start frame.
    * Bake Samples: inter frame value (e.g. 0,5 = bake one more frame between two frame (1 - 1,5 - 2 - 2,5...))
    * Auto validate bake: If set to True/On, the Animation alembic cache will be validate after the bake.
    """
    ICON = "settings"

    naming_convention = flow.Param([], NamingConventionChoices)
    main_dcc = flow.Param("", DCCChoice)
    shots_start_frame = flow.Param(None)
    bake_start_frame = flow.Param(None)
    bake_samples = flow.IntParam(1)
    simulation_preroll = flow.IntParam(101)

    def reset(self):
        self.shots_start_frame.set(None)
        self.bake_start_frame.set(None)
        self.simulation_preroll.set(101)

    def as_dict(self):
        ret = dict(
            shots_start_frame=self.shots_start_frame.get(),
            bake_start_frame=self.bake_start_frame.get(),
            simulation_preroll=self.simulation_preroll.get(),
        )
        return ret

    def set_settings(self, settings):
        self.shots_start_frame.set(settings.shots_start_frame.get())
        self.bake_start_frame.set(settings.bake_start_frame.get())
        self.simulation_preroll.set(settings.simulation_preroll.get())


class LightingRenderSettings(SmksObject):
    ICON = 'settings'

    extension = flow.Param('exr', ImageExtensionValue)

    def reset(self):
        self.extension.set('exr')

    def as_dict(self):
        ret = dict(
            extension=self.extension.get(),
        )
        return ret

    def set_settings(self, lighting_render_settings):
        self.extension.set(lighting_render_settings.extension.get())


class CompExtensionValue(flow.values.ChoiceValue):
    STRICT_CHOICES = False

    def choices(self):
        import smks_studio.flow.organ.organ_procs.nuke.py_render.out_config as out_config
        return out_config.get_config_names()

    def get_extension(self):
        import smks_studio.flow.organ.organ_procs.nuke.py_render.out_config as out_config
        return out_config.get_config_extension(self.get())


class CompoRenderSettings(SmksObject):
    ICON = 'settings'

    extension = flow.Param('png', CompExtensionValue)

    def reset(self):
        self.extension.set('png')

    def as_dict(self):
        ret = dict(
            extension=self.extension.get(),
        )
        return ret

    def set_settings(self, compo_render_settings):
        self.extension.set(compo_render_settings.extension.get())


class MayaSettings(SmksObject):
    ICON = 'settings'

    _main_settings = flow.Parent()

    def __init__(self, parent, name):
        super(MayaSettings, self).__init__(parent, name)
        self.project_path = self.get_maya_project_path()
        self.user_away_path = self.get_user_away_path()

    def as_dict(self):
        ret = dict(
            maya_project_path=self.project_path,
            user_away_path=self.user_away_path,
            height=self._main_settings.image.height.get(),
            width=self._main_settings.image.width.get(),
            frame_rate=self._main_settings.image.frame_rate.get()
        )
        return ret

    def get_maya_project_path(self):
        return os.path.join(self.root().project().get_away_path(), 'MayaProjects').replace('\\', '/')

    def get_user_away_path(self):
        return os.path.join(self.root().project().get_away_path(), 'Users', os.environ['USERNAME'])

    def set_settings(self, settings):
        pass


class Settings(BaseSettings):
    image = flow.Child(BurrowImageSettings)
    maya = flow.Child(MayaSettings).ui(hidden=True)
    global_settings = flow.Child(GlobalSettings).ui(label="Global")
    rendering = flow.Child(RenderingSettings)
    compositing = flow.Child(CompositingSettings)
    asset = flow.Child(AssetSettings)
    lookdev = flow.Child(LookdevSettings)

    def set_settings(self, settings):
        super(Settings, self).set_settings(settings)
        self.global_settings.set_settings(settings.global_settings)
        self.rendering.set_settings(settings.rendering)
        self.compositing.set_settings(settings.compositing)

    def as_dict(self):
        result_dict = super(Settings, self).as_dict()
        result_dict.update(self.global_settings.as_dict())
        result_dict.update(self.rendering.as_dict())
        result_dict.update(self.compositing.as_dict())
        return result_dict

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.PROD)

    def get_lighting_task_type(self):
        from smks_studio.flow.burrow.project.shot.lighting import BlenderLightingTask, MayaLightingTask
        render_software = self.rendering.render_software.get()
        if render_software == self.rendering.render_software.MAYA:
            return MayaLightingTask
        else:
            return BlenderLightingTask

    def get_lookdev_task_type(self):
        from smks_studio.flow.burrow.project.asset.lookdev import BlenderLookdevTask, MayaLookdevTask
        render_software = self.rendering.render_software.get()
        if render_software == self.rendering.render_software.MAYA:
            return MayaLookdevTask
        else:
            return BlenderLookdevTask

# class Settings(BaseSettings):
#     ICON = 'settings'
#
#     image = flow.Child(ImageSettings)
#     maya = flow.Child(MayaSettings).ui(hidden=True)
#
#     def get_maya_settings_dict(self):
#         settings = self.image.as_dict()
#         settings.update(self.maya.as_dict())
#         return settings
#
#     def set_settings(self, settings):
#         self.image.set_settings(settings.image)
#
#     def as_dict(self):
#         result_dict = self.image.as_dict()
#         result_dict.update(self.maya.as_dict())
#         return result_dict
#
#     def _fill_ui(self, ui):
#         from smks_kabaret.flow.user import UserType
#         try:
#             current_user = self.root().session().cmds.Flow.current_user()
#         except AttributeError:
#             return
#         ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST)
