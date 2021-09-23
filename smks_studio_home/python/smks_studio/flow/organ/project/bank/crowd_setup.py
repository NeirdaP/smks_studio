"""
Crowd Setup (Golaem) Module
"""

import os

import kabaret.flow as flow
from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.jobs.local_job import RunJobAction, SingleRunningJobs, MayaLocalJob
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.action.maya_client_actions import MayaContext


class OpenSceneAction(ActionMirror):
    ICON = "maya"

    _crowd = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd.scene.maya_edit)


class InitializeCrowdActionShortcut(ActionMirror):
    ICON = "maya"
    _crowd = flow.Parent()
    
    def __init__(self, parent, name):
        super(InitializeCrowdActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd.scene.initialize)


class InitializeCrowdAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Crowd Setup scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd Setup')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass


class InitCrowdSetupJob(MayaLocalJob):
    _crowd = flow.Parent(3)
    _scene = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._scene.get_environment_namespace()

    def run_job(self, worker):

        from smks_studio.flow.common.dcc_scripts.maya import utils
        self._crowd.scene.add_to_versioning()
        crowd_scene = self._crowd.scene.filename.get()
        for_anim_scene = self.get_for_anim_scene()

        maya_settings = self.get_maya_settings()

        NB_STEPS = 2

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Crowd Setup Scene.')
        utils.open_new_scene(crowd_scene, maya_settings)
        utils.add_reference(for_anim_scene, namespace=":")

        worker.set_progress(2, NB_STEPS, 'Save & Publish.')
        utils.save_scene(crowd_scene, worker.message)
        self._crowd.scene.do_publish("Init With For Anim", False)

        self._crowd.scene.touch()
        self._crowd.touch()

    def get_maya_settings(self):
        return self._crowd.get_settings().get_maya_settings_dict()

    def get_for_anim_scene(self):
        return self._crowd.asset.shad_anim.for_anim_scene.get_valid_filename().replace('\\', '/')


class InitCrowdSetupJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdSetupJob


class CrowdSetupMayaScene(MayaTaskScene):
    initialize = flow.Child(InitializeCrowdAction)
    init_jobs = flow.Child(InitCrowdSetupJobs).ui(hidden=True)


class InitGolaemCharAction(flow.Action):
    ICON = "init_character_file"
    _context = flow.Parent()
    CANCEL, OK = "Cancel", "Initialize"

    def needs_dialog(self):

        gcha_file_path = self.get_gcha_file().path().replace("\\", "/")

        return os.path.exists(gcha_file_path)

    def get_buttons(self):
        if os.path.exists(self.get_gcha_file().path().replace("\\", "/")):
            self.message.set("Golaem Character File (GCHA) already exists.\nConfirm initialization")
            return [self.CANCEL, self.OK]

        else:
            return

    def run(self, button):
        import maya.cmds as cmds
        if button == self.CANCEL:
            return
        if button == self.OK:
            gcha_file = self.get_gcha_file()
            gcha_file_path = gcha_file.path().replace("\\", "/")

            gcha_file.export_file()

            cmds.glmCharacterMaker(f=gcha_file_path)

    def get_gcha_file(self):
        return self._context.asset.for_crowd.golaem_character


class OpenGolaemCharAction(flow.Action):
    ICON = "character_maker"
    _context = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        import maya.cmds as cmds

        gcha_file = self.get_gcha_file()
        gcha_file_path = gcha_file.path().replace("\\", "/")

        if not os.path.exists(gcha_file_path) or os.stat(gcha_file_path).st_size == 0:
            gcha_file.export_file()
            gcha_file.add_to_versioning()

        cmds.glmCharacterMaker(f=gcha_file_path)

    def get_gcha_file(self):
        return self._context.asset.for_crowd.golaem_character


class FetchShaderAttributesJob(MayaLocalJob):
    _asset = flow.Parent(5)
    result = flow.Param()
    last_fetch = flow.Param(0)

    def get_environment_namespace(self):
        return "Maya", "Lighting"

    def run_job(self, worker):
        import time
        import logging
        from smks_studio.utils.file import file_modification_date
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_module
        from smks_core.utils.maya.surfacing.shading import get_shaders_from_shading_node

        worker.set_log_filename(self.get_log_filename(True))
        logger = logging.getLogger('kabaret.smks_studio.maya')

        def print_message(text):
            logger.debug(text)

        work_case = self._asset.shad_render.goto_work_case.get_existing_case()
        if not work_case:
            raise RuntimeError("Cannot find lookdev of %s" % self._asset.name())
        lighting_path = work_case.lighting.scene.path()
        if not lighting_path or not os.path.exists(lighting_path):
            raise RuntimeError("Cannot find lookdev scene of %s" % self._asset.name())

        # if file_modification_date(lighting_path) < self.last_fetch.get():
        #     worker.message("Skip because lighting has not been modified")
        #     return

        maya_module.open_scene(lighting_path, dict(), print_message)
        print(maya_module.ls("VRay*"))
        scalars = maya_module.ls(type="VRayUserScalar")
        result = dict()
        print(scalars)
        for scalar in scalars:
            attribute = maya_module.cmds.getAttr("%s.userAttribute" % scalar)
            result[attribute] = get_shaders_from_shading_node(scalar)
        self.result.set(result)
        self.last_fetch.set(time.time())

    def pop_result(self):
        result = self.result.get()
        return result


class GetShaderAttributes(flow.Action):
    ICON = "shader_vray"
    _context = flow.Parent()
    _asset = flow.Parent(4)
    _job = flow.Child(FetchShaderAttributesJob)
    MODIFIED = True

    def needs_dialog(self):
        return False

    def run(self, button):
        import logging
        import xml.etree.ElementTree as ET
        import maya.cmds as cmds

        from smks_core.utils.maya.surfacing.shading import get_shading_group_from_shader
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_module

        logger = logging.getLogger('kabaret.smks_studio.maya')

        self._job.submit()
        self._job.wait()
        fetch_result = self._job.pop_result()
        maya_module.ensure_golaem_loaded()

        gcha_file = self.get_gcha_file().path()
        if gcha_file in (cmds.glmCharacterMaker(openedFiles=True) or []):
            cmds.glmCharacterMaker(script=True, file=gcha_file, outputFile=gcha_file)

        tree = ET.parse(gcha_file)
        root = list(tree.getroot())[0]

        shading_groups = root.find("shadingGroups")
        shader_attributes = root.find("shaderAttributes")
        for element in list(shader_attributes):
            shader_attributes.remove(element)
        pointer_id = 2000
        attribute_index = len(shader_attributes)

        results = []

        for attribute, shaders in fetch_result.items():
            print(attribute, shaders)
            element = ET.SubElement(shader_attributes, "element",
                          dict(pointer_id=str(pointer_id), index=str(attribute_index)))
            ET.SubElement(element, "attributeName", dict(value=attribute))
            ET.SubElement(element, "attributeType", dict(value="0"))
            ET.SubElement(element, "minValue", dict(value="0"))
            ET.SubElement(element, "maxValue", dict(value="1"))
            ET.SubElement(element, "attributeValueType", dict(value="0"))
            ET.SubElement(element, "ppAttr", dict(value=attribute))

            for shader in shaders:
                maya_shading_group = get_shading_group_from_shader(shader)
                if maya_shading_group:
                    for shading_group in shading_groups:
                        print(shading_group.find('name').attrib['value'], maya_shading_group)
                        if shading_group.find('name').attrib['value'] == maya_shading_group:
                            shading_group_attributes = shading_group.find('shaderAttributes')
                            print(shading_group_attributes)
                            if shading_group_attributes is not None:
                                index = len(shading_group_attributes)
                                e = ET.SubElement(shading_group_attributes, "element",
                                              dict(index=str(index), value=str(attribute_index)))
                                print(e)
                                results.append("found %s %s %s" % (maya_shading_group, index, attribute))
                                break

            pointer_id += 1
            attribute_index += 1
        if not results:
            logger.error("Cannot find any shader attributes !")
            return
        tree.write(gcha_file)
        logger.info('\n'.join(results))
        logger.info("%s Saved !" % gcha_file)
        if gcha_file in (cmds.glmCharacterMaker(openedFiles=True) or []):
            cmds.glmCharacterMaker(f=gcha_file)

    def get_gcha_file(self):
        return self._context.asset.for_crowd.golaem_character


class SaveGlmCharAction(flow.Action):
    ICON = "save"
    _context = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        gcha = self.get_gcha_file()
        current_file = utils.cmds.glmCharacterMaker(crf=True, outputFile=self.get_gcha_filepath())
        utils.cmds.glmCharacterMaker(fta=current_file, outputFile=self.get_gcha_filepath(), script=True)

        gcha.lock_file()
        gcha.do_publish("Updated", True)

    def get_gcha_filepath(self):
        return self._context.asset.for_crowd.golaem_character.path().replace("\\", "/")

    def get_gcha_file(self):
        return self._context.asset.for_crowd.golaem_character


class ExportGlmModAction(flow.Action):
    ICON = "export_gcg"
    _context = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        gcg = self.get_gcg_file()
        golaem.export_gcg(self.get_gcha_path(), self.get_gcg_path())
        gcg.lock_file()
        gcg.do_publish("Updated", True)

    def get_gcha_path(self):
        return self._context.asset.for_crowd.golaem_character.path().replace("\\", "/")

    def get_gcg_path(self):
        return self._context.asset.for_crowd.golaem_model.path().replace("\\", "/")

    def get_gcg_file(self):
        return self._context.asset.for_crowd.golaem_model
class LoadGolaemAction(flow.Action):

    ICON = "golaem"

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class ReleaseGolaemLicenseAction(flow.Action):

    ICON = "golaem_black"

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.release_golaem_license()


class CrowdSetupMayaContext(MayaContext):

    asset = flow.Parent(3)
    load_golaem = flow.Child(LoadGolaemAction)
    release_golaem_license = flow.Child(ReleaseGolaemLicenseAction)
    init_gcha = flow.Child(InitGolaemCharAction)
    open_gcha = flow.Child(OpenGolaemCharAction)
    save_gcha = flow.Child(SaveGlmCharAction)
    export_gcg = flow.Child(ExportGlmModAction)
    get_shader_attributes = flow.Child(GetShaderAttributes)


class CrowdSetup(AssetTask):

    ICON = "golaem"

    asset = flow.Parent(2).ui(hidden=True)
    scene = flow.Child(CrowdSetupMayaScene)
    open_scene_shortcut = flow.Child(OpenSceneAction).ui(label="Open Scene")
    init_shortcut = flow.Child(InitializeCrowdActionShortcut)
    tools = flow.Child(CrowdSetupMayaContext).ui(hidden=True)

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SETUP, UserDepartments.SIMU]

    def summary(self):
        return self.scene.summary()

    def on_validate(self, rvs_file):

        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
        else:
            init_job = self.asset.for_crowd.for_crowd_scene.init_jobs.create_job(force=True)
            init_job.submit()

        return super(CrowdSetup, self).on_validate(rvs_file)

    def get_context_node(self):
        return self.tools


