import logging

from kabaret import flow as flow
from smks_kabaret.flow import SmksObject
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.common.prod_trackers import InvalidIDError
from smks_kabaret.flow.user import UserType


class SupaTaskStatus(SmksChoiceValue):
    """
    This represents a prod tracker task status

    When instantiating a SupaTaskStatus, give it a label corresponding to the task you want to track
    You can see the available labels under STATUSES LABELS below
    You can check which label is associated to in the self.prod_tracker_tasks attribute

    When a task is created in Kabaret, if its parent (asset or shot) is connected,
    it will try to connect all SupaTaskStatuses returned by task_statuses method of task
    and set their id with the corresponding ones from prod tracker if it succeeded

    A task id that is not 0 (get via get_prod_tracker_id method), will mean
    that the SupaTaskStatus is connected to prod tracker

    Choices are filled with self.root().project().admin.task_statuses

    If the SupaTaskStatus is connected, additional statuses coming from prod tracker are added to the choices,
    but will not trigger any pipeline features

    If statuses coming from self.root().project().admin.task_statuses are missing from the prod tracker, they are
    added automatically (also when connecting to the prod tracker).

    WARNING: When sending infos to prod tracker we use the get_status() method instead of the basic get(),
    as get() is used for display and does not respect upper or lower case.

    e.g. : "WIP" is the displayed text (returned by get())
            but "wip" is the real name in prod tracker (returned by get_status())
    """
    DEFAULT = ""
    _parent = flow.Parent()
    _entity = flow.Parent(3)
    _prod_tracker_id = flow.Param(0)

    # STATUSES LABELS
    BLOCKING = "Blocking"
    SPLINE = "Spline"
    CLEAN = "Clean"
    POLISH = "Polish"
    CAM = "Cam"
    LAYOUT = "Layout"
    FX = "FX"
    RENDER_FX = "Render FX"
    LIGHTING = "Lighting"
    RENDER_LIGHTING = "Render Lighting"
    COMPOSITING = "Compositing"
    RENDER_COMPOSITING = "Render Compositing"
    CONFO_ANIM = "Confo Anim"
    LOOKDEV = "Lookdev"
    SETUP = "Setup"
    MODELING = "Modeling"
    SURFACING = "Surfacing"

    def __init__(self, parent, name):

        super(SupaTaskStatus, self).__init__(parent, name)
        self.choices_dict = dict()
        self.colors_dict = dict()
        prod_tracker = self.root().project().admin.production_tracker
        self.prod_tracker_tasks = {self.BLOCKING: prod_tracker.anim_blocking_task_name.get(),
                                   self.SPLINE: prod_tracker.anim_spline_task_name.get(),
                                   self.CLEAN: prod_tracker.anim_clean_task_name.get(),
                                   self.POLISH: prod_tracker.anim_polish_task_name.get(),
                                   self.CAM: prod_tracker.anim_cam_task_name.get(),
                                   self.LAYOUT: prod_tracker.layout_task_name.get(),
                                   self.FX: prod_tracker.fx_task_name.get(),
                                   self.RENDER_FX: prod_tracker.fx_render_task_name.get(),
                                   self.LIGHTING: prod_tracker.lighting_task_name.get(),
                                   self.RENDER_LIGHTING: prod_tracker.lighting_render_task_name.get(),
                                   self.COMPOSITING: prod_tracker.compositing_task_name.get(),
                                   self.RENDER_COMPOSITING: prod_tracker.compositing_render_task_name.get(),
                                   self.CONFO_ANIM: prod_tracker.confo_anim_task_name.get(),
                                   self.LOOKDEV: prod_tracker.lookdev_task_name.get(),
                                   self.SETUP: prod_tracker.setup_task_name.get(),
                                   self.MODELING: prod_tracker.modeling_task_name.get(),
                                   self.SURFACING: prod_tracker.surfacing_task_name.get()
                                   }
        # Add kabaret task statuses
        statuses_group = self.root().project().admin.task_statuses
        relations = statuses_group._mng.relations()
        statuses_values = [getattr(statuses_group, relation.name) for relation in relations if isinstance(relation, flow.Param)]
        statuses = set([status_value.get() for status_value in statuses_values])
        # Filter statuses
        statuses = self.filter_statuses(statuses)

        for status in statuses:
            self.choices_dict[status.upper()] = status

        logger = logging.getLogger("kabaret.smks_studio")

        # If prod tracker is connected and a corresponding task exists,
        # add remaining prod tracker status to choices ans colors

        project = self.root().project()

        if not self.is_connected() or not project.admin.production_tracker.is_enabled():
            return
        else:
            self.fill_choices_and_colors_from_prod_tracker()

    def colors(self):

        return self.colors_dict

    def fill_choices_and_colors_from_prod_tracker(self):
        project = self.root().project()
        prod_tracker_statuses = set([status for status in project.admin.production_tracker.statuses.keys()])
        statuses = set(self.choices_dict.values())
        statuses.update(prod_tracker_statuses)
        statuses = self.filter_statuses(statuses)
        for status in statuses:
            self.choices_dict[status.upper()] = status
            self.colors_dict[status.upper()] = project.admin.production_tracker.statuses[status]

    def _fill_ui(self, ui):
        super(SupaTaskStatus, self)._fill_ui(ui)
        from smks_studio.utils.color import VALID_COLOR, SECONDARY_COLOR
        # Display a tooltip whether a prod tracker is connected or not
        if self.is_connected():
            prod_tracker = self.root().project().production_tracker_client()
            ui["icon"] = prod_tracker.ICON
            ui["tooltip"] = "Task status<br> <font style='color:{}'> " \
                            "Connected to <b >{}</b></font>".format(VALID_COLOR, prod_tracker.prod_tracker_name())
        else:
            ui["icon"] = "clipboard"
            ui["tooltip"] = "Task status<br> <font style='color:{}'> " \
                            "Not connected to prod tracker".format(SECONDARY_COLOR)

        ui["editable"] = self.is_editable()

    def is_editable(self):
        """
        You can overwrite this method to make the Combo Box editable by the user, by returning True or False
        Returning True makes it editable, False makes it not editable.
        :return: True or False
        :rtype: bool
        """
        return False

    def is_connected(self):
        return self.get_prod_tracker_id() != 0

    def choices(self):
        return self.choices_dict.keys()

    def default(self):
        statuses = self.root().project().admin.task_statuses
        default = statuses.todo.get().upper()
        if default not in self.choices_dict.keys():
            default = next(iter(self.choices_dict.keys()))

        return default

    def get(self):
        """
        Only used for display as this value does not respect upper and lower case.
        To send infos to prod tracker, use the get_status method instead
        :return: status name in upper case
        """
        value = super(SupaTaskStatus, self).get()
        if not value:
            return self.default()
        return value

    def get_status(self):
        """
        Used to get the true name from prod tracker
        :return: true status name
        :rtype: str
        """

        return self.choices_dict.get(self.get())

    def send_task_status_to_prod_tracker(self, comment=""):
        """
        Sends task status to prod tracker with the given status and comment
        If task does not exist, does nothing
        """
        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        task_id = self.get_prod_tracker_id()

        if not task_id:
            logger.debug("Can't find task {} from prod tracker, skipping status send".format(
                self.oid()))
            return

        try:
            prod_tracker.set_task_status(task_id, self.get_status(), comment)

        except InvalidIDError:
            logger.debug("Can't find task {} from prod tracker, skipping status send".format(self.oid()))

    def filter_statuses(self, statuses):
        """
        Override this function if you want to filter shown statuses
        :return: Statuses set to filter
        :rtype: set(str)
        """
        return statuses

    def publish_status(self, status, comment=""):
        """
        Set the smks status with given status
        If a prod tracker is connected, sends the status with the given comment
        :param status: str
        :param comment: str
        """
        self.set(status)
        self.send_task_status_to_prod_tracker(comment)

    def set_prod_tracker_id(self, id):
        self._prod_tracker_id.set(id)
        if self.is_connected():
            self.fill_choices_and_colors_from_prod_tracker()
        self.touch()

    def get_prod_tracker_id(self):
        return self._prod_tracker_id.get()

    def connect_to_prod_tracker(self):
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        entity_id = self._entity.get_prod_tracker_id()
        prod_tracker = self.root().project().production_tracker_client()
        ui = self.root().session().cmds.Flow.get_object_ui(self.oid())
        label = ui["label"]
        if not label:
            label = self.name()
        task_name = self.prod_tracker_tasks.get(label)
        if not entity_id:
            logger.debug("Skipping connection of task '{}', parent entity '{}' is not connected".format(
                task_name,
                self._entity.name()))
            return

        if not task_name:
            logger.debug("Task '{}' is not tracked, skipping connection. Available tasks: {}".format(label,
                                                                                list(self.prod_tracker_tasks.keys())))
            return
        try:
            task = prod_tracker.ensure_task_exists(task_name, entity_id)
        except TypeError as e:
            logger.debug("Skipping connection of task '{}': {}".format(task_name, e))
            return
        else:
            self.set_prod_tracker_id(task["id"])
            logger.debug("Successfully connected task '{}' to prod tracker".format(task_name))


class PublishTaskStatus(SupaTaskStatus):
    _parent = flow.Parent()

    def is_connected(self):
        return self._parent.get_task().status.is_connected()

    def filter_statuses(self, statuses):
        supa_statuses = self.root().project().admin.task_statuses
        current_user = self.root().session().cmds.Flow.current_user()
        status_filter = [supa_statuses.work_in_progress.get(),
                         supa_statuses.on_hold.get(),
                         supa_statuses.supervisor_review.get()]

        if current_user["type"] >= UserType.PROD:

            status_filter = [supa_statuses.work_in_progress.get(),
                             supa_statuses.on_hold.get(),
                             supa_statuses.supervisor_review.get(),
                             supa_statuses.director_review.get(),
                             supa_statuses.retake.get(),
                             supa_statuses.approved.get()
                             ]
        return set([status for status in statuses if status in status_filter])

    def default(self):
        statuses = self.root().project().admin.task_statuses
        return statuses.work_in_progress.get().upper()

    def is_editable(self):
        return True


class SupaTaskStatuses(SmksObject):
    """
    Section that determines task statuses names
    These statuses are not be dependant of prod tracker statuses, as they will be part of the pipeline.
    In case a prod tracker is connected to the project, we ensure this statuses are added to the prod tracker
    if they don't exist.
    """
    approved = flow.Param("app")
    director_review = flow.Param("dir rev")
    error = flow.Param("error")
    on_hold = flow.Param("hld")
    rendering = flow.Param("rnd")
    retake = flow.Param("rtk")
    supervisor_review = flow.Param("sup rev")
    todo = flow.Param("todo")
    to_check = flow.Param("to check")
    to_render = flow.Param("to rnd")
    work_in_progress = flow.Param("wip")
    waiting_to_start = flow.Param("wts")