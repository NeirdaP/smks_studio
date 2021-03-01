# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging
import contextlib

try:
    from sqarf import QATest
except ImportError:
    QATest = object

from kabaret import flow
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.muster import submit as muster_submit
from smks_studio.flow.common.action.blender import BlenderContext
from smks_studio.flow.common.jobs.local_job import SingleRunningJobs, RunJobAction
from smks_studio.flow.common.jobs.blender_job import BlenderJob

from . import BlenderWork


class EngineValue(muster_submit.SettingValue):

    def get_default_value(self):
        return self.root().project().settings.rendering.blender_farm.engine.get()


class FormatValue(muster_submit.SettingValue):

    def get_default_value(self):
        return self.root().project().settings.rendering.format.get()


class RenderSettingsGroup(muster_submit.SettingsGroup):

    cam_name = flow.Param('')
    engine = flow.Param('', EngineValue)
    format = flow.Param('', FormatValue)

    def as_dict(self, namespace=None):
        if namespace is None:
            namespace = 'render'
        return self._with_namespace(namespace, dict(
            cam_name=self.cam_name.get(),
            engine=self.engine.resolved(),
            format=self.format.resolved(),
        ))


class SubmitBlenderRender(muster_submit.SubmitAction):
    _work = flow.Parent(3)
    _muster_group = flow.Parent()

    def needs_dialog(self):
        return False

    def allow_context(self, context):
        return True

    def reset(self):
        self._muster_group.job_settings.reset()
        self._muster_group.sequence_settings.reset()
        self._muster_group.image_settings.reset()

    def as_dict(self):
        settings = self._muster_group.job_settings.as_dict('job')
        settings.update(self._muster_group.sequence_settings.as_dict('sequence'))
        settings.update(self._muster_group.image_settings.as_dict('image'))
        settings.update(self._muster_group.render_settings.as_dict('render'))
        settings['version'] = self._muster_group.version.resolved()
        settings['use_scene_settings'] = self._muster_group.use_scene_settings.get()
        return settings

    @contextlib.contextmanager
    def configure_draft(self):
        current_job = self._muster_group.job_settings.values()
        current_seq = self._muster_group.sequence_settings.values()
        self._muster_group.sequence_settings.step.set(int(self._muster_group.sequence_settings.duration() * 0.1))
        self._muster_group.job_settings.packet_size.set(1)
        error = None
        try:
            yield
        except Exception as e:
            error = e
        finally:
            self._muster_group.job_settings.set_dict(current_job)
            self._muster_group.sequence_settings.set_dict(current_seq)
        if error:
            raise error


class LastFrameValue(muster_submit.MontageValue):
    _work = flow.Parent(3)

    def get_montage(self):
        return None

    def get_montage_value(self, montage):
        from smks_studio.flow.burrow.project.asset import CharTask
        if isinstance(self._work._asset, CharTask):
            return 126
        return 100


class SequenceSettingsGroup(muster_submit.SettingsGroup):

    ICON = 'sequence'

    first = flow.Param(1, muster_submit.FirstFrameValue)
    last = flow.Param(None, LastFrameValue)
    step = flow.Param(1, muster_submit.StepFrameValue)

    def __init__(self, parent, name):
        super(SequenceSettingsGroup, self).__init__(parent, name)
        if not self.last.get():
            self.last.set(self.last.get_default_value())

    def parameters(self):
        return dict([
            (self.first.name(), self.first),
            (self.last.name(), self.last),
            (self.step.name(), self.step),
        ])

    def duration(self):
        return int(self.last.resolved()) - int(self.first.resolved())


class PausedValue(muster_submit.SettingValue):

    def get_unset_value(self):
        return False


class JobSettingsGroup(muster_submit.JobSettingsGroup):

    paused = flow.Param(False, PausedValue).ui(editor='bool')


class LookdevMusterGroup(muster_submit.MusterSubmitGroup):

    _asset = flow.Parent(5)
    _task = flow.Parent(3)
    _work = flow.Parent()

    with flow.group("Settings"):
        render_settings = flow.Child(RenderSettingsGroup)
        job_settings = flow.Child(JobSettingsGroup)
        sequence_settings = flow.Child(SequenceSettingsGroup)
        image_settings = flow.Child(muster_submit.ImageSettingsGroup)

    with flow.group("Submit"):
        version = flow.Param(muster_submit.SubmitVersion.DEFAULT, muster_submit.SubmitVersion)
        use_scene_settings = flow.BoolParam(False)
        submit = flow.Child(SubmitBlenderRender)

    def get_muster_group(self):
        return self

    def get_settings(self):
        return self.submit

    def get_shot_settings(self):
        return self.root().project().get_settings()

    def get_image_settings(self):
        return self.root().project().get_settings().image

    def get_settings_summary(self, settings_dict):
        if not settings_dict.get('render.cam_names'):
            return '<font color=red>!!! MISSING CAMERA NAME !!!</font><br>(do you even have a CAM in the casting ?!?)<br>'

    def get_render_file_object(self):
        try:
            self._work.file.get_direct_read_path()
        except:
            raise RuntimeError("Cannot find valid version of %s" % self._work.file.path_basename())
        return self._work.file

    def get_montage(self):
        return None

    def get_render_folders(self):
        from smks_studio.flow.burrow.products.images.render import RenderProduct
        render = self._task.get_product_of_type(RenderProduct, create=True)
        render.main_source.set(self._work.file)
        return render.folder

    def get_dept(self):
        return 'Lookdev'

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return scene_object.blender_edit.get_environment()

    def get_project_path(self):
        return ''

    def _submit_job(
            self, muster, project_name, project_tools_path, dept,
            scene_object, vrak_object, render_folders, project_path,
            settings_dict, environment, muster_template_params
    ):
        version = settings_dict['version']
        use_scene_settings = settings_dict['use_scene_settings']
        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']
        image_width = settings_dict['image.width']
        image_height = settings_dict['image.height']
        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']
        cam_name = settings_dict['render.cam_name']
        engine = settings_dict['render.engine']
        frame_rate = settings_dict['image.frame_rate']
        format = settings_dict['render.format']

        render_basename = render_folders.path_basename() + ".####"

        template_id = int(environment.muster_template.get_template_id())

        job_ids = muster.submit_blender_render_job(
            template_id, dept, self._asset.name(),
            scene_object, render_folders, render_basename, version, engine, cam_name,
            first, last, step, frame_rate, image_width, image_height, format, use_scene_settings,
            environment, muster_template_params, pools=pools, priority=priority,
            packet_size=packet_size, paused=paused
        )
        return job_ids


class SubmitBlenderRenderMirror(ActionMirror):

    _work = flow.Parent()
    publish_n_validate = flow.BoolParam(True)

    def __init__(self, parent, name):
        super(SubmitBlenderRenderMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._work.muster.submit)

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self._mirrored.CANCEL:
            return
        try:
            import bpy
            from smks_studio.flow.common.dcc_scripts.blender import utils
            if bpy.app.background is None:
                raise ImportError("Cannot import bpy")
        except ImportError:  # not blender
            pass
        else:
            utils.save_scene()
        vs_system = self.root().project().versioning_system()
        if self.publish_n_validate.get():
            if self._work.file.can_publish()[0]:
                self._work.file.do_publish("Publish before submitting muster", True)
            elif not vs_system.is_validated(self._work.file):
                self._work.file.validate_last_version.run('')

        return super(SubmitBlenderRenderMirror, self).run(button)


class LookdevContextMusterGroup(LookdevMusterGroup):
    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)


class UpdateInputsAction(flow.Action):
    _work = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._work.update()


class SynchronizeCasting(flow.Action):
    _work = flow.Parent(2)
    do_update_scene = flow.BoolParam(False)

    def needs_dialog(self):
        return True

    def run(self, button):
        import bpy
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.common.dcc_scripts.blender import utils
        main_asset = self._work._asset
        collection = utils.find_collection("*%s*:MODEL*" % main_asset.name())

        existing = set(main_asset.casting.mapped_names())
        added = []
        removed = []

        logger = logging.getLogger("kabaret.smks_studio.blender")

        for object in collection.all_objects:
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
                        added.append(casted)
                if casted:
                    print("Found %s" % casted.reference_id.get())
                    object["reference_id"] = casted.reference_id.get()
                    if casted.name() in existing:
                        existing.remove(casted.name())

        for name in existing:
            print("Remove %s" % name)
            removed.append(name)
            main_asset.casting.remove(name)

        if removed:
            main_asset.casting.notify_modification(removed, 'remove')
        if added:
            main_asset.casting.notify_modification(added, 'add')
        self._work._task.inputs.update_from_casting()

        if self.do_update_scene.get():
            self._work.update()

        logger.info("Synchronize Ended")
        print("\nSynchronize Ended\n\n")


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

            report._display_config.set({'show_logs':True})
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


class LookdevContext(BlenderContext):

    _work = flow.Parent()
    _asset = flow.Parent(5)

    QA = flow.Child(BlenderQARun).ui(label='QA')
    update_inputs = flow.Child(UpdateInputsAction)
    synchronize_casting = flow.Child(SynchronizeCasting)
    open_substance = flow.Child(OpenSubstanceAction)
    muster = flow.Child(LookdevContextMusterGroup)
    submit_muster = flow.Child(SubmitBlenderRenderMirror)

    def __init__(self, parent, name):
        super(LookdevContext, self).__init__(parent, name)
        self.file = self._work.file

    def load(self):
        import bpy
        from bpy.app.handlers import persistent
        super(LookdevContext, self).load()

        if not os.environ.get("SMKS_BLENDER_USE_SCENE_SETTINGS", "True") == "True":
            if not bpy.app.background:
                self._work.apply_blender_settings()
            else:
                @persistent
                def load_handler(scene):
                    self._work.apply_blender_settings(scene)
                bpy.app.handlers.render_init.append(load_handler)

        if not bpy.app.background:
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")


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

                    object.scale = [s*0.1 for s in original_scale]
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
                    object.location = [l*0.1 for l in object.location]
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
        if 0: # Do something clever here...
            return False, "Something is wrong."
        self.log.info("Somethin is nice.")
        return True, ""

    def test_something_place(self, file):
        if 0: # Do something clever here...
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


class BlenderLookdevWork(BlenderWork):

    _context = flow.Child(LookdevContext)
    muster = flow.Child(LookdevMusterGroup)
    rescale_jobs = flow.Child(RescaleJobsGroup).ui(hidden=True)

    with flow.group("More Actions"):
        muster_submit = flow.Child(SubmitBlenderRenderMirror)

    def get_context_node(self):
        return self._context

    def _ingest_input(self, worker, main_source_path, input, is_update):
        import logging
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import createLookdev
        from smks_studio.flow.common.dcc_scripts.blender import import_attributes_in_blender
        from ...project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.products.maya.attributes_json import AttributesJsonProduct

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
                layer_col.exclude = not input.enabled()

        elif isinstance(input, ProductRefInput):
            if isinstance(input.product.get(), AttributesJsonProduct):
                import_attributes_in_blender.execute_in_blender(input_path)
                handled = True
        if not handled:
            if ext == ".abc":
                if not is_update:
                    objects = blender_utils.import_alembic(input_path)
                    createLookdev.rename_root(asset_type, asset_name)
                    createLookdev.clean_n_configure_meshes(objects, asset_type, asset_name)
            else:
                super(BlenderLookdevWork, self)._ingest_input(worker, main_source_path, input, is_update)

    def configure_scene(self, worker, source_path):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import adjust_camera_frame

        super(BlenderLookdevWork, self).configure_scene(worker, source_path)
        if self._asset.ASSET_TYPE != "Background":
            collection = bpy.data.collections[self.default_collection_name()+".001"]
            adjust_camera_frame.adjust_turn_camera_to_meshes(collection.all_objects)

    def load(self):
        import bpy
        if not bpy.app.background:
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")

    def get_scarf_test_types(self):
        return [LookdevQATests]
