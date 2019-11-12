# lib imports

import os
import shutil

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .shot_task import ShotTask, MayaShotTaskScene
from ...file.vrak import VrakStage
from ...event_log import EventLog
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, Jobs, RunJobAction
from ...utils.python import get_call_script

from ...action.maya_client_actions import MayaContext, ExportVRayAttributesToAsset, OpenLibraryBrowserAction, \
    MayaToolActionScript, SupaSaveClientAction

from .render import RenderLayer, RenderLayers, LightingMusterSubmit


def init_lighting(worker, log_filename, maya_settings, first, last, lighting_scene,
                  do_scene_init, force_scene_init, cooked_path, cooked_namespace,
                  vrak_casting_stage, vrak_stage, do_stage_init, force_stage_init):
    import os
    from smks_studio.flow.organ.organ_procs import assets as assets_module
    from smks_studio.flow.organ.organ_procs import utils as utils

    worker.set_log_filename(log_filename)
    
    worker.message('INIT LIGHTING:')
    worker.message('    do scene: %r' % (do_scene_init,))
    worker.message('    scene exists: %r' % (os.path.exists(lighting_scene),))
    worker.message('    force scene: %r' % (force_scene_init,))
    worker.message('    do stage: %r' % (do_stage_init,))
    worker.message('    casting stage exists: %r' % (os.path.exists(vrak_casting_stage),))
    worker.message('    stage exists: %r' % (os.path.exists(vrak_stage),))
    worker.message('    force stage: %r' % (force_stage_init,))
    
    nb_steps = 6
    step = 0
    
    if do_scene_init:
        do_it = True
        forced = False
        if os.path.exists(lighting_scene):
            forced = True
            if not force_scene_init:
                step += 3
                worker.set_progress(step, nb_steps, 'Lighting Scene exists, skipping Init.')
                do_it = False
        
        if do_it:
            step += 1
            worker.set_progress(step, nb_steps, 'Initializing Lighting scene.')
            assets_module.init_lighting_scene(
                maya_settings, lighting_scene, 
                cooked_path, cooked_namespace,
                first, last,
                worker.message
            )
    
            step += 1
            worker.set_progress(step, nb_steps, 'Publishing Lighting Scene.')
            utils.publish_file(lighting_scene, 'Initialized', True, worker.message)

            step += 1
            if not forced: # reset render setting only for first init of lighting scene.
                worker.set_progress(step, nb_steps, 'Initializing Render Settings After First Lighting Initialization.')
                worker.action.reset_render_settings()

    if do_stage_init:
        do_it = True
        if os.path.exists(vrak_casting_stage):
            if not force_stage_init:
                step += 1
                worker.set_progress(step, nb_steps, 'VRAK Casting Stage exists, skipping Init.')
                do_it = False
        if do_it:
            step += 1
            worker.set_progress(step, nb_steps, 'Initializing VRAK Casting Stage.')
            worker.action.do_casting_stage_init()

        do_it = True
        if os.path.exists(vrak_stage):
            if not force_stage_init:
                step += 1
                worker.set_progress(step, nb_steps, 'VRAK Stage exists, skipping Init.')
                do_it = False
        if do_it:
            step += 1
            worker.set_progress(step, nb_steps, 'Initializing VRAK Stage.')
            worker.action.do_casting_stage_file_init()

    # This must be called to trigger next jobs in the pipeline:
    step += 1
    worker.set_progress(step, nb_steps, 'Triggering Validation Pipeline.')
    worker.action.on_validated_lighting()


class InitMode(flow.values.ChoiceValue):

    INIT_IF_MISSING = 'Initialize if missing'
    FORCE_INIT = 'Force Initialization'
    SKIP = 'Do nothing'
    
    CHOICES = [INIT_IF_MISSING, SKIP, FORCE_INIT]

    def get_do_and_force(self):
        '''
        Return 2 bools: do_it, force_it
        '''
        v = self.get()
        if v == self.SKIP:
            return False, False
        if v == self.FORCE_INIT:
            return True, True
        return True, False


class InitLightingJob(MayaLocalJob):
    
    _lighting = flow.Parent(3)
    
    init_vrak = flow.Param(InitMode.INIT_IF_MISSING, InitMode).ui(editable=False)
    init_scene = flow.Param(InitMode.INIT_IF_MISSING, InitMode).ui(editable=False)

    def get_environment_namespace(self):
        return "Maya", self._lighting.scene.get_environment_namespace()
    
    def get_log_filename(self):
        scene_path = self.get_lighting_scene()
        log_path = os.path.normpath(scene_path+'/../.log_files/.'+self.name()+'.log') # use leading '.' to avoid versioning
        return log_path

    def _build_script(self):
        first, last = self.get_range()
        lighting_scene = self.get_lighting_scene()
        cooked_path = self.get_cooked_path()
        cooked_namespace = self.get_cooked_namespace(cooked_path)
        vrak_casting_stage = self.get_vrak_casting_stage()
        vrak_stage = self.get_vrak_stage()
        
        do_scene_init, force_scene_init = self.init_scene.get_do_and_force()
        do_stage_init, force_stage_init = self.init_vrak.get_do_and_force()
        
        maya_settings = self.get_maya_settings()
        
        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            init_lighting, 
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            first=first, last=last,
            lighting_scene=lighting_scene,
            do_scene_init=do_scene_init,
            force_scene_init=force_scene_init,
            cooked_path=cooked_path,
            cooked_namespace=cooked_namespace,
            vrak_casting_stage=vrak_casting_stage,
            vrak_stage=vrak_stage,
            do_stage_init=do_stage_init,
            force_stage_init=force_stage_init,
        )
        return def_script+'\n'+call_script
    
    def get_range(self):
        montage = self._lighting.shot.montage
        first = montage.first.get()
        last = montage.last.get()
        return first, last
    
    def get_lighting_scene(self):
        return self._lighting.scene.filename.get()

    def get_cooked_path(self):
        cooked = self._lighting.shot.bake.scene
        return cooked.get_version_path(version='VALID')

    def get_cooked_namespace(self, alembic_path):
        ns = 'AnimBake' #os.path.basename(alembic_path).split('=',1)[-1].split('.',1)[0].replace('-', '_')
        return ns
    
    def get_vrak_casting_stage(self):
        return self._lighting.casting_stage.filename.get()
    
    def get_vrak_stage(self):
        return self._lighting.stage.filename.get()

    def get_maya_settings(self):
        return self._lighting.get_settings().get_maya_settings_dict()
    
    def do_casting_stage_init(self):
        self._lighting.casting_stage.do_initialize(self.message.set)
    
    def do_casting_stage_file_init(self):
        self._lighting.stage.do_initialize(self.message.set)
        
    def reset_render_settings(self):
        pass
        
    def on_validated_lighting(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._lighting.scene.touch()
        self._lighting.stage.touch()
        self._lighting.stage.trigger_on_validate()


class SubmitInitializeAction(RunJobAction):

    init_vrak = flow.Param(InitMode.INIT_IF_MISSING, InitMode)
    init_scene = flow.Param(InitMode.INIT_IF_MISSING, InitMode)

    def __init__(self, *args, **kwargs):
        super(SubmitInitializeAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        return ['Confirm']

    def _configure_job(self, job, button):
        job.init_vrak.set(self.init_vrak.get())
        job.init_scene.set(self.init_scene.get())

    def submit_from_bake_scene_validation(self):
        '''
        Mimics the run() method, but with a different job configuration...
        '''
        button = 'any button'
        job = self._get_jobs(button).create_job()
        job.show_console.set(self.show_console.get() and True or False)
        job.init_vrak.set(InitMode.INIT_IF_MISSING)
        job.init_scene.set(InitMode.INIT_IF_MISSING)
        job.submit()

class InitializeJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return InitLightingJob

    def _update_stats(self, message):
        message.set('No Statistic for Lighting init :/')

class InitializeGroup(flow.Object):

    ICON = 'job'

    anim = flow.Parent()
    
    submit = flow.Child(SubmitInitializeAction)
    jobs = flow.Child(InitializeJobs).ui(sort_by="Date", sort_order="desc")

class OnValidateParams(flow.Object):

    ICON = 'rvs_valid'

    submit_render = flow.Param(False).ui(editor='bool')


def do_show_vrak(proj_name, project_python_path, stage_path):
    from smks_studio.flow.organ.organ_procs.maya import vrak_embedded as maya_vrak_embedded
    maya_vrak_embedded.show(proj_name, project_python_path, stage_path)


def get_current_vrak_app():
    import slop.gui.embedded

    if slop.gui.embedded.MAIN_WIN:
        return slop.gui.embedded.MAIN_WIN.app
    return None


class OpenVrak(MayaToolActionScript):
    
    _lighting = flow.Parent(3)
        
    def needs_dialog(self):
        return False
    
    def run(self, button):
        project = self.root().project()
        project_name = project.name()
        project_python_path = project.get_tools_path()

        stage_path = self._lighting.stage.filename.get()
        do_show_vrak(project_name, project_python_path, stage_path)
        return self.get_result(close=True)


def do_reboot_vrak():
    from smks_studio.flow.organ.organ_procs.maya import vrak_embedded as maya_vrak_embedded
    maya_vrak_embedded.reboot()


class RebootVrak(MayaToolActionScript):

    def needs_dialog(self):
        return False
    
    def run(self, button):
        do_reboot_vrak()
        return self.get_result(close=True)


class MayaContextVrakTools(flow.Object):
    
    ICON = 'vrak'
    
    _lighting = flow.Parent(2)
    
    open_vrak = flow.Child(OpenVrak)
    reboot_vrak = flow.Child(RebootVrak)


class SendVrakToBank(flow.Action):

    _shot = flow.Parent(3)
    _lighting = flow.Parent(2)

    publish_message = flow.Param("")
    validate = flow.Param(True).ui(editor='bool')

    CANCEL, OK = 'Cancel', 'Send Changes and Publish!'

    def get_asset(self):
        shot = self._shot
        casting = shot.casting
        for name in casting.mapped_names():
            casted_item = casting.get_mapped(name)
            asset = casted_item.asset.get()
            if asset.name() == shot.name():
                return asset
        raise Exception('Could not find asset of Work Case :/')

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if not get_current_vrak_app():
            self.message.set("Cannot find any Vrak instance bro !")
            return [self.CANCEL]

        try:
            asset = self.get_asset()
        except Exception as e:
            self.message.set(str(e))
            return [self.CANCEL]

        lighting_stage_path = self._lighting.stage.filename.get()
        asset_stage_path = asset.shad_render.stage.filename.get()

        self.message.set("You are about to send %r opinions into %r" % (lighting_stage_path, asset_stage_path))
        return [self.CANCEL, self.OK]

    def publish(self):
        asset = self.get_asset()

        asset.shad_render.stage.publish.publish_message.set(self.publish_message.get())
        asset.shad_render.vsl.publish.publish_message.set(self.publish_message.get())
        asset.shad_render.stage.publish.validate.set(self.validate.get())
        asset.shad_render.vsl.publish.validate.set(self.validate.get())

        asset.shad_render.stage.publish.run(asset.shad_render.stage.publish._PUBLISH_BUTTON)
        asset.shad_render.vsl.publish.run(asset.shad_render.stage.publish._PUBLISH_BUTTON)

    def run(self, button):
        if button == self.CANCEL:
            return

        app = get_current_vrak_app()
        asset = self.get_asset()
        affected_item = app.session().stage().get_affected_items()

        if not affected_item:
            self.message.set("No changes found...")
            return self.get_result(close=False)

        opinions = affected_item[0].get_opinions(True)
        root_opinions = affected_item[0].get_opinions(False)
        lighting_stage_path = self._lighting.stage.filename.get().replace('\\','/')
        asset_stage_path = asset.shad_render.stage.filename.get().replace('\\','/')

        lighting_stage = app.session().stage()
        asset_stage = None
        all_stages = app.session().stage().get_included_stages(True)

        for stage in all_stages:
            stage_filename = stage.filename().replace('\\','/')
            if stage_filename == asset_stage_path:
                asset_stage = stage
                break

        if not asset_stage:
            self.message.set("Cannot find asset vrak stage %r :o !" % asset_stage_path)
            return self.get_result(close=False)

        if not lighting_stage:
            self.message.set("Cannot find lighting vrak stage %r :o !" % lighting_stage_path)
            return self.get_result(close=False)

        asset_path = 'ASSETS/%s/%s' % (asset.asset_type_name(), asset.name())
        for opinion in opinions:
            if opinion.owner() == lighting_stage and opinion not in root_opinions\
                    and opinion.path().startswith(asset_path):
                opinion.change_owner(asset_stage)

        lighting_stage.save(True)
        asset_stage.save(True)
        self.publish()

        app.cmds.ctrl.item_opinions.refresh(None, [])

        return self.get_result(close=True)


class HairToolAction(MayaToolActionScript):

    _tools = flow.Parent()

    def needs_dialog(self):
        return False
    
    def get_asset(self):
        shot = self._tools._lighting.shot
        casting = shot.casting
        for name in casting.mapped_names():
            casted_item = casting.get_mapped(name)
            asset = casted_item.asset.get()
            if asset.name() == shot.name():
                return asset
        raise Exception('Could not find asset of Work Case :/')
    
    def _get_hair_set_names(self):
        shot = self._tools._lighting.shot
        return '%s_HAIR' % (shot.name(),), '%s_SCALP' % (shot.name(),)


class CreateHairSetsAction(HairToolAction):
    
    def needs_dialog(self):
        return True

    @classmethod
    def create_hair_sets(cls, name, hair_set_name, scalp_set_name):
        try:
            import maya.cmds
        except ImportError:
            raise
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_utils
        from smks_studio.flow.organ.organ_procs.assets import print_message
        maya_utils._ensure_vray_loaded(print_message)
        scalp_set = scalp_set_name
        if not maya.cmds.objExists(scalp_set):
            maya.cmds.sets(n=scalp_set)
        if not maya.cmds.objExists('HAIR'):
            maya.cmds.group(n='HAIR', empty=True)
            maya.cmds.vray("addAttributesFromGroup", 'HAIR', "vray_user_attributes", 1)
            maya.cmds.setAttr('HAIR.vrayUserAttributes', name, type='string')
        hair_set = hair_set_name
        if not maya.cmds.objExists(hair_set):
            maya.cmds.sets('HAIR', scalp_set, n=hair_set)

    def run(self, button):
        hair_set_name, scalp_set_name = self._get_hair_set_names()
        try:
            CreateHairSetsAction.create_hair_sets(self._tools._lighting.shot.name(), hair_set_name, scalp_set_name)
        except ImportError:
            self.message.set("Please run it in Maya")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def summary(self):
        return 'Creates the _HAIR, _SCALP sets and the HAIR root group.'
    
    def _get_hair_set_names(self):
        asset = self.get_asset()
        hair_set_name = asset.asset_config.hair_set_name.get()
        scalp_set_name = asset.asset_config.scalp_set_name.get()
        return hair_set_name, scalp_set_name

class ExportHairToAssetAction(HairToolAction):
        
    def get_buttons(self):
        self.message.set('Confirm export Hair to asset?')
        return ['Confirm']

    def needs_dialog(self):
        return True

    @classmethod
    def export_hair_to_asset(cls, hair_set_name, scene, wcase_name):
        try:
            import maya.cmds
        except ImportError:
            raise
        import os, sys
        from smks_studio.flow.organ.organ_procs import utils as utils

        if not os.path.exists(os.path.dirname(scene)):
            os.makedirs(os.path.dirname(scene))

        maya.cmds.select(hair_set_name, r=True, ne=True)
        maya.cmds.file(scene, force=True, options="v=0;", typ="mayaAscii", es=True)

        def messager(x):
            sys.stderr.write(str(x) + '\\n')

        publish_msg = "Validated after export from work case %s" % wcase_name
        utils.publish_file(scene, publish_msg, True, messager)

    def run(self, button):
        if button != 'Confirm':
            return
        
        asset = self.get_asset()
        asset_hair_scene = asset.hair.scene.filename.get()
        hair_set_name, _scalp_set_name = self._get_hair_set_names()
        ExportHairToAssetAction.export_hair_to_asset(hair_set_name, asset_hair_scene,
                                                     self._tools._lighting.oid())
        asset.asset_config.has_hair.set(True)
        return self.get_result(close=True)

    def summary(self):
        return 'Export the Hair to the asset.'

        
class MayaContextTools(MayaContext):

    ICON = 'maya_tools'

    _export_vray_attributes = flow.Child(ExportVRayAttributesToAsset)
    vrak_tools = flow.Child(MayaContextVrakTools)


class MayaWorkCaseContextTools(MayaContextTools):
    
    _lighting = flow.Parent()
    
    shading_sep = flow.Param(None).ui(editor='label', text='<h2>Shading WCase Tools</h2>').ui(label='')
    send_vrak_to_bank = flow.Child(SendVrakToBank)
    
    hair_sep = flow.Param(None).ui(editor='label', text='<h2>Hair WCase Tools</h2>').ui(label='')
    create_hair_sets = flow.Child(CreateHairSetsAction)
    export_to_asset = flow.Child(ExportHairToAssetAction)


class InitCastingVrakStageAction(flow.Action):
    
    _casting_stage = flow.Parent()
    
    def get_buttons(self):
        if self._casting_stage.exists.get():
            self.message.set('The stage already exists.')
            return ['Reset the stage']
        else:
            self.message.set('The stage does not exists yet.')
            return ['Initialize the stage.']

    def needs_dialog(self):
        return True
        
    def run(self, button):
        self._casting_stage.do_initialize(messager=self.message.set)


class CastingVrakStage(VrakStage):
    
    _lighting = flow.Parent()
    
    initialize = flow.Child(InitCastingVrakStageAction)

    def do_initialize(self, messager):
        content = ['#\n# Lighting Stage Casting\n#\n\n']
        def add_stage(path):
            content.append("include(%r, under='')"%(path,))
            
        content.append('\n# - Pipe Stages')
        
        film = self._lighting.shot.sequence.film
        proj_vraks = film.project.vraks
        for stage in proj_vraks.get_all_stage_paths():
            add_stage(stage)
        
        content.append('\n# - Asset Stages')
        casting = self._lighting.shot.casting
        for stage in casting.get_casted_vrak_stages():
            add_stage(stage)

        content.append('\n# - Film override Stages')
        shared_vrak = film.shared_vrak
        if 0:
            # those stage are to be added manually by users when needed...
            for stage in shared_vrak.get_all_stage_paths():
                add_stage(stage)
        else:
            add_stage(shared_vrak.film_vrak.filename.get())
            
        content.append('\n# - Seq override Stages')
        seq_vrak = self._lighting.shot.sequence.override_stage
        add_stage(seq_vrak.filename.get())
                    
        with open(self.filename.get(), 'w') as fh:
            fh.write('\n'.join(content)+'\n')
        
        try:
            self.do_publish('(re)Initialized', also_validate=True)
        except Exception as err:
            messager('ERROR: '+str(err))
            raise

        messager('Publish done.')
        self.trigger_on_validate()

class InitVrakStageAction(flow.Action):
    
    _stage = flow.Parent()
    
    def get_buttons(self):
        if self._stage.exists.get():
            self.message.set('The stage already exists.')
            return ['Reset the stage']
        else:
            self.message.set('The stage does not exists yet.')
            return ['Initialize the stage.']

    def needs_dialog(self):
        return True
        
    def run(self, button):
        self._stage.do_initialize(messager=self.message.set)


class LightingVrakStage(VrakStage):
    
    _lighting = flow.Parent()
    _shot = flow.Parent(2)

    initialize = flow.Child(InitVrakStageAction)
    
    def path(self): 
        """Use path of the lighting scene, with .vrak extension."""
        return self._lighting.scene.path().rsplit('.', 1)[0]+'.'+self.path_extension()
    
    def do_initialize(self, messager):
        content = ['#\n# Lighting Stage\n#\n\n']
        
        casting_vrak_path = self._lighting.casting_stage.get_valid_filename()
        content.append("include(%r, under='')"%(casting_vrak_path,))
        
        self.add_wcase_vrak_content(content)
         
        with open(self.filename.get(), 'w') as fh:
            fh.write('\n'.join(content)+'\n')
        
        try:
            self.do_publish('(re)Initialized', also_validate=True)
        except Exception as err:
            messager('ERROR: '+str(err))
            raise

        messager('Publish done.')
        self.trigger_on_validate()
    
    def add_wcase_vrak_content(self, content):
        if not self._lighting.is_workcase():
            return
        try:
            asset = self._lighting.get_case_asset()
        except Exception:
            import traceback
            traceback.print_exc()
            asset = None

        if asset:
            vsl_path = asset.shad_render.vsl.filename.get()
            asset_type = asset.asset_type_name()
            asset_name = asset.name()
        else:
            vsl_path = ''
            asset_type = 'MISC'
            asset_name = self._shot.name()

        content += ['''
set_kind(%(vsl_export_eid)r, 'VSL_Export')
set('WCase/VSL_Export', material_shape_pattern='@./sel', settings_pattern='_NONE_', vsl_path=%(vsl_path)r)

set_kind(' %(vsl_export_eid)s/sel', 'Selector_V2')
set(' %(vsl_export_eid)s/sel', patterns='$%(asset_name)s*')

set_kind(' %(vsl_load_eid)s', 'VSL_Load')
set(%(vsl_load_eid)r, vsl_path=%(vsl_path)r)
''' % dict(
            vsl_path=vsl_path,
            vsl_load_eid='ASSETS/%s/%s/SHADING/VSL_Load' % (asset_type, asset_name),
            vsl_export_eid='WCase/VSL_Export',
            asset_name=asset_name,
        )]


class EXRFolderChoice(flow.values.ChoiceValue):
    render_layer_folder = flow.Parent(2)

    def __init__(self, parent, name):
        super(EXRFolderChoice, self).__init__(parent, name)
        self.folders = []

    def choices(self):
        if not self.folders:
            folder_path = self.render_layer_folder.get_valid_dirname()
            self.folders = self.find_exr_folders(folder_path)
        return self.folders

    def refresh(self):
        self.folders = []

    @classmethod
    def find_exr_folders(cls, path):
        import os
        import fnmatch

        result = set()
        for file in os.listdir(path):
            if fnmatch.fnmatch(file, '*.exr'):
                result.add('.')
            else:
                subfolder = os.path.join(path, file)
                if os.path.isdir(subfolder):
                    for subfile in os.listdir(os.path.join(path, file)):
                        if fnmatch.fnmatch(subfile, '*.exr'):
                            result.add(file)
                            break
        return list(result)


class ExportCameraData(flow.Action):
    render_layer_folder = flow.Parent()
    exr_folder = flow.Param('', EXRFolderChoice)

    CANCEL, OK, AUTO = 'Cancel', 'Generate', '__AUTO__'

    def needs_dialog(self):
        self.exr_folder.refresh()
        if self.exr_folder.choices():
            self.exr_folder.set(self.exr_folder.choices()[0])
            return len(self.exr_folder.choices()) > 1
        return True

    def get_buttons(self):
        choices = self.exr_folder.choices()
        if choices:
            default = ('rgb', 'rgba')
            self.exr_folder.set(choices[0])
            for default_choice in default:
                if default_choice in choices:
                    self.exr_folder.set(default_choice)
                    break
            self.message.set('Select the folder from which you to create camera')
            return [self.CANCEL, self.OK]
        self.message.set('Cannot find EXR in the valid version')
        return [self.CANCEL]

    @classmethod
    def remove_file(cls, file, parent_path=None):
        if not parent_path:
            parent_path = os.path.dirname(file)
        folder_path = os.path.dirname(parent_path)
        filename = os.path.splitext(os.path.basename(file))
        trash_folder = os.path.join(folder_path, '.trash')

        if os.path.exists(file):
            if not os.path.exists(trash_folder):
                os.makedirs(trash_folder)
            i = 0
            trash_file = os.path.join(trash_folder, '%s%d%s' % (filename[0], i, filename[1]))
            while os.path.isfile(trash_file):
                i = i + 1
                trash_file = os.path.join(trash_folder, '%s%d%s' % (filename[0], i, filename[1]))
            os.rename(file, trash_file)

    def run(self, button):
        import subprocess
        import sys
        import os

        choices = self.exr_folder.choices()
        if button == self.CANCEL or not choices:
            return

        render_layer_folder = self.render_layer_folder
        folder_path = render_layer_folder.get_valid_dirname()
        input_folder = os.path.join(folder_path, self.exr_folder.get())

        if (not self.exr_folder.get() or not os.path.isdir(input_folder)) and button == self.AUTO:
            default = ('rgb', 'rgba')
            self.exr_folder.set(choices[0])
            for default_choice in default:
                if default_choice in choices:
                    self.exr_folder.set(default_choice)
                    break
            input_folder = os.path.join(folder_path, self.exr_folder.get())

        environ = os.environ.copy()
        environ['PYTHONPATH'] = r"I:\bin\SMKS_BIN\cafe"

        maya_output = os.path.join(folder_path, '%s_Camera.ma' % render_layer_folder.path_basename())
        if os.path.exists(maya_output):
            self.remove_file(maya_output, os.path.dirname(folder_path))

        alembic_output = os.path.join(folder_path, '%s_Camera.abc' % render_layer_folder.path_basename())
        if os.path.exists(alembic_output):
            self.remove_file(alembic_output, os.path.dirname(folder_path))

        subprocess.Popen([sys.executable, "-m", "cafe.converter", '-i', input_folder, '-o',
                          maya_output, '-tm'], env=environ, stdout=sys.stdout, stderr=sys.stderr)
        subprocess.Popen([sys.executable, "-m", "cafe.converter", '-i', input_folder, '-o',
                          alembic_output, '-ta'], env=environ, stdout=sys.stdout, stderr=sys.stderr)


class OnValidateOptions(flow.Object):
    export_camera_data = flow.Param(True).ui(editor='bool')


class LightingRenderLayer(RenderLayer):

    on_validate_options = flow.Child(OnValidateOptions)
    export_camera_action = flow.Child(ExportCameraData).ui(label='Generate Camera From EXR')

    @classmethod
    def get_layer_folder_prefix_for_shot(cls, shot):
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()

        return film_name + '_' + seq_name + '_' + shot_name + '-lighting-'

    def get_extension(self):
        return self.render.render.submit.sequence_settings.extension.resolved()


class RenderGroupRenderLayers(RenderLayers):
    
    lighting = flow.Parent()
    
    def path_dirname(self):
        return os.path.join(self.lighting.path_dirname(), 'render')

    def mapped_type(cls):
        return LightingRenderLayer

    def on_validate(self, render_layer_folder):
        import threading
        import time

        self.render.log.add_entry('Validated Layer', render_layer_folder.name())
        if render_layer_folder.on_validate_options.export_camera_data.get():
            render_layer_folder.export_camera_action.run(ExportCameraData.AUTO)
            time.sleep(1)
        threading.Thread(target=render_layer_folder.update_products_list).start()
        time.sleep(2)


class InitializeFromAnimAction(flow.Action):
    
    SHOW_IN_PARENT_INLINE = False
    
    _lighting = flow.Parent()
    
    def get_buttons(self):
        self.message.set('Will init Lighting Scene by copying Anim scene.')
        return ['Ok, go.']

    def needs_dialog(self):
        return True
        
    def run(self, button):
        lighting = self._lighting
        anim = lighting.shot.anim
        
        src = anim.scene.get_valid_filename()
        if not os.path.exists(src):
            self.message.set(
                '<font color=red><b>Anim Scene not found !</b></font>'
            )
            return self.get_result(close=False)
        
        dst = lighting.scene.filename.get()
        if not os.path.exists(os.path.dirname(dst)):
            os.mkdir(os.path.dirname(dst))
        try:
            shutil.copy(src, dst)
        except OSError:
            import traceback
            self.message.set(traceback.format_exc())


class RenderChoices(flow.values.ChoiceValue):

    _lighting = flow.Parent(2)

    def __init__(self, name, parent):
        super(RenderChoices, self).__init__(name, parent)
        self.folders = {}

    def choices(self):
        if not self.folders:
            self.folders.clear()
            renders = self._lighting.layers.mapped_names()
            if renders:
                for render_name in renders:
                    render = self._lighting.layers.get_mapped(render_name)
                    history = render.history.mapped_names()
                    if history:
                        entry = render.history.get_mapped(history[0])
                        content = entry.content.mapped_names()
                        if content:
                            self.folders[render_name] = entry.content.get_mapped(content[0])
        return self.folders.keys()

    def get_folder_to_open(self):
        try:
            return self.folders[self.get()]
        except KeyError:
            return None


class LayerChoice(flow.values.ChoiceValue):
    _lighting = flow.Parent(2)
    _open_render = flow.Parent()

    def __init__(self, parent, name):
        super(LayerChoice, self).__init__(parent, name)
        self._folders_cache = []

    def choices(self):
        if not self._folders_cache:
            layer_name = self._open_render.folder.get()
            if not self._lighting.layers.has_mapped_name(layer_name):
                return []
            layer = self._lighting.layers.get_mapped(layer_name)
            self._folders_cache = sorted(
                layer.find_sequence_folders(layer.path(), layer.get_extension()))
            if not self.get():
                self.set_default_value(self._folders_cache[0])
                for pass_folder in RenderLayer.DEFAULT_PASS:
                    if pass_folder in self._folders_cache:
                        self.set_default_value(pass_folder)
                        break
        return self._folders_cache


class OpenRender(flow.Action):

    _lighting = flow.Parent()
    folder = flow.Param("", RenderChoices).watched(True)
    layer = flow.Param("", LayerChoice)

    CANCEL_BTN = 'Cancel'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        content = self.folder.choices()
        if content:
            self.message.set("Choose a folder:")
            return [self.CANCEL_BTN, 'PDPlayer']
        self.message.set("No folder to open :(...")
        return [self.CANCEL_BTN]

    def run(self, button):
        if button == self.CANCEL_BTN:
            return self.get_result()
        folder_to_open = self.folder.get_folder_to_open()
        if folder_to_open:
            return folder_to_open.pd_player.run("")
        else:
            self.message.set("Please choose a folder")
            return self.get_result(close=False)

    def child_value_changed(self, child_value):
        if child_value is self.folder:
            self.layer.touch()
        else:
            super(OpenRender, self).child_value_changed(child_value)


class OpenSceneAction(flow.Action):

    ICON = "maya_lighting"
    SHOW_IN_PARENT_INLINE = True

    _lighting_parent = flow.Parent()

    def needs_dialog(self):
        return self._lighting_parent.scene.maya_edit.needs_dialog()

    def get_buttons(self):
        buttons = self._lighting_parent.scene.maya_edit.get_buttons()
        self.message.set(self._lighting_parent.scene.maya_edit.message.get())
        return buttons

    def run(self, button):
        return self._lighting_parent.scene.maya_edit.run(button)


class ExportVrayAttributesJob(MayaLocalJob):
    _scene = flow.Parent(2)
    _lighting = flow.Parent(3)
    _shot = flow.Parent(4)

    message = flow.Param('').ui(editor='textarea', editable=False, html=True)
    to_mod = flow.Param(True).ui(editor="bool", editable=False)
    to_setup = flow.Param(True).ui(editor="bool", editable=False)
    publish_n_validate_after_export = flow.Param(False).ui(editor="bool")

    def get_log_filename(self):
        log_path = os.path.normpath(
            self._scene.path() + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def run_job(self, worker):
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_module

        worker.set_log_filename(self.get_log_filename())

        nb_step = 3
        step = 0

        worker.message('Export VRay Attributes ')
        worker.set_progress(step, nb_step, 'Initialise Job.')
        step = step + 1
        self._lighting.tools._export_vray_attributes.to_mod.set(self.to_mod.get())
        self._lighting.tools._export_vray_attributes.to_setup.set(self.to_setup.get())
        self._lighting.tools._export_vray_attributes.publish_n_validate_after_export.set(self.publish_n_validate_after_export.get())
        self._lighting.tools._export_vray_attributes.open_scene_after_export.set(False)

        worker.set_progress(step, nb_step, 'Opening %s' % self._scene.path())
        step = step + 1
        maya_module.open_scene(self._scene.path(), None, worker.message)

        worker.set_progress(step, nb_step, 'Export...')
        step = step + 1
        self._lighting.tools._export_vray_attributes.run('')

        worker.set_progress(step, nb_step, 'Done !\n')

    def finish(self):
        self.status.set('DONE')
        self.progress.set(100)
        self.message.set(self._lighting.tools._export_vray_attributes.message.get())

    def _build_script(self):
        return "worker.job.run_job(worker)"

    def get_project_tools_path(self):
        project = self.root().project()
        return project.get_tools_path()

    def get_maya_settings(self):
        return self._shot.get_settings().get_maya_settings_dict()


class ExportVrayAttributesJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return ExportVrayAttributesJob


class ExportVrayAttributesAction(RunJobAction):

    _lighting_scene = flow.Parent()

    to_mod = flow.Param(True).ui(editor="bool")
    to_setup = flow.Param(True).ui(editor="bool")
    publish_n_validate_after_export = flow.Param(False).ui(editor="bool", label="Publish & Validate After")

    def _get_jobs(self, button):
        return self._lighting_scene.export_vray_attributes_jobs

    def _configure_job(self, job, button):
        job.to_mod.set(self.to_mod.get())
        job.to_setup.set(self.to_setup.get())
        job.publish_n_validate_after_export.set(self.publish_n_validate_after_export.get())


class LightingMayaShotTaskScene(MayaShotTaskScene):

    ICON = 'maya_lighting'

    _export_vray_attributes = flow.Child(ExportVrayAttributesAction)
    export_vray_attributes_jobs = flow.Child(ExportVrayAttributesJobs).ui(hidden=True)


class Lighting(ShotTask):

    ICON = 'lighting'

    open_lighting = flow.Child(OpenSceneAction).ui(default=True)

    scene = flow.Child(LightingMayaShotTaskScene)
    casting_stage = flow.Child(CastingVrakStage)
    stage = flow.Child(LightingVrakStage)
    
    tools = flow.Child(MayaContextTools).ui(hidden=True)
    work_case_tools = flow.Child(MayaWorkCaseContextTools).ui(hidden=True)

    initialize = flow.Child(InitializeGroup)
    initialize_from_anim = flow.Child(InitializeFromAnimAction).ui(hidden=True)
    
    on_validate_options = flow.Child(OnValidateParams)

    open_render = flow.Child(OpenRender)
    layers = flow.Child(RenderGroupRenderLayers)

    render = flow.Child(LightingMusterSubmit).ui(hidden=False)

    log = flow.Child(EventLog).ui(hidden=True)

    def get_maya_context(self):
        if self.is_workcase():
            return self.work_case_tools
        else:
            return self.tools

    def summary(self):
        return self.scene.summary()
    
    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            if self.stage.can_publish():
                self.log.add_entry('Validate Scene', 'Auto Publish+Validate Stage')
                self.stage.do_publish('Auto publish after scene validation', also_validate=True)
            else:
                self.log.add_entry('Validate Scene', 'Cannot publish (no work or locked)')
                
            if self.on_validate_options.submit_render.get():
                self.log.add_entry('Validate Scene', 'Submitting Render on new version')
                return flow.Action.get_result(next_action=self.render.submit.oid())
                
        elif rvs_file == self.casting_stage:
            self.log.add_entry('Validate Casting Vrak Stage', 'Nothing to do...')
            
        elif rvs_file == self.stage:
            self.log.add_entry('Validate Vrak Stage', 'Nothing to do...')

        else:
            self.log.add_entry('Validate Unknown Scene', 'Path='+rvs_file.filename.get())
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())

        if self.is_workcase():
            try:
                asset = self.get_case_asset()
            except Exception:
                pass
            else:
                asset.shad_render.stage.publish.run(asset.shad_render.stage.publish._PUBLISH_BUTTON)
                asset.shad_render.vsl.publish.run(asset.shad_render.stage.publish._PUBLISH_BUTTON)

    def _sync_with_disk(self, logger, recursive=False):
        self.render._sync_from_last_job(logger)
