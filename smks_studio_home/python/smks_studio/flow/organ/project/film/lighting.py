"""
Lighting module
"""

import os
import re
import shutil
import logging
import time

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksAction
from smks_studio.utils import file
from smks_studio.utils.html_parse import error_message

# smks_studio.flow.organ imports
from .shot_task import ShotTask, MayaShotTaskScene
from smks_studio.flow.common.file.vrak import VrakStage
from smks_studio.flow.common.event_log import EventLog
from smks_studio.flow.common.jobs.local_job import GoToLastJobAction, MayaLocalJob,\
                                                    Jobs, RunJobAction, SingleRunningJobs
from smks_studio.flow.common.dispatcher.submit.vray_vrak_submit import UpdateEidsFromVrakAction
from smks_studio.utils.process import watch_process
from smks_studio.utils.flow_utils import OnValidateOptions, ActionMirror

from smks_studio.flow.common.action.maya_client_actions import MayaContext, ExportVRayAttributesToAsset
from .render import RenderFolder, RenderFolders, LightingDispatcherSubmit, RenderChoice, LayerChoice
from smks_studio.flow.organ.project.film.anim import SaveRangeClientAction, UpdateRangeClientAction
from smks_studio.flow.organ.project.shared.crowd import CheckSceneLicense


def get_entities_id_from_vrak(vrak_path, entity_type, result_flag=None):
    """
    print Render items id of the vrak stage between result_flag
    :param vrak_path: vrak stage path
    :param entity_type: entity class name
    :param result_flag: flag to print before and after result
    """
    import sys
    import json

    from slop.app.script_app import ScriptApp
    from vrak import scene as vrak_scene

    title = 'Get Entities IDs'

    eids = []
    do_reset = False
    if not vrak_scene.Scene._THE_SCENE:
        slop_app = ScriptApp(title=title, stage_to_open=vrak_path)
        do_reset = True
    else:
        slop_app = vrak_scene.Scene._THE_SCENE._app
    scene = slop_app.session().stage().scene(refreshed=True)

    for item_id, item in scene.items():
        if item.is_active() and item.is_branch_active() and (item.kind() == entity_type):
            eids.append(item_id)
    if result_flag:
        sys.stdout.write(result_flag)
        sys.stdout.write(json.dumps(eids))
        sys.stdout.write(result_flag)

    if do_reset:
        vrak_scene.reset()
        del slop_app
    return eids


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
    
    _lighting = flow.Parent(2)
    
    init_vrak = flow.Param(InitMode.INIT_IF_MISSING, InitMode).ui(editable=False)
    init_casting_stage = flow.Param(InitMode.INIT_IF_MISSING, InitMode).ui(editable=False)
    init_scene = flow.Param(InitMode.INIT_IF_MISSING, InitMode).ui(editable=False)

    def get_environment_namespace(self):
        return "Maya", self._lighting.scene.get_environment_namespace()

    def get_environment_dict(self):
        env_dict = super(InitLightingJob, self).get_environment_dict()
        settings = self._lighting.get_settings().as_dict()
        env_dict["OCIO"] = str(settings.get("ocio_config_file", '')).replace('\\', '/')
        return env_dict

    def run_job(self, worker):
        import os
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import lighting

        first, last = self.get_range()

        lighting_scene = self._lighting.scene
        scene_path = lighting_scene.path()

        inputs, replacements = self.get_inputs_and_replacements()
        shots_start_frame = self._lighting.get_settings().global_settings.shots_start_frame.get()

        do_scene_init, force_scene_init = self.init_scene.get_do_and_force()
        do_casting_init, force_casting_init = self.init_casting_stage.get_do_and_force()
        do_stage_init, force_stage_init = self.init_vrak.get_do_and_force()

        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())
        worker.message('INIT LIGHTING:')
        worker.message('    do scene: %r' % (do_scene_init,))
        worker.message('    do stage: %r' % (do_stage_init,))

        nb_steps = 6
        step = 0

        if do_scene_init:
            if os.path.exists(scene_path) and not force_scene_init:
                step += 3
                worker.set_progress(step, nb_steps, 'Lighting Scene exists, skipping Init.')
            else:
                step += 1
                worker.set_progress(step, nb_steps, 'Initializing Lighting scene.')
                if shots_start_frame:
                    last = shots_start_frame + last - first
                    first = shots_start_frame
                lighting_scene.add_to_versioning()
                lighting.init_lighting_scene(
                    maya_settings, scene_path,
                    first, last, inputs, replacements,
                    worker.message
                )
                try:
                    self._lighting.hook_init_lighting()
                except AttributeError as e:
                    worker.message(str(e))

                utils.handle_baked_assignations(worker.message)
                utils.save_scene(scene_path, worker.message)

                step += 1
                worker.set_progress(step, nb_steps, 'Publishing Lighting Scene.')
                lighting_scene.do_publish('Initialized', True)

                step += 1

        if do_casting_init:
            step += 1
            worker.set_progress(step, nb_steps, 'Initializing Casting VRAK Stage.')
            self.init_casting_vrak(worker, force_casting_init)

        if do_stage_init:
            step += 1
            worker.set_progress(step, nb_steps, 'Initializing VRAK Stage.')
            self.init_stage_vrak(worker, force_stage_init)

    def init_casting_vrak(self, worker, force):
        vrak_stage = self._lighting.casting_stage
        if not os.path.exists(vrak_stage.path()) or force:
            vrak_stage.do_initialize(worker.message)

    def init_stage_vrak(self, worker, force):
        vrak_stage = self._lighting.stage
        if not os.path.exists(vrak_stage.path()) or force:
            vrak_stage.do_initialize(worker.message)

    def get_range(self):
        montage = self._lighting.shot.montage
        first = montage.first.get()
        last = montage.last.get()
        return first, last

    def get_cooked_path(self):
        cooked = self._lighting.shot.bake.scene
        return cooked.get_version_path(version='VALID')

    def get_inputs_and_replacements(self):
        casting = self._lighting.shot.casting
        inputs = []
        replacements = []

        inputs.append({'path': self.get_cooked_path(), 'position': (0, 0, 0), 'namespace': 'AnimBake'})

        for casting_item in casting.mapped_items():
            if casting_item.use_shading_scene.get():
                path = casting_item.asset.get().shad_render.shading_scene.get_direct_read_path()
                namespace = '%s_Shading' % casting_item.namespace.get()
                inputs.append({'path': path, 'position': (0, 0, 0),
                               'namespace': namespace})
                replacements.append(('AnimSet', namespace))
                replacements.append(('AnimBake', namespace))
        return inputs, replacements

    def get_cooked_namespace(self):
        ns = 'AnimBake'  # os.path.basename(alembic_path).split('=',1)[-1].split('.',1)[0].replace('-', '_')
        return ns

    def get_maya_settings(self):
        return self._lighting.get_maya_settings_dict()

    def on_validated_lighting(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._lighting.scene.touch()
        self._lighting.stage.touch()
        self._lighting.touch()
        self._lighting.stage.trigger_on_validate()


class SubmitInitializeAction(RunJobAction):

    ICON = 'init-file'

    _lighting = flow.Parent()

    init_vrak = flow.Param(InitMode.INIT_IF_MISSING, InitMode)
    init_casting_stage = flow.Param(InitMode.INIT_IF_MISSING, InitMode)
    init_scene = flow.Param(InitMode.INIT_IF_MISSING, InitMode)

    def __init__(self, *args, **kwargs):
        super(SubmitInitializeAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        return ['Confirm']

    def _get_jobs(self, button):
        return self._lighting.init_jobs

    def _configure_job(self, job, button):
        job.init_vrak.set(self.init_vrak.get())
        job.init_casting_stage.set(self.init_casting_stage.get())
        job.init_scene.set(self.init_scene.get())

    def submit_from_bake_scene_validation(self):
        '''
        Mimics the run() method, but with a different job configuration...
        '''
        button = 'any button'
        job = self._get_jobs(button).create_job(self.show_console.get(), force=True)
        job.init_vrak.set(InitMode.INIT_IF_MISSING)
        job.init_casting_stage.set(InitMode.INIT_IF_MISSING)
        job.init_scene.set(InitMode.INIT_IF_MISSING)
        job.submit()


class InitializeJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitLightingJob

    def _update_stats(self, message):
        message.set('No Statistic for Lighting init :/')


class OnValidateParams(OnValidateOptions):

    ICON = 'rvs_valid'

    submit_render = flow.Param(True).ui(editor='bool')


def do_show_vrak(proj_name, project_python_path, stage_path):
    from smks_studio.flow.common.dcc_scripts.maya import maya_vrak
    maya_vrak.show(proj_name, project_python_path, stage_path)


def get_current_vrak_app():
    import slop.gui.embedded

    if slop.gui.embedded.MAIN_WIN:
        return slop.gui.embedded.MAIN_WIN.app
    return None


class OpenVrak(SmksAction):

    ICON = 'vrak'
    
    _lighting = flow.Parent(2)
        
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
    from smks_studio.flow.common.dcc_scripts.maya import maya_vrak
    maya_vrak.reboot()


class RebootVrak(SmksAction):
    ICON = 'vrak'

    def needs_dialog(self):
        return False
    
    def run(self, button):
        do_reboot_vrak()
        return self.get_result(close=True)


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
            self.message.set("<font color='orange'>"
                             "Cannot find any Vrak instance/window bro !"
                             "</font><br/>"
                             "Please open Vrak before run this action.")
            return [self.CANCEL]

        try:
            asset = self.get_asset()
        except Exception as e:
            self.message.set(str(e))
            return [self.CANCEL]

        lighting_stage_path = self._lighting.stage.filename.get()
        asset_stage_path = asset.shad_render.stage.filename.get()

        self.message.set("You are about to send<br/>"
                         "%s opinions<br/>"
                         "into<br/>"
                         "%s" % (lighting_stage_path, asset_stage_path))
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
        self._lighting.stage.add_to_versioning()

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


class ExportToShadRender(flow.Action):

    EXPORT_SET_NAME = "%s_SHAD_RENDER_SET"

    _shot = flow.Parent(3)
    _lighting = flow.Parent(2)

    publish_message = flow.Param("")
    export_meshes = flow.Param(True).ui(editor='bool')
    active_shad_render = flow.Param(False).ui(editor='bool')
    validate = flow.Param(True).ui(editor='bool')

    CANCEL, OK = 'Cancel', 'Export Selection and Publish!'

    def __init__(self, parent, name):
        super(ExportToShadRender, self).__init__(parent, name)
        self._to_export = []
        self._meshes = []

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
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.utils import print_message
        from smks_core.utils.maya import shapes as shapes_utils
        from smks_core.utils.maya.surfacing import shading as shading_utils

        try:
            asset = self.get_asset()
        except Exception as e:
            self.message.set(str(e))
            return [self.CANCEL]

        asset_scene_path = asset.shad_render.shading_scene.filename.get()

        set_name = self.EXPORT_SET_NAME % asset.name()

        try:
            maya_utils.assert_selection_set_exists(set_name, print_message)
        except Exception:
            self._meshes = [str(item) for item in shapes_utils.get_children_shapes()]
            if not self._meshes:
                self.message.set(error_message("You must select what you want to export"))
                return [self.CANCEL]
            else:
                maya_utils.add_selection_to_set(set_name, print_message)
        else:
            self._meshes = maya_utils.ls(sl=True)
            if not self._meshes:
                self._meshes = maya_utils.list_set_content(set_name)
            self._meshes = [str(item) for item in shapes_utils.get_children_shapes(self._meshes)]

        if self.export_meshes.get():
            self._to_export = shading_utils.get_shaders_from_objects(self._meshes)
            print(self._to_export)

        maya_utils.select(self._to_export + self._meshes)
        export = self._to_export
        if len(export) > 20:
            export = "%r" % (export[:20] + ['...'])
        self.message.set("You are about to send the selection and its shading network to %s\n\nExported:%r\n\n"
                         "Meshes:%d shapes" % (asset_scene_path, export, len(self._meshes)))
        return [self.CANCEL, self.OK]

    def publish(self):
        asset = self.get_asset()

        asset.shad_render.shading_scene.active.set(self.active_shad_render.get())
        asset.shad_render.shading_scene.publish.publish_message.set(self.publish_message.get())
        asset.shad_render.shading_scene.publish.validate.set(self.validate.get())
        asset.shad_render.shading_scene.publish.run(asset.shad_render.stage.publish._PUBLISH_BUTTON)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.utils import print_message
        from smks_core.utils.maya import dependencies_of

        if button == self.CANCEL:
            return

        asset = self.get_asset()
        asset_scene_path = asset.shad_render.shading_scene.filename.get()
        set_name = self.EXPORT_SET_NAME % asset.name()

        try:
            maya_utils.assert_selection_set_exists(set_name, print_message)
        except Exception:
            maya_utils.add_objects_to_set(self._meshes, set_name, print_message)

        to_export = set(self._to_export)
        if self.export_meshes.get():
            print(to_export)
            to_export.update(self._meshes)
            to_export.update(dependencies_of(self._meshes, 1))
            print(to_export)

        maya_utils.export_scene(asset_scene_path, list(to_export),
                                keep_reference=True, messager=print_message)

        self.publish()
        return self.get_result(close=True)


class HairToolAction(SmksAction):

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

    def get_asset_hair_sets(self):
        asset = self.get_asset()
        hair_set_name = asset.asset_config.hair_set_name.get()
        scalp_set_name = asset.asset_config.scalp_set_name.get()
        return hair_set_name, scalp_set_name


class CreateHairSetsAction(HairToolAction):
    
    def needs_dialog(self):
        return True

    def get_buttons(self):
        hair_set_name, scalp_set_name = self.get_asset_hair_sets()
        self.message.set("You are going to create %s and %s sets" % (hair_set_name, scalp_set_name))
        return super(CreateHairSetsAction, self).get_buttons()

    @classmethod
    def create_hair_sets(cls, name, hair_set_name, scalp_set_name):
        import maya.cmds

        scalp_set = scalp_set_name
        groupe_name = 'HAIR'
        if not maya.cmds.objExists(scalp_set):
            maya.cmds.sets(n=scalp_set)
        if not maya.cmds.objExists(groupe_name):
            maya.cmds.group(n=groupe_name, empty=True)
            try:
                maya.cmds.vray('addAttributesFromGroup', groupe_name, "vray_user_attributes", 1)
            except AttributeError:
                if not maya.cmds.attributeQuery('vrayUserAttributes', node=groupe_name, exists=True):
                    maya.cmds.addAttr(groupe_name, ln='vrayUserAttributes', dt="string")
            maya.cmds.setAttr(groupe_name+'.vrayUserAttributes', name+'_hair=sel', type='string')
        if not maya.cmds.objExists(hair_set_name):
            maya.cmds.sets('HAIR', scalp_set, n=hair_set_name)

    def run(self, button):
        if button == self.CANCEL:
            return
        hair_set_name, scalp_set_name = self.get_asset_hair_sets()
        self.create_hair_sets(self.get_asset().name(), hair_set_name, scalp_set_name)

        return self.get_result(close=True)


class ExportHairToAssetAction(HairToolAction):

    _tools = flow.Parent()
        
    def get_buttons(self):
        self.message.set('Confirm export Hair to asset?<br/>It will publish this scene.')
        return ['Confirm']

    def needs_dialog(self):
        return True

    @classmethod
    def export_hair_to_asset(cls, hair_set_name, scene, wcase_name):
        import maya.cmds

        import os

        scene_path = scene.path()
        if not os.path.exists(os.path.dirname(scene_path)):
            os.makedirs(os.path.dirname(scene_path))

        maya.cmds.select(hair_set_name, r=True, ne=True)
        maya.cmds.file(scene_path, force=True, options="v=0;", typ="mayaAscii", es=True)

        scene.do_publish("Validated after export from work case %s" % wcase_name, True)

    def run(self, button):
        if button != 'Confirm':
            return
        
        asset = self.get_asset()
        hair_set_name, _scalp_set_name = self.get_asset_hair_sets()
        self._tools.supa_save.publish_message.set("Export Version")
        self._tools.supa_save.run(self._tools.supa_save.OK)
        print(self._tools.supa_save.message.get())
        ExportHairToAssetAction.export_hair_to_asset(hair_set_name, asset.fx_setup.hair.scene,
                                                     self._tools._lighting.oid())
        asset.asset_config.has_hair.set(True)
        return self.get_result(close=True)


class SwitchGpuCacheChoiceValue(flow.values.ChoiceValue):

    DEFAULT, SHAD_RENDER = "Alembic", "Shad Render"

    CHOICES = {DEFAULT: "alembic",
               SHAD_RENDER: "shad_render"}


    def choices(self):
        return self.CHOICES.keys()


class SwitchGpuCacheAction(SmksAction):
    """
    This function will import Alembic or Shad Render Scene of an asset's GPU Cache that are selected
    and hide the current GPU cache.
    """

    ICON = 'alembic'

    _lighting = flow.Parent(2)
    _shot = flow.Parent(3)

    OK = 'Switch me please...'
    DEFAULT_MESSAGE = 'This action will hide the current gpu_cache selection \n' \
                      'and add alembic or shad render . '
    switch_type = flow.Param([], SwitchGpuCacheChoiceValue).ui()

    def run(self, button):
        if button == 'Cancel':
            print("Au revoir !")
            return self.get_result(close=True)

        from smks_studio.flow.common.dcc_scripts.maya.bake import import_alembic_cache
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from maya import cmds

        if not cmds.ls(selection=True, long=True):
            print("Nothing selected")
        else:
            for gpu_cache in cmds.ls(selection=True, long=True):
                if not "gpu_cache" in gpu_cache:
                    print("%s  isn't a gpu cache" % gpu_cache)
                else:
                    # print(gpu_cache)
                    gpu_cache_name = gpu_cache.split(":")[-1]
                    asset_name = "_".join(gpu_cache_name.split("_")[:-3])  # Get rid of the "id" and "_gpu_cache"
                    # asset_root = '|'.join(gpu_cache.split('|')[:-1])  # Get the parent
                    casting = self._shot.get_casting()

                    cmds.hide(gpu_cache)
                    # Param of the loop
                    bool_asset_found = False
                    i = 0
                    bank = ""  # Init
                    cast_asset_name = ""
                    while (not bool_asset_found) and i < len(casting):  # Loop for finding the asset
                        bank, asset_type, cast_asset_name, id, name_space, path = casting[i].get_anim_casting_info()
                        print(cast_asset_name, "from the casting")
                        if cast_asset_name == asset_name:
                            bool_asset_found = True
                            print("Asset %s found in the casting" % asset_name)
                        i += 1
                    if not bool_asset_found:
                        print("Asset %s not found in the casting" % asset_name)
                    else:
                        asset = self.root().project().banks.get_mapped(bank).assets.get_mapped(cast_asset_name)
                        print(self.switch_type.get())
                        if self.switch_type.get() == "Alembic":  # Import the Alembic
                            cache_path = asset.shad_anim.static_cache.get_direct_read_path()
                            if not os.path.exists(cache_path):
                                print("No alembic cache found for %s" % cast_asset_name)
                                cmds.showHidden(gpu_cache)
                            else:
                                import_alembic_cache(cache_path, None, "")


                        elif self.switch_type.get() == "Shad Render":  # Import Shad Render
                            shad_render_path = asset.shad_render.shading_scene.get_direct_read_path()
                            if not os.path.exists(shad_render_path):
                                print("No shad render scene found for %s" % cast_asset_name)
                                cmds.showHidden(gpu_cache)
                            else:
                                utils.add_reference(shad_render_path, namespace=name_space)


class UpdateInputsAction(SmksAction):

    ICON = 'update_maya'

    _lighting = flow.Parent(2)
    _shot = flow.Parent(3)

    def run(self, buttons):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import substitution

        inputs, replacements = self._lighting.get_inputs_and_replacements()
        for input in inputs:
            path = input["path"]
            namespace = input.get("namespace")
            if namespace and utils.list_objects_in_namespace(namespace):
                continue
            if input.get("as_reference", True):
                utils.ensure_reference(path, namespace=namespace or '', reload=True)
            else:
                utils.import_file(path, namespace=namespace or '')

        visited = set()
        for to_replace_namespace, replacer_namespace in replacements:
            substitution.process_replacement_by_attr(to_replace_namespace, replacer_namespace,
                                                     False, visited, False, True, handle_lo_to_hi=True)


class ImportCrowdAction(flow.Action):
    ICON = "crowd_for_lighting"
    _context = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        if utils.cmds.objExists(self.get_crowd_ref_node()):

            self.message.set("Crowd already referenced in the scene\n"
                             "Do you want to reload it?")
            return ["Cancel", "Reload"]
        else:
            self.message.set("Import crowd?")
            return ["Cancel", "Import"]

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        crowd_for_lighting_scene = self.get_crowd_for_lighting_scene()
        crowd_for_lighting_scene_path = crowd_for_lighting_scene.get_valid_filename().replace("\\", "/")
        crowd_polish_scene = self.get_crowd_polish_scene()

        crowd_polish_scene_path = crowd_polish_scene.path().replace("\\", "/")
        crowd_polish_valid_scene_path = crowd_polish_scene.get_valid_filename().replace("\\", "/")
        if button == "Cancel":
            return

        if button == "Import":

            if not os.path.exists(crowd_for_lighting_scene_path):
                if not os.path.exists(crowd_polish_valid_scene_path):
                    if not os.path.exists(crowd_polish_scene_path):

                        job = crowd_polish_scene.init_jobs.create_job(False, force=True)
                        job.validate.set(True)
                        job.reset_layouts.set(True)
                        job.submit().wait()
                        crowd_for_lighting_scene.init_jobs.wait_current_job()

                    else:
                        crowd_polish_scene.do_validate_last_version()
                        crowd_for_lighting_scene.init_jobs.wait_current_job()

                else:
                    job = crowd_for_lighting_scene.init_jobs.create_job(False, force=True)
                    job.submit().wait()

            utils.add_reference(crowd_for_lighting_scene_path)

        elif button == "Reload":
            ref_node = self.get_crowd_ref_node()
            utils.cmds.file(loadReference=ref_node)

    def get_crowd_for_lighting_scene(self):
        return self._context.asset.shot.crowd.crowd_for_lighting.scene

    def get_crowd_polish_scene(self):
        return self._context.asset.shot.crowd.crowd_polish.scene

    def get_crowd_ref_node(self):
        buffer_scene_path = self.get_crowd_for_lighting_scene().get_valid_filename().replace("\\", "/")
        file_name = os.path.splitext(os.path.basename(buffer_scene_path))[0]
        ref_node = "{}RN".format(file_name).replace("=", "_").replace("-", "_")

        return ref_node


class MayaContextTools(MayaContext):

    ICON = 'maya_tools'
    asset = flow.Parent().ui(hidden=True)
    _export_vray_attributes = flow.Child(ExportVRayAttributesToAsset)
    pull_range = flow.Child(UpdateRangeClientAction)
    push_range = flow.Child(SaveRangeClientAction)
    switch_gpu_cache = flow.Child(SwitchGpuCacheAction)
    check_licences = flow.Child(CheckSceneLicense)
    # update_inputs = flow.Child(UpdateInputsAction) TODO: Check this action
    import_crowd = flow.Child(ImportCrowdAction)

    with flow.group("Vrak"):
        open_vrak = flow.Child(OpenVrak)
        reboot_vrak = flow.Child(RebootVrak)

    def on_maya_load(self):
        os.environ["GLMCROWD_LAYOUTSAVE_ENABLE"] = "0"


class MayaWorkCaseContextTools(MayaContextTools):
    
    _lighting = flow.Parent()

    with flow.group("Shading WCase Tools"):
        send_vrak_to_bank = flow.Child(SendVrakToBank)
        export_to_shad_render = flow.Child(ExportToShadRender)

    with flow.group("Hair WCase Tools"):
        create_hair_sets = flow.Child(CreateHairSetsAction)
        export_to_asset = flow.Child(ExportHairToAssetAction)


class InitCastingVrakStageAction(flow.Action):
    
    _casting_stage = flow.Parent()
    
    def get_buttons(self):
        if os.path.exists(self._casting_stage.path()):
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
        self.add_to_versioning()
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

        try:
            self._lighting.shot.fx.hair_fx
        except AttributeError:
            pass
        else:
            for hair in self._lighting.shot.fx.hair_fx.hair_fx_map.mapped_items():
                for stage in hair.get_shad_hair_stages():
                    add_stage(stage)

        content.append('\n# - Film override Stages')
        shared_vrak = film.shared_vrak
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
        if os.path.exists(self._stage.path()):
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
        self.add_to_versioning()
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
''' % dict(
            vsl_path=vsl_path,
            vsl_export_eid='WCase/VSL_Export',
            asset_name=asset_name,
        )]


class EXRFolderChoice(flow.values.ChoiceValue):
    render_layer_folder = flow.Parent(2)

    def __init__(self, parent, name):
        super(EXRFolderChoice, self).__init__(parent, name)
        self.products = dict()

    def choices(self, update=False):
        if not self.products:
            self.products = self.render_layer_folder.products(update=update)
        return list(self.products.keys())

    def refresh(self):
        self.products = self.render_layer_folder.products(update=True)

    def get_render_layer_path(self, choice=None):
        if not choice:
            choice = self.get()
        if self.products and choice in self.products:
            return os.path.dirname(self.products[choice][1])
        return ''


class ExportCameraData(flow.Action):
    CAFE_PATH = r"\\supafiles.isi01.supamonks.lan\IT\bin\cafe"

    render_layer_folder = flow.Parent()
    exr_folder = flow.Param('', EXRFolderChoice)

    CANCEL, OK, AUTO = 'Cancel', 'Generate', '__AUTO__'

    @classmethod
    def maya_conversion_end(cls, process, succeed):
        if succeed and process.returncode == 0:
            logging.getLogger("kabaret.smks_studio.lighting").info("Export of camera into Maya scene succeed !")
        else:
            logging.getLogger("kabaret.smks_studio.lighting").error("Export of camera into Maya scene failed !")

    @classmethod
    def alembic_conversion_end(cls, process, succeed):
        if succeed and process.returncode == 0:
            logging.getLogger("kabaret.smks_studio.lighting").info("Export of camera into Alembic scene succeed !")
        else:
            logging.getLogger("kabaret.smks_studio.lighting").error("Export of camera into Alembic scene failed !")

    def needs_dialog(self):
        self.exr_folder.refresh()
        choices = iter(self.exr_folder.choices())
        try:
            choice = next(choices)
            self.exr_folder.set(choice)
            next(choices)
            return True
        except StopIteration:
            pass
        return False

    def get_buttons(self):
        choices = self.exr_folder.choices(update=True)
        if choices:
            default = ('rgb', 'rgba')
            self.exr_folder.set(next(iter(choices)))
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
        import threading
        import os

        choices = self.exr_folder.choices()
        if button == self.CANCEL or not choices:
            return
        render_layer_folder = self.render_layer_folder
        folder_path = render_layer_folder.get_valid_dirname()

        render_layer = ''
        if not self.exr_folder.get() and button == self.AUTO:
            default_layers = ('Render_RGB', 'rgb', 'rgba')
            for default_layer in default_layers:
                if default_layer in choices:
                    render_layer = default_layer
                    break
            if not render_layer:
                render_layer = choices[0]
        else:
            render_layer = self.exr_folder.get()
        render_layer_path = self.exr_folder.get_render_layer_path(render_layer)

        env = self.root().project().get_environment('Maya')
        environ = os.environ.copy()
        if env:
            environ = env.get_env(self, base_environment=environ)
        environ['PYTHONPATH'] = "%s;%s" % (self.CAFE_PATH, environ.get("PYTHONPATH", ""))

        maya_output = os.path.join(folder_path, '%s_Camera.ma' % render_layer_folder.path_basename())
        if os.path.exists(maya_output):
            self.remove_file(maya_output, os.path.dirname(folder_path))

        alembic_output = os.path.join(folder_path, '%s_Camera.abc' % render_layer_folder.path_basename())
        if os.path.exists(alembic_output):
            self.remove_file(alembic_output, os.path.dirname(folder_path))

        python = os.environ.get("PYTHON2DIR", "")
        if python:
            python = os.path.join(python, "python")
        else:
            python = "I:/bin/PythonKBR/python"

        args = [python, "-m", "cafe.converter", '-i', render_layer_path, '-o', maya_output, '-tm']
        logging.getLogger('kabaret.smks_studio.lighting').debug('Running %s' % ' '.join(args))
        process = subprocess.Popen(args, env=environ,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.PIPE)
        threading.Thread(target=watch_process, args=(process, self.maya_conversion_end)).start()

        args = [python, "-m", "cafe.converter", '-i', render_layer_path,
                '-o', alembic_output, '-ta']
        logging.getLogger('kabaret.smks_studio.lighting').debug('Running %s' % ' '.join(args))
        process = subprocess.Popen(args, env=environ,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.PIPE)
        threading.Thread(target=watch_process, args=(process, self.alembic_conversion_end)).start()


class OnValidateOptions(SmksObject):
    export_camera_data = flow.Param(True).ui(editor='bool')


class LightingRenderFolder(RenderFolder):

    _lighting = flow.Parent(2)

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

    def get_render_source(self):
        return self._lighting.scene

    def get_extension(self):
        return self.render.render.submit.sequence_settings.extension.resolved()


class LightingRenderFolders(RenderFolders):

    lighting = flow.Parent()
    
    def path_dirname(self):
        return os.path.join(self.lighting.path_dirname(), 'render')

    def mapped_type(cls):
        return LightingRenderFolder

    def update_products(self, render_layer_folder):
        render_layer_folder.update_products_list()

    def on_validate(self, render_layer_folder):
        import threading
        import time

        self.render.log.add_entry('Validated Layer', render_layer_folder.name())
        # self.update_products(render_layer_folder)
        threading.Thread(target=self.update_products, args=(render_layer_folder,)).start()
        time.sleep(2)
        if render_layer_folder.on_validate_options.export_camera_data.get():
            if os.path.isdir(render_layer_folder.path()) and os.listdir(render_layer_folder.path()):
                render_layer_folder.export_camera_action.run(ExportCameraData.AUTO)
                time.sleep(1)


class InitializeFromAnimAction(flow.Action):
    ICON = 'init-file'
    _lighting = flow.Parent(2)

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


class OpenSceneAction(ActionMirror):

    ICON = "maya_lighting"
    SHOW_IN_PARENT_INLINE = True

    _lighting_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._lighting_parent.scene.maya_edit)


class ExportVrayAttributesJob(MayaLocalJob):
    _scene = flow.Parent(2)
    _lighting = flow.Parent(3)
    _shot = flow.Parent(4)

    message = flow.Param('').ui(editor='textarea', editable=False, html=True)
    to_mod = flow.Param(True).ui(editor="bool", editable=False)
    to_setup = flow.Param(True).ui(editor="bool", editable=False)
    publish_n_validate_after_export = flow.Param(False).ui(editor="bool", label="Publish & Validate After")

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_module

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


class InitializeLightingScene(ActionMirror):

    ICON = 'init-file'

    init_vrak = flow.Param(InitMode.INIT_IF_MISSING, InitMode)
    init_scene = flow.Param(InitMode.INIT_IF_MISSING, InitMode)
    init_casting_stage = flow.Param(InitMode.INIT_IF_MISSING, InitMode)

    _lighting = flow.Parent(2)

    def __init__(self, parent, name):
        super(InitializeLightingScene, self).__init__(parent, name)
        self.set_mirrored_action(self._lighting.initialize)


class LightingMayaShotTaskScene(MayaShotTaskScene):

    ICON = 'maya_lighting'

    initialize = flow.Child(InitializeLightingScene)
    initialize_from_anim = flow.Child(InitializeFromAnimAction).ui(hidden=True)
    _export_vray_attributes = flow.Child(ExportVrayAttributesAction)
    export_vray_attributes_jobs = flow.Child(ExportVrayAttributesJobs).ui(hidden=True)


class OpenRenderShortcut(ActionMirror):

    ICON = 'pdplayer'

    _lighting = flow.Parent()

    folder = flow.Param("", RenderChoice).watched(True)
    layer = flow.Param("", LayerChoice)

    def __init__(self, parent, name):
        super(OpenRenderShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._lighting.layers.open_render)

    def child_value_changed(self, child_value):
        if child_value is self.folder:
            self.layer.refresh()
            self.layer.touch()
        else:
            super(OpenRenderShortcut, self).child_value_changed(child_value)

    def get_layers(self):
        return self._lighting.layers
    
    def run(self, button):
        self._mirrored.folder.set(self.folder.get())
        self._mirrored.layer.set(self.layer.get())
        return super(OpenRenderShortcut, self).run(button)


class SubmitMusterShortcut(ActionMirror):
    ICON = 'muster8'

    _lighting = flow.Parent()

    def __init__(self, parent, name):
        super(SubmitMusterShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._lighting.render.submit)


class LightingUnitTest(MayaLocalJob):

    _lighting = flow.Parent()

    def get_environment_namespace(self):
        return "Maya", self._lighting.scene.get_environment_namespace()

    def run_job(self, worker):
        import tempfile
        import logging
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_module
        from smks_studio.flow.common.dcc_scripts.maya import lighting
        from smks_studio.flow.common.dcc_scripts.maya import unit_test

        worker.set_log_filename(self.get_log_filename())
        logger = logging.getLogger('kabaret.organ.maya')

        def print_message(text):
            logger.debug(text)

        scene_path = self._lighting.scene.path()
        maya_module.open_scene(scene_path, self._lighting.get_maya_settings_dict(), print_message)
        logger.info("Scene: %s" % scene_path)
        unit_test.make_lighting_test_scene()

        self._lighting.tools.supa_save.publish_message.set("UNIT TEST")
        self._lighting.tools.supa_save.validate.set(True)
        self._lighting.tools.supa_save.run(self._lighting.tools.supa_save.OK)

        output_path = tempfile.NamedTemporaryFile(delete=False).name
        logger.debug("Output: %s" % output_path)
        lighting.render_vray(output_path, 960, 540)

        self._lighting.tools.supa_save.run(self._lighting.tools.supa_save.OK)


class GoToLastInitJobAction(GoToLastJobAction):

    _parent = flow.Parent()

    def jobs_list(self):
        return [self._parent.init_jobs]


class UpdateLayersFromVrakAction(UpdateEidsFromVrakAction):

    _lighting = flow.Parent(2)

    def get_vrak_stage(self):
        return self._lighting.stage

    def get_eids_value(self):
        return self._settings.render_layer


class VRSceneFileValue(flow.values.StringValue):

    DEFAULT_EDITOR = "path"

    _lighting = flow.Parent(2)  # type: Lighting

    def _fill_ui(self, ui):
        super(VRSceneFileValue, self)._fill_ui(ui)
        shot = self._lighting.get_shot()
        sequence = shot.sequence
        film = sequence.film
        vrscene_pattern = r"{}_{}_{}-lighting_*.vrscene".format(
            film.name(), sequence.name(), shot.name()
        )
        ui["filters"] = vrscene_pattern


class SubmitToQuarnotAction(SmksAction):
    """
    Submit a VRScene to Qarnot
    It's more a Proof of Concept to check if we can script the submission of
    a new task to the qarnot rendering system
    You select a resources folder and a vrscene to render, it
    will first synchronize the data in some "buckets" in the data-storage
    provided by Qarnot, then it will create a "task".

    You can learn more here:

     * data S3: https://qarnot.com/fr/developers/develop/data
     * SDK Python Qarnot: https://qarnot.com/documentation/sdk-python/index.html
     * Qarnot V-Ray Standalone (https://blog.qarnot.com/v-ray-standalone-on-qarnot-documentation/)
     * Qarnot tips: https://blog.qarnot.com/white-paper-3d-animation-and-vfx-on-qarnot/
    """

    _lighting = flow.Parent()  # type: Lighting

    DEFAULT_MESSAGE = "Submit to an extern renderfarm\n" \
                      "Specify the folder where you have the render resources " \
                      "(textures, scenes, ...)"

    SERVER_RCLONE = "I:/bin/rclone/rclone.exe"
    LOCAL_RCLONE = "C:/software/rclone/rclone.exe"

    # TODO: if many layers should be rendered, we need to handle them
    # update_eids_from_vrak = flow.Child(UpdateEidsFromVrakAction)

    # active .watched() in resources_folder to fill automatically the vrscene_file
    resources_folder = flow.Param("").ui(editor="path", mode="d")
    vrscene_file = flow.Param("", VRSceneFileValue).ui(editor="path", mode="r").watched()
    job_name = flow.Param("")
    # render_layers = flow.Param(VrakRenderEidsValue.get_default(), VrakRenderEidsValue)

    _last_copy = flow.Param(0)

    def child_value_changed(self, child_value):
        if child_value is self.resources_folder:
            vrscene_path = self._fast_find_vrscene()
            if vrscene_path:
                self.vrscene_file.set(vrscene_path)
        elif child_value is self.vrscene_file:
            vrscene = self.vrscene_file.get()
            vrscene_basename = os.path.splitext(os.path.basename(vrscene))[0]
            self.job_name.set(vrscene_basename)

    def get_vrak_stage(self):
        return self._lighting.stage

    def _get_vray_exporter_entities(self):
        """
        Fetches from a bash vrak, all entities of type "VrayExporter"
        :return: a list of Vrak Entities of type "VrayExporter"
        """
        from smks_studio.utils.python import get_call_script
        import subprocess
        import sys
        import json

        RESULT_FLAG = "-- Result --"

        stage = self.get_vrak_stage()
        stage_path = stage.get_valid_filename()
        eids = []

        if os.path.isfile(stage_path):
            try:
                import maya.cmds
            except:
                env = stage.vrak_edit.get_environment_dict('')
                def_script, call_script = get_call_script(
                    get_entities_id_from_vrak, vrak_path=stage_path, entity_type="VrayExporter",
                    result_flag=RESULT_FLAG
                )
                try:
                    result = subprocess.check_output([sys.executable, '-c',  def_script + '\n' + call_script], env=env,
                                                  stderr=subprocess.STDOUT)
                    result = str(result).split(RESULT_FLAG)[-2]
                except subprocess.CalledProcessError:
                    sys.stderr.write("Get render eids failed !\n")
                else:
                    eids = json.loads(result)
            else:
                os.environ.update(stage.vrak_edit.get_environment_dict(''))
                eids = get_entities_id_from_vrak(stage_path, "VrayExporter")
        return eids

    def _fast_find_vrscene(self):
        """
        :return: a vrscene path corresponding to the parent shot within the
        configured folder
        """
        resources_folder = self.resources_folder.get()
        if not resources_folder or not os.path.isdir(resources_folder):
            return ""

        shot = self._lighting.get_shot()
        sequence = shot.sequence
        film = sequence.film

        vrscene_pattern = r"{}_{}_{}-lighting_[a-zA-Z]+\.vrscene".format(
            film.name(), sequence.name(), shot.name()
        )
        vrscene_matcher = re.compile(vrscene_pattern)

        current_vrscene_basename = os.path.basename(self.vrscene_file.get())
        if vrscene_matcher.match(current_vrscene_basename):
            vrscene_matcher = re.compile(re.escape(current_vrscene_basename))

        for item in os.listdir(resources_folder):
            if vrscene_matcher.match(item):
                return os.path.join(resources_folder, item)
        for item in os.listdir(resources_folder):
            if shot.name() in item and item.endswith(".vrscene"):
                return os.path.join(resources_folder, item)
        return ""

    def _find_vrscene(self):
        """
        Find the vrscene file within the configured folder according to the
        current vrak stage
        Few slow, for now we rather use _fast_find_vrscene
        """
        resources_folder = self.resources_folder.get()
        if not resources_folder or not os.path.isdir(resources_folder):
            return ""

        shot = self._lighting.get_shot()
        sequence = shot.sequence
        film = sequence.film

        exporters = self._get_vray_exporter_entities()
        exporters = [
            "{}_{}_{}-lighting_{}.vrscene".format(film.name(), sequence.name(), shot.name(), e.rsplit('/', 1)[-1])
            for e in exporters
        ]

        for item in os.listdir(resources_folder):
            for exporter in exporters:
                if item == exporter:
                    return os.path.join(resources_folder, item)
        for item in os.listdir(resources_folder):
            if shot.name() in item and item.endswith(".vrscene"):
                return os.path.join(resources_folder, item)
        return ""

    def get_rclone_executable(self):
        """
        Get the Rclone executable, copy from server if it does not exist in local
        disk
        :return: rclone executable path
        """
        if not os.path.exists(self.LOCAL_RCLONE):
            file.copy_file(self.SERVER_RCLONE, os.path.dirname(self.LOCAL_RCLONE))
        return self.LOCAL_RCLONE

    def run(self, button):
        import subprocess
        import qarnot

        if button == self.CANCEL:
            return

        shot = self._lighting.get_shot()
        sequence = shot.sequence
        film = sequence.film
        image_settings = shot.get_settings().image.as_dict()

        project_name = film.name()

        rclone = self.get_rclone_executable()

        # default configuration to connect rclone to the qarnot server
        # see https://qarnot.com/fr/developers/develop/data > RClone section
        subprocess.check_call([
            rclone, "config", "create", "supa_qarnot",
            "s3", "provider=Ceph", "access_key_id=it@supamonks.com",
            "secret_access_key=0eecfca561f36a42a007e9342fa2ebe2c89f745dc36cb71bf216258dba9665f7",
            "endpoint=storage.qarnot.com", "acl=public-read-write", "server_side_encryption=AES256"
        ])

        # https://rclone.org/commands/rclone_copy/
        resources_folder = self.resources_folder.get()
        if resources_folder:
            if not os.path.isdir(resources_folder):
                self.set_warning_message("{} is not a valid directory !")
                return self.get_result(close=False)
            remote_path = "supa_qarnot:{}_INPUTS/".format(project_name)
            if time.time() - self._last_copy.get() < 60*60*24:  # one day ago
                # speedup the copy if data was synchronized recently
                subprocess.check_call([
                    rclone, "copy", "--progress",
                    "--max-age", "24h", "--no-traverse",
                    resources_folder, remote_path
                ])
            else:
                subprocess.check_call([
                    rclone, "copy", "--progress",
                    resources_folder, remote_path
                ])
            self._last_copy.set(time.time())

        conn = qarnot.connection.Connection(
            client_token="0eecfca561f36a42a007e9342fa2ebe2c89f745dc36cb71bf216258dba9665f7"
        )
        range = "{}-{}".format(*self._lighting.get_shot().get_montage().get_scene_range())
        input_bucket = conn.retrieve_bucket('{}_INPUTS'.format(project_name))
        output_bucket = conn.create_bucket('{}_OUTPUTS'.format(project_name))

        vrscene = self.vrscene_file.get()
        vrscene = os.path.relpath(vrscene, resources_folder)
        vrscene_basename = os.path.splitext(os.path.basename(vrscene))[0]
        output_path = "{}_{}/{}".format(sequence.name(), shot.name(), vrscene_basename)

        task = conn.create_task(self.job_name.get(), 'vray-standalone-43', range)
        task.resources.append(input_bucket)
        task.results = output_bucket
        task.constants["VRAY_FILE"] = vrscene  # Path to the V-Ray file (.vrscene) used for the render
        task.constants["OUT_FILE"] = output_path  # Output name
        task.constants["WIDTH"] = image_settings.get("width")
        task.constants["HEIGHT"] = image_settings.get("height")
        task.constants["FORMAT"] = "exr"
        task.submit()
        logging.getLogger("kabaret.smks_studio.render").info(
            "Task submitted !\n"
            "You can watch it here: https://render.qarnot.com/app/tasks/{}\n"
            "Rendered images will be here: https://render.qarnot.com/app/buckets/{}/{}"
                .format(task.uuid, output_bucket.uuid, os.path.basename(output_path))
        )



class Lighting(ShotTask):

    ICON = 'lighting'
    HELP_LINK = 'https://sites.google.com/supamonks.com/workflows/prod-le-suivi?authuser=0'

    initialize = flow.Child(SubmitInitializeAction).ui(hidden=True, label="Initialize All")

    open_lighting = flow.Child(OpenSceneAction)

    scene = flow.Child(LightingMayaShotTaskScene)
    casting_stage = flow.Child(CastingVrakStage).ui(hidden=True)
    stage = flow.Child(LightingVrakStage)
    
    tools = flow.Child(MayaContextTools).ui(hidden=True)
    work_case_tools = flow.Child(MayaWorkCaseContextTools).ui(hidden=True)

    with flow.group("Pipe Stuff"):
        init_jobs = flow.Child(InitializeJobs)
        last_job = flow.Child(GoToLastInitJobAction).ui(hidden=True)
        on_validate_options = flow.Child(OnValidateParams)

    with flow.group("Rendering"):
        submit = flow.Child(SubmitMusterShortcut).ui(label="Submit With Last Params", hidden=True)
        submit_to_qarnot = flow.Child(SubmitToQuarnotAction)
        render = flow.Child(LightingDispatcherSubmit)

        _sep = flow.Separator()

        open_render = flow.Child(OpenRenderShortcut).ui(hidden=True)
        layers = flow.Child(LightingRenderFolders).ui(expanded=False)

    with flow.group("Tech"):
        log = flow.Child(EventLog).ui(hidden=True)
        _unit_test = flow.Child(LightingUnitTest)

    def get_context_node(self):
        if self.is_workcase():
            return self.work_case_tools
        else:
            return self.tools

    def get_inputs_and_replacements(self):
        casting = self.shot.casting
        inputs = []
        replacements = []

        cook_path = self.shot.bake.scene.get_direct_read_path()
        inputs.append({'path': cook_path, 'position': (0, 0, 0), 'namespace': 'AnimBake'})

        try:
            crowd_path = self.shot.fx.crowd_fx.crowd_polish.scene.get_direct_read_path()
        except RuntimeError as e:
            logging.getLogger("kabaret.smks_studio.lighting").debug("Cannot get crowd path: %s" % e)
            crowd_path = ''

        if crowd_path and os.path.isfile(crowd_path):
            inputs.append({'path': crowd_path, 'position': (0, 0, 0), 'namespace': 'Crowd'})

        return inputs, replacements

    def summary(self):
        summary = self.scene.summary()
        jobs_summary = self.init_jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary
    
    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            if self.stage.can_publish()[0]:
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

        if self.is_workcase() and rvs_file == self.stage:
            try:
                asset = self.get_case_asset()
            except Exception:
                pass
            else:
                return flow.Action.get_result(next_action=asset.shad_render.publish.oid())

    def _sync_with_disk(self, logger, recursive=False):
        self.render._sync_from_last_job(logger)

    def products_names(self):
        return self.layers.products_names()

    def products(self, update=False):
        return self.layers.products(update=update)

    def get_casting(self):
        return self.shot.casting

    def hook_init_lighting(self):
        print("No Hook")

    @classmethod
    def departments(cls):
        from smks_kabaret.flow.user import UserDepartments
        return [UserDepartments.LIGHTING, UserDepartments.SHADING]

    def get_work_file(self):
        return self.scene

    def reinit_casting_stage(self):
        self.initialize.init_vrak.set(InitMode.SKIP)
        self.initialize.init_casting_stage.set(InitMode.FORCE_INIT)
        self.initialize.init_scene.set(InitMode.SKIP)
        job = self.init_jobs.create_job()
        self.initialize._configure_job(job, '')
        job.submit().wait()

    def unit_test(self):
        import logging

        logger = logging.getLogger('kabaret.organ.mod.test')

        logger.debug("Initialization")
        self.initialize.init_vrak.set(InitMode.FORCE_INIT)
        self.initialize.init_casting_stage.set(InitMode.FORCE_INIT)
        self.initialize.init_scene.set(InitMode.FORCE_INIT)

        job = self.init_jobs.create_job()
        self.initialize._configure_job(job, '')
        job.submit().wait()

        logger.debug("Building")
        self._unit_test.submit().wait()
