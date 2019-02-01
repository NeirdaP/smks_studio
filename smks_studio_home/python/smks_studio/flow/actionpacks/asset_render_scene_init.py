

raise RuntimeError('--OBSOLET MODULE-- '+__name__)


import os

from kabaret import flow

from .asset_anim import (
    AssetInitAnimJob, SubmitInitializeAction,
    RunJobAction, InitializeJobs
)


class InitRenderSceneJob(AssetInitAnimJob):

    _anim = flow.Parent(3).ui(hidden=True)
    _render = flow.Parent(3)

    def get_anim_first_last(self):
        return self._render.montage.first.get(), self._render.montage.last.get()

    def get_casting_asset_infos(self):
        anim = self._render.asset_action_framing.asset_actions.asset.anim
        return anim.get_casting_asset_infos(with_lightset=True)

    def get_maya_settings(self):
        exemple = '''
        {
            'width': 1920, 
            'height': 1080,
            'padding': 4, 
            'pixel_aspect_ratio': 1.0, 
            'maya_project_path': u'P:/KABARET_PROJECTS/OrganProj/AWAY/MayaProjects', 
            'frame_rate': 25, 
            'user_away_path': u'P:/KABARET_PROJECTS/OrganProj/AWAY/Users/dee', 
        }

        '''
        return {
            'width': 1920,
            'height': 1080,
            'padding': 4,
            'pixel_aspect_ratio': 1.0,
            'maya_project_path': self.root().project().get_maya_project_path().replace('\\', '/'),
            'frame_rate': 25,
            'user_away_path': self.root().project().get_user_away_path().replace('\\', '/'),
        }

class SubmitRenderInitializeAction(SubmitInitializeAction):

    _group = flow.Parent()

    def get_buttons(self):
        return ['Initialize Render Scene']

    def _configure_job(self, job, button):
        pass

class InitRenderSceneJobs(InitializeJobs):

    @classmethod
    def mapped_type(cls):
        return InitRenderSceneJob

    def _update_stats(self, message):
        message.set('No Statistic for Anim init :/')

class InitializeGroup(flow.Object):

    ICON = 'job'

    anim = flow.Parent().ui(hidden=True)
    render = flow.Parent()
    submit = flow.Child(SubmitInitializeAction)
    jobs = flow.Child(InitRenderSceneJobs).ui(sort_by="Date", sort_order="desc")
