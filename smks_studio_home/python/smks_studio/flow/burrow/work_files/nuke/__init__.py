"""
Nuke Work classes
"""
import os
import contextlib
import os
import shutil
import tempfile
import time

from kabaret import flow

from smks_kabaret.flow import SmksRelative, SmksAction
from smks_kabaret.utils import copy_child, copy_param
from smks_kabaret.values.choices import SmksMultiChoice
from smks_studio.flow.common.action.nuke_client_actions import NukeContextTools
from smks_studio.flow.common.dispatcher import submit as dispatcher_submit
from smks_studio.flow.common.file.nuke import NukeScript
from smks_studio.flow.common.jobs.local_job import NukeLocalJob
from smks_studio.flow.common.jobs.worker.worker import FakeWorker
from smks_studio.flow.common.settings.project_settings import CompExtensionValue
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work, InitializeWorkAction
from smks_studio.utils.flow_utils import ActionMirror


class BuildNukeWorkJob(NukeLocalJob):
    _work = flow.Parent(2)

    update = flow.BoolParam().ui(editable=False)
    do_publish = flow.BoolParam().ui(editable=False)
    make_prod_ready = flow.BoolParam().ui(editable=False)
    publish_message = flow.Param().ui(editable=False)

    def get_nuke_exe(self):
        try:
            return self._work.file.nuke_edit._get_executable('')
        except:
            return super(BuildNukeWorkJob, self).get_nuke_exe()

    def title(self):
        return "Make {} Job".format(self._work.type_name())

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._work.build(self, worker)


class FakeNukeWorker(FakeWorker):
    pass


class UpdateNukeRenderNodeNamesAction(SmksAction):
    ICON = "update"
    _node_names_value = flow.Parent()

    def run(self, button):
        self._node_names_value.update_choices()


class ResetNukeRenderNodeNamesAction(flow.Action):
    _nrnnsv = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._nrnnsv.reset()


class AddNukeRenderNodeNameAction(flow.Action):
    _nrnnsv = flow.Parent()
    node_name = flow.SessionParam('')

    CANCEL = 'Cancel'
    ADD = 'Add'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.ADD]

    def run(self, button):
        if button == self.ADD:
            v = self.node_name.get().strip()
            if v:
                self._nrnnsv.add(v)
                self._nrnnsv.touch()
        return self.get_result()


class NukeRenderNodeNamesSettingsValue(flow.values.MultiChoiceValue):
    DEFAULT_EDITOR = "smks_multichoice"
    STRICT_CHOICES = False

    _work = flow.Parent(4)

    update_list = flow.Child(UpdateNukeRenderNodeNamesAction).ui(label="", tooltip="Update Write nodes from Nuke file")

    @classmethod
    def get_default(cls):
        return []

    def __init__(self, *args, **kwargs):
        super(NukeRenderNodeNamesSettingsValue, self).__init__(*args, **kwargs)
        self._choices = None
        self._last_update = 0

    def reset(self):
        self.set([])

    def choices(self):
        self.update_choices()
        return self._choices

    def update_choices(self):
        from smks_studio.utils.file import file_modification_date

        script = self._work.file_path()
        if file_modification_date(script) < self._last_update:
            return
        self._last_update = time.time()
        if os.path.isfile(script):
            script_tmp = os.path.join(tempfile.gettempdir(), os.path.basename(script))
            shutil.copy(script, script_tmp)  # I don't know why but the file is not always readable from nuke
            with open(script_tmp, 'rb') as fh:
                lines = fh.readlines()
            names = []
            store = False
            for line in lines:
                line = line.decode("latin-1")
                stripped = line.strip()
                if stripped.startswith('Write {'):
                    store = True
                    continue
                if stripped.startswith('name '):
                    if store:
                        names.append(stripped.split(' ', 1)[-1].strip())
                    store = False
            self._choices = names
            os.remove(script_tmp)
        else:
            self._choices = []
        self.touch()


class NukeRenderSettingsGroup(dispatcher_submit.DispatcherSettingsGroup):
    render_node_names = flow.Param(
        NukeRenderNodeNamesSettingsValue.get_default(),
        NukeRenderNodeNamesSettingsValue
    )
    all_in_one = flow.Param(False, dispatcher_submit.SettingValue).ui(editor="bool") \
        .ui(label="Render in One Job", tooltip="If checked, all write nodes will be "
                                               "processed in the same job. Otherwise one job "
                                               "per node will be submitted")

    def reset(self):
        self.render_node_names.set(NukeRenderNodeNamesSettingsValue.get_default())
        self.all_in_one.set(False)

    def check_parameters(self):
        if not self.render_node_names.get():
            raise RuntimeError("Please select at least one Render Node")

    def default_namespace(self):
        return "render"


class NukeJobSettingsGroup(dispatcher_submit.JobSettingsGroup):
    pool = copy_param(
        dispatcher_submit.JobSettingsGroup.pool,
        default_value=["nuke"]
    )
    paused = flow.Param(False, dispatcher_submit.PausedValue).ui(editor="bool")

    def __init__(self, parent, name):
        super(NukeJobSettingsGroup, self).__init__(parent, name)
        if self.pool.get() == "NONE" or self.pool.get() == "":
            self.pool.set("NUKE")

    def reset(self):
        super(NukeJobSettingsGroup, self).reset()
        self.pool.set('NUKE')

    def parameters(self):
        parameters = super(NukeJobSettingsGroup, self).parameters()
        return parameters

class GoToRenderSettingsAction(flow.Action):
    render = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self.render.submit.oid())


class ImageSettingsGroup(dispatcher_submit.ImageSettingsGroup):
    frame_rate = flow.Param('', dispatcher_submit.ImageSettingsGroup.frame_rate.related_type).ui(hidden=True)


class CompExtensionSettingsValue(dispatcher_submit.SettingValue, CompExtensionValue):

    def choices(self):
        return [''] + super(CompExtensionSettingsValue, self).choices()

    def get_default_value(self):
        return self.get_dispatcher_group().get_default_extension()


class CompSequenceSettings(dispatcher_submit.SequenceSettingsGroup):
    extension = flow.Param('', CompExtensionSettingsValue).ui(placeholder='Film settings by default')

    def parameters(self):
        return dict([
            (self.first.name(), self.first),
            (self.last.name(), self.last),
            (self.step.name(), self.step),
            (self.extension.name(), self.extension),
        ])


class CompSubmitAction(dispatcher_submit.SubmitRenderAction):
    """
This action send a Dispatcher Job configured for running a Nuke Rendering
You can change the following Job parameters:
 * Dispatcher Job Generic Parameters such as priority or Packet Size
 * Nuke Render Parameters, you can define which outputs must be rendered
 * Sequence Settings which override the shot info such as start and end frame
 * Image Settings which  override the sequence format such as the resolution
    """

    job_settings = flow.Child(NukeJobSettingsGroup)
    render_settings = flow.Child(NukeRenderSettingsGroup).ui(expanded=True)

    sequence_settings = flow.Child(CompSequenceSettings)
    image_settings = flow.Child(ImageSettingsGroup)

    def get_shot(self):
        return self._dispatcher_group.render.shot

    def get_montage(self):
        return self.get_shot().get_montage()

    @contextlib.contextmanager
    def configure_draft(self):
        current_job = self.job_settings.values()
        current_seq = self.sequence_settings.values()
        self.sequence_settings.step.set(int(self.sequence_settings.duration() * 0.1))
        self.job_settings.packet_size.set(1)
        error = None
        try:
            yield
        except Exception as e:
            error = e
        finally:
            self.job_settings.set_dict(current_job)
            self.sequence_settings.set_dict(current_seq)
        if error:
            raise error


class CompDispatcherGroup(dispatcher_submit.DispatcherSubmitGroup):
    _shot = flow.Parent(5)
    _task = flow.Parent(3)
    _work = flow.Parent()

    goto_settings = flow.Child(GoToRenderSettingsAction)
    submit = flow.Child(CompSubmitAction)

    def get_dept(self):
        return 'Comp'

    def get_settings(self):
        return self.submit

    def get_job_prefix(self):
        return ""

    def get_job_path(self):
        shot = self.get_entity()
        return [
            shot.get_film().name(),
            shot.get_sequence().name(),
            shot.name(),
            self.get_dept()
        ]

    def get_image_settings(self):
        return self._task.get_settings().image

    def get_settings_summary(self, settings_dict):
        if not settings_dict.get('render.render_node_names'):
            return '<font color=red>!!! MISSING WRITE NODE NAME !!!</font>'

    def get_setting_names_for_job_row(self):
        return ['version', 'render.render_node_names']

    def get_shot(self):
        return self._shot

    def get_task(self):
        return self._task

    def get_render_file_object(self):
        return self._work.file

    def get_render_folders(self):
        """
        :return: task, let's task manage render folders
        """
        return self._task

    def get_default_extension(self):
        return self._task.get_settings().compo_render.extension.get()

    def get_environment(self, scene_object):
        return scene_object.nuke_edit.get_environment()

    def get_project_path(self):
        return ''

    def get_on_render_start_callback_oid(self):
        return "{}/on_render_start".format(self._task.oid())

    def get_on_render_end_callback_oid(self):
        return "{}/on_render_end".format(self._task.oid())

    def _submit_job(
            self, dispatcher, project_name, project_tools_path, dept,
            scene_object, render_folders, settings_dict, environment,
            job_start_callback_oid, job_end_callback_oid, job_folder_path=None
    ):
        render_node_names = settings_dict['render.render_node_names']
        all_in_one = settings_dict['render.all_in_one']
        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']
        image_extension = settings_dict['sequence.extension']
        width = settings_dict['image.width']
        height = settings_dict['image.height']
        color_space = settings_dict['image.color_space']
        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']
        override_job_error_limit = settings_dict['job.override_error_limit']
        job_error_limit = settings_dict['job.error_limit']

        job_prefix = self.get_job_prefix()

        job_ids = dispatcher.submit_nuke_job(
            0, dept, project_tools_path, scene_object,
            render_folders, "",
            render_node_names=render_node_names, first=first,
            last=last, step=step, image_extension=image_extension,
            environment=environment, width=width, height=height,
            color_space=color_space, pools=pools,
            priority=priority, packet_size=packet_size,
            paused=paused, all_in_one=all_in_one,
            job_folder_path=job_folder_path,
            job_name_prefix=job_prefix, job_name_suffix="",
            job_start_callback_oid=job_start_callback_oid,
            job_end_callback_oid=job_end_callback_oid,
            override_job_error_limit=override_job_error_limit,
            job_error_limit=job_error_limit
        )
        self._task.inputs.touch()
        return job_ids


class SubmitCompRenderMirror(ActionMirror):
    _task = flow.Parent()

    def __init__(self, parent, name):
        super(SubmitCompRenderMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._task.dispatcher.submit)


class TemplatesChoices(SmksMultiChoice):
    _action = flow.Parent()

    def __init__(self, parent, name):
        super(TemplatesChoices, self).__init__(parent, name)
        self._choices = dict()

    def update_choices(self):
        self._choices = dict()
        raise RuntimeError("Deprecated, the template choices should be discussed")

    def unfiltered_choices(self):
        self.update_choices()
        return sorted(self._choices.keys())

    def get_template_file(self):
        if not self._action.get_shot().is_master_shot():
            return []
        self.update_choices()
        return [self._choices[template] for template in self.get()]


class InitializeNukeAction(InitializeWorkAction):
    _task = flow.Parent(3)

    # templates = flow.Param([], TemplatesChoices).ui(hidden=True)  # Maybe we need to implement it in another way

    def run(self, button):
        if button is self.CANCEL:
            return
        # templates = self.templates.get_template_file()
        # if templates:
        #     self._work.use_keyshot.set(False)
        #     for template in templates:
        #         self._task.inputs.add_input_from_file(template)
        return super(InitializeNukeAction, self).run(button)

    def get_shot(self):
        return self._task._shot


class NukeWork(Work):
    ICON = "nuke"
    NODE_MARGINS = (40, 60)

    initialize_action = flow.Child(InitializeNukeAction).ui(label="Initialize...")

    dispatcher = flow.Child(CompDispatcherGroup)  # type: CompDispatcherGroup
    dispatcher_submit = SmksRelative(default_type=flow.Action)

    tools = flow.Child(NukeContextTools).ui(hidden=True)

    def get_shot(self):
        return self.dispatcher.get_shot()

    def get_nuke_context(self):
        return self.tools

    def on_nuke_load(self):
        """
        Override this function to add start behavior when opening Maya
        """
        self._apply_open_hooks(work=self)
        try:
            self.get_task().update_flow_data_from_dcc()
        except AttributeError:
            self.logger.debug(
                "{} does not have update_flow_data_flow_dcc()".format(self.get_task())
            )

    def on_nuke_save(self):
        """
        Override this function to add start behavior when opening Maya
        """
        self._apply_save_hooks(work=self)
        try:
            self.get_task().update_flow_data_from_dcc()
        except AttributeError:
            self.logger.debug(
                "{} does not have update_flow_data_flow_dcc()".format(self.get_task())
            )

    def set_ocio_config(self, worker, nuke, image_settings):
        color_config = image_settings.get("ocio_config_file")
        print(image_settings)
        print("CONFIG", color_config)
        if not color_config or not os.path.exists(color_config):
            return

        nuke.root()["colorManagement"].setValue("OCIO")
        if not os.getenv("OCIO"):
            nuke.root()["OCIO_config"].setValue("custom")
            nuke.root()["customOCIOConfigPath"].setValue(color_config.replace('\\', '/'))

        worker.message("OCIO Config: %r %r" %
                       (image_settings.get("rendering_color_space"),
                        image_settings.get("monitor_color_space")))
        nuke.root()["workingSpaceLUT"].setValue(
            "ACES/" + image_settings.get("rendering_color_space"))
        nuke.root()["monitorLut"].setValue("ACES/" + image_settings.get("monitor_color_space"))
        nuke.root()["int8Lut"].setValue("Utility - sRGB - Texture")
        nuke.root()["int16Lut"].setValue("ACES/" + image_settings.get("rendering_color_space"))
        nuke.root()["floatLut"].setValue("ACES/" + image_settings.get("rendering_color_space"))

    def get_child_relative_oid(self, relation):
        if relation is NukeWork.dispatcher_submit:
            return self.dispatcher.submit.oid()
        return super(NukeWork, self).get_child_relative_oid(relation)

    def __init__(self, parent, name):
        super(NukeWork, self).__init__(parent, name)
        self.default_width = 80  # cannot get real width due to batch mode
        self.default_height = 80  # cannot get real height due to batch mode

    def on_prod_ready(self, file, *args, **kwargs):
        super(NukeWork, self).on_prod_ready(file)
        time.sleep(2)  # wait for script to be readable
        return dict(next_action=self.dispatcher.submit.oid())

    def pre_build_work(self):
        from smks_studio.flow.burrow.project.shot.comp import CompTask

        super(NukeWork, self).pre_build_work()
        # TODO: should be in a subclass of NukeWork (ShotNukeWork)
        try:
            keyshot = self._asset.get_keyshot()
        except RuntimeError as e:
            pass
        else:
            if keyshot and keyshot is not self.get_task().get_shot():
                keyshot_comp = keyshot.get_task_of_type(CompTask)
                keyshot_comp = keyshot_comp.default_work()
                if keyshot_comp:
                    self.main_source.set(keyshot_comp)

    def _injection_provider(self, slot_name, default_type):
        return NukeScript

    def get_build_work_job_type(self):
        return BuildNukeWorkJob

    def update_is_available(self):
        return True

    def create_read_nodes(self, worker, nuke, nodes, group_label, x, y, width, height, margins,
                          group_color=None, font_size=None):
        from smks_studio.utils import color

        backdrop = nuke.createNode('BackdropNode')
        backdrop['label'].setValue(group_label)
        backdrop['xpos'].setValue(x - margins[0] * 2)
        backdrop['ypos'].setValue(y)
        if font_size:
            backdrop['note_font_size'].setValue(font_size)
        if group_color:
            backdrop['tile_color'].setValue(color.hex_from_rgb(group_color))

        w = margins[0] * 4
        h = 0
        y = y + margins[1] + font_size
        for node in nodes:
            node['xpos'].setValue(x)
            node['ypos'].setValue(y)
            offset = (node.screenWidth() or width) + margins[0]
            x = x + offset
            w = w + offset
            h = max(height, (node.screenHeight() or height))
        backdrop['bdwidth'].setValue(w)
        backdrop['bdheight'].setValue(h + margins[1] * 2 + font_size)
        y = backdrop.ypos() + backdrop['bdheight'].getValue() + margins[1]
        return x, y


    def get_image_settings(self):
        print(self._asset, self._asset.get_settings(), self._asset.get_settings().image)
        return self._asset.get_settings().image.as_dict()

    def configure_nuke_script(self, worker):
        import nuke
        first, last = self._asset.montage.get_scene_range()
        image_settings = self.get_image_settings()
        root = nuke.root()

        project_format = '%s %s project_format' % (str(image_settings.get("width")), str(image_settings.get("height")))
        nuke.addFormat(project_format)
        root["format"].setValue("project_format")
        root["fps"].setValue(25)
        root["first_frame"].setValue(first)
        root["last_frame"].setValue(last)
        root["lock_range"].setValue(True)
        self.set_ocio_config(worker, nuke, image_settings)

        return first, last

    def build(self, job, worker):
        # do what you want to get the value of parameters:
        import nuke  # @UnresolvedImport
        import os

        super(NukeWork, self).build(job, worker)

        comp = self.file
        comp_script = comp.path().replace('\\', '/')
        is_update = job.update.get()
        main_source = self.main_source.get()
        main_source_path = ''
        main_read = None
        settings = self.get_task().get_settings_dict()

        worker.set_progress(0, 100, 'Initializing Compo.')

        if os.path.exists(comp_script) and is_update:
            nuke.scriptOpen(comp_script)
        else:
            if main_source:
                main_source_path = main_source.get_direct_read_path()
                if main_source_path.endswith('nk') and os.path.isfile(main_source_path):
                    nuke.scriptOpen(main_source_path)
                    main_name = os.path.basename(main_source.file_path()).split("-Compo")[0]
                    main_read = [node for node in nuke.allNodes("Read") if main_name in node["file"].getValue()]
                    main_read = main_read[-1] if main_read else None
                    if main_read:
                        main_read.setName("MainRead")
            try:
                os.makedirs(os.path.dirname(comp_script))
            except OSError:
                pass
            nuke.scriptSave(comp_script)

        first, last = self.configure_nuke_script(worker)
        nodes = dict()
        all_nodes = nuke.allNodes("Read")

        origin_pos = [0, 0]

        if all_nodes:
            origin_pos[0] = min(node['xpos'].getValue() for node in all_nodes) \
                            + self.default_width
            origin_pos[1] = max(node['ypos'].getValue() for node in all_nodes) \
                            + self.default_height * 2

        max_inputs = len(self._task.inputs)
        max_y = origin_pos[1]

        existing_nodes = dict()
        if is_update:
            for read_node in all_nodes:
                basename = os.path.splitext(os.path.basename(read_node['file'].getValue()))[0]
                existing_nodes[basename] = read_node

        if main_read:
            main_read['first'].setValue(first)
            main_read['last'].setValue(last)

        for i, input in enumerate(self._task.inputs.mapped_items()):
            job.set_progress(10 + (i / max_inputs) * 75, 100, "Handle input %s" % input.file_path())
            pos = list(origin_pos)
            if main_read and self._asset.name() in input.name():
                self._update_main_read(worker, main_read, input, is_update)
            else:
                if main_source_path and main_source_path == input.file_path():
                    continue
                created_nodes = self._ingest_input(worker, input, is_update, first, last, nodes, pos, existing_nodes)
                if not main_read and self._asset.name() in input.name():
                    main_read = [node for node in created_nodes if node.Class() == 'Read']
                    main_read = main_read[-1] if main_read else None

                all_nodes += created_nodes
            origin_pos[0] = max(origin_pos[0], pos[0]) + self.NODE_MARGINS[0]
            max_y = max(max_y, pos[1])
        nuke.scriptSaveAs(comp_script, overwrite=True)

        job.set_progress(70, 100, "Build Outputs")
        self.build_write_nodes(is_update, origin_pos, max_y, settings, worker)
        self.configure_read_nodes(main_read, is_update, origin_pos, max_y, worker)

        job.set_progress(75, 100, "Apply Init Hook")
        # Apply init hooks
        self._apply_init_hooks(work=self)

        job.set_progress(80, 100, "Saving")
        nuke.scriptSave(comp_script)
        if job.do_publish.get():
            job.set_progress(90, 100, "Publishing")
            self.file.do_publish(job.publish_message.get() or "Build Work", job.make_prod_ready.get())

    def build_write_nodes(self, is_update, origin_pos, max_y, settings, worker):
        """
        :param is_update:
        :param origin_pos:
        :param max_y:
        :param dict settings: settings dict, expected keys:
         * sequence.extension -> output format (png, exr, ...)
        :param smks_studio.flow.common.jobs.worker.worker.WorkerSession worker:
        """
        import nuke  # @UnresolvedImport

        from smks_studio.flow.common.dcc_scripts.nuke import utils, smks_nodes
        from smks_studio.flow.common.dcc_scripts.nuke.py_render.out_config import OutConfig

        write_node = None
        out_node = nuke.toNode("Out")
        out_dot = nuke.toNode("OutputDot")

        if not out_dot:
            out_dot = nuke.nodes.Dot(name="OutputDot")
            if out_node:
                input = out_node.input(0)
                if input:
                    out_dot.setInput(0, input)
                nuke.delete(out_node)
            else:
                visited = set()
                leafs = set()
                for node in nuke.allNodes("Shuffle") + nuke.allNodes("Read"):
                    utils.get_leafs(node, leafs, visited)

                out_node = [output for output in leafs if output.Class() != 'Read']
                out_node = out_node[-1] if out_node else None

                if out_node and out_node.Class() == 'Viewer':
                    for input in range(out_node.inputs()):
                        input = out_node.input(input)
                        if input:
                            out_node = input
                            break
                out_dot.setInput(0, out_node)

                if out_node:
                    max_y = out_node['ypos'].getValue() + self.NODE_MARGINS[1] * 4
                    origin_pos[0] = out_node['xpos'].getValue()

                    print(max_y, origin_pos)

                    out_dot['xpos'].setValue(origin_pos[0])
                    out_dot['ypos'].setValue(max_y)

        if not nuke.toNode("Output"):
            worker.message("Making Output")
            write_node = nuke.nodes.Write(name="Output")
            smks_nodes.configure_write_node(write_node)
            print(settings)
            config = OutConfig.get_config(settings.get("sequence.extension"))
            config.apply(write_node)

            write_node.setInput(0, out_dot)

            write_node['ypos'].setValue(max_y + self.NODE_MARGINS[0] * 6)
            write_node['xpos'].setValue(origin_pos[0] - 50)
            worker.message("Making Output x: %s, y: %s" % (write_node['xpos'], write_node['ypos']))
        else:
            worker.message("Output already exists")

        write_node = nuke.toNode("OutputEXR")
        if not write_node:
            worker.message("Making OutputEXR")
            colorspace = nuke.nodes.Colorspace(name="ColorspaceREC709")
            colorspace["channels"].setValue("rgb")

            utils.set_enum_value(colorspace["colorspace_in"], "linear")
            utils.set_enum_value(colorspace["colorspace_out"], "rec709")

            colorspace.setInput(0, out_dot)

            write_node = nuke.nodes.Write(name="OutputEXR")
            write_node.setInput(0, colorspace)

            colorspace['ypos'].setValue(max_y + self.NODE_MARGINS[0] * 4)
            colorspace['xpos'].setValue(origin_pos[0] + 150)

            write_node['ypos'].setValue(max_y + self.NODE_MARGINS[0] * 6)
            write_node['xpos'].setValue(origin_pos[0] + 150)
            worker.message("Making OutputEXR x: %s, y: %s" % (write_node['xpos'], write_node['ypos']))
        else:
            worker.message("OutputEXR already exists")

        smks_nodes.configure_write_node(write_node)
        write_node["file_type"].setValue("exr")
        write_node["channels"].setValue("rgba")
        utils.set_enum_value(write_node["colorspace"], "linear")
        write_node["compression"].setValue("none")

        max_y = max(max_y, write_node['ypos'].getValue())

        if write_node:
            v = nuke.allNodes("Viewer")
            v = v[0] if v else nuke.nodes.Viewer(name="Viewer")
            v.setInput(0, write_node)
            v['ypos'].setValue(max_y + self.NODE_MARGINS[0] * 8)

    def configure_read_nodes(self, main_read, is_update, origin_pos, max_y, worker):
        from smks_studio.flow.common.dcc_scripts.nuke.utils import backdrop_children
        import nuke  # @UnresolvedImport

        for backdrop in nuke.allNodes("BackdropNode"):
            label = backdrop["label"].getValue().lower()
            if "main" in label and "connect" in label:
                backdrop.setName("MainConnect")

            name = backdrop.name().lower()
            if "main" in name and "connect" in name:
                for child in backdrop_children(backdrop):
                    print(main_read, backdrop, label, child.name())
                    try:
                        child.setInput(0, main_read)
                    except Exception as e:
                        worker.warning("Cannot connect %r with %r (%s)" % (main_read, child, e))

    def get_read_file_patterns(self, input, messager):
        from smks_studio.utils.file import get_nuke_sequence_pattern
        result = dict()
        products = input.folder.products()

        for product in products.values():
            messager(str(product))
            frame_path = product[1]
            pattern = get_nuke_sequence_pattern(frame_path)
            name = product[0].split('.', 1)[0]
            result[name] = result.get(name, []) + [pattern]
        return result

    def _update_main_read(self, worker, main_read, input, is_update):
        import nuke
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput, VersionableInput
        from smks_studio.flow.supa_nexus.dpa.file.product import BaseProduct
        from smks_studio.flow.burrow.products.images.render import RenderProduct

        enabled = input.enabled.get()
        if isinstance(input, ProductRefInput):
            input = input.product.get()

        if isinstance(input, BaseProduct) or isinstance(input, VersionableInput):
            if enabled and isinstance(input, RenderProduct):
                worker.message("Computing %r" % input)
                read_file_patterns = self.get_read_file_patterns(input, worker.message)
                for key, patterns in read_file_patterns.items():
                    for pattern in patterns:
                        pattern = pattern.replace('\\', '/')
                        worker.message("Add Read Node %r" % pattern)
                        main_name = os.path.basename(main_read["file"].getValue()).split('.', 1)[0].replace('_', ' ')
                        main_read['file'].setValue(pattern)
                        for backdrop in nuke.allNodes("BackdropNode"):
                            if main_name in backdrop["label"].getValue():
                                backdrop["label"].setValue(os.path.basename(pattern).split('.', 1)[0].replace('_', ' '))
                        break

    def _ingest_input(self, worker, input, is_update, first_frame, last_frame, nodes, origin_pos, existing_nodes):
        import nuke
        from smks_studio.flow.common.dcc_scripts.nuke import utils
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput, VersionableInput
        from smks_studio.flow.supa_nexus.dpa.file.product import BaseProduct
        from smks_studio.flow.burrow.products.images.render import RenderProduct

        input_path = input.file_path()
        enabled = input.enabled.get()

        if isinstance(input, ProductRefInput):
            input = input.product.get()

        result = []

        if input_path.endswith('.nk') and input:
            if not is_update:
                return utils.import_file(input_path, messager=worker.message)

        if isinstance(input, BaseProduct) or isinstance(input, VersionableInput):
            if enabled and isinstance(input, RenderProduct):
                worker.message("Computing %r" % input)
                basename = os.path.splitext(os.path.basename(input.file_path()))
                if basename in existing_nodes:
                    worker.message("\tAlready exists. Skip.")
                    return
                read_file_patterns = self.get_read_file_patterns(input, worker.message)
                for key, patterns in read_file_patterns.items():
                    created_nodes = []
                    for pattern in patterns:
                        pattern = pattern.replace('\\', '/')
                        worker.message("Add Read Node %r" % pattern)
                        r = nuke.nodes.Read(file=pattern)
                        r['first'].setValue(first_frame)
                        r['last'].setValue(last_frame)
                        created_nodes.append(r)
                        result.append(r)
                    nodes[key] = created_nodes
        x, y = origin_pos[0], origin_pos[1]

        font_size = 32
        for i, item in enumerate(nodes.items()):
            key, nodes_list = item
            x = origin_pos[0]
            key = key.replace('_', ' ')
            r, g, b = 20, 30, 125
            if len(key) > 3:
                r, g, b = 30 + ord(key[-1]) * 2 % 150, \
                          60 + ord(key[i - 4]) * 3 % 150, \
                          90 + ord(key[i - 6]) * 4 % 150

            x, y = self.create_read_nodes(worker, nuke, nodes_list, key, x, y,
                                          self.default_width, self.default_height,
                                          self.NODE_MARGINS,
                                          (r, g, b), font_size)
        origin_pos[0], origin_pos[1] = x, y
        return result
