import logging

from kabaret import flow as flow
from smks_kabaret.flow import SmksObject
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.common.prod_trackers import InvalidIDError
from smks_studio.flow.common.user import UserType

class SmksTaskStatusChoice(SmksChoiceValue):
    """
    Smks tracker status choices
    Choices are filled with self.root().project().admin.task_statuses

    If the task is found on prod tracker (via _get_prod_tracker_task method), kabaret's task will be connected to
    prod_tracker

    If a prod tracker is connected, additional statuses coming from prod tracker are added to the choices,
    but will not trigger any pipeline features (this is done when connecting to the prod tracker)

    If statuses coming from self.root().project().admin.task_statuses are missing from the prod tracker, they are
    added automatically (also when connecting to the prod tracker).

    Override the get_task method to return the kabaret task you want to track, this will be used to access
    the task.get_prod_tracker_id(), or try to get it from prod tracker with the task's name if it returns 0.
    If the task id is not found in prod tracker, the task will not be connected.

    Override prod_tracker_task_dict method if you want to get a task in prod tracker not matching the name of Kabaret's task
    (for example Animation task in kabaret, usually corresponding to Blocking, Spline and Polish Anim in prod tracker)
    If the returned task by this method does not exist, the task will be disconnected from prod tracker

    WARNING: When sending infos to prod tracker we use the get_status() method instead of the basic get(),
    as get() is used for display and does not respect upper or lower case.
    """
    DEFAULT = ""
    _parent = flow.Parent()

    def __init__(self, parent, name):

        super(SmksTaskStatusChoice, self).__init__(parent, name)
        self.choices_dict = dict()
        self.colors_dict = dict()
        self._task_connected = False

        statuses = self.root().project().admin.task_statuses
        relations = statuses._mng.relations()
        for relation in relations:
            if not isinstance(relation, flow.Param):
                continue
            status = getattr(statuses, relation.name)
            if self.status_filter():
                if status.get() not in self.status_filter():
                    continue

            self.choices_dict[status.get().upper()] = status.get()

        # If prod tracker is connected and a corresponding task exists,
        # add remaining prod tracker status to choices
        logger = logging.getLogger("kabaret.smks_studio")
        prod_tracker = self.root().project().production_tracker_client()
        if not prod_tracker.is_connected() \
                or not self._get_prod_tracker_task():
            logger.debug("{} not connected to prod tracker".format(self.get_task().name()))
            self._task_connected = False
            return
        for status_short_name, status in prod_tracker.get_statuses_by_short_name().items():
            if self.status_filter():
                if status_short_name not in self.status_filter():
                    continue

            self.choices_dict[status_short_name.upper()] = status_short_name
            self.colors_dict[status_short_name.upper()] = status["color"]

        self._task_connected = True

    def colors(self):

        return self.colors_dict

    def _fill_ui(self, ui):
        from smks_studio.utils.color import VALID_COLOR
        super(SmksTaskStatusChoice, self)._fill_ui(ui)
        if self.is_task_connected():
            prod_tracker = self.root().project().production_tracker_client()
            ui["icon"] = prod_tracker.ICON
            ui["tooltip"] = "Task status<br> <font style='color:{}'> " \
                            "Connected to <b >{}</b></font>".format(VALID_COLOR, prod_tracker.prod_tracker_name())
        else:
            ui["icon"] = "default_profile"
            ui["tooltip"] = "Task status"

        current_user = self.root().session().cmds.Flow.current_user()
        if current_user["type"] < UserType.PROD:
            ui["editable"] = False

    def is_task_connected(self):
        return self._task_connected

    def choices(self):
        return self.choices_dict.keys()

    def default(self):
        statuses = self.root().project().admin.task_statuses
        default = statuses.todo.get().upper()
        if default not in self.choices_dict.keys():
            default = list(self.choices_dict.keys())[0]

        return default

    def get(self):
        """
        Only used for display as this value does not respect upper and lower case.
        To send infos to prod tracker, use the get_status method instead
        :return: status name in upper case
        """
        value = super(SmksTaskStatusChoice, self).get()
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

    def send_task_status_to_prod_tracker(self):
        """
        Sends task status to prod tracker
        If task does not exist, does nothing
        """
        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        task_dict = self.prod_tracker_task_dict()
        if not task_dict:
            # Take the task id stored in kabaret's task, or update it if does not exist
            task = self.get_task()
            task_id = task.get_prod_tracker_id()
            task_dict = self._get_prod_tracker_task()
            if not task_dict:
                logger.debug("Can't find task {} from prod tracker, skipping status send".format(
                    self.get_task().name()))
                return
            else:
                task_id = task_dict["id"]
                task.set_prod_tracker_id(task_id)
        else:
            task_id = task_dict["id"]

        try:
            prod_tracker_current_status = prod_tracker.get_task_status(task_dict)
            if self.get() != prod_tracker_current_status:
                prod_tracker.set_task_status(task_id, self.get_status())
        except InvalidIDError:
            # Here we double check if the task exists in prod tracker,
            # as the stored id in the task.get_prod_tracker_id may be outdated
            logger.debug("Can't find task from stored task id, trying to update it")
            task_dict = self._get_prod_tracker_task()

            if not task_dict:
                logger.debug(
                    "Can't find task {} from prod tracker, skipping status send".format(self.get_task().name()))
                return
            else:
                logger.debug("Successfully updated task id")
                task_id = task_dict["id"]
                self.get_task().set_prod_tracker_id(task_id)
                prod_tracker_current_status = prod_tracker.get_task_status(task_dict)
                if self.get() != prod_tracker_current_status:
                    prod_tracker.set_task_status(task_id, self.get_status())

    def get_task(self):
        return self._parent

    def prod_tracker_task_dict(self):
        """
        Override this function by returning a prod tracker task dict if you want to have access to a different one
        than the one from your task.
        Useful for kabaret tasks containing multiple prod tracker tasks like Animation (Blocking, Spline, Anim Polish)
        or for prod tracker tasks not matching the name of the kabaret task.
        If this returns an empty dict, prod tracker task is taken from the name of kabaret's task
        in _get_prod_tracker_task method.
        :return: task dict
        :rtype: dict()
        """
        return dict()

    def _get_prod_tracker_task(self):
        """
        Gets the task infos from prod tracker, if it can't find anything, returns None
        :return: Task infos of dictionary, if nothing was found in prod tracker, returns None
        :rtype: dict or None
        """
        from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
        from smks_studio.flow.burrow.project.asset.asset_task import AssetProductTask

        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")

        # If a prod tracker task is given "by hand" with the prod_tracker_task_dict()
        # tries to get it, if task is not found on prod tracker, returns None
        try:
            if self.prod_tracker_task_dict():
                return self.prod_tracker_task_dict()
        except InvalidIDError as e:
            logger.debug(e)
            return

        prod_tracker = self.root().project().production_tracker_client()
        task = self.get_task()
        if isinstance(task, ShotProductTask):
            shot = task.get_shot()
            if shot.is_sequence():
                sequence = shot
                film = sequence.get_film()
                try:
                    task_dict = prod_tracker.get_task_by_episode_sequence_shot_name(
                        task_name=task.name(),
                        episode_name=film.name(),
                        sequence_name=sequence.name(),
                        shot_name=self.root().project().admin.production_tracker.sequence_name.get()
                    )
                    return task_dict
                except InvalidIDError as e:
                    logger.debug(e)
                    return

            else:
                film = shot.get_film()
                sequence = shot.get_sequence()
                try:
                    task_dict = prod_tracker.get_task_by_episode_sequence_shot_name(
                        task_name=task.name(),
                        episode_name=film.name(),
                        sequence_name=sequence.name(),
                        shot_name=shot.name()
                    )
                    return task_dict
                except InvalidIDError as e:
                    logger.debug(e)
                    return

        elif isinstance(task, AssetProductTask):
            asset = task.get_asset()
            try:
                task_dict = prod_tracker.get_task_of_asset_by_name(
                    task_name=task.name(),
                    asset_name=asset.name()
                )
                return task_dict
            except InvalidIDError as e:
                logger.debug(e)
                return

    def set_task_status_from_prod_tracker(self):
        """
        Sets the task status with the status found from prod tracker
        """
        prod_tracker = self.root().project().production_tracker_client()
        task_dict = self._get_prod_tracker_task()

        # Set the kabaret task status from kitsu, if task exists on kitsu

        task_status = prod_tracker.get_task_status(task_dict)

        if task_status != self.get():
            self.set(task_status)

    def status_filter(self):
        """
        Used to filter status choices coming from prod tracker
        Only statuses that are both in prod tracker statuses and this list will be shown
        If list is empty no filter is done
        :return: statuses list to filter
        :rtype: list(str)
        """
        return []


class PublishTaskStatusChoiceOption(SmksTaskStatusChoice):
    _parent = flow.Parent()

    def status_filter(self):
        statuses = self.root().project().admin.task_statuses
        current_user = self.root().session().cmds.Flow.current_user()
        if current_user["type"] < UserType.PROD:
            return [statuses.work_in_progress.get(),
                    statuses.on_hold.get(),
                    statuses.supervisor_review.get()]
        else:
            return [statuses.work_in_progress.get(),
                    statuses.on_hold.get(),
                    statuses.supervisor_review.get(),
                    statuses.director_review.get(),
                    statuses.retake.get(),
                    statuses.approved.get()
                    ]

    def get_task(self):
        return self._parent.get_task()

    def default(self):
        statuses = self.root().project().admin.task_statuses
        return statuses.work_in_progress.get().upper()

    def _fill_ui(self, ui):
        super(PublishTaskStatusChoiceOption, self)._fill_ui(ui)
        ui["editable"] = True


class SmksTaskStatuses(SmksObject):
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