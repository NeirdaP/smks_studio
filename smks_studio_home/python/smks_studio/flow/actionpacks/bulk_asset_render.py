
import os
import time
import traceback
import getpass

from kabaret import flow

from smks_studio.flow.organ.file.file import File
from smks_studio.flow.organ.file.maya import MayaSceneMayaProcs

from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.file.browsing.browser import PDPlayer
from smks_studio.flow.organ.action.vrak import VrakEdit
from smks_studio.flow.organ.action.maya import MayaEdit
from smks_studio.flow.organ.action.edit_action import ExploreEditAction

from smks_studio.flow.organ.action.local_job import MayaLocalJob, MayaEnv2015, logging, subprocess, ReRunJobAction
from smks_studio.flow.organ.utils.python import get_call_script

from smks_studio.flow.organ.project.film.lighting import MayaContextTools

from .studiolibrary_tools import StudioLibraryTools
from .muster.render import MusterRenderGroup

#
# ------------------------------------------------------ MAYAPY STUFF
#

class MayaPyJob(MayaLocalJob):
    # SUBMITABLE LOCAL JOB TURNED INTO A SIMPLE subprossess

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

    def _build_script(self):
        def_script, call_script = get_call_script(
            self.do_maya_stuff,
            litteral_args='worker',
        )
        return 'if 1:\n'+def_script+'\n'+call_script

        # we are in the mayapy process here, so let's do it here
        try:
            message = self.do_maya_stuff()
        except Exception as err:
            return 'print("!!! ERROR !!!\\n"+{}+"!!! ERROR: "+{})'.format(
                repr(traceback.format_exc()), repr(str(err))
            )
        else:
            self.show_message(message)

    def get_log_filename(self):
        return os.path.join(
            os.path.dirname(self.get_scene().filename.get()),
            '.mayapy_log/{}_{}_{}.log'.format(self.name(), time.time(), getpass.getuser())
        )

    def get_scene(self):
        raise NotImplementedError()

    def do_maya_stuff(worker):
        '''
        do all the maya stuff you want, return a message to show.
        to access self, use worker.job
        '''
        raise NotImplementedError()

#
# ------------------------------------------------------ FILE STUFF
#

class InitFileAction(flow.Action):

    _file = flow.Parent()

    overwrite = flow.BoolParam()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Confirm']

    def run(self, button):
        try:
            self._file.do_initialize(self.overwrite.get())
        except ValueError as err:
            self.message.set(
                (
                    '<font color=orange>{}'
                    '<pre>{}</pre>'
                    '</font>'
                ).format(err, traceback.format_exc())
            )
            return self.get_result(close=False)
        else:
            self.message.set('')
            self._file.exists.touch()

class RenderGroupFile(File):

    render_group = flow.Parent()

    initialize = flow.Child(InitFileAction)

    # def path_dirname(self):
    #     return os.path.join(
    #         super(RenderVrak, self).path_dirname(), 'Vrak'
    #     )

    def path_basename(self):
        return self.render_group.namespace()+'.'+self.path_extension()

    def do_initialize(self, overwrite):
        raise NotImplementedError()

#
# ------------------------------------------------------ VRAK
#


class UnversionnedVrakStage(RenderGroupFile):

    ICON = 'vrak'

    vrak_edit = flow.Child(VrakEdit).ui(label='Open in VRak')

    def path_extension(self):
        return 'vrak'

class RenderVrak(UnversionnedVrakStage):

    def do_initialize(self, overwrite):
        if not overwrite and os.path.exists(self.filename.get()):
            raise ValueError('File Exists !!!')

        asset = self.render_group.asset_action_framing.asset_actions.asset
        source_asset = asset.get_source()
        if source_asset is None:
            raise ValueError('Could not find source asset from %s'%(self.oid(),))

        shad_vrak = source_asset.shad_render.stage
        master_vrak = asset.pack.vrak.master_vrak
        close_framing_vrak = asset.pack.vrak.close_framing_vrak

        close_framing_vrak_path = close_framing_vrak.get_valid_filename().replace('\\', '/')
        master_vrak_path = master_vrak.get_valid_filename().replace('\\', '/')
        shad_vrak_path = shad_vrak.get_valid_filename().replace('\\', '/')

        content = ['#']
        content += ['# ActionPack Flow RenderVrak for '+self.oid()]
        content += ['#']
        content += ["include('%s', under='')" %(master_vrak_path,)]
        content += ["include('%s', under='')" %(shad_vrak_path,)]
        if 'CLOSE' in self.render_group.asset_action_framing.name().upper():
            content += ["include('%s', under='')" % (close_framing_vrak_path,)]
        content += ['']

        filename = self.filename.get()
        dirname = os.path.dirname(filename)
        if not os.path.exists(dirname):
            os.makedirs(dirname)

        with open(filename, 'w') as fh:
            fh.write('\n'.join(content))


#
# ------------------------------------------------------ SCENE
#

class BlastSceneMayaContextAction(flow.Action):

    _render_group = flow.Parent(2)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Blast To Movie']

    def run(self, button):
        self._group.scene.maya_blast()

class MyMayaContextTools(MayaContextTools):

    blast = flow.Child(BlastSceneMayaContextAction)

class InitSceneJob(MayaPyJob):

    SHOW_IN_PARENT_INLINE = False

    _scene = flow.Parent()

    def get_scene(self):
        return self._scene

    def do_maya_stuff(worker):
        self = worker.job
        scene = self.get_scene()
        filename = scene.filename.get()
        scene.maya_build(new_scene=False, save_to=filename)
        return filename

class UnversionnedMayaScene(RenderGroupFile):

    ICON = 'maya'

    maya_edit = flow.Child(MayaEdit).ui(label='Open in Maya')

    def path_extension(self):
        return 'ma'

class RenderScene(UnversionnedMayaScene):

    init_job = flow.Child(InitSceneJob).ui(hidden=True)

    def do_initialize(self, overwrite):
        if not overwrite and os.path.exists(self.filename.get()):
            raise ValueError('File Exists !!!')

        self.init_job.submit()

    def maya_build(self, new_scene=False, casting=True, with_lightset=True, poses=True, save_to=None):
        import maya.cmds

        if new_scene:
            maya.cmds.file(new=True, force=True)

        print "###########"
        print "########### HARD-CODED SETTINGS"
        print "###########"
        project = self.root().project()
        def messager(*args):
            print(' '.join([str(i) for i in args ]))
        MayaSceneMayaProcs.apply_settings_script(
            messager,
            dict(
                padding=4,
                pixel_aspect_ratio=1.0,
                height=1080,
                width=1920,
                frame_rate=25,
                maya_project_path=project.get_maya_project_path(),
                user_away_path=project.get_user_away_path(),
            )
        )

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

        if save_to:
            dirname = os.path.dirname(save_to)
            if not os.path.exists(dirname):
                os.makedirs(dirname)
            maya.cmds.file(rename=save_to)
            maya.cmds.file(save=True, force=True, type="mayaAscii")

    def maya_load_poses_and_anim(self, with_lightset):
        print "###########"
        print "########### LOADING POSES/ANIM"
        print "###########"
        import maya.cmds


        framing = self.render_group.asset_action_framing
        asset = framing.asset_actions.asset
        studio_library_tools = self.render_group._studio_library_tools

        # CAM POSE
        framing_pose_path = framing.item_path.get()
        #FIXME: selection set must not be hardcoded, use the Cam Object !
        cam_selection_set = 'cam_id0:all_anim_set'
        studio_library_tools.load_framing(
            cam_selection_set, framing_pose_path
        )

        # LIGHTSET POSE
        if with_lightset:
            lightset = framing.asset_actions.asset.pack.lightset
            lightpose_path = lightset.get_framing_pose_path(framing.name())
            #FIXME: selection set must not be hardcoded !
            lightset_selection_set = '%s_id0:%s'%(lightset.name(), lightset.anim_set.get())
            studio_library_tools.load_pose(
                lightset_selection_set, lightpose_path
            )

        # ASSET ANIM
        motion_clip_path = framing.asset_motion.item_path.get()
        #FIXME: selection set must not be hardcoded, use the Asset Object !
        asset = framing.asset_actions.asset
        asset_selection_set = '%s_id0:%s'%(asset.name(), asset.anim_set.get())
        studio_library_tools.load_anim(
            asset_selection_set, motion_clip_path
        )
        length = framing.asset_actions.length.get() or 10
        maya.cmds.playbackOptions(aet=length)
        maya.cmds.playbackOptions(max=length)

    def maya_open_and_blast(self, blast_path=None):
        import maya.cmds

        maya.cmds.file(self.filename.get(), open=True, force=True)
        self.maya_blast(blast_path)

    def maya_blast(self, movie_path=None):
        import maya.cmds

        if not movie_path:
            movie_path = self.render_group.blast.get_blast_path()
        print '--> BLASTING TO', movie_path

        #start = 1
        #end = maya.cmds.playbackOptions(q=True, aet=True)
        start = self.render_group.first.get()
        end = self.render_group.last.get()


        if 0:
            blast_format = 'qt'
            compression = 'H.264'
            path = movie_path.split('.', 1)[0]  # maya will add the extension
            if not os.path.exists(os.path.dirname(path)):
                os.makedirs(os.path.dirname(path))
        else:
            # Movie path like /path/to/my/sequence_name
            blast_format = 'image'
            compression = 'jpg'
            dir = os.path.dirname(movie_path)
            if not os.path.exists(dir):
                os.makedirs(dir)
            path = movie_path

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

        # hide some arbitrary stuff:
        names = self.render_group.blast_hide_names.get()

        # select all geom + set display smoothness
        selection_set = '{name}_id0:{name}_BKSN'.format(
            name=self.render_group.asset_action_framing.asset_actions.asset.name()
        )
        maya.cmds.select(selection_set)
        maya.cmds.displaySmoothness(
            divisionsU=3, divisionsV=3, pointsWire=16, pointsShaded=4, polygonObject=3
        )
        maya.cmds.select([])

        for n in names.split(' '):
            maya.cmds.setAttr(n+'.visibility', 0)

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
            forceOverwrite=True
        )

#
# ------------------------------------------------------ BLAST FOLDER
#

class NoInlineReRunJobAction(ReRunJobAction):

    SHOW_IN_PARENT_INLINE = False

class BlastSceneJob(MayaPyJob):

    SHOW_IN_PARENT_INLINE = False

    _blast_folder = flow.Parent()

    re_run = flow.Child(NoInlineReRunJobAction).ui(hidden=True)

    def get_scene(self):
        return self._blast_folder.render_group.scene

    def do_maya_stuff(worker):
        self = worker.job

        scene = self.get_scene()
        loaded = False
        # UPDATE: alwasy regenerate the scene:
        if 1 or not scene.exists.get():
            filename = scene.filename.get()
            scene.maya_build(new_scene=True, save_to=filename)
            loaded = True

        self._blast_folder.do_initialize()

        scene = self.get_scene()
        filename = scene.filename.get()
        if loaded:
            scene.maya_blast(self._blast_folder.get_blast_path())
        else:
            scene.maya_open_and_blast(self._blast_folder.get_blast_path())

    def path_basename(self):
        # needed by organ muster stuff...
        framing = self._blast_folder.render_group.asset_action_framing
        action = framing.asset_actions
        asset = action.asset
        pack = asset.pack
        return '{}_{}_{}-yo'.format(
            pack.name(),
            pack.output_folder.get(),
            asset.name(),
        )

class SubmitBlastAction(flow.Action):

    _blast_folder = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            '<font color=orange>Submitting will regenerate the Maya scene.</font>'
        )
        return ['Show Job', 'Submit Local Job', 'Submit Muster Job']

    def run(self, button):
        if button == 'Show Job':
            return self.get_result(
                next_action=self._blast_folder.blast_job.oid()
            )
        elif button == 'Submit Local Job':
            self._blast_folder.blast_job.submit()

        elif button == 'Submit Muster Job':
            self._blast_folder.muster_submit()


class ShowBlastAction(PDPlayer):

    _blast = flow.Parent()

    def _get_edited_path(self, button):
        return self._blast.get_blast_path()+'.0001.jpg'

class BlastFolder(File):

    ICON = 'pdplayer'

    render_group = flow.Parent()

    first_frame_filename = flow.Computed()

    blast_job = flow.Child(BlastSceneJob)
    submit = flow.Child(SubmitBlastAction)
    play = flow.Child(ShowBlastAction)

    def compute_child_value(self, child_value):
        if child_value is self.first_frame_filename:
            path = self.filename.get()
            image_name = path.split('\\')[-2]
            path = os.path.join(path, image_name + '.0001.jpg')
            self.first_frame_filename.set(
                path
            )
        else:
            return super(BlastFolder,self).compute_child_value(child_value)

    def path_basename(self):
        return 'Blast'

    def do_initialize(self):
        path = self.path()
        if not os.path.exists(path):
            os.makedirs(path)

    def get_blast_path(self):
        basename = self.render_group.scene.path_basename().split('.', 1)[0]
        blast_path = self.filename.get() + '/' + basename
        return blast_path

    def muster_submit(self):
        worker_module_name = "smks_studio.flow.organ.run_mayapy"
        args = ' '.join([
            '-m',
            worker_module_name,
            self.blast_job.oid()
        ])
        env = MayaEnv2015(os.environ.copy()).get_env()
        # run_mayapy is responsible to find mayapy.exe, do not specify it:
        env.pop('MAYAPY')

        muster = self.root().project().muster
        job_id = muster.submit_script_job(
            r"I:/bin/Python273_KBR/python.exe",
            args,
            dept='Anim',
            parent=self.blast_job,
            env=env,
            pools='SUPAFARM',
            paused=True,
        )
        print 'Muster Job Created:', job_id
#
# ------------------------------------------------------ RENDER FOLDER
#

# -> use firegreen awesomw submiter as base here when ready:
class RenderFolder(MusterRenderGroup):

    ICON = 'muster8'

    render_group = flow.Parent()
    dirname = flow.Computed()

    def compute_child_value(self, child_value):
        if child_value is self.dirname:
            self.dirname.set(
                os.path.join(
                    self.render_group.path(),
                    'Img'
                )
            )
        else:
            super(RenderFolder, self).compute_child_value(child_value)

    def get_frame_range(self):
        return (
            self.render_group.first.get(),
            self.render_group.last.get(),
            1
        )
#
# ------------------------------------------------------ MAIN GROUP
#

class ExploreRenderAction(ExploreEditAction):

    _render_group = flow.Parent()

    def _get_raw_path(self):
        return self._render_group.path()

class _SetRenderStatusAction(flow.Action):

    VALUE = '???'

    _v = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._v.set(self.VALUE)
        self._v._mng.parent.touch()
        
class SetRenderStatusAction_NYS(_SetRenderStatusAction):
    VALUE = 'NYS'
    ICON = ('icons.status', VALUE)

class SetRenderStatusAction_WIP(_SetRenderStatusAction):
    VALUE = 'WIP'
    ICON = ('icons.status', VALUE)

class SetRenderStatusAction_RVW(_SetRenderStatusAction):
    VALUE = 'RVW'
    ICON = ('icons.status', VALUE)

class SetRenderStatusAction_DONE(_SetRenderStatusAction):
    VALUE = 'DONE'
    ICON = ('icons.status', VALUE)

class RenderStatus(flow.values.Value):

    NYS = flow.Child(SetRenderStatusAction_NYS)
    WIP = flow.Child(SetRenderStatusAction_WIP)
    RVW = flow.Child(SetRenderStatusAction_RVW)
    DONE = flow.Child(SetRenderStatusAction_DONE)

class BulkAssetRender(flow.Object, FolderMixin):

    asset_action_framing = flow.Parent()

    explore = flow.Child(ExploreRenderAction)

    status = flow.Param('NYS', RenderStatus).ui(editable=False)

    stage = flow.Child(RenderVrak)
    scene = flow.Child(RenderScene)
    blast = flow.Child(BlastFolder)
    render = flow.Child(RenderFolder)

    _studio_library_tools = flow.Child(StudioLibraryTools)

    tools = flow.Child(MyMayaContextTools).ui(hidden=True)

    with flow.group('Config'):
        first = flow.Computed()
        last = flow.Computed()
        blast_hide_names = flow.Param('_ASSETS_|Bank|LightSet')

    def compute_child_value(self, child_value):
        if child_value is self.first:
            self.first.set(1)

        elif child_value is self.last:
            self.last.set(
                self.asset_action_framing.asset_actions.length.get()
            )

        else:
            super(BulkAssetRender, self).compute_child_value(child_value)

    def get_maya_context(self):
        return self.tools

    def get_pack(self):
        return self.asset_action_framing.asset_actions.asset.pack

    def _get_path_folder_object(self):
        return self.get_pack()

    def namespace(self):
        out_name = self.get_pack().output_folder.get()
        namespace = '_'.join((
            self.asset_action_framing.asset_actions.asset.name(),
            self.asset_action_framing.asset_actions.name(),
            self.asset_action_framing.name(),
        ))
        return namespace

    def path_basename(self):
        return self.namespace()

    def path_dirname(self):
        pack = self.get_pack()
        return os.path.join(
            pack.get_output_root_path(),
            pack.output_folder.get()
        )

        # return os.path.join(
        #     super(BulkAssetRender, self).path_dirname(), 'Renders'
        # )

    def get_layers_frames(self, override_length=None):
        if override_length is not None:
            length = override_length
        else:
            length = self.asset_action_framing.asset_actions.length.get()
        blast_path = self.blast.filename.get()
        render_path = self.render.dirname.get()
        base = self.namespace()

        blast_tmpl = '{path}/{base}.{frame:04d}.jpg'
        blasts = [ blast_tmpl.format(base=base, frame=f, path=blast_path) for f in range(1, length+1) ]

        rgb_tmpl = '{path}/{base}-Render_RGB/rgba/{base}-Render_RGB_VRAK.rgba.{frame:04d}.exr'
        rgbs = [ rgb_tmpl.format(base=base, frame=f, path=render_path) for f in range(1, length+1) ]

        occ_tmpl = '{path}/{base}-Render_RGB/AO/{base}-Render_RGB_VRAK.AO.{frame:04d}.exr'
        occs = [ occ_tmpl.format(base=base, frame=f, path=render_path) for f in range(1, length+1) ]

        return blasts, rgbs, occs
