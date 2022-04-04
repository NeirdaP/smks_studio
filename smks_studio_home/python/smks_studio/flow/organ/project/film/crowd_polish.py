import logging
import os

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksMap, SmksObject
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.flow.organ.project.film.crowd_shot_sim import CrowdShotSimScene, ShotGolaemLayout
from smks_studio.flow.organ.task import Task
from smks_studio.flow.organ.project.shared.crowd import CrowdContext
from smks_studio.utils.flow_utils import ActionMirror


class InitCrowdPolishSceneJob(MayaLocalJob):

    _task = flow.Parent(3)

    reset_layouts = flow.Param()
    validate = flow.Param()

    def get_environment_namespace(self):
        return "Maya", self._task.scene.get_environment_namespace()

    def run_job(self, worker):
        import shutil
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        utils.ensure_golaem_loaded()
        try:
            from glm import simCacheUtils
            from glm.simCacheLib import simCacheLib
        except ImportError:
            raise RuntimeError("Cannot import Golaem utils ! Please check if Golaem is correctly installed")

        scene = self._task.scene
        scene.add_to_versioning()

        maya_settings = self.get_maya_settings()
        crowd_polish_scene_path = scene.path().replace('\\', '/')

        settings = self._task.get_settings().fxs
        units = settings.crowd_units.get_maya_value()

        steps = 10

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, steps, 'Initializing Crowd Polish Scene.')
        utils.open_new_scene(crowd_polish_scene_path, maya_settings, messager=worker.message)

        utils.cmds.setAttr("{}.crowdUnit".format(golaem.get_crowd_manager()), units)

        errors = []
        crowd_caches_infos = self._task.get_crowd_caches_infos()
        steps = 3 + len(crowd_caches_infos)

        for i, cache_infos in enumerate(crowd_caches_infos):
            namespace = cache_infos["namespace"]
            cache = cache_infos["cache"]
            original_layout = cache_infos["layout"]
            cache_folder_path = cache.get_direct_read_path()
            worker.set_progress(1 + i, steps, "Import cache {}".format(cache_folder_path))

            layout_name = "{}_{}".format(namespace, cache.crowd_sim.name())
            try:
                layout = self._task.layouts.add(layout_name)
                layout.set_origin(namespace)

            except ValueError:
                layout = self._task.layouts.get_mapped(layout_name)
                layout.set_origin(namespace)

            layout_path = layout.path()
            cache_lib = golaem.import_simulation_cache(cache_folder_path=cache_folder_path,
                                                       layout_path=layout_path,
                                                       namespace=namespace)

            for item in cache_lib.items:

                try:
                    os.makedirs(os.path.dirname(layout_path))
                except OSError:
                    pass

                if not os.path.isfile(layout_path) or self.reset_layouts.get():
                    layout.add_to_versioning()
                    if original_layout and os.path.isfile(original_layout.get_direct_read_path()):
                        shutil.copyfile(original_layout.get_direct_read_path(), layout_path)
                        layout.lock_file()
                        layout.do_publish("Initialized", True)
                    else:
                        layout.build()
                        layout.do_publish("Initialized", True)

        worker.set_progress(steps-1, steps, 'Import archive')
        utils.add_reference(self._task.shot.bake.archive.get_valid_filename().replace("\\", "/"))
        worker.set_progress(steps, steps, 'Save & Publish.')
        utils.save_scene(crowd_polish_scene_path, worker.message)
        scene.do_publish("Initialized", bool(self.validate.get()))

        self._task.scene.touch()
        self._task.touch()
        self._task.layouts.touch()

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()


class InitCrowdPolishSceneJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdPolishSceneJob


class InitCrowdPolishSceneAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()

    validate = flow.BoolParam(True)
    reset_layouts = flow.BoolParam(False)

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Crowd Polish scene already exists.\nInitialize anyway?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd Polish')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        job.validate.set(self.validate.get())
        job.reset_layouts.set(self.reset_layouts.get())


class InitCrowdPolishSceneShortcut(ActionMirror):
    ICON = "init-file"
    validate = flow.BoolParam(True)
    reset_layouts = flow.BoolParam(False)
    _task = flow.Parent()

    def __init__(self, parent, name):
        super(InitCrowdPolishSceneShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.initialize)


class CrowdPolishScene(CrowdShotSimScene):
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-polish?authuser=1"
    shot = flow.Parent(3)
    initialize = flow.Child(InitCrowdPolishSceneAction)  # type: InitCrowdPolishSceneAction
    init_jobs = flow.Child(InitCrowdPolishSceneJobs).ui(hidden=True)


class ClearLayoutsAction(SmksAction):
    ICON = "delete"
    layouts = flow.Parent().ui(hidden=True)
    DEFAULT_MESSAGE = "Are you sure you want to clear all layouts?"

    def run(self, button):
        if button == "Cancel":
            return
        self.layouts.clear()
        self.layouts.touch()


class PublishAllLayouts(PublishAll):
    """
    Publishes all the Golaem Layouts of the Crowd Polish
    """
    _layouts = flow.Parent()

    def update_targets(self):
        if self._files_to_publish:
            return
        super(PublishAllLayouts, self).update_targets()
        for layout in self._layouts.mapped_items():
            self._files_to_publish.append(layout)

    def run(self, button):
        super(PublishAllLayouts, self).run(button)

        self._layouts.touch()


class GolaemLayouts(SmksMap, FolderMixin):
    """
    Map Containing all the Golaem Layouts used in the shot
    """
    HELP_LINK = "https://golaem.com/content/doc/golaem-crowd-documentation/file-formats_0"
    ICON = "crowd_layout"
    shot = flow.Parent(3).ui(hidden=True)
    publish_layouts = flow.Child(PublishAllLayouts)  # type: PublishAllLayouts
    clear_layouts = flow.Child(ClearLayoutsAction)  # type: ClearLayoutsAction

    def columns(self):
        return ["Origin", "Name", "Type", "Summary"]

    def _fill_row_cells(self, row, item):
        origin = item.get_origin() or self.shot.name()

        row["Origin"] = origin
        row["Name"] = item.name().split("_")[-1]
        row["Type"] = item.file_type()
        row["Summary"] = item.summary()

    @classmethod
    def mapped_type(cls):
        return ShotGolaemLayout


class OpenCrowdPolishSceneShortcut(ActionMirror):
    _layout = flow.Parent()

    def __init__(self, parent, name):
        super(OpenCrowdPolishSceneShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._layout.scene.maya_edit)


class OpenCacheLibrary(SmksAction):
    """
    Opens the Golaem Cache Library
    Not used anymore
    TODO: Check this action
    """
    ICON = 'glm_cache_library'

    _crowd_polish = flow.Parent(3)

    def run(self, button):
        import tempfile
        import glob
        from smks_studio.flow.common.dcc_scripts.maya import utils

        utils.ensure_golaem_loaded()
        logger = logging.getLogger("kabaret.smks_studio.maya")

        try:
            from glm.simCacheLib import simCacheLibWindowMayaWrapper
            from glm.simCacheLib import simCacheLibWindow
            from glm.simCacheLib import simCacheLib
        except ImportError:
            logger.error("Cannot import Golaem utils ! Please check if Golaem is correctly loaded")

        print(simCacheLib.__file__)

        window = simCacheLibWindow.SimCacheLibWindow(simCacheLibWindowMayaWrapper.SimCacheLibWindowMayaWrapper())
        window.show()

        lib_file = os.path.join(tempfile.gettempdir(), utils.current_scene_name() + '.gscb')

        cache_lib = simCacheLib.SimCacheLib()
        errors = []
        for cache in self._crowd_polish.get_crowd_caches():

            cache_folder_path = cache.get_direct_read_path()
            cache_files = glob.glob(os.path.join(cache_folder_path, "*.gscb"))
            for cache_file in cache_files:
                try:
                    cache_lib.importLibFile(cache_file)
                except Exception as error:
                    errors.append((cache_file, error))
        cache_lib.writeLibFile(lib_file)
        window.openInNewTab(lib_file)
        if errors:
            logger.error("\n<br/>".join("Cannot load cache %s: %s" % (os.path.basename(file), e) for file, e in errors))


class CrowdPolishContext(CrowdContext):
    pass
    #open_cache_library = flow.Child(OpenCacheLibrary)  # type: OpenCacheLibrary TODO: Check this action


class CrowdPolish(Task):
    """
    Scene where all the Crowd Simulations are imported, before sending it to the lighting
    the alembic of the animation is also imported to have a preview of the whole shot with the crowd simulation.
    Creates a Crowd For Lighting scene when validated
    """
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-polish?authuser=1"

    ICON = 'crowd_polish'

    shot = flow.Parent(2).ui(hidden=True)

    initialize = flow.Child(InitCrowdPolishSceneShortcut)  # type: InitCrowdPolishSceneShortcut
    open = flow.Child(OpenCrowdPolishSceneShortcut)  # type: OpenCrowdPolishSceneShortcut
    scene = flow.Child(CrowdPolishScene)  # type: CrowdPolishScene
    layouts = flow.Child(GolaemLayouts).ui(expanded=True)

    _tools = flow.Child(CrowdPolishContext)  # type: CrowdPolishContext

    def get_crowd_caches_infos(self):
        """
        Gets the crowd caches infos from the shot, and assets in the shot's casting
        :return:list(
                    dict(
                    "namespace": str, names of the asset where the cache is coming from
                    "cache": GolaemCacheFolder,
                    "layout": GolaemLayout))
        """
        caches = self._mng.parent.get_crowd_caches_infos()
        for item in self.shot.casting.mapped_items():
            caches += item.asset.get().crowd.get_crowd_caches_infos()
        return caches

    def get_settings(self):
        return self.shot.get_settings()

    def get_context_node(self):
        return self._tools

    def get_casting(self):
        return self.shot.casting

    def summary(self):
        return self.scene.summary()

    def on_validate(self, rvs_file):
        super(CrowdPolish, self).on_validate(rvs_file)

        if rvs_file == self.scene:
            
            # Validate crowd layouts
            for layout in self.layouts.mapped_items():
                if layout.can_publish()[0]:
                    layout.do_publish("Published from Crowd Polish validation", True)
                else:
                    layout.do_validate_last_version()
                layout.touch()

            self.touch()

            # Create crowd for lighting scene
            job = self.shot.crowd.crowd_for_lighting.scene.init_jobs.create_job()
            job.submit()