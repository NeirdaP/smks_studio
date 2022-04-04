# lib imports

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports

from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.vrak import VrakStage


class GenericProjVrak(VrakStage):
    pass


class DefaultShadingVrak(GenericProjVrak):

    bank = flow.Parent(2)


class DefaultLightingVrak(GenericProjVrak):

    bank = flow.Parent(2)


class RenderSettingsVrak(GenericProjVrak):

    proj = flow.Parent(2)


class ProjVraks(SmksObject, FolderMixin):

    ICON = 'vrak'

    default_shading = flow.Child(DefaultShadingVrak)  # type: DefaultShadingVrak
    default_lighting = flow.Child(DefaultLightingVrak)  # type: DefaultLightingVrak
    render_settings = flow.Child(RenderSettingsVrak)  # type: RenderSettingsVrak

    def get_all_stage_paths(self):
        return [
            self.default_shading.filename.get(),
            self.default_lighting.filename.get(),
            self.render_settings.filename.get(),
        ]
    
    def on_validate(self, child):  # this is needed by contained reversionned file. It's called upon validation
        pass
