'''


    Synopsis:
        Subclass the DispatcherSubmitGroup() class and add settings to it.
        The settgins must be a subclass of SubmitSettings() (or at least
        have a as_dict() method)

        Implement all the needed methods in your DispatcherSubmitGroup() subclass:
            get_settings(), get_shot(), get_render_file_object(), get_output_folder_object(),
            get_dept(), and _submit_job()
        The _submit_job must use the dispatcher passed as argument to submit a job
        and return the jobId.

    See an example in the Lighting Render task...

'''
import contextlib
import getpass
import os
# lib imports
import time

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksAction
from smks_kabaret.flow import VirtualChild
from smks_studio.flow.common.action.environment import Environment
from smks_studio.flow.common.file.versioning import VersionChoice


class Dispatcher_MIXIN(object):

    def __init__(self, *args, **kwargs):
        super(Dispatcher_MIXIN, self).__init__(*args, **kwargs)
        self._icon = ""
        self._dispatcher = None

    def get_dispatcher(self):
        if not self._dispatcher:
            self._dispatcher = self.root().project().dispatcher()
        return self._dispatcher

    def _fill_ui(self, ui):
        super(Dispatcher_MIXIN, self)._fill_ui(ui)
        if not self._icon:
            self._icon = self.get_dispatcher().ICON
        ui["icon"] = self._icon


#
#    SETTING VALUE (value that have a default and can reset)
#
class UseDefaultValueAction(SmksAction):
    _value = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(UseDefaultValueAction, self).__init__(*args, **kwargs)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._value.do_use_default()


class SetDefaultValueAction(SmksAction):
    _value = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(SetDefaultValueAction, self).__init__(*args, **kwargs)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._value.do_set_default()


class SettingValue(flow.values.Value):
    _parent = flow.Parent()

    use_default = flow.Child(UseDefaultValueAction)

    def reset(self):
        self.do_use_default()

    def get_dispatcher_group(self):
        return self._parent.get_dispatcher_group()

    def do_use_default(self):
        self.set(self.get_unset_value())

    def get_unset_value(self):
        return ''

    def do_set_default(self):
        self.set(self.get_default_value())

    def get_default_value(self):
        return self.get_unset_value()

    def resolved(self):
        v = self.get()
        if v == self.get_unset_value():
            return self.get_default_value()
        return v


class CamNamesValue(SettingValue):
    from_casting = flow.Child(SetDefaultValueAction)

    def get_default_value(self):
        v = ['AnimBake:CAM']
        shot = self.get_dispatcher_group().get_shot()
        if shot is not None:
            v = ' '.join(shot.casting.get_render_camera_names())
        return v


class PriorityValue(SettingValue):

    # set_default = flow.Child(SetDefaultValueAction)

    def get_unset_value(self):
        return 10


class PacketSizeValue(SettingValue):

    def get_unset_value(self):
        return 5


class PausedValue(SettingValue):

    def get_unset_value(self):
        return True


#
#         PROJECT SETTINGS VALUE
#
class ImageSettingsValue(SettingValue):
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


class ColorSpaceValue(flow.values.ChoiceValue):
    _parent = flow.Parent()

    use_default = flow.Child(UseDefaultValueAction)

    def choices(self):
        image_settings = self.get_image_settings()
        return [self.get_unset_value()] + image_settings.color_space.rendering_space.choices()

    def reset(self):
        self.do_use_default()

    def get_dispatcher_group(self):
        return self._parent.get_dispatcher_group()

    def do_use_default(self):
        self.set(self.get_unset_value())

    def get_unset_value(self):
        return ''

    def do_set_default(self):
        self.set(self.get_default_value())

    def resolved(self):
        v = self.get()
        if v == self.get_unset_value():
            return self.get_default_value()
        return v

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

        return image_settings.color_space.rendering_space.get() if image_settings.color_space.active.get() else ''


class WidthValue(ImageSettingsValue):

    def get_image_setting(self, image_settings):
        return image_settings.width.get()


class HeightValue(ImageSettingsValue):

    def get_image_setting(self, image_settings):
        return image_settings.height.get()


class PaddingValue(ImageSettingsValue):

    def get_image_setting(self, image_settings):
        return image_settings.padding.get()


#
#         MONTAGE VALUE
#


class MontageValue(SettingValue):

    def get_montage(self):
        return self.get_dispatcher_group().get_montage()

    def get_shot_settings(self):
        return self.get_dispatcher_group().get_shot_settings()

    def get_montage_value(self, montage):
        raise NotImplementedError()

    def get_default_value(self):
        return self.get_montage_value(self.get_montage())

    from_montage = flow.Child(SetDefaultValueAction)


class FirstFrameValue(MontageValue):

    def get_montage_value(self, montage):
        first_frame = self.get_shot_settings().global_settings.shots_start_frame.get()
        if first_frame:
            return first_frame
        try:
            return montage.first.get()
        except:
            return 1


class LastFrameValue(MontageValue):

    def get_montage_value(self, montage):
        first_frame = self.get_shot_settings().global_settings.shots_start_frame.get()
        if first_frame:
            return first_frame + montage.last.get() - montage.first.get()
        try:
            return montage.last.get()
        except:
            return 100


class StepFrameValue(MontageValue):

    def get_montage_value(self, montage):
        return 1


class CustomFramesValue(MontageValue):

    def get_montage_value(self, montage):
        return ""

    def _fill_ui(self, ui):
        ui["placeholder"] = '1,5,10'

    def resolved(self):
        frames = super(CustomFramesValue, self).resolved()
        if isinstance(frames, (list, tuple)):
            return ','.join([str(frame) for frame in frames])
        return frames


#
#    EVEN MORE COMPLICATED VALUES
#

class UpdatePoolsAction(flow.Action):
    _pool_value = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._pool_value.update_pool_list()


class PoolValue(flow.values.ChoiceValue):
    STRICT_CHOICES = False

    POOL_LIST = None

    update = flow.Child(UpdatePoolsAction)

    @classmethod
    def get_default(cls):
        return 'SUPA_ALL'

    def update_pool_list(self):
        dispatcher = self.root().project().dispatcher()
        self.__class__.POOL_LIST = dispatcher.fetch_pools(True)
        self.set(self.get())

    def choices(self):
        if not self.__class__.POOL_LIST:
            dispatcher = self.root().project().dispatcher()
            self.__class__.POOL_LIST = dispatcher.fetch_pools(False)
        return self.__class__.POOL_LIST

    def reset(self):
        return self.set(self._default_value)

    def resolved(self):
        return self.get()


class MultiPoolValue(flow.values.MultiChoiceValue):
    STRICT_CHOICES = False

    POOL_LIST = None

    update = flow.Child(UpdatePoolsAction)

    @classmethod
    def get_default(cls):
        return ['SUPA_ALL']

    def update_pool_list(self):
        dispatcher = self.root().project().dispatcher()
        self.__class__.POOL_LIST = dispatcher.fetch_pools(True)
        self.set(self.get())

    def choices(self):
        if not self.__class__.POOL_LIST:
            dispatcher = self.root().project().dispatcher()
            self.__class__.POOL_LIST = dispatcher.fetch_pools(False)
        return self.__class__.POOL_LIST

    def reset(self):
        return self.set(self._default_value)

    def resolved(self):
        return ','.join(self.get())


class SubmitVersion(VersionChoice):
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


class SaveDefaultChoicesAction(flow.Action):
    _value = flow.Parent()

    def get_buttons(self):
        self.message.set('Save current selected items as permanent choices ?\n(Unchecked items will be lost!)')
        return ['Yes']

    def needs_dialog(self):
        return True

    def run(self, button):
        value = self._value.get()
        saved = ' '.join(sorted(set(value)))
        self._value.defaults.set(saved)
        self.message.set('List saved !')
        self._value.touch()


def get_render_eids_from_vrak(vrak_path, result_flag=None):
    """
    print Render items id of the vrak stage between result_flag
    :param result_flag:
    """
    import sys
    import json

    from slop.app.script_app import ScriptApp
    from vrak import scene as vrak_scene

    title = 'Get Render Eids'

    eids = []
    do_reset = False
    if not vrak_scene.Scene._THE_SCENE:
        slop_app = ScriptApp(title=title, stage_to_open=vrak_path)
        do_reset = True
    else:
        slop_app = vrak_scene.Scene._THE_SCENE._app
    scene = slop_app.session().stage().scene(refreshed=True)

    for item_id, item in scene.items():
        if item.is_active() and item.is_branch_active() and (item.kind() == 'Render'
                                                             or item.kind() == 'RenderMask'
                                                             or item.kind() == 'VrayExporter'):
            eids.append(item_id)
    if result_flag:
        sys.stdout.write(result_flag)
        sys.stdout.write(json.dumps(eids))
        sys.stdout.write(result_flag)

    if do_reset:
        vrak_scene.reset()
        del slop_app
    return eids


class UpdateEidsFromVrakAction(flow.Action):
    _main_settings = flow.Parent(3)
    _settings = flow.Parent()

    CANCEL = 'Cancel'

    def get_vrak_stage(self):
        return self._main_settings.get_vrak_object()

    def get_eids_value(self):
        return self._settings.vrak_render_eids

    def needs_dialog(self):
        stage = self.get_vrak_stage()
        return stage is None or not os.path.exists(stage.path())

    def run(self, button):
        if button == self.CANCEL:
            return
        from smks_studio.utils.python import get_call_script
        import subprocess
        import sys
        import json

        RESULT_FLAG = "-- Result --"

        stage = self.get_vrak_stage()
        eids_value = self.get_eids_value()

        eids = []
        stage_path = stage.get_valid_filename()
        if os.path.isfile(stage_path):
            try:
                import maya.cmds
            except:
                env = stage.vrak_edit.get_environment_dict('')
                def_script, call_script = get_call_script(get_render_eids_from_vrak, vrak_path=stage_path,
                                                          result_flag=RESULT_FLAG)
                try:
                    result = subprocess.check_output([sys.executable, '-c', def_script + '\n' + call_script], env=env,
                                                     stderr=subprocess.STDOUT)
                    result = str(result).split(RESULT_FLAG)[-2]
                except subprocess.CalledProcessError:
                    sys.stderr.write("Get render eids failed !\n")
                else:
                    eids = json.loads(result)
            else:
                os.environ.update(stage.vrak_edit.get_environment_dict(''))
                eids = get_render_eids_from_vrak(stage_path)
        if eids:
            eids_value.defaults.set(' '.join(set(eids_value.get_default() + eids)))
        eids_value.touch()


class AddEidsValueAction(flow.Action):
    eids_value = flow.Parent()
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
            if v and v not in self.eids_value.get():
                self.eids_value.add(v)
                self.eids_value.touch()
        return self.get_result()


class ResetDefaultEidsAction(flow.Action):
    eids_value = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self.eids_value.reset()


class AddEidsValueAction(flow.Action):
    eids_value = flow.Parent()
    node_name = flow.SessionParam()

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
                self.eids_value.add(v)
                self.eids_value.touch()
        return self.get_result()


class VrakRenderEidsValue(flow.values.MultiChoiceValue):
    STRICT_CHOICES = False

    defaults = flow.Param('')
    add_eid = flow.Child(AddEidsValueAction)
    save_list = flow.Child(SaveDefaultChoicesAction)
    reset_list = flow.Child(ResetDefaultEidsAction)

    @classmethod
    def get_default(cls):
        return ['Renderers/RGB']

    def reset(self):
        self.set([])

    def resolved(self):
        return self.get()

    def choices(self):
        try:
            return [i.strip() for i in self.defaults.get().split(' ')]
        except:
            return ['Error in choice list !']


class VrakRenderLayerValue(flow.values.Value):

    def summary(self):
        return ' (<- You should not have to change that...)'


#
#
#    SETTINGS GROUPS
#
#
class DispatcherSettingsGroup(SmksObject):
    ICON = 'settings'

    _parent = flow.Parent()

    def __init__(self, parent, name):
        super(DispatcherSettingsGroup, self).__init__(parent, name)
        self._parameters = dict()

    def get_dispatcher_group(self):
        return self._parent.get_dispatcher_group()

    def _with_namespace(self, namespace, d):
        if namespace is None:
            return d
        return dict([('.'.join((namespace, k)), v) for k, v in d.items()])

    def parameters(self):
        """ Returns a dict of (parameter name, SettingValue) """
        raise NotImplementedError()

    def set(self, name, value):
        if not self._parameters:
            self._parameters = self.parameters()
        self.parameters()[name].set(value)

    def get(self, name):
        if not self._parameters:
            self._parameters = self.parameters()
        return self.parameters()[name].resolved()

    def reset(self):
        if not self._parameters:
            self._parameters = self.parameters()
        for value in self._parameters.values():
            value.reset()

    def as_dict(self, namespace=None):
        if not self._parameters:
            self._parameters = self.parameters()
        return self._with_namespace(namespace, dict(
            (param, value.resolved()) for param, value in self._parameters.items()
        ))

    def values(self):
        if not self._parameters:
            self._parameters = self.parameters()
        return dict(
            (param, value.get()) for param, value in self._parameters.items()
        )

    def set_dict(self, dict):
        for param, value in dict.items():
            self.set(param, value)


class ImageSettingsGroup(DispatcherSettingsGroup):
    width = flow.Param('', WidthValue).ui(placeholder='Film resolution by default')
    height = flow.Param('', HeightValue).ui(placeholder='Film resolution by default')
    frame_rate = flow.Param('', FrameRateValue).ui(placeholder='Film fps by default')
    color_space = flow.Param('', ColorSpaceValue).ui(placeholder='Film color space by default')

    def reset(self):
        self.width.reset()
        self.height.reset()
        self.frame_rate.reset()
        self.color_space.reset()

    def as_dict(self, namespace=None):
        return self._with_namespace(namespace, dict(
            width=self.width.resolved(),
            height=self.height.resolved(),
            frame_rate=self.frame_rate.resolved(),
            color_space=self.color_space.resolved()
        ))


class ExtensionValue(SettingValue, flow.values.ChoiceValue):
    set_default = flow.Child(SetDefaultValueAction)

    def choices(self):
        from smks_studio.flow.organ.project.settings import ImageExtensionValue
        return [''] + ImageExtensionValue.CHOICES

    def get_default_value(self):
        return self.get_dispatcher_group().get_default_extension()


class SequenceSettingsGroup(DispatcherSettingsGroup):
    ICON = 'sequence'

    first = flow.Param('', FirstFrameValue).ui(placeholder='Montage settings by default')
    last = flow.Param('', LastFrameValue).ui(placeholder='Montage settings by default')
    step = flow.Param('', StepFrameValue)

    # extension = flow.Param('', ExtensionValue).ui(placeholder='Film settings by default')

    def parameters(self):
        return dict([
            (self.first.name(), self.first),
            (self.last.name(), self.last),
            (self.step.name(), self.step),
            # (self.extension.name(), self.extension),
        ])

    def duration(self):
        return int(self.last.resolved()) - int(self.first.resolved())


class VrakSettingsGroup(DispatcherSettingsGroup):
    update_eids_from_vrak = flow.Child(UpdateEidsFromVrakAction)

    vrak_render_eids = flow.Param(
        VrakRenderEidsValue.get_default(), VrakRenderEidsValue
    ).ui(editor='multichoice')
    vrak_render_layer = flow.Param('VRAK', VrakRenderLayerValue)

    def reset(self):
        self.vrak_render_eids.set(VrakRenderEidsValue.get_default())
        self.vrak_render_layer.set('VRAK')

    def as_dict(self, namespace=None):
        if not namespace:
            namespace = 'render'
        return self._with_namespace(namespace, dict(
            vrak_render_eids=self.vrak_render_eids.resolved(),
            vrak_render_layer=self.vrak_render_layer.get(),
        ))


class VrakRenderSettingsGroup(VrakSettingsGroup):
    cam_names = flow.Param('', CamNamesValue)

    def reset(self):
        self.cam_names.reset()
        super(VrakRenderSettingsGroup, self).reset()

    def as_dict(self, namespace=None):
        settings_dict = super(VrakRenderSettingsGroup, self).as_dict(namespace)
        settings_dict.update(self._with_namespace(namespace, dict(
            cam_names=self.cam_names.resolved(),
        )))
        return settings_dict


class JobSettingsGroup(DispatcherSettingsGroup):
    """
    Settings for job management
    """

    pool = flow.Param("SUPAFARM", PoolValue)
    priority = flow.Param(1, PriorityValue)
    packet_size = flow.Param(5, PacketSizeValue)
    paused = flow.Param(True, PausedValue).ui(editor='bool')

    def parameters(self):
        return dict([
            (self.pool.name(), self.pool),
            (self.priority.name(), self.priority),
            (self.packet_size.name(), self.packet_size),
            (self.paused.name(), self.paused)
        ])


#
#
#    SETTINGS BASE CLASS
#
#
class ResetAllSettingsAction(flow.Action):
    _settings = flow.Parent()

    CANCEL, OK = 'Finally... Let it as it is...', 'DO IT !!'

    def get_buttons(self):
        self.message.set('Confirm ???\nNO UNDO !!!')
        return [self.CANCEL, self.OK]

    def needs_dialog(self):
        return False

    def run(self, button):
        if button == self.CANCEL:
            return
        self._settings.reset()


class OpenDispatcher(SmksAction):
    CANCEL, OK = 'Nope', 'Open Dispatcher'
    DEFAULT_MESSAGE = "Jobs has been submitted." \
                      "Do you want to Open the Dispatcher to check your jobs ?"

    def run(self, button):
        if button == self.CANCEL:
            return
        try:
            return self.root().project().dispatcher().open_monitor.run('')
        except AttributeError:
            return self.root().project().dispatcher().open_console.run('')


class SubmitAction(Dispatcher_MIXIN, SmksAction):
    _dispatcher_group = flow.Parent()
    _open_dispatcher = flow.Child(OpenDispatcher)

    reset_all_settings = flow.Child(ResetAllSettingsAction)
    inherit_previous_render = flow.BoolParam(False)

    CANCEL, OK, DRAFT = 'Cancel', 'Submit', 'Submit Draft'

    def get_dispatcher_group(self):
        """
        :rtype: DispatcherSubmitGroup
        """
        return self._dispatcher_group

    def get_buttons(self):
        self.message.set('Submit a render job to {}:'.format(self.get_dispatcher().name().capitalize()))
        return super(SubmitAction, self).get_buttons() + [self.DRAFT]

    def reset(self):
        '''
        Must be implemented to make all setting value use the default.
        '''
        raise NotImplementedError()

    def as_dict(self):
        '''
        Must be implemented to return a dict with all settings.
        '''
        raise NotImplementedError()

    @contextlib.contextmanager
    def configure_draft(self):
        '''
        Must be implemented to configure job with draft parameter and after yield reset original parameters
        '''
        raise NotImplementedError()

    def needs_dialog(self):
        return True

    def process(self, button):
        try:
            if button == self.DRAFT:
                with self.configure_draft():
                    job_ids = self._dispatcher_group.do_submit(self.inherit_previous_render.get())
            else:
                job_ids = self._dispatcher_group.do_submit(self.inherit_previous_render.get())
        except RuntimeError as e:
            import traceback
            traceback.print_exc()
            self.logger.error("{}\nNothing has been submitted !".format(e))
            return
        self._dispatcher_group.jobs.touch()
        if job_ids:
            job_paths = self._dispatcher_group.get_dispatcher().get_jobs_paths(job_ids)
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
            self.logger.info(
                "Following jobs has been submitted:\n"
                "<ul style=\"color: #a4e4bb;\">"
                "{}"
                "</ul>".format(
                    ''.join("<li style=\"margin-bottom:20px;\">{}</li>".format(path)
                            for path in job_paths)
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
        else:
            self.logger.error("Nothing has been submitted !")

    def run(self, button):
        import threading
        if button == self.CANCEL:
            return

        threading.Thread(target=self.process, args=[button]).start()
        time.sleep(5)
        self._open_dispatcher.message.set("Would you open the Dispatcher ?")

        return self.get_result(next_action=self._open_dispatcher.oid())


#
#    SUBMIT GROUP (and job map)
#

class DispatcherJob(SmksObject, Dispatcher_MIXIN):
    job_id = flow.Param().ui(editable=False)
    timestamp = flow.Param().ui(editor='datetime').ui(editable=False)
    user = flow.Param().ui(editable=False)
    settings = flow.Param().ui(editable=False)
    environment = VirtualChild(Environment)

    def configure(self, job_id, settings, environment):
        self.job_id.set(job_id)
        self.timestamp.set(time.time())
        self.user.set(getpass.getuser())
        self.settings.set(settings)
        if environment:
            VirtualChild.override_child_type(self.environment, environment.__class__)
            self.environment.copy(environment)


class _SetNbJobDisplayAction(flow.Action):
    NB = -1

    _jobs = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(_SetNbJobDisplayAction, self).__init__(*args, **kwargs)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._jobs.set_max_job_display(self.NB)


class SetNbJobDisplayAction_5(_SetNbJobDisplayAction):
    NB = 5


class SetNbJobDisplayAction_10(_SetNbJobDisplayAction):
    NB = 10


class SetNbJobDisplayAction_20(_SetNbJobDisplayAction):
    NB = 20


class SetNbJobDisplayAction_50(_SetNbJobDisplayAction):
    NB = 50


class SetNbJobDisplayAction_ALL(_SetNbJobDisplayAction):
    NB = -1


class DispatcherJobs(flow.Map, Dispatcher_MIXIN):
    _dispatcher_group = flow.Parent()

    @classmethod
    def mapped_type(cls):
        return DispatcherJob

    @staticmethod
    def nice_setting_name(setting_name):
        return setting_name.split('.', 1)[-1].replace('_', ' ').title()

    def columns(self):
        return ['ID', 'Created', 'By', ] + [self.nice_setting_name(i) for i in
                                            self._dispatcher_group.get_setting_names_for_job_row()]

    def rows(self):
        page_num = self.current_page_num()
        page_size = self.page_size()
        rows = []
        for item in reversed(self.mapped_items(page_num, page_size)):
            rows.append(self.row(item))
        return rows

    def _fill_row_cells(self, row, item):
        setting_cols = self._dispatcher_group.get_setting_names_for_job_row()
        ts = item.timestamp.get()
        row.update(dict(
            ID=item.job_id.get(),
            Created=time.ctime(ts),
            By=item.user.get(),
        ))
        if setting_cols:
            settings = item.settings.get() or {}
            for setting_col in setting_cols:
                row[self.nice_setting_name(setting_col)] = settings.get(setting_col)

    def get_job_from_id(self, id):
        job_entry_name = 'Job%s' % id
        return self.get_mapped(job_entry_name)

    def add(self, id, object_type=None):
        job_entry_name = 'Job%s' % id
        return super(DispatcherJobs, self).add(job_entry_name)


class DispatcherSubmitGroup(SmksObject, Dispatcher_MIXIN):
    jobs = flow.Child(DispatcherJobs)

    def get_project_name(self):
        return self.root().project().name()

    def get_project_tools_path(self):
        return self.root().project().get_tools_path()

    def get_image_settings(self):
        raise NotImplementedError()

    def get_settings(self):
        '''
        :rtype: DispatcherSettingsGroup
        '''
        raise NotImplementedError()

    def get_environment(self, scene_object):
        raise NotImplementedError()

    def get_settings_summary(self, settings_dic):
        '''
        Override to return html text depicting the current state of the settings.
        Default is to return None.
        '''
        return None

    def get_setting_names_for_job_row(self):
        '''
        Must return the list of settings keys in self.settings.as_dict() to
        display in the job map.
        '''
        return []

    def get_shot(self):
        """
        Must return the instance of the Shot owning the task to render.
        """
        raise NotImplementedError()

    def get_task(self):
        """
        Must return the instance of the Task owning the file to render.
        """
        raise NotImplementedError()

    def get_montage(self):
        return self.get_shot().montage

    def get_shot_settings(self):
        return self.get_shot().get_settings()

    def get_render_file_object(self):
        '''
        Must return an instance of the ReversionedFile to render.
        '''
        raise NotImplementedError()

    def get_vrak_object(self):
        '''
        Must return an instance of the VrakStage to use for render.
        Not all job will need this, so default is to return None.
        '''
        return None

    def get_render_folders(self):
        """
        :return: a kabaret Object which manage render folders, this object
        should have get_folder(basename, create) method to return the folder object
        in which we will render.
        """
        raise NotImplementedError()

    def get_dept(self):
        '''
        Must return the departement owning the job (a string).
        '''
        raise NotImplementedError()

    def get_default_extension(self):
        '''
        Must return the default extension for rendered files.
        (Used only when using a ExtensionValue in the settings)
        '''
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

    def get_maya_settings(self):
        parent = self._mng.parent
        while parent:
            try:
                return parent.get_maya_settings()
            except (AttributeError, NotImplementedError):
                parent = parent._mng.parent
        return self.root().project().get_default_settings().maya

    def get_project_path(self):
        return self.get_maya_settings().get_maya_project_path()

    def get_dispatcher(self):
        project = self.root().project()
        try:
            return project.dispatcher()
        except (AttributeError, TypeError):
            return project.muster

    def do_submit(self, inherit_previous_render):
        dispatcher = self.get_dispatcher()
        project_name = self.get_project_name()
        project_tools_path = self.get_project_tools_path()
        dept = self.get_dept()
        scene_object = self.get_render_file_object()
        vrak_object = self.get_vrak_object()
        render_folders = self.get_render_folders()
        project_path = self.get_project_path()
        settings = self.get_settings().as_dict()
        environment = self.get_environment(scene_object)

        job_start_callback_oid = self.get_on_render_start_callback_oid()
        job_end_callback_oid = self.get_on_render_end_callback_oid()

        job_ids = self._submit_job(
            dispatcher, project_name, project_tools_path, dept, scene_object,
            vrak_object, render_folders, project_path, settings, environment,
            inherit_previous_render, job_start_callback_oid, job_end_callback_oid
        )

        project = self.root().project()
        render_task_id = self.get_task().get_prod_tracker_render_id()
        prod_tracker = project.production_tracker_client()
        task_statuses = project.admin.task_statuses

        prod_tracker.post_task_comment(
            render_task_id, "Submit Render from {}".format(getpass.getuser()),
            status=task_statuses.to_render.get()
        )

        for job_id in job_ids:
            job = self.jobs.add(job_id)
            job.configure(job_id, settings, environment)
        return job_ids

    def _submit_job(
            self, dispatcher, project_name, project_tools_path, dept,
            scene_object, vrak_object, render_folders, project_path,
            settings_dict, environment, inherit_previous_render,
            job_start_callback_oid, job_end_callback_oid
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
        :param vrak_object: obsolete (used for vray job but not relevant for other jobs)
        :param render_folders: the folder provided by get_render_folders, may have a
        get_folder(basename, create) method which give the folder in which we render.
        :param str project_path: obsolete (used for vray job)
        :param dict settings_dict:
        :param smks_studio.flow.common.action.environment.Environment environment:
        environment which will be used to configure the render environment
        :param inherit_previous_render: if True, it will fill the render folder with
        previous version before rendering, useful to render only specific frames
        :param job_start_callback_oid: oid of the method which will be called when the
        job starts
        :param job_end_callback_oid: oid of the method which will be called when the
        job ends
        :return: new jobs ids
        """
        raise NotImplementedError()
