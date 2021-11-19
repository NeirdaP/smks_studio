"""
Shared crowd module
"""
import logging
import os
from kabaret import flow, flow as flow
from smks_kabaret.flow import SmksAction, SmksObject

from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.common.file.golaem_cache import ExportCrowdCacheAction, ImportCrowdCacheAction
from smks_studio.flow.common.jobs.local_job import MayaLocalJob
from smks_studio.flow.organ.project.settings import MayaUnits


class RepathLayoutFiles(SmksAction):
    """
    Action to repath layout files when they were created by the artist
    Not used anymore since it's automatic now
    Should we remove it?
    """
    ICON = 'glm_repath_layout'

    _layout_group = flow.Parent(2)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        import maya.cmds as cmds

        logger = logging.getLogger("kabaret.smks_studio.maya")

        proxies = cmds.ls(type="SimulationCacheProxy") or []
        proxies = [proxy for proxy in proxies if proxy]
        if not proxies:
            logger.error("Cannot find any proxies")
            return

        proxy = proxies[0]
        cache_path = cmds.getAttr("%s.inputCacheDir" % proxy) or ''

        # should be done in the simulation cache exportation
        cmds.setAttr("%s.inputCacheDir" % proxy, cache_path.replace('\\', '/').replace('/WORK/', '/SYSTEM/RVS/REPO/'),
                     type="string")

        layout_path = self._layout_group.crowd_layout.path()
        utils.retarget_attribute_path(proxy, "layoutFiles[0].path", layout_path,
                                      default_content="{\"layoutFileVersion\": 1}", messager=logger.info)
        self._layout_group.crowd_layout.add_to_versioning()


class LoadGolaemAction(flow.Action):

    """
    Button to load Golaem plugin in maya, if not already loaded
    """

    ICON = "golaem"

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class ReleaseGolaemLicenseAction(flow.Action):

    """
    Button to release Golaem license
    """
    ICON = "golaem_black"

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.release_golaem_license()


class CheckSceneLicense(flow.Action):
    """
    Button to check current scene license infos
    """

    ICON = "glm_check_license"

    def needs_dialog(self):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        license_data = golaem.check_scene_license()
        self.message.set(license_data)
        return True

    def get_buttons(self):
        return ["OK Bro"]

    def run(self, button):
        pass


class CrowdContext(MayaContext):
    """
    Crowd Maya Context
    """
    task = flow.Parent().ui(hidden=True)
    check_scene_license = flow.Child(CheckSceneLicense)
    load_golaem = flow.Child(LoadGolaemAction)
    release_golaem_license = flow.Child(ReleaseGolaemLicenseAction)

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()

        os.environ["GLMCROWD_LAYOUTSAVE_ENABLE"] = "1"


class CrowdSimulationContext(CrowdContext):
    """
    Crowd Simulation Context
    """

    export_cache = flow.Child(ExportCrowdCacheAction)
    import_cache = flow.Child(ImportCrowdCacheAction)
    #repath_layout_file = flow.Child(RepathLayoutFiles) temporary button, to remove


class InitGolaemCharAction(flow.Action):
    """
    Button in maya to initializee Golaem Character file (or reset it if already exists)
    """
    ICON = "golaem_character"
    _context = flow.Parent()
    CANCEL, OK = "Cancel", "Initialize"

    def needs_dialog(self):

        gcha_file_path = self.get_gcha().path().replace("\\", "/")

        return os.path.exists(gcha_file_path)

    def get_buttons(self):
        if os.path.exists(self.get_gcha().path().replace("\\", "/")):
            self.message.set("Golaem Character File (GCHA) already exists.\nInitialize anyway?")
            return [self.CANCEL, self.OK]

        else:
            return

    def run(self, button):
        import maya.cmds as cmds
        if button == self.CANCEL:
            return
        if button == self.OK:
            gcha_file = self.get_gcha()
            gcha_file_path = gcha_file.path().replace("\\", "/")

            gcha_file.build()

            cmds.glmCharacterMaker(f=gcha_file_path)

    def get_gcha(self):
        return self._context.asset.crowd.get_gcha()


class OpenGolaemCharAction(flow.Action):
    """
    Button in Maya Context to open a Golaem Character in the Golaem Character Maker
    """
    ICON = "glm_character_maker"
    _context = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        import maya.cmds as cmds

        gcha_file = self.get_gcha_file()
        gcha_file_path = gcha_file.path().replace("\\", "/")

        if not os.path.exists(gcha_file_path) or os.stat(gcha_file_path).st_size == 0:
            gcha_file.build()
            gcha_file.add_to_versioning()

        cmds.glmCharacterMaker(f=gcha_file_path)

    def get_gcha_file(self):
        return self._context.asset.crowd.get_gcha()


class FetchShaderAttributesJob(MayaLocalJob):
    _asset = flow.Parent(5)
    result = flow.Param()
    last_fetch = flow.Param(0)

    def get_environment_namespace(self):
        return "Maya", "Lighting"

    def run_job(self, worker):
        import time
        import logging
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
        return self._context.asset.crowd.get_gcha()


class SaveGlmCharAction(flow.Action):
    """
    Saves, publishes and validates the current Golaem Character in the Golaem Character Maker.
    """
    ICON = "glm_save_character"
    _context = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        gcha = self.get_gcha()
        current_file = utils.cmds.glmCharacterMaker(crf=True, outputFile=self.get_gcha_path())
        utils.cmds.glmCharacterMaker(fta=current_file, outputFile=self.get_gcha_path(), script=True)

        gcha.lock_file()
        gcha.do_publish("Updated", True)

    def get_gcha_path(self):
        return self._context.asset.crowd.get_gcha_path()

    def get_gcha(self):
        return self._context.asset.crowd.get_gcha()


class ExportGlmModAction(flow.Action):
    """
    Exports the Golaem Model (gcg)
    """
    ICON = "glm_export_gcg"
    _context = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        gcg = self.get_gcg()
        golaem.export_gcg(self.get_gcha_path(), self.get_gcg_path())
        gcg.lock_file()
        gcg.do_publish("Updated", True)

    def get_gcha_path(self):
        return self._context.asset.crowd.get_gcha_path()

    def get_gcg_path(self):
        return self._context.asset.crowd.get_gcg_path()

    def get_gcg(self):
        return self._context.asset.crowd.get_gcg()


class ExportGolaemMappingAction(flow.Action):
    """
    Exports the Golaem Motion Mapping (gmm)
    """
    ICON = "golaem_mapping"
    _context = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):

        gmm_file = self.get_gmm()
        gmm_file.build()
        gmm_file.do_publish("Updated", True)

    def get_gmm(self):
        """
        Gets Golaem Motion Mapping of the asset
        :return: Golaem Motion Mapping (smks_studio.flow.common.file.golaem.GolaemMotionMapping)
        """
        return self._context.asset.crowd.get_gmm()


class CrowdSetupContext(CrowdContext):
    """
    Tools for Crowd Setup
    """
    asset = flow.Parent(3)
    init_gcha = flow.Child(InitGolaemCharAction)
    open_gcha = flow.Child(OpenGolaemCharAction)
    save_gcha = flow.Child(SaveGlmCharAction)
    export_gcg = flow.Child(ExportGlmModAction)
    export_mapping = flow.Child(ExportGolaemMappingAction)
    get_shader_attributes = flow.Child(GetShaderAttributes)


class CrowdSettings(SmksObject):
    """
    Used to set default parameters when itinializing a crowd simulation
    """
    ICON = "settings"
    crowd_simu_duration = flow.Param(500)
    crowd_units = flow.Param(MayaUnits.DEFAULT, MayaUnits)