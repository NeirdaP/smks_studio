# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import os
import re

from smks_kabaret.flow import SmksAction, SmksRelative
from smks_studio.flow.burrow.work_files.blender import BlenderWork, InitSettingsAction
from smks_studio.flow.burrow.work_files.blender.lighting import RenderLayersIOAction
from smks_studio.flow.burrow.work_files.loookdev import InitializeLookdevAction
from smks_studio.flow.common.jobs.blender_job import BlenderJob
from smks_studio.flow.common.jobs.local_job import RunJobAction, SingleRunningJobs

try:
    from sqarf import QATest
except ImportError:
    QATest = object

from kabaret import flow
from smks_studio.flow.burrow.work_files.blender.dispatcher import (
    LookdevContextDispatcherGroup,
    LookdevDispatcherGroup,
    SubmitBlenderRenderMirror,
)
from smks_studio.flow.common.action.blender import BlenderContext, SupaSaveAction
from smks_studio.flow.common.file.blender import BlenderRenderSet


def repath_broken_textures(job, messager=None):
    import tempfile
    import shutil
    from smks_studio.utils.file import is_image

    from smks_studio.flow.burrow.project.asset.actors import repair_texture_path
    import bpy
    logger = logging.getLogger('kabaret.smks_studio.blender')
    project_disk, project_folder = os.path.splitdrive(bpy.data.filepath)
    project_disk = project_disk + '\\'

    errors = []
    processed = []
    for material in bpy.data.materials:
        material.use_fake_user = False

    for image in bpy.data.images:
        image_path = image.filepath
        asset = image_path.replace('\\', '/').split('/Surfacing/')[0].split('/')[-1]
        new_path = ''
        if asset:
            basename = os.path.basename(image_path)
            try:
                asset = job.root().project().assets.get_mapped(asset)
            except Exception:
                pass
            else:
                try:
                    surfacing = asset.get_task("Surfacing")
                except flow.MappedNameError:
                    logger.warning("There are no Surfacing task")
                else:
                    for output in surfacing.outputs.mapped_items():
                        if output.folder.can_publish()[0]:
                            path = output.folder.path()
                            copy_dir = os.path.join(tempfile.gettempdir(), os.path.basename(path))
                            if os.path.isdir(copy_dir):
                                shutil.rmtree(copy_dir)
                            shutil.copytree(path, copy_dir,
                                            ignore=lambda dir, files:
                                            [f for f in files if
                                             not is_image(f) and not os.path.isdir(os.path.join(dir, f))])
                            logger.debug("COPY !", path, copy_dir)
                            output.file.do_publish("Auto Publish", True)
                            shutil.rmtree(path)
                            shutil.copytree(copy_dir, path,
                                            ignore=lambda dir, files:
                                            [f for f in files if
                                             not is_image(f) and not os.path.isdir(os.path.join(dir, f))])
                        else:
                            textures_path = output.get_direct_read_path()
                            if not os.path.isdir(textures_path) or not os.listdir(textures_path):
                                output.generate_multi_resolutions(asynchronous=False, optimize_images=True)
                                textures_path = output.get_direct_read_path()
                            if basename in os.listdir(textures_path):
                                new_path = os.path.join(textures_path, basename)

            if not new_path:
                if not image_path.startswith(project_disk):
                    image_disk, image_folder = os.path.splitdrive(image_path)
                    new_path = os.path.join(project_disk, image_folder)

                    if not os.path.exists(new_path):
                        new_path = new_path.replace("{sep}VERSIONS{sep}".format(sep=os.sep), os.sep)
                        new_path = new_path.replace(".VALID" + os.sep, os.sep)
                        try:
                            os.makedirs(os.path.dirname(new_path))
                        except OSError:
                            pass
                        shutil.copyfile(image_path, new_path)

        if not new_path:
            new_path = repair_texture_path(image_path, low=False)
        else:
            new_path = repair_texture_path(new_path, low=False)

        if os.path.abspath(new_path) != os.path.abspath(image_path):
            if os.path.isfile(new_path):
                messager('\tChange path %s' % new_path)
                image.filepath = new_path
            else:
                messager('\tFailed to change path: cannot find valid path for %s'
                         % os.path.basename(image_path))
                errors.append(os.path.basename(image_path))
    return processed, errors


class UpdateInputsAction(flow.Action):
    _work = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._work.update()


class SynchronizeCasting(flow.Action):
    _work = flow.Parent(2)

    def needs_dialog(self):
        return False

    def get_main(self):
        return self._work._asset

    def get_objects(self):
        from smks_studio.flow.common.dcc_scripts.blender import utils
        main_asset = self.get_main()
        collection = utils.find_collection("*%s*:MODEL*" % main_asset.name())
        return collection.all_objects

    def run(self, button):
        logger = logging.getLogger("kabaret.smks_studio.blender")

        main_asset = self.get_main()
        if not main_asset:
            logger.error("Cannot find main_asset to change casting")

        existing = set(main_asset.casting.mapped_names())
        added = []
        removed = []

        for object in self.get_objects():
            if object.instance_collection:
                print("Process %s" % object)
                id = object.name.rsplit('.', 1)[-1]
                try:
                    id = int(id)
                except (TypeError, ValueError) as e:
                    print(e)
                    id = 1
                sub_asset = object.name.split('_', 1)[-1].split(':')[0]
                print("Find %s %s" % (sub_asset, id))
                casted = main_asset.casting.find(sub_asset, id)
                if not casted:
                    try:
                        sub_asset = self.root().project().assets.get_mapped(sub_asset)
                    except Exception as e:
                        print(e)
                    else:
                        print("Not Found, add %s" % sub_asset)
                        casted = main_asset.casting.add(sub_asset, id,
                                                        origin="Synchro Casting of %s" % self._work.file.path_basename())
                        added.append(dict(asset=sub_asset, cast_id=id))
                if casted:
                    print("Found %s" % casted.reference_id.get())
                    object["reference_id"] = casted.reference_id.get()
                    if casted.name() in existing:
                        existing.remove(casted.name())

        if not isinstance(self, SynchronizeShotCasting):
            for name in existing:
                print("Remove %s" % name)
                removed.append(name)
                main_asset.casting.remove(name)

        if removed:
            main_asset.casting.notify_modification(removed, 'remove')
        if added:
            main_asset.casting.notify_modification(added, 'add')
        self._work._task.inputs.update_from_casting()

        logger.info("Synchronize Ended")
        print("\nSynchronize Ended\n\n")


class SynchronizeShotCasting(SynchronizeCasting):
    shot_name = flow.Param()

    def needs_dialog(self):
        return True

    def get_main(self):
        import re

        numbers = re.findall(r"\d+", self.shot_name.get())
        shot_name = "Seq%04d_Sh%04d" % (int(numbers[0]), int(numbers[1]))

        shot = None
        for act_num in range(1, 4):
            try:
                all_shot_name = "Act%02d_%s" % (act_num, shot_name)
                shot = self._work.root().project().shots.get_mapped(all_shot_name)
            except:
                continue

        if not shot:
            for shot in self._work.root().project().shots.mapped_items():
                if shot_name in shot.name():
                    break

        return shot

    def get_objects(self):
        from smks_studio.flow.common.dcc_scripts.blender import utils
        return utils.selected_objects()

    def run(self, button):
        super(SynchronizeShotCasting, self).run(button)

        shot = self.get_main()
        bg = self._work._asset

        casted = shot.casting.find(bg.name(), 1)
        if not casted:
            shot.casting.add(bg, 1, origin="Synchro Casting of %s" % self._work.file.path_basename())


class OpenSubstanceAction(flow.Action):
    _work = flow.Parent(2)
    _task = flow.Parent(4)

    def needs_dialog(self):
        return False

    def run(self, button):
        import bpy
        import logging

        from smks_studio.utils import clipboard
        from smks_studio.flow.common.dcc_scripts.blender import utils
        from ...products.blender.surfacing import BlenderFBXforSubstance
        from smks_studio.flow.burrow.project.asset.surfacing import SurfacingTask
        # TODO: transfer this action/context to lookdev task

        asset = self._work._asset

        fbx = self._task.get_product_of_type(BlenderFBXforSubstance, create=True)
        fbx.basename.set(asset.name())

        surfacing = asset.get_task_of_type(SurfacingTask, create=True)
        work = surfacing.default_work()

        logging.getLogger("kabaret.smks_studio").info(work.file.path())

        init_substance = None
        if not os.path.isfile(work.file.path()):
            init_substance = work.initialize(do_publish=True, do_validate=True)

        fbx_path = fbx.file.get_direct_write_path()
        utils.select(utils.list_meshes("*%s*:MODEL*" % asset.name()))
        bpy.ops.export_scene.fbx(filepath=fbx_path, use_selection=True, bake_anim=False)
        fbx.file.do_publish("Export from Blender", True)
        clipboard.copy(fbx.file.path())

        if init_substance:
            init_substance.wait(timeout=8)

        work.edit.run(work.edit.OK)


def do_sanity_checks():
    import bpy
    import mathutils
    root = ''
    logs = []
    nomenclature = []
    no_initial_names = []
    regex = '\w*:\w*\.001$'
    try:
        root = [i for i in bpy.data.objects if ':ROOT' in i.name_full][0]
        attributes = {'location': (0, 0, 0), 'rotation_euler': (0, 0, 0), 'scale': (1, 1, 1)}
        for a in attributes:
            attr = getattr(root, a)
            if mathutils.Vector(attr) != mathutils.Vector(attributes[a]):
                logs.append(':ROOT {} is not at {}'.format(a))
        if root.parent:
            logs.append(':ROOT is not at root')
        for i in root.children:
            if not re.match(regex, i.name):
                nomenclature.append(i.name)
            if i.type == 'MESH':
                try:
                    if not i['initial_name']:
                        # If the attribute is empty
                        no_initial_names.append(i.name)
                except KeyError:
                    no_initial_names.append(i.name)
        if nomenclature:
            logs.append('These nodes have a wrong nomenclature: {}'.format(nomenclature))
        if no_initial_names:
            logs.append('These nodes have no "initial_name": {}'.format(no_initial_names))
    except IndexError:
        logs.append('No ":ROOT" node found in the scene.')
    return logs


class SanityChecks(flow.Action):
    def needs_dialog(self):
        return False

    def run(self, button):
        logger = logging.getLogger("kabaret.smks_studio")
        logs = do_sanity_checks()
        if logs:
            logger.error('\n'.join(logs))
        else:
            logger.info('Everything seems fine')


class BlenderQARun(flow.Action):
    _ctx = flow.Parent()

    def _qa(self):
        return self._ctx._work.QA

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self._qa()._BUTTON_RUN_TEST]

    def run(self, button):
        self.message.set('Running tests...')
        r = self._qa().run(button)

        self.message.set('Exporting report...')
        report_oid = r and r.get('goto') or None
        if report_oid is not None:
            import tempfile, webbrowser

            # this is so uggly :/
            report = self.root()._mng.get_object(report_oid)

            report._display_config.set({'show_logs': True})
            html = report.get_html_report()
            fd, filename = tempfile.mkstemp(
                prefix="QAReport",
                suffix='.html',
            )
            with os.fdopen(fd, 'w') as fp:
                fp.write(html)
            IN_SAME_TAB = 0
            webbrowser.open(filename, new=IN_SAME_TAB)
            self.message.set('Report Exported.')
        else:
            self.message.set('Error getting Report :/')

        return self.get_result(close=False)


class OpenSelectedAssetAction(SmksAction):
    _context = flow.Parent()
    _task = flow.Parent(4)
    _main_asset = flow.Parent(6)

    def allow_context(self, context):
        from smks_studio.flow.burrow.project.asset import SetTask
        if not isinstance(self._main_asset, SetTask):
            return False
        return True

    def run(self, button):
        import bpy
        from smks_studio.flow.burrow.project.asset.lookdev import LookdevTask
        logger = logging.getLogger('kabaret.smks_studio.blender')
        selected_objects = bpy.context.selected_objects
        if not selected_objects:
            logger.info("Nothing selected")
            return

        obj = selected_objects[0]  # Maybe in the future permit to open multiple asset simultaneously
        reference_id = obj.get("reference_id")
        if reference_id is None:
            logger.info("Asset selected as no reference ID")
            return

        asset = self._main_asset.casting.get_mapped(reference_id).casted.get()
        lookdev_task = asset.get_task_of_type(LookdevTask)
        asset_work = lookdev_task.default_work()
        asset_work.edit.run(asset_work.edit.OK)

        # Switching asset to the Work to get modification without publishing
        obj.instance_collection.library.filepath = asset_work.get_work_file().path()

        # Add to open assets for being reload when we need the scene to be update
        self._context._opened_asset_list.append(asset.name())


class ReloadOpenedAsset(SmksAction):
    """
    This function will reload all the asset that has been loaded from the current scene.
    Warning: It will be reload even if the blender file has been closed.
    """
    _context = flow.Parent()
    _main_asset = flow.Parent(6)

    def allow_context(self, context):
        from smks_studio.flow.burrow.project.asset import SetTask
        if not isinstance(self._main_asset, SetTask):
            return False
        return True

    def run(self, button):
        import bpy
        open_asset_list = self._context._opened_asset_list
        for library in bpy.data.libraries:
            for open_asset_name in open_asset_list:
                if open_asset_name in library.name:  # Maybe too permissif (it will reload similar assets)
                    library.reload()
        if open_asset_list:
            logging.getLogger('kabaret.smks_studio.blender').info("Open assets has been updated")


class LookdevSupaSaveAction(SupaSaveAction):
    """
    Override of classic SupaSave, switch to valid files all the libraries that point into the working file.
    Then publish and reswitch again. Notice that there will be a warning for each asset that has been open
    """
    _context = flow.Parent()

    @classmethod
    def extract_asset_name_from_file(cls, file_name):
        """
        Extract the asset name from the name file
        e.g. : CH_asset_name-ActorRenderHI.blend will return asset_name
        :param (str) file_name: The asset file name
        :return: The asset name
        """
        return "_".join(file_name.split("-")[0].split("_")[1:])

    def run(self, button):
        from smks_studio.utils.file import file_modification_date
        from smks_studio.flow.burrow.project.asset import SetTask
        import bpy

        work_lib = dict()

        if not isinstance(self._context._asset, SetTask):
            super(LookdevSupaSaveAction, self).run(button)
            return

        # Feature only for Sets : switching all assets that has been opened to the valid file before saving and reswitch after
        for library in bpy.data.libraries:
            lib_path = os.path.normpath(library.filepath)
            if lib_path.split(os.sep)[-2] == "WORKS":
                asset_name = self.extract_asset_name_from_file(os.path.basename(lib_path))
                asset = self.root().project().assets.get_mapped(asset_name)
                task = asset.get_task('Lookdev')
                work_file = task.get_default_work().get_work_file()
                valid_work_file = work_file.get_direct_read_path()

                work_lib[asset_name] = [library, work_file.path()]

                library.filepath = valid_work_file

                if file_modification_date(valid_work_file) < file_modification_date(work_file.path()):
                    logging.getLogger('kabaret.smks_studio.blender').info(
                        "Problem with {}, please publish the asset that has been opened".format(asset_name))

        super(LookdevSupaSaveAction, self).run(button)

        # Then we switch again to the work file for the asset that has been changed
        for asset, value in work_lib.items():
            lib = value[0]
            work_path = value[1]
            lib.filepath = work_path


class PublishSelectedAssetsAction(SmksAction):
    _context = flow.Parent()
    _main_asset = flow.Parent(6)

    publish_message = flow.Param("Save with Publish Selected Tools")
    publish_all_opened_asset = flow.BoolParam(False)

    OK = "Publish and validate"

    def allow_context(self, context):
        from smks_studio.flow.burrow.project.asset import SetTask
        if not isinstance(self._main_asset, SetTask):
            return False
        return True

    def needs_dialog(self):
        return True

    def publish_asset_lookdev(self, asset, logger):
        """
        Publish and validate the lookdev of the asset
        :param asset: Asset we want to publish
        :param logger:
        """
        from smks_studio.flow.burrow.project.asset.lookdev import LookdevTask
        lookdev_task = asset.get_task_of_type(LookdevTask)
        asset_work = lookdev_task.default_work().file
        asset_work.do_publish(publish_message=self.publish_message.get(), also_validate=True)
        logger.info("Asset {} as been publish".format(asset.name()))

    def run(self, button):
        import bpy
        logger = logging.getLogger('kabaret.smks_studio.blender')
        if button == self.CANCEL:
            return

        if not self.publish_all_opened_asset.get():
            selected_objects = bpy.context.selected_objects
            if not selected_objects:
                logger.info("Nothing selected")
                return
            for obj in selected_objects:
                reference_id = obj.get("reference_id")
                if reference_id is None:
                    logger.info("Asset selected as no reference ID")
                    continue

                asset = self._main_asset.casting.get_mapped(reference_id).casted.get()
                self.publish_asset_lookdev(asset, logger)
        else:
            opened_asset = self._context._opened_asset_list
            if not opened_asset:
                logger.info("Any asset has been open")
                return
            for asset_name in opened_asset:
                asset = self.root().project().assets.get_mapped(asset_name)
                self.publish_asset_lookdev(asset, logger)
            logger.info("All opened assets has been publish")


class FixTextureAction(SmksAction):
    """
    Fix the texture problems bellow:
    With the new functionality that takes folder name "4096" (not hardcode) instead of "hi"
    if somebody validate texture folder in an old asset it will export images into the folder "4096"
    so we need to change the path from "hi" to "4096" in all images

    And and also the old problem that was due to some artists that have put texture directly
    into valid folder without creating a "hi" folder so we create now a 4096 folder to correct it
    Todo: Remove this action when the problem is definitively outdated in all assets
    """

    _context = flow.Parent()  # type: LookdevContext

    def run(self, button):
        import bpy
        import os
        from smks_studio.flow.burrow.project.asset.surfacing import SurfacingTask
        from smks_studio.flow.burrow.products.images import TexturesFolderProduct

        for image in bpy.data.images:
            image_path = os.path.normpath(image.filepath)
            if "ASSETS" in image.filepath and "hi" == image_path.split(os.sep)[-2]:
                split_path = image_path.split(os.sep)
                split_path[-2] = "4096"
                image.filepath = os.sep.join(split_path)
            elif "ASSETS" in image.filepath:
                """
                Old problem that was due to some artists that have put texture directly into valid folder 
                without creating a "hi" folder so we create now a 4096 folder to correct it
                """
                surfacing_task = self._context._asset.get_task_of_type(SurfacingTask)
                valid_dir = surfacing_task.outputs.get_product_of_type(TexturesFolderProduct).get_direct_read_path()
                basename = os.path.basename(image.filepath)
                new_filepath = os.path.join(valid_dir, basename)
                if not os.path.isfile(new_filepath):
                    logging.getLogger("kabaret.smks_studio").warning("There are no valid texture, "
                                                                     "please valid your texture folder")
                image.filepath = new_filepath


class LookdevContext(BlenderContext):
    _work = flow.Parent()
    _asset = flow.Parent(5)

    _opened_asset_list = []
    supa_save = flow.Child(LookdevSupaSaveAction)
    update_inputs = flow.Child(UpdateInputsAction)
    synchronize_casting = flow.Child(SynchronizeCasting)
    open_substance = flow.Child(OpenSubstanceAction)
    with flow.group("Sets Tools"):
        open_selected_asset = flow.Child(OpenSelectedAssetAction)
        reload_opened_asset = flow.Child(ReloadOpenedAsset)
        publish_selected_asset = flow.Child(PublishSelectedAssetsAction)

    with flow.group("Dispatcher"):
        dispatcher = flow.Child(LookdevContextDispatcherGroup)
        submit_dispatcher = flow.Child(SubmitBlenderRenderMirror)

    with flow.group("Check"):
        repath_broken_texture = flow.Child(FixTextureAction)
        sanity_checks = flow.Child(SanityChecks)
        QA = flow.Child(BlenderQARun).ui(label='QA')

    with flow.group("Settings"):
        init_settings = flow.Child(InitSettingsAction)
        render_layers_settings = flow.Child(RenderLayersIOAction)
    add_to_shot_casting = flow.Child(SynchronizeShotCasting)

    def __init__(self, parent, name):
        super(LookdevContext, self).__init__(parent, name)
        self.file = self._work.file

    def load(self):
        import bpy
        from bpy.app.handlers import persistent
        super(LookdevContext, self).load()

        if not os.environ.get("SMKS_BLENDER_USE_SCENE_SETTINGS", "True") == "True":
            if not bpy.app.background:
                self._work.configure_blender()
            else:
                @persistent
                def load_handler(scene):
                    self._work.configure_blender(scene)

                bpy.app.handlers.render_init.append(load_handler)

        if not bpy.app.background:
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")
            session.create_view(bl_space_type="NODE_EDITOR")


class RescaleJob(BlenderJob):
    _asset = flow.Parent(7)
    _task = flow.Parent(5)
    _work = flow.Parent(3)
    _group = flow.Parent(2)

    def get_blender_exe(self):
        return self._work.file.blender_edit._get_executable('')

    def run_job(self, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        main_source = self._work.file
        bpy.ops.wm.open_mainfile(filepath=main_source.get_direct_read_path())

        rescaled_objects = []

        for object in bpy.context.scene.objects:
            object.location = [l * 0.1 for l in object.location]
            if not object.parent and not object.library and not object.override_library:
                try:
                    if object["rescaled"]:
                        continue
                except KeyError:
                    pass
                if object.instance_type != "COLLECTION":
                    utils.unselect_all()
                    worker.message("Scale %s" % object.name)
                    original_scale = object.scale

                    object.scale = [s * 0.1 for s in original_scale]
                    utils.set_object_as_current(object)
                    try:
                        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True, properties=False)
                    except RuntimeError as e:
                        worker.message("\tFAILED: %s" % e)
                        object.scale = original_scale
                        continue
                    utils.select([child for child in utils.all_children(object) if child.users < 2])
                    try:
                        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True, properties=False)
                    except RuntimeError as e:
                        worker.message("\tFAILED: %s" % e)
                        continue
                else:
                    worker.message("Move %s" % object.name)
                    object.location = [l * 0.1 for l in object.location]
                object["rescaled"] = True
                rescaled_objects.append(object)

        message = "SMKS Rescaling (%s objects rescaled)" % len(rescaled_objects)
        utils.save_scene(filepath=main_source.working_path())
        main_source.do_publish(publish_message=message, also_validate=True)

        id = self._asset._prod_tracker_id.get()
        if id:
            prod_tracker = self.root().project().production_tracker_client()
            metadata = {
                "rescale-setup": "SUP REV",
                "rescale-lookdev": "SUP REV"
            }
            prod_tracker.update_asset_metada(id, **metadata)
        self._group.done.set(True)


class SubmitRescaleJob(RunJobAction):

    def _configure_job(self, job, button):
        pass


class RescaleJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return RescaleJob


class RescaleJobsGroup(flow.Object):
    done = flow.BoolParam()
    jobs = flow.Child(RescaleJobs).ui(expanded=True)
    submit = flow.Child(SubmitRescaleJob)


class RepathTexturesJob(BlenderJob):
    _asset = flow.Parent(7)
    _task = flow.Parent(5)
    _work = flow.Parent(3)
    _group = flow.Parent(2)

    def get_blender_exe(self):
        return self._work.file.blender_edit._get_executable('')

    def run_job(self, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        worker.set_log_filename(self.get_log_filename())

        main_source = self._work.file
        bpy.ops.wm.open_mainfile(filepath=main_source.working_path())
        processed, errors = repath_broken_textures(self, messager=worker.message)

        if errors:
            for error in errors:
                worker.warning('\tFailed to change path: cannot find valid path for %s' % error)

        message = "SMKS Repath (%s images processed)" % len(processed)
        utils.save_scene(filepath=main_source.working_path())
        main_source.do_publish(publish_message=message, also_validate=True)
        self._group.done.set(True)


class SubmitRepathTexturesJob(RunJobAction):

    def _configure_job(self, job, button):
        pass


class RepathTexturesJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return RepathTexturesJob


class SubmitRepathJob(RunJobAction):

    def _configure_job(self, job, button):
        pass


class RepathTexturesGroup(flow.Object):
    done = flow.BoolParam()
    jobs = flow.Child(RepathTexturesJobs).ui(expanded=True)
    submit = flow.Child(SubmitRepathJob)


class FlowTests(QATest):
    """
    LookDev work tests.

    Checks/Fixes flow stuff that are really really
    important but I can't tell what because I have
    poney right now but let's have a beer someday
    and I'll tell you everything !

    """

    def can_fix(self, context):
        return False, "We gonna need a bigger boat."

    def test_someting_right(self, file):
        if 0:  # Do something clever here...
            return False, "Something is wrong."
        self.log.info("Somethin is nice.")
        return True, ""

    def test_something_place(self, file):
        if 0:  # Do something clever here...
            return False, "Something should be somewhere."
        self.log.info("Somethin is in place.")
        return True, ""

    def test(self, context):
        work = context.get('TESTED')
        if work is None:
            return False, "Lookdev work oject not found in context."

        passed = True
        why = 'GG !'
        with self.log.section('Checking Work file'):
            b, s = self.test_someting_right(work.file)
            if not b:
                passed, why = b, s
            b, s = self.test_something_place(work.file)
            if not b:
                passed, why = b, s
        return passed, why


class SceneIsSaved(QATest):

    def can_fix(self, context):
        return False, "Save your scene yourself !"

    def test(self, context):
        import bpy
        if not bpy.data.is_saved or bpy.data.is_dirty:
            return False, "File not saved."
        return True, ""


class DefaultCollectionExists(QATest):
    """
    Blender LookDev work content tests/fixes.

    Only relevant when run from inside blender.

    Checks default collection exists, etc...
    Should check/fix anything related to the current blender
    scene content.
    """

    def can_fix(self, context):
        return True, ""

    def fix(self, context):
        import bpy
        collection_name = context['TESTED'].default_collection_name()
        collection = bpy.data.collections.new(collection_name)
        bpy.context.scene.collection.children.link(collection)

        return True, "Mattafix !"

    def test(self, context):
        import bpy

        work = context['TESTED']

        collection_name = work.default_collection_name()
        collection = bpy.data.collections.get(collection_name)
        if collection is None:
            return (
                False,
                "Collection '{}' not found !".format(collection_name)
            )
        else:
            self.log.info("Collection '{}' exists.".format(collection_name))

        return True, 'GG !'


class SceneContentTests(QATest):
    """
    Tests to perform while inside Blender.
    """

    @classmethod
    def test_name(self):
        return "Scene Content"

    @classmethod
    def get_sub_test_types(cls):
        return [
            DefaultCollectionExists,
            SceneIsSaved,
        ]

    def relevant_for(self, context):
        try:
            import bpy
        except ImportError:
            return (
                False,
                "Scene content can only be tested from inside blender."
            )
        else:
            return True, ""


class LookdevQATests(QATest):
    """
    Ensuring and Fixing LookDev work scene.
    """

    @classmethod
    def test_name(cls):
        return "LookDev Work"

    @classmethod
    def get_sub_test_types(cls):
        return [FlowTests, SceneContentTests]

    def test(self, context):
        context.set_allow_auto_fix(True)
        return True, ""


class InitializeBlenderLookdevAction(InitializeLookdevAction):
    RENDER_SET_TYPE = "blender"


class BlenderLookdevWork(BlenderWork):
    _context = flow.Child(LookdevContext)
    dispatcher = flow.Child(LookdevDispatcherGroup)
    rescale_jobs = flow.Child(RescaleJobsGroup).ui(hidden=True)
    repath_jobs = flow.Child(RepathTexturesGroup).ui(hidden=True)

    initialize_action = flow.Child(InitializeBlenderLookdevAction).ui(label="Initialize...")

    with flow.group("More Actions"):
        submit = SmksRelative(default_type=flow.Action)

    NUMBER_REGEX = re.compile(r"_0\d+")

    def get_child_relative_oid(self, relation):
        if relation is BlenderLookdevWork.submit:
            return self.dispatcher.submit.oid()
        return super(BlenderLookdevWork, self).get_child_relative_oid(relation)

    def rename_object(self, obj, asset_type, asset_name):
        obj.name = "{}_{}:{}.001".format(asset_type, asset_name, obj.name)
        try:
            obj.data.name = "{}_{}:{}".format(asset_type, asset_name, obj.name)
        except AttributeError as e:
            print(e)
        return obj.name

    def add_initial_name_attribute(self, obj):
        obj["initial_name"] = obj.name.rsplit('.', 1)[0]
        try:
            obj.data["initial_name"] = obj.data.name.rsplit('.', 1)[0]
        except AttributeError:
            pass

    def clean_n_configure_meshes(self, meshes, asset_type, asset_name):
        """
        Apply Transform (Freeze transform in maya) and add initial name custom attributes and
        rename every mesh with the name of the asset.
        :param meshes: List of meshes
        :param (str) asset_type: Type of the asset
        :param (str) asset_name: Name of the asset
        """
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

        for mesh in meshes:
            blender_utils.set_object_as_current(mesh)
            blender_utils.freeze_transforms([mesh])

            self.add_initial_name_attribute(mesh)
            self.rename_object(mesh, asset_type, asset_name)

    def get_context_node(self):
        return self._context

    def _ingest_input(self, worker, main_source_path, input, is_update):
        import bpy
        import logging
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import (attributes_io, alembic, shading)
        from ...project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.products.maya.attributes_json import AttributesJsonProduct
        from smks_studio.flow.supa_nexus.dpa.file.input import VersionableRefInput

        # TODO: should be in project.asset.looked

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

        asset_collection = blender_utils.find_collection("*%s*:MODEL*" % asset_name)

        if isinstance(input, AssetActorInput):
            if ext == ".blend":
                try:
                    blender_utils.reference_external_scene(input_path, id=namespace,
                                                           library_override=input.overridable.get(),
                                                           collection_pattern="*%s*:MODEL*" % input.asset.get().name(),
                                                           destination=asset_collection,
                                                           messager=worker.message)
                except Exception as e:
                    logging.getLogger("kabaret.smks_studio.lookdev").info(
                        "Error when importing %s: %s" % (input_path, str(e))
                    )
                handled = True

                layer_col = blender_utils.find_layer_collection(asset_collection.name)
                layer_col.exclude = not input.enabled.get()

        if isinstance(input, VersionableRefInput):
            file_object = input.file.get()
            if isinstance(file_object, BlenderRenderSet):
                blender_utils.import_external_scene(file_object.get_direct_read_path(),
                                                    collection_pattern="*",
                                                    with_worlds=True, link=False, instanciate=False)
                handled = True

        elif isinstance(input, ProductRefInput):
            if isinstance(input.product.get(), AttributesJsonProduct):
                attributes_io.transfer_data_from_json(input.get_direct_read_path())
                handled = True

            if ext == ".abc":
                existing_objects = list(asset_collection.all_objects)
                new_objects = alembic.import_alembic(alembic_path=input_path)
                root_objects = [new_object for new_object in new_objects if not new_object.parent]
                blender_utils.apply_pipeline_scale(root_objects,
                                                   ext,
                                                   input.product.get().export_origin.get(),
                                                   input.product.get().scale_info.get())
            elif ext == ".fbx":
                existing_objects = list(asset_collection.all_objects)
                bpy.ops.import_scene.fbx(filepath=input_path)
                new_objects = bpy.context.selected_objects
                blender_utils.freeze_transforms(new_objects)  # Apply the automatic FBX Import scale
                root = [new_object for new_object in new_objects if not new_object.parent]
                # Apply pipeline scale on the root
                blender_utils.apply_pipeline_scale(root, ext,
                                                   input.product.get().export_origin.get(),
                                                   input.product.get().scale_info.get())

            if ext in ('.abc', '.fbx'):
                if is_update:
                    shading.copy_mesh_properties(existing_objects, new_objects)
                blender_utils.remove(existing_objects)
                self.clean_n_configure_meshes(new_objects, asset_type, asset_name)
                handled = True
        if not handled:
            super(BlenderLookdevWork, self)._ingest_input(worker, main_source_path, input, is_update)

    def configure_scene(self, worker, source_path):
        super(BlenderLookdevWork, self).configure_scene(worker, source_path)

    def load(self):
        import bpy
        if not bpy.app.background:
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")

    def get_scarf_test_types(self):
        return [LookdevQATests]
