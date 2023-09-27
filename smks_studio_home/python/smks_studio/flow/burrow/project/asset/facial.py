from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_studio.flow.burrow.project.asset import AssetProductTask, MayaAnimActor, MayaLayoutActor, \
    MayaGPUActor
from smks_studio.flow.burrow.work_files.maya.rig import MayaRigWork
from smks_studio.flow.common.action.maya_client_actions import MayaWorkContext, ShapeRenamer


class ImportFacialMod(SmksAction):
    _scene = flow.Parent(2)

    def run(self, button):
        import logging
        import maya.cmds as cmds

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.burrow.project.asset.mod import ModTask
        from smks_studio.flow.burrow.project.asset.mod import MayaModAlembicFacial

        # TODO: put the namespace in a constant attribute
        if cmds.namespace(exists=':MOD_facial'):
            logging.getLogger('kabaret.smks_studio.maya').error(
                "Namespace facial_MOD already exists: source meshes for "
                "facial were already imported. \n"
                "Remove sources via Kabaret Context and try again."
            )
            return

        mode = self._scene.asset.get_task_of_type(ModTask, create=False)
        if not mode:
            return
        facial_mod_output_product = mode.get_product_of_type(MayaModAlembicFacial, create=False)
        if not facial_mod_output_product:
            logging.getLogger('kabaret.smks_studio.maya').error("Facial Mod Product not generated")
            return

        utils.import_file(facial_mod_output_product.get_direct_read_path(), 'MOD_facial')


class RemoveFacialSources(SmksAction):
    _scene = flow.Parent(2)

    def run(self, button):
        import maya.cmds as cmds
        import logging

        if not cmds.namespace(exists=':MOD_facial'):
            logging.getLogger('kabaret.smks_studio.maya').error(
                "No source in the scene."
            )
            return

        res = cmds.confirmDialog(
            title="Delete sources",
            message="Removing source will delete 'MOD_facial' "
                    "namespace and its content. Are you sure you want to continue?",
            button=['Cancel', 'Process'],
            defaultButton='Process',
            cancelButton='Cancel',
            dismissString='Cancel'
        )

        if res == 'Process':
            cmds.namespace(removeNamespace=':MOD_facial', deleteNamespaceContent=True)


class MayaFacialContext(MayaWorkContext):
    with flow.group("Inputs"):
        import_facial_mod_output = flow.Child(ImportFacialMod)
        remove_facial_sources = flow.Child(RemoveFacialSources)
    # sanity_checks_facial = flow.Child(SanityChecksFacialAction)

    with flow.group("Tools"):
        shape_renamer = flow.Child(ShapeRenamer)


class MayaFacialWork(MayaRigWork):
    TYPENAME = 'Facial'
    _maya_context = flow.Child(MayaFacialContext)

    def pre_configure_scene(self, job, worker):
        pass

    @classmethod
    def get_main_output_set_name_from_asset(cls, asset_name):
        return ""

    def pre_build_work(self):
        # Get mod product
        pass
        # from smks_studio.flow.burrow.project.asset import ModTask
        # from smks_studio.flow.burrow.project.asset.mod import MayaModAlembicFacial
        #
        # mod_task = self._asset.get_task_of_type(ModTask)
        # if not mod_task:
        #     return
        #
        # alembic_facial = mod_task.get_product_of_type(MayaModAlembicFacial)
        # if not alembic_facial:
        #     return
        #
        # pre_lighting_input = self._task.inputs.add_input_from_work(alembic_facial)
        # pre_lighting_input.namespace.set(mod_task.TYPENAME.lower())

    def get_sanity_checks(self):
        """
        List of all sanity check for Facial
        """
        return [
            "Sets Output", "Homonyms"
        ]

    def mandatory_sets(self):
        """
        Return mandatory set name for Rig
        """
        return [self.asset.get_bake_output_set_name()]

    def optional_sets(self):
        """
        Return optional set name for Rig
        """
        return []

    def root_group(self):
        return "rig_root_grp"


class FacialTask(AssetProductTask):
    TYPENAME = 'Facial'
    TASK_SHORT_TYPE = 'FAC'
    DEFAULT_ENV = "Anim"
    ICON = 'facial'

    @classmethod
    def enabled_casting_actor_types(cls):
        from .actors import (
            MayaGeoActor
        )
        return [
            MayaAnimActor, MayaGeoActor, MayaLayoutActor, MayaGPUActor
        ]

    def available_work_types(self):
        return [MayaFacialWork]

    def get_default_work_type(self, for_basename=''):
        return MayaFacialWork

    def available_product_types(self):
        return []

    def get_default_product_type(self):
        return None

    def on_validate(self, product):
        pass
