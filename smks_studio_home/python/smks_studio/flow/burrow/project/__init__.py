"""
BurrowProject

.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>

"""

import getpass
import logging
import os
import traceback

from kabaret import flow

from smks_kabaret.flow import SmksMap, SmksObject
from smks_studio.flow.burrow.project.set import Sets
from smks_studio.flow.burrow.project.settings import Settings
from smks_studio.flow.burrow.project.shot.film import Films
from smks_studio.flow.burrow.project.shot.film import Films
from smks_studio.flow.common.action.video import ConversionPresets
from smks_studio.flow.common.file.blender import BlenderScene
from smks_studio.flow.common.jobs.batch import Batches
from smks_studio.flow.common.project import SmksProject
from .admin import Admin, ProdTrackerClientChoice
from .asset import Assets
from .asset import Assets
from .common_resources import CommonResources
from .hook import HookScriptsMap
from .launchers import Launchers
from smks_studio.flow.burrow.project.shot.edit import Edit
from smks_studio.flow.burrow.project.asset import MultiSanityChecksJobs
from smks_studio.flow.common.file.file import TextFile


def register_work_files():
    """
    Register default Work Types
    """
    from smks_studio.flow.common.task.product_task import ProductTask
    from .asset.shading import MayaShadingWork
    from .asset.rig import MayaRigWork
    from .asset.mod import MayaModWork
    from .shot.anim import MayaAnimWork
    from .shot.lighting import MayaLightingWork
    from .shot.comp import NukeWork

    ProductTask.register_work_file_class(MayaRigWork)
    ProductTask.register_work_file_class(MayaModWork)
    ProductTask.register_work_file_class(MayaShadingWork)
    ProductTask.register_work_file_class(MayaAnimWork)
    ProductTask.register_work_file_class(MayaLightingWork)
    ProductTask.register_work_file_class(NukeWork)


def register_products():
    """
    Register default Product Types
    """
    from smks_studio.flow.common.task.product_task import ProductTask
    from .asset.rig import MayaAnimActor
    from .asset.shading import MayaRenderActor

    ProductTask.register_product_file_class(MayaAnimActor)
    ProductTask.register_product_file_class(MayaRenderActor)


class ProductsReferences(SmksMap):

    @classmethod
    def mapped_type(cls):
        return SmksObject


class ShadingRenderSet(BlenderScene):
    """
    Render Set which should be integrated to Shading Blender scenes
    """

    def path_dirname(self):
        return os.path.join(super(ShadingRenderSet, self).path_dirname(), "shading")


class BurrowProject(SmksProject):
    """
    Burrow home page, like Organ, it is mainly a list of assets and films with some settings.

    To initialize it, please refer to this page
    https://www.notion.so/supamonks/Burrow-2231f19a01604014bf07dca45588d433
    """
    open = flow.Child(Launchers).ui(hidden=True)

    products = flow.Child(ProductsReferences).ui(hidden=True)
    assets = flow.Child(Assets).ui(expanded=True, show_filter=True, columns_width=(25, 8, 8, 15, 15, 8),
                                   default_height=250, auto_fit=False)  # type: Assets

    sets = flow.Child(Sets).ui(expanded=True, show_filter=True, default_height=150)

    films = flow.Child(Films).ui(expanded=True, show_filter=True)
    common_resources = flow.Child(CommonResources)  # type: CommonResources
    sanity_checks_results = flow.Child(TextFile)
    sanity_checks_batch_jobs = flow.Child(MultiSanityChecksJobs)

    with flow.group('Admin'):
        batches = flow.Child(Batches).ui(hidden=True).ordered(100)  # type: Batches
        conversion_presets = flow.Child(ConversionPresets).ordered(100)  # type: ConversionPresets
        settings = flow.Child(Settings).ui(label="Film Settings").ordered(100) # type: Settings
        admin = flow.Child(Admin) .ui(label="Project Administration").ordered(100) # type: Admin

    def __init__(self, parent, name):
        super(BurrowProject, self).__init__(parent, name)

        self._prod_tracker_attempt = 0
        try:
            # The ProjectRoot (self.root()) is the first thing initialized when opening a project
            # This is the one which instantiate the BurrowProject and at this point
            # it has not the _project attribute yet. So we manually define this attribute to get
            # the update_current_user_tasks working (it need a well-initialized root).
            if not self.root().project():
                self.root()._set_project(self)
        except AttributeError:  # TODO: is this try/except necessary ?
            import traceback
            self.logger.debug(traceback.format_exc())
        else:
            self.update_current_user_tasks()

        register_work_files()
        register_products()

    def get_default_bank(self):
        return self.common_resources

    def get_default_settings(self):
        return self.settings

    def get_user_away_path(self):
        return os.path.join(
            self.path(),
            "Users",
            self.root().session().cmds.Flow.current_user()["account_name"]
        )

    def get_settings(self):
        return self.settings

    def get_launcher_actions_oid(self):
        return self.open.oid()

    def production_tracker_client(self, auto_connect=True):
        """
        return the object which manage the interaction with the production tracker

        :param auto_connect: connect with the production tracker if not connected yet
        :rtype: smks_studio.flow.common.prod_trackers.ProdTrackerClient
        """
        production_tracker = self.admin.production_tracker.system

        if production_tracker.get() == ProdTrackerClientChoice.NONE:
            return None

        if production_tracker.get() == ProdTrackerClientChoice.AQUARIUM:
            # Aquarium isn't implemented yet
            client = self.admin.production_tracker.aquarium
            if self._prod_tracker_attempt < 2:
                logging.getLogger('kabaret.smks_studio').error("Production tracker Aquarium is not implemented yet.")
                self._prod_tracker_attempt += 1
            return client
        else:
            client = self.admin.production_tracker.kitsu

        if self._prod_tracker_attempt < 1 and auto_connect and not client.is_connected():
            try:
                client.connect()
            except Exception as e:
                self._prod_tracker_attempt += 1
                logging.getLogger('kabaret.smks_studio').warning(
                    "Could not connect to production tracker: {}".format(
                        e,
                        exc_info=e
                    )
                    )
            else:
                statuses = self.admin.task_statuses
                relations = statuses._mng.relations()
                for param in relations:
                    if isinstance(param, flow.Param):
                        value = getattr(statuses, param.name)
                        client.ensure_status_exists(value.get())
        return client

    def dispatcher(self):
        """
        return the object which manage the interaction with the dispatcher
        :rtype: smks_studio.flow.common.dispatcher.Dispatcher
        """
        dispatcher = self.admin.dispatcher.system
        if dispatcher.get() == dispatcher.MUSTER:
            client = self.admin.dispatcher.muster
        else:
            client = self.admin.dispatcher.deadline
        return client

    def initialize_project(self, progress_visitor=None):
        self.admin.versioning_system.system.set("Versa")
        self.admin.versioning_system.versa_system.initialize()
        super(BurrowProject, self).init_folders()
        self.common_resources.publish_all("Initialize Project", True)

    def update_current_user_tasks(self):
        return
        # TODO: TOO LONG
        client = self.production_tracker_client()
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            pass
        else:
            user = self.get_user(current_user["name"])
            existing = user.assigned_tasks.mapped_items()
            existing = dict((item._prod_tracker_id.get(), item) for item in existing)
            for task_id, task in client.get_current_user_tasks().items():
                task_object = None
                if task_id in existing:
                    del existing[task_id]
                if task['is_from_shot']:
                    try:
                        task_object = self.shots.get_mapped(task['parent_name'].lower())
                    except flow.MappedNameError:
                        pass
                else:
                    try:
                        task_object = self.assets.get_mapped(task['parent_name'])
                    except flow.MappedNameError:
                        pass
                if task_object:
                    try:
                        task_object = task_object.get_task(task['name'])
                    except Exception as e:
                        logging.getLogger('kabaret.smks_studio.prod_tracker').debug(str(e))
                    else:
                        task_object.assigned.assign(user)
                        task_object.status.set(task['status'])
            for prod_id, task in existing.items():
                task.assigned.reset()

    def versioning_system(self):
        """
        return the object which manage the interaction with the versioning system

        :rtype: smks_studio.flow.common.file.versioning.VersioningSystem
        """
        system_choice = self.admin.versioning_system.system
        if system_choice.get() == system_choice.VERSA:
            return self.admin.versioning_system.versa_system
        return self.admin.versioning_system.reversion_system

    def get_work_path(self):
        return self.path_dirname()

    def get_assets_path(self):
        return self.assets.path()

    def get_shots_path(self):
        return self.shots.path()
