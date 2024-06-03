"""
Synopsis:
    Subclass the DispatcherSubmitGroup() class and add settings to it.
    The settgins must be a subclass of SubmitSettings() (or at least
    have a as_dict() method)

    Implement all the needed methods in your DispatcherSubmitGroup() subclass:
        get_settings(), get_entity(), get_render_file_object(), get_output_folder_object(),
        get_dept(), and _submit_job()
    The _submit_job must use the dispatcher passed as argument to submit a job
    and return the jobId.

See an example in the Lighting Render task...
"""

import contextlib
import getpass
import logging

import time
import traceback

from kabaret import flow as flow

from smks_kabaret.flow import SmksAction, SmksObject
from smks_kabaret.utils import copy_child, copy_param
from smks_studio.flow.common.file.versioning import VersionChoice
from smks_studio.utils.html_parse import warning_message

from .. import Dispatcher_MIXIN
from ..jobs import DispatcherJobs


class UseDefaultValueAction(SmksAction):
    _value = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(UseDefaultValueAction, self).__init__(*args, **kwargs)

    # def allow_context(self, context):
    #     allowed = super(UseDefaultValueAction, self).allow_context()
    #     return allowed and self._value.has_default()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._value.do_use_default()


class SettingValue(flow.values.Value):
    """
    Dispatcher job settings value which can return a non-hardcoded default value 
    TODO: move some behaviors (default value) into parent
    """
    _parent = flow.Parent()

    use_default = flow.Child(UseDefaultValueAction)

    def get_dispatcher_group(self):
        return self._parent.get_dispatcher_group()

    def do_use_default(self):
        self.set(self._default_value)

    def get_default_value(self):
        """
        :return: the value to use when the field is empty, override this if you
        need to compute/retrieve the default value from other objects
        """
        return self._default_value
    
    def _fill_ui(self, ui):
        super()._fill_ui(ui)
        placeholder = ui.get("placeholder")
        if placeholder:
            ui["placeholder"] = "{} ({})".format(placeholder, self.get_default_value())
        else:
            ui["placeholder"] = "{} by default".format(self.get_default_value())

    def resolved(self):
        v = self.get()
        if v is None or v == "":
            return self.get_default_value()
        return v


class SettingChoiceValue(flow.values.ChoiceValue):
    """
    Dispatcher job settings choice value 
    which can return a non-hardcoded default value 
    TODO: move some behaviors (default value) into parent
    """
    _parent = flow.Parent()

    use_default = flow.Child(UseDefaultValueAction)

    def get_dispatcher_group(self):
        return self._parent.get_dispatcher_group()

    def do_use_default(self):
        self.set(self._default_value)

    def get_default_value(self):
        """
        :return: the value to use when the field is empty, override this if you
        need to compute/retrieve the default value from other objects
        """
        return self._default_value

    def _fill_ui(self, ui):
        super()._fill_ui(ui)
        placeholder = ui.get("placeholder")
        if placeholder:
            ui["placeholder"] = "{} ({})".format(placeholder, self.get_default_value())
        else:
            ui["placeholder"] = "{} by default".format(self.get_default_value())

    def resolved(self):
        v = self.get()
        if v is None or v == "":
            return self.get_default_value()
        return v


class PriorityValue(SettingValue):
    pass


class PacketSizeValue(SettingValue):
    pass


class ErrorLimitValue(SettingValue):
    pass


class PausedValue(SettingValue):
    DEFAULT_EDITOR = "bool"


class ImageSettingsValue(SettingValue):
    """
    Base class for value depending on image settings
    """
    _parent = flow.Parent()

    def get_image_settings(self):
        return self._parent.get_dispatcher_group().get_image_settings()

    def get_image_setting(self, image_settings):
        raise NotImplementedError()

    def get_default_value(self):
        return self.get_image_setting(self.get_image_settings())


class FrameRateValue(ImageSettingsValue):

    def get_image_setting(self, image_settings):
        return image_settings.frame_rate.get()


class ColorSpaceValue(SettingChoiceValue):

    def choices(self):
        image_settings = self.get_image_settings()
        return [""] + image_settings.color_space.rendering_space.choices()

    def get_image_settings(self):
        return self._parent.get_dispatcher_group().get_image_settings()

    def get_default_value(self):
        return self.get_image_setting(self.get_image_settings())

    def get_image_setting(self, image_settings):
        """
        Get the active rendering_space
        :param image_settings: Image
        :return: Return the rendering color space of the image_settings settings if the color_space is active
        """
        if not hasattr(image_settings.color_space, "active"):
            return ""

        return image_settings.color_space.rendering_space.get() if image_settings.color_space.active.get() else ""


class WidthValue(ImageSettingsValue):

    def get_image_setting(self, image_settings):
        return image_settings.width.get()


class HeightValue(ImageSettingsValue):

    def get_image_setting(self, image_settings):
        return image_settings.height.get()


class MontageValue(SettingValue):

    def get_montage(self):
        return self.get_dispatcher_group().get_montage()

    def get_entity_settings(self):
        return self.get_dispatcher_group().get_entity_settings()

    def get_montage_value(self, montage):
        raise NotImplementedError()

    def get_default_value(self):
        return self.get_montage_value(self.get_montage())


class FirstFrameValue(MontageValue):

    def get_montage_value(self, montage):
        if not montage:
            return 1
        try:
            return montage.get_render_range()[0]
        except AttributeError:
            return montage.first.get()


class LastFrameValue(MontageValue):

    def get_montage_value(self, montage):
        if not montage:
            return 100
        try:
            return montage.get_render_range()[1]
        except AttributeError:
            return montage.last.get()


class StepFrameValue(MontageValue):

    def get_montage_value(self, montage):
        return 1


class CustomFramesValue(MontageValue):

    def get_montage_value(self, montage):
        return ""

    def _fill_ui(self, ui):
        ui["placeholder"] = 'Override frames, ex: 1,5,10'

    def resolved(self):
        frames = super(CustomFramesValue, self).resolved()
        if isinstance(frames, (list, tuple)):
            return ','.join([str(frame) for frame in frames])
        return frames


class UpdatePoolsAction(SmksAction):
    ICON = "update"
    _pool_value = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._pool_value.update_pool_list()


class PoolValue(flow.values.MultiChoiceValue):
    """
    Which machines pool will render the job
    According to the dispatcher, we can define many pools or not
    """
    STRICT_CHOICES = False
    POOL_LIST = None

    update = flow.Child(UpdatePoolsAction).ui(label="", tooltip="Update pools from dispatcher")

    def __init__(self, parent, value):
        from ..deadline import Deadline

        super().__init__(parent, value)
        dispatcher = self.root().project().dispatcher()
        if isinstance(dispatcher, Deadline):
            PoolValue.DEFAULT_EDITOR = "choice"
        if not self.get() or self.get().lower() == "none":
            self.set(self._default_value)

    def _fill_ui(self, ui):
        from ..deadline import Deadline

        dispatcher = self.root().project().dispatcher()
        if isinstance(dispatcher, Deadline):
            ui["editor_type"] = "choice"

    def get(self):
        value = super().get()
        if PoolValue.DEFAULT_EDITOR == "choice":
            if isinstance(value, list):
                return value[0]
            else:
                return value
        else:
            if not isinstance(value, list):
                return [value]
            else:
                return value
        return value

    def update_pool_list(self):
        dispatcher = self.root().project().dispatcher()
        self.__class__.POOL_LIST = dispatcher.fetch_pools(True)

    def choices(self):
        if not self.__class__.POOL_LIST:
            dispatcher = self.root().project().dispatcher()
            self.__class__.POOL_LIST = dispatcher.fetch_pools(False)
        return self.__class__.POOL_LIST

    def resolved(self):
        return self.get()


class SubmitVersion(VersionChoice):
    """
    Value to indicate which version will be rendered
    """
    _parent = flow.Parent()

    def get_versionable(self):
        return self.get_dispatcher_group().get_render_file_object()

    def get_dispatcher_group(self):
        return self._parent.get_dispatcher_group()

    def set_new_version(self):
        self.reset()

    def resolved(self):
        version = self.get_version()
        if version and version not in self._versions:
            # if new version it will be added with the submission
            self._versions.insert(0, version)
        return version


class DispatcherSettingsGroup(SmksObject):
    """
    Section of job parameters
    Any subclass should have a list of `SettingValue`
    """
    ICON = "settings"

    _parent = flow.Parent()

    def __init__(self, parent, name):
        super(DispatcherSettingsGroup, self).__init__(parent, name)
        self._parameters = dict()

    def get_dispatcher_group(self):
        return self._parent.get_dispatcher_group()

    def parameters(self):
        """ Returns a dict of (parameter name, SettingValue) """
        self.logger.debug(
            "parameters() not implemented, listing all parameters by default"
        )
        parameters = dict()
        for rel in self._mng.relations():
            if isinstance(rel, flow.Param):
                parameters[rel.name] = getattr(self, rel.name)
        return parameters

    def reset(self):
        if not self._parameters:
            self._parameters = self.parameters()
        for value in self._parameters.values():  # type: SettingValue
            value.do_use_default()

    def default_namespace(self):
        """
        :return: default namespace to add into keys when computing as_dict()
        """
        return ""

    def check_parameters(self):
        """
        raise an error if a parameters is not correctly filled
        """
        pass

    def as_dict(self, namespace=None):
        if not self._parameters:
            self._parameters = self.parameters()
        namespace = namespace if namespace is not None else self.default_namespace()
        if namespace:
            namespace = namespace + '.'
        result = dict()
        for key, value in self._parameters.items():
            try:
                result[namespace+key] = value.resolved()
            except AttributeError:
                result[namespace+key] = value.get()
        return result

    def set_dict(self, dict_):
        for param, value in dict_.items():
            param = param.rsplit('.', 1)[-1]
            setattr(self, param, value)


class ImageSettingsGroup(DispatcherSettingsGroup):
    """
    Image format settings
    """
    width = flow.Param("", WidthValue).ui(placeholder="Film resolution by default")
    height = flow.Param("", HeightValue).ui(placeholder="Film resolution by default")
    frame_rate = flow.Param("", FrameRateValue).ui(placeholder="Film fps by default")
    color_space = flow.Param("", ColorSpaceValue).ui(placeholder="Film color space by default")

    def default_namespace(self):
        return "image"


class FileFormatValue(SettingChoiceValue):

    def choices(self):
        from smks_studio.flow.common.settings.image import ImageExtensionValue
        return [""] + ImageExtensionValue.CHOICES

    def get_default_value(self):
        return self.get_dispatcher_group().get_default_extension()


class SequenceSettingsGroup(DispatcherSettingsGroup):
    """
    Montage settings
    """
    ICON = "sequence"

    first = flow.Param("", FirstFrameValue).ui(placeholder="Montage settings by default")
    last = flow.Param("", LastFrameValue).ui(placeholder="Montage settings by default")
    step = flow.Param(1, StepFrameValue)
    custom_frames = flow.Param("", CustomFramesValue)

    def default_namespace(self):
        return "sequence"

    def duration(self):
        return int(self.last.resolved()) - int(self.first.resolved())


class JobSettingsGroup(DispatcherSettingsGroup):
    """
    Settings which indicate to the dispatcher how to manage the job
    """

    pool = flow.Param(["ARNOLD"], PoolValue)
    priority = flow.Param(1, PriorityValue)
    packet_size = flow.Param(5, PacketSizeValue)
    override_error_limit = flow.BoolParam(True)
    error_limit = flow.Param(40, ErrorLimitValue)
    paused = flow.Param(True, PausedValue).ui(editor="bool")

    def default_namespace(self):
        return "job"

    def parameters(self):
        return dict([
            (self.pool.name(), self.pool),
            (self.priority.name(), self.priority),
            (self.packet_size.name(), self.packet_size),
            (self.override_error_limit.name(), self.override_error_limit),
            (self.error_limit.name(), self.error_limit),
            (self.paused.name(), self.paused)
        ])


class RenderJobSettingsGroup(JobSettingsGroup):
    pool = copy_param(JobSettingsGroup.pool, default_value=["ARNOLD"])

    check_frames_job = flow.Param(True, SettingValue).ui(
        editor="bool",
        tooltip="Create an additional job with only the first, middle and last frame with a high priority."
    )

    def parameters(self):
        return dict([
            (self.pool.name(), self.pool),
            (self.priority.name(), self.priority),
            (self.packet_size.name(), self.packet_size),
            (self.paused.name(), self.paused),
            (self.override_error_limit.name(), self.override_error_limit),
            (self.error_limit.name(), self.error_limit),
            (self.check_frames_job.name(), self.check_frames_job)
        ])



class ResetAllSettingsAction(SmksAction):
    _settings = flow.Parent()

    DEFAULT_MESSAGE = warning_message("<b>Confirm ?<b>")
    CANCEL, OK = "Finally... Let it as it is...", "DO IT !!"

    def run(self, button):
        if button == self.CANCEL:
            return
        self._settings.reset()


class OpenDispatcher(SmksAction):
    CANCEL, OK = "Nope", "Open Dispatcher"
    DEFAULT_MESSAGE = "Jobs has been submitted." \
                      "Do you want to Open the Dispatcher to check your jobs ?"

    def get_buttons(self):
        from smks_studio.utils import color
        dispatcher = self.root().project().dispatcher()

        return [
            self.make_button(
                run_oid="", button_text=self.CANCEL, button_background=color.GRAY_BUTTON_COLOR,
            ),
            self.make_button(
                button_text=self.OK, button_icon=("icons.flow", dispatcher.ICON),
            )
        ]

    def run(self, button):
        if button == self.CANCEL:
            return
        dispatcher = self.root().project().dispatcher()
        try:
            return dispatcher.open_monitor.run("")
        except AttributeError:
            return dispatcher.open_console.run("")


class DoPublishValue(flow.values.BoolValue):
    _work = flow.Parent(3)
    _submit_group = flow.Parent(2)  # type: DispatcherSubmitGroup

    def get_render_file_object(self):
        return self._submit_group.get_render_file_object()

    def get(self):
        vs_system = self.root().project().versioning_system()
        render_file = self._submit_group.get_render_file_object()
        if not render_file.can_publish()[0] and vs_system.is_validated(render_file):
            return False
        return super(DoPublishValue, self).get()

    def _fill_ui(self, ui):
        vs_system = self.root().project().versioning_system()
        render_file = self._submit_group.get_render_file_object()

        ui["tooltip"] = "Publish and validate {} last save before submitting".format(render_file.path_basename())
        if not render_file.can_publish()[0] and vs_system.is_validated(render_file):
            ui["editable"] = False
            ui["tooltip"] += "\nIt's already published and validated"


class SubmitAction(Dispatcher_MIXIN, SmksAction):
    """
    Base class for submitting a dispatcher job. It should contain the job
    settings and implement the configure_draft method.
    the run will call the do_submit() method of the parent
    (normally a DispatcherSubmitGroup) with the a the settings gathered into
    a dict
    """
    _dispatcher_group = flow.Parent()  # type: DispatcherSubmitGroup
    _open_dispatcher = flow.Child(OpenDispatcher)

    DEFAULT_MESSAGE = "Submit a job to the dispatcher"
    CANCEL, OK, DRAFT = "Cancel", "Submit", "Submit Draft"

    def get_dispatcher_group(self):
        """
        :rtype: DispatcherSubmitGroup
        """
        return self._dispatcher_group

    @property
    def logger(self):
        if not self._logger:
            self._logger = logging.getLogger(
                "kabaret.smks_studio.dispatcher"
            )
        return self._logger

    def get_buttons(self):
        self.message.set('Submit a render job to {}:'.format(self.get_dispatcher().name()))
        return [self.CANCEL, self.OK]

    def reset(self):
        """
        Must be implemented to make all setting value use the default.
        """
        raise NotImplementedError()

    def as_dict(self):
        """
        return a dict with all settings, each SettingsGroup provide
        parameters with key like "<namespace>.<param_name>".
        :rtype: dict
        """
        parameters = dict()
        for rel in self._mng.relations():
            if rel.related_type and isinstance(rel, flow.Child) \
                    and issubclass(rel.related_type, DispatcherSettingsGroup):
                settings = getattr(self, rel.name)  # type: DispatcherSettingsGroup
                parameters.update(settings.as_dict())
            elif isinstance(rel, flow.Param):
                try:
                    parameters[rel.name] = getattr(self, rel.name).resolved()
                except AttributeError:
                    parameters[rel.name] = getattr(self, rel.name).get()
        return parameters

    @contextlib.contextmanager
    def configure_draft(self):
        """
        Must be implemented to configure job with draft parameter and after yield reset original parameters
        """
        raise NotImplementedError()

    def handle_submitted_job(self, jobs_id):
        job_paths = self._dispatcher_group.get_dispatcher().get_jobs_paths(jobs_id)
        dispatcher = self.root().project().dispatcher()
        try:
            open_dispatcher = dispatcher.open_monitor
        except AttributeError:
            open_dispatcher = dispatcher.open_console

        self.logger.debug("Jobs submitted: {}".format(job_paths))
        job_paths = [path.rsplit('/', 1)[-1] for path in job_paths]
        if ')' in job_paths[0]:
            job_paths = [
                "{}) <font style=\"font-size:10pt;\"><b>{}</b></font>".format(*path.rsplit(')', 1))
                for path in job_paths
            ]
        else:
            job_paths = [
                "<font style=\"font-size:10pt;\"><b>{}</b></font>".format(path)
                for path in job_paths
            ]
        jobs_string = "<ul style=\"color: #a4e4bb;\">{}</ul>".format(
            "".join("<li style=\"margin-bottom:20px;\">{}</li>".format(path) for path in job_paths)
        )
        self.logger.info(
            "Following jobs has been submitted:\n{}\naction_oid:{}".format(
                jobs_string, open_dispatcher.oid()
            )
        )

        # update prod tracker status
        try:
            task = self.get_dispatcher_group().get_task()
        except NotImplementedError:
            task = None
        tracker_task = task.task_tracker.get_tracked_tasks()[-1]
        tracker_task.publish_status(
            self.root().project().admin.task_statuses.to_render.get().upper()
        )

    def process(self, button):
        try:
            if button == self.DRAFT:
                with self.configure_draft():
                    job_ids = self._dispatcher_group.do_submit()
            else:
                job_ids = self._dispatcher_group.do_submit()
        except RuntimeError as e:
            import traceback
            traceback.print_exc()
            self.logger.error("{}\nNothing has been submitted !".format(e))
            return
        self._dispatcher_group.jobs.touch()
        if job_ids:
            self.handle_submitted_job(job_ids)
        else:
            self.logger.info(
                "Nothing submitted\nprogress:100"
            )
            self.logger.error("Nothing has been submitted !")

    def run(self, button):
        import threading
        if button == self.CANCEL:
            return

        threading.Thread(target=self.process, args=[button]).start()
        self.logger.info(
            "Start submitting\nprogress:0"
        )

class SubmitRenderAction(SubmitAction):
    """
    Base class for submitting a render job to the dispatcher.
    In addition to the SubmitAction, it allow to publish and validate the
    work file before submitting (for now, we render only the valid version) and
    also allow to get the previous rendered images as a base of the new render
    folder.
    the _submit_job() method of the parent should handle the "inherit_previous_render"
    key of settings dict.
    """

    inherit_previous_render = flow.Param(False).ui(
        editor="bool",
        tooltip="If ON, the previous rendered images will be copied "
                "in the new folder version before rendering"
    )
    publish_n_validate = flow.BoolParam(True, DoPublishValue)  # type: DoPublishValue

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
        return super(SubmitRenderAction, self).run(button)

    def check_parameters(self):
        errors = []
        for rel in self._mng.relations():
            if isinstance(rel, flow.Child) and issubclass(rel.related_type, DispatcherSettingsGroup):
                try:
                    rel.get_related(self).check_parameters()
                except Exception as e:
                    errors.append(str(e))
        if errors:
            raise RuntimeError('\n'.join(errors))

    def as_dict(self):
        settings_dict = super().as_dict()
        settings_dict["inherit_previous_render"] = self.inherit_previous_render.get()
        settings_dict["publish_n_validate"] = self.publish_n_validate.get()
        settings_dict["version"] = ""  # retro compatibility
        return settings_dict


class DispatcherSubmitGroup(SmksObject, Dispatcher_MIXIN):
    jobs = flow.Child(DispatcherJobs)

    def get_project_name(self):
        return self.root().project().name()

    def get_project_tools_path(self):
        return self.root().project().get_tools_path()

    def get_image_settings(self):
        raise NotImplementedError()

    def get_settings(self):
        """
        :rtype: DispatcherSettingsGroup
        """
        raise NotImplementedError()

    def get_environment(self, scene_object):
        raise NotImplementedError()

    def get_settings_summary(self, settings_dic):
        """
        Override to return html text depicting the current state of the settings.
        Default is to return None.
        """
        return None

    def get_setting_names_for_job_row(self):
        """
        Must return the list of settings keys in self.settings.as_dict() to
        display in the job map.
        """
        return []

    def get_entity(self):
        """
        Must return the instance of the Shot owning the task to render.
        """
        return self.get_task().get_entity()

    def get_task(self):
        """
        Must return the instance of the Task owning the file to render.
        """
        raise NotImplementedError()

    def get_montage(self):
        return self.get_entity().get_montage()

    def get_entity_settings(self):
        return self.get_entity().get_settings()

    def get_render_file_object(self):
        """
        Must return an instance of the ReversionedFile to render.
        """
        raise NotImplementedError()

    def get_vrak_object(self):
        """
        Must return an instance of the VrakStage to use for render.
        Not all job will need this, so default is to return None.
        """
        return None

    def get_render_folders(self):
        """
        :return: a kabaret Object which manage render folders, this object
        should have get_folder(basename, create) method to return the folder object
        in which we will render.
        """
        raise NotImplementedError()

    def get_dept(self):
        """
        Must return the departement owning the job (a string).
        """
        raise NotImplementedError()

    def get_default_extension(self):
        """
        Must return the default extension for rendered files.
        (Used only when using a ExtensionValue in the settings)
        """
        raise NotImplementedError()

    def get_on_render_start_callback_oid(self):
        """
        Must return the callback oid launched when render starts
        :return: callback oid
        :rtype: str
        """
        self.logger.debug("No render start callback given")
        return ""

    def get_on_render_end_callback_oid(self):
        """
        Return the callback oid launched when render ends
        :return: callback oid
        :rtype: str
        """
        self.logger.debug("No render end callback given")
        return ""

    def get_job_prefix(self):
        return "{} / ".format(
            self.root().project().name()
        )

    def get_job_path(self):
        """
        :return: list of string representing the job path in the dispatcher
        for deadline, there is no hierarchy for know, so the path is concatenated
        """
        return []

    def do_submit(self):
        dispatcher = self.get_dispatcher()
        project_name = self.get_project_name()
        project_tools_path = self.get_project_tools_path()
        dept = self.get_dept()
        scene_object = self.get_render_file_object()
        render_folders = self.get_render_folders()
        job_folder_path = self.get_job_path()
        settings = self.get_settings().as_dict()
        environment = self.get_environment(scene_object)

        if isinstance(environment, list):
            environment = environment[0]

        job_start_callback_oid = self.get_on_render_start_callback_oid()
        job_end_callback_oid = self.get_on_render_end_callback_oid()
        job_ids = self._submit_job(
            dispatcher, project_name, project_tools_path, dept,
            scene_object, render_folders, settings, environment,
            job_start_callback_oid, job_end_callback_oid,
            job_folder_path=job_folder_path
        )

        project = self.root().project()
        try:
            render_task_id = self.get_task().get_prod_tracker_render_id()
            prod_tracker = project.production_tracker_client()
            task_statuses = project.admin.task_statuses

            prod_tracker.post_task_comment(
                render_task_id,
                "Submit Render from {}".format(self.root().session().cmds.Flow.current_user()["account_name"]),
                status=task_statuses.to_render.get()
            )
        except RuntimeError as e:
            self.logger.warning(
                "Cannot update prod tracker:\n{}".format(e)
            )

        for job_id in job_ids:
            job = self.jobs.add(job_id)
            job.configure(job_id, settings, environment)
        return job_ids

    def _submit_job(
            self, dispatcher, project_name, project_tools_path, dept,
            scene_object, render_folders, settings_dict, environment,
            job_start_callback_oid, job_end_callback_oid, job_folder_path=None
    ):
        """
        main method called by SubmitAction to ask the dispatcher to create
        a new job.
        It must use settings_dict content which is provided by
        DispatcherSettingsGroup.as_dict (settings group returned by get_settings())
        Also, implemented dispatchers should have a submit method corresponding to
        the job type, e.g. `dispatcher.submit_blender_render_job(...)`

        :param smks_studio.flow.common.dispatcher.Dispatcher dispatcher: configured dispatcher
        :param project_name:
        :param project_tools_path: obsolete
        :param dept: lighting, animation, compo...
        :param scene_object: work file
        :param render_folders: the folder provided by get_render_folders, may have a
        get_folder(basename, create) method which give the folder in which we render.
        :param dict settings_dict:
        :param smks_studio.flow.common.action.environment.Environment environment:
        environment which will be used to configure the render environment
        previous version before rendering, useful to render only specific frames
        :param job_start_callback_oid: oid of the method which will be called when the
        job starts
        :param job_end_callback_oid: oid of the method which will be called when the
        job ends
        :return: new jobs ids
        """
        raise NotImplementedError()
