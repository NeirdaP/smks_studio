# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import json
import logging
from smks_studio.flow.burrow.work_files.maya import MayaWork


class MayaSetupWork(MayaWork):

    def configure_scene(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        
        super(MayaSetupWork, self).configure_scene(job, worker)

        meshes = generate_alembic.list_all_msh()
        maya_utils.add_objects_to_set(meshes, get_bksn_name(self._asset.name()),
                                      worker.message)

        all = cmds.ls("|ALL")
        if not all:
            all = cmds.group(empty=True, n='ALL')
        else:
            all = all[0]

        geo = cmds.ls("|ALL|GEO")
        if not geo:
            geo = cmds.group(empty=True, n='GEO', parent=all)
        else:
            geo = geo[0]

        for mesh in meshes:
            if not cmds.listRelatives(mesh, p=True):
                cmds.parent(mesh, geo)

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        from smks_studio.flow.burrow.project.asset.asset_task import AssetActorInput
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.products.blender.scene_description import SceneDescriptionJson

        input_path = input.file_path()
        ext = os.path.splitext(input_path)[1]

        asset_name = self._asset.name()
        asset_type = self._asset.ASSET_SHORT_TYPE

        namespace = ''
        try:
            namespace = input.namespace.get()
        except AttributeError as e:
            namespace = input.name()

        handled = False

        if isinstance(input, AssetActorInput):
            if ext == ".ma":
                try:
                    maya_utils.add_reference(
                        input_path,
                        namespace=namespace,
                        messager=worker.message
                    )

                except Exception as e:
                    logging.getLogger("kabaret.smks_studio.lookdev").info(
                        "Error when importing %s: %s" % (input_path, str(e))
                    )
                handled = True

        elif isinstance(input, ProductRefInput):
            if isinstance(input.product.get(), SceneDescriptionJson):
                with open(input_path, 'r') as json_file:
                    sceneDescription = json.load(json_file)
                    for namespace, asset in sceneDescription["casting"].items():
                        assetRoot = maya_utils.ls('|{0}:*'.format(namespace))
                        if not assetRoot:
                            continue
                        if len(assetRoot) != 1:
                            continue

                        if assetRoot[0].endswith('WORLD'):
                            assetWorld = assetRoot

                        else:
                            for rel in maya_utils.get_relatives(assetRoot[0]):
                                if not rel.endswith('WORLD'):
                                    continue
                                assetWorld = rel

                        maya_utils.move_to_matrix_position(
                            assetWorld,
                            asset['translation'],
                            asset['rotation'],
                            asset['scale']
                        )

                handled = True

        if not handled:
            super(MayaSetupWork, self)._ingest_input(worker, main_source_path, input, is_update)