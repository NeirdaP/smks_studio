
import os

from kabaret import flow


from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.file.maya import MayaScene
from smks_studio.flow.organ.project.film.lighting import (
    Lighting, RunJobAction, Jobs, InitLightingJob, MayaContextTools,
    RenderGroupRenderLayers
)
from smks_studio.flow.organ.project.film.render import RenderSubmitAction
from smks_studio.flow.organ.muster import submit as muster_submit

class RenderScene(MayaScene):

    render_group = flow.Parent()

    def path_dirname(self):
        return os.path.join(
            super(RenderScene, self).path_dirname(), 'Scene'
        )

    def path_basename(self):
        return self.render_group.namespace()+'_Render.ma'

class RenderFolder(RenderGroupRenderLayers):

    def path_dirname(self):
        return os.path.join(
            super(RenderFolder, self).path_dirname(), 'Render'
        )


class SubmitAction(RenderSubmitAction):

    def get_shot(self):
        raise NotImplementedError()
        return self._muster_group.render.shot

    def get_montage(self):
        raise NotImplementedError()
        return self.get_shot().montage

    # def reset(self):
    #     self.job_settings.reset()
    #     self.render_settings.reset()
    #     self.sequence_settings.reset()
    #     self.image_settings.reset()
    #     self.version.reset()
    #
    # def as_dict(self):
    #     settings = dict(
    #         version=self.version.resolved()
    #     )
    #     settings.update(self.job_settings.as_dict('job'))
    #     settings.update(self.render_settings.as_dict('render'))
    #     settings.update(self.sequence_settings.as_dict('sequence'))
    #     settings.update(self.image_settings.as_dict('image'))
    #     return settings

class SubmitGroup(muster_submit.MusterSubmitGroup):

        render = flow.Parent()

        # goto_settings = flow.Child(GoToRenderSettingsAction)
        submit = flow.Child(SubmitAction)

        def get_settings(self):
            return self.submit

        def get_image_settings(self):
            return self.render.shot.sequence.film.get_settings().image

        def get_settings_summary(self, settings_dict):
            if not settings_dict.get('render.cam_names'):
                return '<font color=red>!!! MISSING CAMERA NAME !!!</font><br>(do you even have a CAM in the casting ?!?)<br>'

        def get_setting_names_for_job_row(self):
            return ['version', 'render.vrak_render_eids']

        def get_shot(self):
            return self.render.shot

        def get_montage(self):
            # override to return a fake montage that proxies the action length
            return self.render.montage

        def get_render_file_object(self):
            return self.render.scene

        def get_vrak_object(self):
            print '@@@@@@!!!!'
            print '@@@@@@!!!! USE THE ASSET VRAK INSTEAD OF THE PACK VRAK !!!'
            print '@@@@@@!!!!'
            print '@@@@@@!!!!'
            #return self.render.asset_action_framing.asset_actions.asset.vrak
            return self.render.asset_action_framing.asset_actions.asset.pack.master_vrak

        def get_output_path(self):
            return self.render.layers.path()

        def get_dept(self):
            return 'Render'

        def get_default_extension(self):
            return '.exr'#self.get_shot().get_settings().lighting_render.extension.get()

        def _submit_job(
                self, muster, project_name, project_tools_path, dept,
                scene_object, vrak_object, output_path, maya_project_path,
                settings_dict
        ):
            version = settings_dict['version']
            render_eids = settings_dict['render.vrak_render_eids']
            cam_names = settings_dict['render.cam_names'].split(' ')
            vrak_render_layer = settings_dict['render.vrak_render_layer']
            first = settings_dict['sequence.first']
            last = settings_dict['sequence.last']
            step = settings_dict['sequence.step']
            image_extension = settings_dict['sequence.extension']
            image_width = settings_dict['image.width']
            image_height = settings_dict['image.height']
            pools = settings_dict['job.pool']
            priority = settings_dict['job.priority']
            packet_size = settings_dict['job.packet_size']
            paused = settings_dict['job.paused']

            env = scene_object.maya_edit.get_render_env()

            job_id = muster.submit_vray_job(
                dept, project_tools_path,
                scene_object, vrak_object, output_path, version, maya_project_path,
                render_eids, cam_names=cam_names, vrak_render_layer=vrak_render_layer,
                first=first, last=last, step=step, image_extension=image_extension,
                image_width=image_width, image_height=image_height, env=env,
                pools=pools, priority=priority, packet_size=packet_size, paused=paused
            )
            return job_id


class RenderMontage(flow.Object):

    first = flow.Computed()
    last = flow.Computed()

    def compute_child_value(self, child_value):
        if child_value is self.first:
            self.first.set(3)
        elif child_value is self.last:
            self.last.set(7)

class RenderGroup(flow.Object, FolderMixin):

    montage = flow.Child(RenderMontage)
    scene = flow.Child(RenderScene)
    layers = flow.Child(RenderFolder)

    submit = flow.Child(SubmitGroup)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    def _get_path_folder_object(self):
        return self.asset_action_framing.asset_actions.asset.pack

    def namespace(self):
        namespace = '_'.join((
            self.asset_action_framing.asset_actions.asset.name(),
            self.asset_action_framing.asset_actions.name(),
            self.asset_action_framing.name(),
        ))
        return namespace

    def path_basename(self):
        return self.namespace()

    def path_dirname(self):
        return os.path.join(
            super(RenderGroup, self).path_dirname(), 'Renders'
        )

    def get_maya_context(self):
        return self.tools

    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            self.log.add_entry('Validate Scene', 'Nothing to trigger...')

class AssetRender(RenderGroup):

    asset_action_framing = flow.Parent()


