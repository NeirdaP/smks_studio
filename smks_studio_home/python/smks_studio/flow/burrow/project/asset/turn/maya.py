import os.path

from kabaret import flow
from smks_kabaret.flow import SmksRelative
from smks_kabaret.utils import copy_child
from smks_studio.flow.burrow.products.maya.render import RibProduct
from smks_studio.flow.burrow.work_files.maya.render import MayaRenderContext
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.common.dispatcher.submit import DispatcherSettingsGroup, FileFormatValue, \
    DoPublishValue, RenderJobSettingsGroup, SettingValue
from smks_studio.flow.common.dispatcher.submit.maya_submit import MayaRenderSubmitGroup, CameraValue, \
    RenderLayersChoices
from .render import SubmitTurnAction
from .turn import AssetTurn
from smks_studio.flow.burrow.work_files.maya import MayaWork, BuildMayaWorkJob, FakeMayaWorker
from smks_studio.flow.common.file.maya import MayaScene


class MayaTurnContext(MayaRenderContext):

    _turn = flow.Parent()

    submit = SmksRelative(default_type=flow.Action)

    def get_child_relative_oid(self, relation):
        if relation is MayaTurnContext.submit:
            return self._turn.submit_group.submit.oid()

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import camera as camera_utils

        super(MayaTurnContext, self).on_maya_load()

        cameras = maya_utils.get_user_cameras()
        cameras = list(set(maya_utils.cmds.listRelatives(cameras, parent=True) or [])) + ["persp"]
        cameras = sorted(cameras, key=lambda x: int("render_set:" in x) * 2 + int("render_set_" in x), reverse=True)
        camera_utils.set_current_camera(cameras[0])

    def _update_flow_data(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        work = self.get_work()
        try:
            work.maya_camera_names
        except AttributeError:
            self.logger.debug("Cannot find maya_camera_names attr in {}".format(self.get_task()))
            return

        cameras = maya_utils.get_user_cameras()
        cameras = list(set(maya_utils.cmds.listRelatives(cameras, parent=True) or [])) + ["persp"]
        work.maya_camera_names.set(
            sorted(cameras, key=lambda x: int("render_set:" in x) * 2 + int("render_set_" in x), reverse=True)
        )

        layers = dict()
        maya_layers = sorted(maya_utils.cmds.ls(type="renderLayer"), key=lambda x: x.count(':'), reverse=True)
        print(maya_layers)
        for layer in maya_layers:
            layers[maya_utils.mel.eval("renderLayerDisplayName " + layer)] = layer

        work.maya_render_layers.set(layers)


class MayaRenderSettingsGroup(DispatcherSettingsGroup):
    _main_settings = flow.Parent()

    camera = flow.Param('', CameraValue)
    render_layers = flow.Param([], RenderLayersChoices)
    file_format = flow.Param('', FileFormatValue)

    def default_namespace(self):
        return "render"


class SubmitMayaTurnAction(SubmitTurnAction):

    job_settings = copy_child(SubmitTurnAction.job_settings, override_type=RenderJobSettingsGroup)\
        .ui(expanded=True)
    render_settings = copy_child(SubmitTurnAction.render_settings, override_type=MayaRenderSettingsGroup)\
        .ui(expanded=True)
    check_frames_job = flow.Param(True, SettingValue).ui(
        editor="bool",
        tooltip="Create an additional job with only the first, middle and last frame with a high priority."
    )
    publish_n_validate = flow.BoolParam(True, DoPublishValue)  # type: DoPublishValue

    def as_dict(self):
        result = super(SubmitMayaTurnAction, self).as_dict()
        result["job.check_frames_job"] = self.check_frames_job.resolved()
        return result

    def check_parameters(self):
        return

    def run(self, button):
        if button == self.CANCEL:
            return
        render_object = self._dispatcher_group.get_render_file_object()
        if render_object and self.publish_n_validate.get():
            render_object.do_publish("Auto Publish Before Rendering", True)
            render_object.touch()
        try:
            self.check_parameters()
        except Exception as e:
            self.set_error_message(str(e))
            return self.get_result(close=False)
        return super(SubmitMayaTurnAction, self).run(button)


class MayaTurnRenderSubmitGroup(MayaRenderSubmitGroup):
    _parent = flow.Parent()  # type: MayaTurn

    submit = copy_child(MayaRenderSubmitGroup.submit, override_type=SubmitMayaTurnAction)

    def get_render_file_object(self):
        return self.get_turn().get_render_file_object()

    def get_task(self):
        """
        :rtype: AssetProductTask
        """
        return self._parent.get_task()

    def get_turn(self):
        """
        :rtype: MayaTurn
        """
        return self._parent

    def get_render_folders(self):
        """
        :return: task, let's task manage render folders
        """
        return self.get_turn()

    def get_maya_render_layers(self):
        return self.get_turn().maya_render_layers.get()

    def get_maya_camera_names(self):
        return self.get_turn().maya_camera_names.get()

    def get_dept(self):
        return self.get_task().name()

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return scene_object.maya_edit.get_environment()

    def get_on_render_start_callback_oid(self):
        return "{}/on_render_start".format(self._parent.oid())

    def get_on_render_end_callback_oid(self):
        return "{}/on_render_end".format(self._parent.oid())

    def get_job_prefix(self):
        return ""

    def get_job_path(self):
        shot = self.get_entity()
        path = []
        pack = shot.pack.get()
        if pack:
            path.append(pack)
        else:
            path.append(self.root().project().name())
        return path + [
            shot.name(),
            self.get_dept()
        ]


class MayaTurn(AssetTurn):

    RENDER_SET_NAMESPACE = "render_set"

    submit_group = flow.Child(MayaTurnRenderSubmitGroup).ui(hidden=True)
    submit = SmksRelative(default_type=flow.Action).ui(hidden=True)

    maya_camera_names = flow.Param([]).ui(editable=False).ui(hidden=True)
    maya_render_layers = flow.Param(dict()).ui(editable=False).ui(hidden=True)

    _maya_context = flow.Child(MayaTurnContext)  # type: MayaTurnContext
    filling_score = flow.Param(85).ui(label="Filling Score (%)")

    def __init__(self, parent, name):
        super().__init__(parent, name)
        self.source_namespace = ""  # Adapts depending on source type

    def get_context_node(self):
        return self._maya_context

    def get_child_relative_oid(self, relation):
        if relation is MayaTurn.submit:
            return self.submit_group.submit.oid()
        return super(MayaTurn, self).get_child_relative_oid(relation)

    def _injection_provider(self, slot_name, default_type):
        return MayaScene

    def get_build_work_job_type(self):
        return BuildMayaWorkJob

    def update_is_available(self):
        return self.file.is_versioned() and self.main_source.get()

    def pre_build_work(self):
        if not self.main_source.get():
            self.logger.warning("No source work has been set, the default work will be used")
            self.main_source.set(self.get_task().default_work())
        super(MayaTurn, self).pre_build_work()

    def update(self, **kwargs):
        try:
            import maya.cmds
        except ImportError:
            super(AssetTurn, self).update(**kwargs)
        else:
            worker = FakeMayaWorker()
            self.post_configure_scene(worker)

    def build(self, job, worker):
        """
        Method called in mayapy to create the scene and save it
        :param job: MayaLocalJob object to get job parameters
        :param worker: Kabaret session to make logging (use worker.show_message or worker.show_warning)
        :return:
        """
        import tempfile
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        super(MayaTurn, self).build(job, worker)

        source = self.main_source.get()  # type: None|MayaWork
        source_path = source.get_direct_read_path() if source else ''
        self.source_namespace = source.TYPENAME
        render_set = self.render_set.get()
        render_set = render_set.get_direct_read_path() if render_set else ''

        if not source_path:
            raise RuntimeError("No work file")

        turn_file = self.file.working_path()
        is_update = job.update.get() and os.path.isfile(turn_file)

        max = 100

        worker.set_progress(0, max, 'Initializing Scene.')

        if not is_update:
            if render_set:
                worker.set_progress(10, max, 'Open {}'.format(render_set))
                maya_utils.open_scene(render_set, self.get_maya_settings(), messager=worker.message)
                maya_utils.save_scene(turn_file, worker.message)
                maya_utils.cmds.delete(maya_utils.cmds.ls(transforms=True))
                maya_utils.cmds.delete("*render_set*")  # to have the right namespace
                maya_utils.add_reference(render_set, namespace=self.RENDER_SET_NAMESPACE)
            else:
                maya_utils.open_new_scene(turn_file, self.get_maya_settings(), messager=worker.message)

            worker.set_progress(20, max, 'Add Work')
            maya_utils.add_reference(source_path, namespace=self.source_namespace)
        else:
            worker.set_progress(10, max, 'Open {}'.format(turn_file))
            maya_utils.open_scene(turn_file, messager=worker.message)
            if not maya_utils.cmds.ls("{}::*".format(self.source_namespace), type="mesh"):
                job.update.set(False)
                return self.build(job, worker)

        worker.set_progress(50, max, 'Configure Turn')
        self.post_configure_scene(worker)

        worker.set_progress(80, max, 'Save')
        maya_utils.save_scene(turn_file, worker.message)
        if job.do_publish.get():
            worker.set_progress(90, max, 'Publishing Scene.')
            message = job.publish_message.get() or ("Update Work" if is_update else "Build Work")
            self.file.do_publish(message, job.do_validate.get())

    def find_scale_control(self):
        from smks_studio.flow.global_resources import render_set
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        scale = maya_utils.filter_set_content(
            "{}:{}".format(self.RENDER_SET_NAMESPACE, render_set.SCALE_SELECTION_SET), object_types=["nurbsCurve"]
        )

        if scale:
            return scale[0]

        controls = sorted(
            maya_utils.ls("{}::*".format(self.RENDER_SET_NAMESPACE), type="nurbsCurve", long=True),
            key=lambda x: x.count(':')
        )
        if controls:
            return controls[0]
        return None

    def find_camera(self):
        from smks_studio.flow.common.dcc_scripts.maya import camera as camera_utils
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        cameras = maya_utils.ls(
            "{}::*".format(self.RENDER_SET_NAMESPACE), type="camera"
        )

        if cameras:
            return cameras[0]

        cameras = camera_utils.get_user_cameras()

        if cameras:
            return cameras[0]

        return "persp"

    def post_configure_scene(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import camera as camera_utils
        from third_party.smks_core.api.smks_studio import assign_shader, get_shaders_from_objects

        maya_utils.apply_maya_settings(self.get_maya_settings(), worker.message)

        source = self.main_source.get()

        if isinstance(source, MayaWork):
            maya_utils.remove_ref_edits(self.source_namespace, edit_filter="visibility")

            output_set = "{}:{}".format(self.source_namespace, source.get_main_output_set_name())
            objects = maya_utils.list_set_content(output_set, all_descendants=True)
            if not objects:
                worker.warning("There is no objects in selection set \"{}\"".format(output_set))
                objects = maya_utils.cmds.ls("{}::*".format(self.source_namespace), type="mesh", v=True)
                objects = maya_utils.cmds.listRelatives(objects, p=True) or []
                if not objects:
                    worker.warning("Cannot get meshes !")
                    return

            objects = maya_utils.cmds.ls(objects, l=True, visible=True)

            if not objects:
                worker.warning("Cannot find visible meshs from {}".format(output_set))
                return

        else:
            objects = maya_utils.cmds.ls(f"{self.source_namespace}::*", v=True)
            objects = [obj for obj in objects if maya_utils.cmds.objectType(obj) in ["mesh", "gpuCache"]]
            objects = [maya_utils.cmds.listRelatives(obj, p=True)[0] for obj in objects]
            if not objects:
                worker.warning("Cannot get meshes !")
                return

        scale_controller = self.find_scale_control()

        if not scale_controller:
            self.logger.warning("Cannot find scale controller")
            return

        def scaler(value):
            maya_utils.cmds.xform(scale_controller, s=[value, value, value], worldSpace=True)

        try:
            material = maya_utils.ls("turn_shader*", materials=True)[0]
        except IndexError:
            material = maya_utils.cmds.shadingNode('aiLambert', name="turn_shader", asShader=True)
            maya_utils.cmds.setAttr("{}.Kd".format(material), 0.5)

        for ground in maya_utils.cmds.ls(["::*ground*", "::*unit*"], shapes=True):
            ground = maya_utils.cmds.listRelatives(ground, p=True)
            maya_utils.cmds.xform(ground, worldSpace=True, t=[0, 0, 0])

        for o in objects:
            try:
                shape = maya_utils.cmds.listRelatives(o, shapes=True)[0]
            except (TypeError, AttributeError):
                continue

            try:
                current_material = get_shaders_from_objects([o])[0]
            except IndexError:
                continue

            if current_material and "lambert" in current_material.lower():
                assign_shader(material, [o])

            try:
                maya_utils.cmds.setAttr("{}.aiSubdivType".format(shape), 1)
            except RuntimeError:
                pass
            else:
                maya_utils.cmds.setAttr("{}.aiSubdivIterations".format(shape), 2)

        camera = self.find_camera()
        for i in range(3):
            maya_utils.cmds.currentTime(1)

            print(f"Fit {len(objects)} objects")
            print(objects)

            bounding_box = maya_utils.cmds.exactWorldBoundingBox(objects)
            p1 = bounding_box[:3]
            p2 = bounding_box[3:]

            maya_utils.cmds.setAttr(
                "{}.ty".format(scale_controller), (p2[1] + p1[1]) / 2
            )

            y = camera_utils.fit_camera_to_objects(
                camera, objects, scaler, filling_score=self.filling_score.get() / 100
            )

            ratio = 0.5/y
            maya_utils.cmds.setAttr(
                "{}.ty".format(scale_controller), ratio * (p2[1] + p1[1]) / 2
            )

        self._maya_context._update_flow_data()

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()
