

raise RuntimeError('--OBSOLET MODULE-- '+__name__)

import os

from kabaret import flow


from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.file.maya import MayaScene
from smks_studio.flow.organ.file.vrak import VrakStage
from smks_studio.flow.organ.project.film.lighting import (
    Lighting, RunJobAction, Jobs, InitLightingJob, MayaContextTools,
    RenderGroupRenderLayers
)
from smks_studio.flow.organ.project.film.render import RenderSubmitAction
from smks_studio.flow.organ.muster import submit as muster_submit

from smks_studio.flow.organ.action.local_job import MayaLocalJob, MayaEnv2015, logging, subprocess

from .asset_render_scene_init import InitializeGroup

from .studiolibrary_tools import StudioLibraryTools


class InitRenderVrakAction(flow.Action):

    _vrak = flow.Parent()

    also_validate = flow.BoolParam()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Confirm']

    def run(self, button):
        self._vrak.initialize_vrak(self.also_validate.get())

class RenderVrak(VrakStage):

    render_group = flow.Parent()

    initialize = flow.Child(InitRenderVrakAction)

    def path_dirname(self):
        return os.path.join(
            super(RenderVrak, self).path_dirname(), 'Vrak'
        )

    def path_basename(self):
        return self.render_group.namespace()+'.vrak'

    def initialize_vrak(self, also_validate):
        asset = self.render_group.asset_action_framing.asset_actions.asset
        source_asset = asset.get_source()
        if source_asset is None:
            raise ValueError('Could not find source asset from %s'%(self.oid(),))

        shad_vrak = source_asset.shad_render.stage
        master_vrak = asset.pack.vrak.master_vrak

        content = ['#']
        content += ['# ActionPack Flow RenderVrak for '+self.oid()]
        content += ['#']
        content += ["include('%s', under='')" %(master_vrak.get_valid_filename(),)]
        content += ["include('%s', under='')" %(shad_vrak.get_valid_filename(),)]
        content += ['']

        self.do_add_to_reversion()
        with open(self.filename.get(), 'w') as fh:
            fh.write('\n'.join(content))
        self.do_publish('(re)Initialization', also_validate=also_validate)
        
class RenderScene(MayaScene):

    render_group = flow.Parent()

    _studio_library_tools = flow.Child(StudioLibraryTools)

    def path_dirname(self):
        return os.path.join(
            super(RenderScene, self).path_dirname(), 'Scene'
        )

    def path_basename(self):
        return self.render_group.namespace()+'_Render.ma'

    def can_maya_build(self):
        framing = self.render_group.asset_action_framing
        return (
            os.path.exists(
                framing.item_path.get()
            )
            and
            os.path.exists(
                framing.asset_actions.asset.pack.lightset.get_framing_pose_path(framing.name())
            )
            and
            os.path.exists(
                framing.asset_motion.item_path.get()
            )
        )

    def maya_build(self, new_scene=False, casting=True, with_lightset=False, poses=True):
        import maya.cmds

        if new_scene:
            maya.cmds.file(new=True, force=True)

        if casting:
            print "###########"
            print "########### CASTING STUFFS"
            print "###########"
            asset = self.render_group.asset_action_framing.asset_actions.asset
            casting_infos = asset.anim.get_casting_asset_infos(with_lightset=with_lightset)

            import smks_studio.flow.organ.organ_procs.assets as assets_module
            for casting_info in casting_infos:
                bank_name, asset_type, asset_name, ref_index, ref_namespace, scene = casting_info
                try:
                    assets_module.ensure_is_casted(
                        bank_name=bank_name, asset_type=asset_type,
                        asset_name=asset_name, ref_index=ref_index,
                        ref_namespace=ref_namespace,
                        for_anim_scene=scene,
                        messager=None,
                    )
                except Exception as err:
                    import traceback
                    traceback.print_exc()
                    print '!!!'
                    print '!!! Error Building RenderScene', self.oid()
                    print '!!! could not cast asset: %r'%(casting_info,)
                    print '!!!'
                    raise

        if poses:
            self.maya_load_poses_and_anim(with_lightset)

    def maya_load_poses_and_anim(self, with_lightset):
        print "###########"
        print "########### LOADING POSES/ANIM"
        print "###########"
        import maya.cmds


        framing = self.render_group.asset_action_framing
        asset = framing.asset_actions.asset

        # CAM POSE
        framing_pose_path = framing.item_path.get()
        #FIXME: selection set must not be hardcoded, use the Cam Object !
        cam_selection_set = 'cam_id0:all_anim_set'
        self._studio_library_tools.load_framing(
            cam_selection_set, framing_pose_path
        )

        # LIGHTSET POSE
        if with_lightset:
            lightset = framing.asset_actions.asset.pack.lightset
            lightpose_path = lightset.get_framing_pose_path(framing.name())
            #FIXME: selection set must not be hardcoded !
            lightset_selection_set = '%s_id0:%s'%(lightset.name(), lightset.anim_set.get())
            self._studio_library_tools.load_pose(
                lightset_selection_set, lightpose_path
            )

        # ASSET ANIM
        motion_clip_path = framing.asset_motion.item_path.get()
        #FIXME: selection set must not be hardcoded, use the Asset Object !
        asset = framing.asset_actions.asset
        asset_selection_set = '%s_id0:%s'%(asset.name(), asset.anim_set.get())
        self._studio_library_tools.load_anim(
            asset_selection_set, motion_clip_path
        )
        length = framing.asset_actions.length.get() or 10
        maya.cmds.playbackOptions(aet=length)
        maya.cmds.playbackOptions(max=length)

    def maya_blast(self, movie_path=None):
        import maya.cmds

        if not movie_path:
            movie_path = self.render_group.get_dyn_blast_path()
        print '--> BLASTING TO', movie_path

        start = 1
        end = maya.cmds.playbackOptions(q=True, aet=True)


        if 0:
            blast_format = 'qt'
            compression = 'H.264'
            path = movie_path.split('.', 1)[0]  # maya will add the extension
            if not os.path.exists(os.path.dirname(path)):
                os.makedirs(os.path.dirname(path))
        else:
            blast_format = 'image'
            compression = 'jpg'
            dir = movie_path.split('.')[0]
            if not os.path.exists(dir):
                os.makedirs(dir)
            path = dir+'/'+os.path.basename(movie_path).split('.',1)[0]

        for _camera in maya.cmds.ls(cameras=True):
            maya.cmds.setAttr(_camera + '.rnd', 0)
        camera = maya.cmds.listRelatives('cam_id0:camera', children=True, type='camera')[0]
        maya.cmds.setAttr(camera + '.rnd', 1)

        # fix transparency issues:
        maya.cmds.setAttr(
            "hardwareRenderingGlobals.transparencyAlgorithm", 3
        )

        # fix flicking issues:
        maya.cmds.setAttr(camera + '.nearClipPlane', 1)
        maya.cmds.setAttr(camera + '.farClipPlane', 100)

        maya.cmds.playblast(
            startTime=start,
            endTime=end,
            format=blast_format,
            filename=path,
            sequenceTime=0,
            clearCache=1,
            viewer=0,
            #sound=blast.sound,
            showOrnaments=1,
            offScreen=True,
            fp=4,
            percent=100.0 * 1,
            compression=compression,
            quality=100,
            w=1920,
            h=1080,
        )


class RenderFolder(RenderGroupRenderLayers):

    def path_dirname(self):
        return os.path.join(
            self.render.path(), 'Render'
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

class BuildSceneAction(flow.Action):

    _group = flow.Parent(2)
    clear_scene_before = flow.BoolParam(False)
    ensure_casting = flow.BoolParam(True)
    with_lightset = flow.BoolParam(True)
    load_poses_and_anim = flow.BoolParam(True)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Build']

    def run(self, button):
        self._group.scene.maya_build(
            new_scene=self.clear_scene_before.get(),
            casting=self.ensure_casting.get(),
            with_lightset=self.with_lightset.get(),
            poses=self.load_poses_and_anim.get(),
        )

class BlastSceneAction(flow.Action):

    _group = flow.Parent(2)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Blast To Movie']

    def run(self, button):
        self._group.scene.maya_blast()

class MyMayaContextTools(MayaContextTools):

    build_scene = flow.Child(BuildSceneAction)
    blast = flow.Child(BlastSceneAction)

class DynBlastLocalJob(MayaLocalJob):
    # SUBMITABLE LOCAL JOB TURNED INTO A SIMPLE subprossess

    _render_group = flow.Parent()

    def submit(self):
        # !!!! THIS IS A FULL DUPLICATE OF BASE CLASSE
        # just to add MAYA_VP2_DEVICE_OVERRIDE env var !!!

        env = MayaEnv2015(os.environ.copy())

        # mayapy.exe -m smks_studio.mayapy_client <JOB_OID>
        command_args = [env.get_mayapy(), '-m', 'smks_studio.flow.organ.worker', self.oid()]
        env_dict = env.get_env()
        env_dict['MAYA_VP2_DEVICE_OVERRIDE'] = 'VirtualDeviceDx11'

        creationflags = 0  # <- NOT USED, replaced by 'start cmd...' and shell=True
        shell = False
        if self.show_console.get():
            command_args = ['start', 'cmd', '/C'] + command_args  # use /K instead of /C to keep shell open ?
            shell = True

        logging.getLogger('kabaret.smks_studio.maya').debug('### MayaLocalJob Command Line ###\n',
                                                            subprocess.list2cmdline(command_args))
        subprocess.Popen(command_args, creationflags=creationflags, shell=shell, env=env_dict)

    def get_buttons(self):
        return []

    def get_log_filename(self):
        return self._render_group.path()+'/.dyn_blast_log/dyn_blast_job.log'

    def _build_script(self):
        # we are in the mayapy process here, so let's do it here
        self._render_group.scene.maya_build(with_lightset=False)
        self._render_group.scene.maya_blast()
        return 'print("THE JOB IS DONE")'

class RenderGroup(flow.Object, FolderMixin):

    montage = flow.Child(RenderMontage)
    initialize = flow.Child(InitializeGroup)
    scene = flow.Child(RenderScene)
    dyn_blast = flow.Child(DynBlastLocalJob)
    stage = flow.Child(RenderVrak)
    layers = flow.Child(RenderFolder)

    submit = flow.Child(SubmitGroup)

    tools = flow.Child(MyMayaContextTools).ui(hidden=True)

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

    def get_dyn_blast_path(self):
        render_group_path = self.path()
        return os.path.join(
            render_group_path,
            'blasts',
            os.path.basename(render_group_path) + '.avi'
        )

class AssetRender(RenderGroup):

    asset_action_framing = flow.Parent()


