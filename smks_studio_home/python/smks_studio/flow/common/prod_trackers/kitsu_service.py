"""
Module to launch a kitsu service that will update smks studio info
"""
import sys
import logging
import time

import gazu

from kabaret.app.session import KabaretSession
from kabaret.flow.exceptions import MappedNameError, MissingRelationError

from smks_kabaret.flow.actors import SmksFlow
from smks_kabaret.flow.cluster import ClusterWithCredentials
from smks_studio.flow.common.prod_trackers.exceptions import \
    TaskNotFoundError, AssetNotFoundError, ShotNotFoundError, SequenceNotFoundError

start_time = 0


class KitsuService(KabaretSession):

    """
    Kabaret session which runs a Kitsu service
    """
    
    def __init__(self, name=None, debug=False):
        super(KitsuService, self).__init__(name, debug)
        global start_time
        start_time = time.time()
        # Create logger
        self.kitsu_logger = logging.getLogger('kitsu_service')
        self.kitsu_logger.setLevel(logging.INFO)
        if "--debug" in sys.argv[1:]:
            self.kitsu_logger.setLevel(logging.DEBUG)

        # Connect to Kitsu
        self.connect_to_kitsu()

        # Disable kabaret logger so it does not flood the logs with internal errors and tracebacks
        kabaret_logger = logging.getLogger("kabaret")
        kabaret_logger.handlers = []
        kabaret_logger.addHandler(logging.NullHandler())

        default_log_handler = logging.StreamHandler(sys.stdout)
        log_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s: %(message)s')
        default_log_handler.setFormatter(log_formatter)
        self.kitsu_logger.addHandler(default_log_handler)

    def event(function):
        def handled_function(self, *args, **kwargs):
            global start_time
            current_time = time.time()
            if current_time - start_time >= 432000:  # 5 days
                self.kitsu_logger.debug("It's been 5 days since Kitsu's connection ! "
                                        "Refreshing Kitsu's authentication token")
                self.refresh_token()
                start_time = current_time

            self.kitsu_logger.debug("Triggering event '{}'".format(function.__name__))
            data = args[-1]
            project_id = data["project_id"]
            project = gazu.project.get_project(project_id)
            kabaret_project_name = self.get_kabaret_project_name_from_kitsu_project_name(project["name"])
            if not kabaret_project_name:
                return
            kabaret_project = self.get_kabaret_project_from_name(kabaret_project_name)
            if not self.check_if_burrow_project(kabaret_project):

                self.kitsu_logger.debug("Project '{}' is not supported by Kitsu Service as it is not a "
                                       "BurrowProject type".format(project["name"]))
            else:
                function(self, *args, **kwargs)

        return handled_function

    def connect_to_kitsu(self):
        args = self.parse_command_line_args(sys.argv[1:])

        self.cmds.Cluster.smksconnect(*args[1:6])

        kitsu_url = "https://supamonks.cg-wire.com"
        gazu.set_host("{}/api".format(kitsu_url))
        gazu.set_event_host(kitsu_url)
        gazu.log_in("supaservice@supamonks.com", "8dGYZqby!$JqWy")

        self.kitsu_logger.debug("Successfully authenticated on Kitsu")

    def refresh_token(self):
        gazu.refresh_token()
        self.kitsu_logger.debug("Successfully refreshed Kitsu token")

    def _create_actors(self):
        SmksFlow(self)
        ClusterWithCredentials(self)

    def log_user_from_event(self, event):
        person_id = event["person_id"]
        person = gazu.person.get_person(person_id)
        person_name = person["full_name"]
        self.kitsu_logger.debug("Receiving kitsu event from user {}".format(person_name))

    @event
    def on_status_changed(self, data):
        """
        Function called when any task status changes on Kitsu
        :param dict data: Gazu event's data
        """
        self.log_user_from_event(data)

        task_id = data["task_id"]
        task = gazu.task.get_task(task_id)

        try:
            tracked_task = self.get_tracked_task_from_kitsu_task(task)
        except TaskNotFoundError as e:
            self.kitsu_logger.debug(e)
            return
        new_task_status_id = data["new_task_status_id"]
        new_task_status_name = gazu.task.get_task_status(new_task_status_id)["short_name"]

        task_status = new_task_status_name.upper()

        try:
            tracked_task.set(task_status)
        except ValueError as e:
            self.kitsu_logger.debug("Failed to update '{}' to status '{}'\nError : {}".format(tracked_task.oid(),
                                                                                              task_status, e))

        else:
            self.kitsu_logger.debug("Successfully updated '{}' to status '{}'".format(tracked_task.oid(),
                                                                                      task_status))

    @event
    def on_new_task(self, data):

        task_id = data["task_id"]
        task = gazu.task.get_task(task_id)
        asset_name = task["entity"]["name"]
        task_name = task["task_type"]["name"]
        try:
            tracked_task = self.get_tracked_task_from_kitsu_task(task)
            tracked_task.set_prod_tracker_id(task_id)
        except TaskNotFoundError as e:
            self.kitsu_logger.debug("Failed to update prod tracker id of task '{}' from asset '{}': {}".format(task_name, asset_name, e))
        else:
            self.kitsu_logger.debug("Successfully updated prod tracker id of task '{}'".format(task_name))

    @event
    def on_new_asset(self, data):

        asset_id = data["asset_id"]
        asset = gazu.asset.get_asset(asset_id)
        asset_name = asset["name"]
        try:
            kabaret_asset = self.get_kabaret_asset_from_kitsu_asset(asset)
            kabaret_asset.set_prod_tracker_id(asset_id)
        except Exception as e:
            self.kitsu_logger.debug("Failed to update prod tracker id of asset '{}': {}".format(asset_name, e))
        else:
            kabaret_asset.set_prod_tracker_id(asset_id)
            self.kitsu_logger.debug("Successfully updated prod tracker id of asset '{}'".format(asset_name))

    @event
    def on_new_shot(self, data):
        shot_id = data["shot_id"]
        shot = gazu.shot.get_shot(shot_id)
        shot_name = shot["name"]

        try:
            kabaret_shot = self.get_kabaret_shot_from_kitsu_shot(shot)
        except Exception as e:
            self.kitsu_logger.debug("Failed to update prod tracker id of shot '{}': '{}'".format(shot_name, e))
        else:
            kabaret_shot.set_prod_tracker_id(shot_id)
            self.kitsu_logger.debug("Successfully updated prod tracker id of shot '{}'".format(shot_name))

    def get_kabaret_asset_from_kitsu_asset(self, asset):
        project_id = asset["project_id"]
        kitsu_project = gazu.project.get_project(project_id)
        kitsu_project_name = kitsu_project["name"]
        kabaret_project_name = self.get_kabaret_project_name_from_kitsu_project_name(kitsu_project_name)
        asset_name = asset["name"]
        kabaret_asset = self.get_kabaret_asset(kabaret_project_name, asset_name)
        return kabaret_asset

    def get_kabaret_shot_from_kitsu_shot(self, shot):
        """
        Returns the related Kabaret shot from the given prod tracker shot dict.
        If prod tracker shot name matches sequence's shot name in the prod tracker settings of kabaret project,
        returns a sequence instead.

        :param dict shot: prod tracker shot
        :return: kabaret shot object or kabaret sequence object
        :rtype: Shot or Sequence
        """
        kitsu_project_name = shot["project_name"]
        kabaret_project_name = self.get_kabaret_project_name_from_kitsu_project_name(kitsu_project_name)
        kabaret_project = self.get_kabaret_project_from_name(kabaret_project_name)
        prod_tracker = kabaret_project.admin.production_tracker
        project_id = shot["project_id"]
        kitsu_project = gazu.project.get_project(project_id)
        kitsu_project_name = kitsu_project["name"]
        shot_name = shot["name"]
        sequence_name = shot["sequence_name"]
        film_name = shot["episode_name"]
        # Check if it's a sequence
        if shot_name == prod_tracker.sequence_name.get():
            kabaret_object = self.get_kabaret_sequence(kabaret_project_name, film_name, sequence_name)
        else:
            kabaret_object = self.get_kabaret_shot(kabaret_project_name, film_name, sequence_name, shot_name)
        return kabaret_object

    def get_kabaret_project_from_kitsu_project(self, project):
        kitsu_project_name = project["name"]
        kabaret_project_name = self.get_kabaret_project_name_from_kitsu_project_name(kitsu_project_name)
        kabaret_project = self.get_kabaret_project_from_name(kabaret_project_name)
        return kabaret_project

    def get_kabaret_project_from_name(self, project_name):
        return self.get_actor("Flow").get_project_root(project_name).project()

    def get_kabaret_asset(self, project_name, asset_name):
        oid = "/{}/assets/{}".format(project_name, asset_name)
        try:
            return self.get_actor("Flow").get_object(oid)
        except MappedNameError:
            raise AssetNotFoundError("Could not find asset '{}' under project '{}'".format(asset_name, project_name))

    def get_kabaret_shot(self, project_name, film_name, sequence_name, shot_name):
        oid = "/{}/films/{}/sequences/{}/shots/{}".format(project_name, film_name, sequence_name, shot_name)
        try:
            return self.get_actor("Flow").get_object(oid)
        except MappedNameError:
            raise ShotNotFoundError("Could not find shot '{}' in sequence '{}' "
                                    "of film '{}' for project '{}'".format(shot_name,
                                                                           sequence_name,
                                                                           film_name,
                                                                           project_name))

    def get_kabaret_sequence(self, project_name, film_name, sequence_name):
        oid = "/{}/films/{}/sequences/{}".format(project_name,
                                                 film_name,
                                                 sequence_name)
        try:
            return self.get_actor("Flow").get_object(oid)
        except MappedNameError:
            raise SequenceNotFoundError("Could not find sequence '{}' "
                                        "of film '{}' for project '{}'".format(sequence_name,
                                                                               film_name,
                                                                               project_name))

    def get_asset_tracked_task_object(self, project_name, asset_name, task_name):
        """
        Gets the smks asset task object from project name, asset_name and task name
        :param str project_name: name of the project
        :param asset_name: name of the asset
        :param task_name: name of the task
        :return: None or Task
        :rtype: NoneType or Task
        """

        oid = "/{}/assets/{}/tasks/{}/task_tracker".format(
            project_name,
            asset_name,
            task_name
        )
        try:
            task_tracker = self.get_actor("Flow").get_object(oid)
        except (MappedNameError, MissingRelationError, ValueError) as e:
            self.kitsu_logger.debug(e)
            return
        else:
            try:
                return task_tracker.get_tracked_task(task_name)
            except TaskNotFoundError as e:
                self.kitsu_logger.debug(e)
                return

    def get_shot_tracked_task_object(self, project_name, film_name, sequence_name, shot_name, task_name):
        """
        Gets the smks shot task tracker object
        Returns None if nothing is found
        :param str, project_name: name of the project
        :param str, film_name: name of the film
        :param str, sequence_name: name of the sequence
        :param str, shot_name: name of the shot
        :param str, task_name: name of the task
        :return: Task object or None
        :rtype: NoneType or SmksObject
        """
        try:
            kabaret_project = self.get_kabaret_project_from_name(project_name)
        except KeyError as e:
            self.kitsu_logger.debug(e)
            return

        prod_tracker_settings = kabaret_project.admin.production_tracker
        kabaret_task_name = prod_tracker_settings.get_kabaret_task_name_from_prod_tracker_task_name(task_name)
        if not kabaret_task_name:
            return
        # Check if its a sequence
        if prod_tracker_settings.sequence_name.get() == shot_name:
            oid = "/{}/films/{}/sequences/{}/tasks/{}/task_tracker".format(
                project_name,
                film_name,
                sequence_name,
                kabaret_task_name
            )

        else:
            oid = "/{}/films/{}/sequences/{}/shots/{}/tasks/{}/task_tracker".format(
                project_name,
                film_name,
                sequence_name,
                shot_name,
                kabaret_task_name
            )

        try:
            task_tracker = self.get_actor("Flow").get_object(oid)
        except (MappedNameError, MissingRelationError, ValueError) as e:
            self.kitsu_logger.debug(e)
            return
        else:
            try:
                return task_tracker.get_tracked_task(task_name)
            except TaskNotFoundError as e:
                self.kitsu_logger.debug(e)
                return

    def get_all_kitsu_burrow_projects(self):
        """
        Functions to get all kitsu projects that are made with BurrowProject
        :return: Kitsu Projects
        :rtype: list[dict], list[dict]
        """
        projects = gazu.project.all_projects()
        kitsu_projects = list()
        kabaret_projects = list()
        for project in projects:
            kabaret_project_name = self.get_kabaret_project_name_from_kitsu_project_name(project["name"])
            if not kabaret_project_name:
                continue
            kabaret_project = self.get_kabaret_project_from_name(kabaret_project_name)
            if self.check_if_burrow_project(kabaret_project):
                kitsu_projects.append(project)
                kabaret_projects.append(kabaret_project)

        return kitsu_projects, kabaret_projects

    @staticmethod
    def check_if_burrow_project(kabaret_project):
        """
        Check if given kabaret_project is a burrow project
        :param kabaret_project: kabaret project
        :return: True or False, returns False if no project corresponds in kabaret
        :rtype: bool
        """
        from smks_studio.flow.burrow.project import BurrowProject
        return isinstance(kabaret_project, BurrowProject)

    def update_smks_from_kitsu(self):
        """
        Updates all smks prod tracker related content with info coming from Kitsu
        Used first when launching the kitsu service to ensure everything is synchronised
        Updates:
        - Status ids
        - Shot ids
        - Sequence ids
        - Current Task Statuses
        """

        self.kitsu_logger.debug("Updating all Kabaret prod tracker related content from Kitsu")
        kitsu_projects, kabaret_projects = self.get_all_kitsu_burrow_projects()
        # Here we want to get all the tasks from all possible entities
        # We don't use the simpler gazu.task.all_tasks_for_project(project) as the returned info are not sufficient

        for kitsu_project, kabaret_project in zip(kitsu_projects, kabaret_projects):

            self.update_all_tasks(kitsu_project, kabaret_project)
            self.update_all_assets(kitsu_project, kabaret_project)
            self.update_all_shots(kitsu_project, kabaret_project)

    def update_all_tasks(self, kitsu_project, kabaret_project):
        for task in gazu.task.all_tasks_for_project(kitsu_project):
            task = gazu.task.get_task(task["id"])
            # Set status
            self.set_task_status_from_kitsu_task(task)

            # Set task id
            self.set_task_id_from_kitsu_task(task)

    def update_all_assets(self, kitsu_project, kabaret_project):
        for asset in gazu.asset.all_assets_for_project(kitsu_project):
            try:
                kabaret_asset = kabaret_project.assets.get_mapped(asset["name"])
            except MappedNameError:
                self.kitsu_logger.debug(
                    "Could not find asset '{}' in '{}' project".format(
                        asset["name"],
                        kabaret_project.name()
                    )
                )
                continue

            kabaret_asset.set_prod_tracker_id(asset["id"])
            self.kitsu_logger.debug(
                "Successfully connected asset '{}' from '{}' project".format(
                    kabaret_asset.name(),
                    kabaret_project.name()
                )
            )

    def update_all_shots(self, kitsu_project, kabaret_project):

        for shot in gazu.shot.all_shots_for_project(kitsu_project):
            # Gazu meets an error when parent id is None so we check it first
            if not shot["parent_id"]:
                self.kitsu_logger.debug("Shot '{}' has no parent, skipping".format(shot["name"]))
                continue

            sequence = gazu.shot.get_sequence_from_shot(shot)
            if not sequence["parent_id"]:
                self.kitsu_logger.debug("Sequence '{} has no parent', skipping".format(sequence["name"]))
                continue

            episode = gazu.shot.get_episode_from_sequence(sequence)
            shot_name = shot["name"]
            sequence_name = sequence["name"]
            film_name = episode["name"]
            project_name = kabaret_project.name()

            # Check if its a sequence
            if kabaret_project.admin.production_tracker.sequence_name.get() == shot_name:
                try:
                    kabaret_object = self.get_kabaret_sequence(project_name, film_name, sequence_name)
                except SequenceNotFoundError:
                    self.kitsu_logger.debug(
                        "Could not find sequence '{}' in film '{}' "
                        "for project '{}'".format(
                            sequence_name,
                            film_name,
                            project_name)
                    )
                    continue
                else:
                    message = "Successfully connected sequence '{}' " \
                        "of film '{}' for project '{}'".format(
                            sequence_name,
                            film_name,
                            project_name
                        )

            else:
                try:
                    kabaret_object = self.get_kabaret_shot(
                        project_name,
                        film_name,
                        sequence_name,
                        shot_name
                    )

                except ShotNotFoundError:
                    self.kitsu_logger.debug(
                        "Could not find shot '{}' in sequence '{}' "
                        "of film '{}' for project '{}'".format(
                            shot["name"],
                            sequence["name"],
                            episode["name"],
                            project_name)
                    )
                    continue

                else:
                    message = "Successfully connected shot '{}' in sequence '{}' " \
                        "of film '{}' for project '{}'".format(
                            shot_name,
                            sequence_name,
                            film_name,
                            project_name
                        )

            kabaret_object.set_prod_tracker_id(shot["id"])
            self.kitsu_logger.debug(message)

    def set_task_id_from_kitsu_task(self, task):
        from smks_studio.flow.common.task.status import TrackedTask
        try:
            tracked_task = self.get_tracked_task_from_kitsu_task(task)
        except TaskNotFoundError:
            pass
        else:
            # In an older version of the pipe, it could return a base Value type if the task was not meant to be tracked
            # Should not be the case anymore, but we check the type just in case
            if not isinstance(tracked_task, TrackedTask):
                return
            tracked_task.set_prod_tracker_id(task["id"])
            self.kitsu_logger.debug("Successfully updated prod tracker id of task '{}'".format(
                tracked_task.oid()))

    def set_task_status_from_kitsu_task(self, task):
        try:
            tracked_task = self.get_tracked_task_from_kitsu_task(task)
        except TaskNotFoundError as e:
            pass
        else:
            task_status_id = task["task_status_id"]
            task_status = gazu.task.get_task_status(task_status_id)
            task_status_name = task_status["short_name"].upper()

            try:
                tracked_task.set(task_status_name)
            except ValueError as e:
                self.kitsu_logger.debug("Failed to update '{}' to status '{}'".format(tracked_task.oid(),
                                                                                      task_status_name))
                self.kitsu_logger.debug("Error : {}".format(e))
            else:
                self.kitsu_logger.debug("Successfully updated '{}' to status '{}'".format(tracked_task.oid(),
                                                                                          task_status_name))

    def get_tracked_task_from_kitsu_task(self, task_dict):
        """
        Gets the smks task status object related to the given kitsu task dict
        If nothing is found, returns None
        :param dict task_dict: kitsu's task info from gazu.task.get_task(task_id)
        """
        from smks_studio.flow.common.task.status import TrackedTask
        project_id = task_dict["project_id"]
        project = gazu.project.get_project(project_id)
        kabaret_project_name = self.get_kabaret_project_name_from_kitsu_project_name(project["name"])
        entity_type_id = task_dict["entity_id"]
        task_type = task_dict["task_type"]
        task_type_name = task_type["name"]
        entity = gazu.entity.get_entity(entity_type_id)
        if entity["type"] == "Shot":
            shot = entity
            shot_name = shot["name"]
            sequence = gazu.shot.get_sequence_from_shot(shot)
            if not sequence["parent_id"]:
                raise TaskNotFoundError("Sequence '{}' has no parent, can't find task status".format(
                    sequence["name"]))
            sequence_name = sequence["name"]
            film = gazu.shot.get_episode_from_sequence(sequence)
            film_name = film["name"]

            tracked_task = self.get_shot_tracked_task_object(
                kabaret_project_name,
                film_name,
                sequence_name,
                shot_name,
                task_type_name
            )

            if not tracked_task or not isinstance(tracked_task, TrackedTask):

                raise TaskNotFoundError("Could not find task '{}' from shot '{}' from sequence '{}' "
                                        "from film '{}' in '{}' project".format(task_type_name,
                                                                                shot_name,
                                                                                sequence_name,
                                                                                film_name,
                                                                                kabaret_project_name))

            else:
                return tracked_task

        elif entity["type"] == "Asset":
            asset_name = task_dict["entity"]["name"]

            tracked_task = self.get_asset_tracked_task_object(
                kabaret_project_name,
                asset_name,
                task_type_name
            )

            if not tracked_task or not isinstance(tracked_task, TrackedTask):
                raise TaskNotFoundError(
                    "Could not find task '{}' from asset '{}' in '{}' project".format(
                        task_type_name,
                        asset_name,
                        kabaret_project_name
                    )
                )

            else:
                return tracked_task

        else:
            raise TaskNotFoundError("Entity Type '{}' is not supported".format(task_type["for_entity"]))

    def get_kabaret_project_name_from_kitsu_project_name(self, name):
        """
        Gets the kabaret project name from kitsu project name
        :param str name: name of the kitsu project
        :return: name of the corresponding kabaret project, or None if nothing is found
        :rtype: str or NoneType
        """
        flow_actor = self.get_actor('Flow')
        kabaret_project_names = [name for name, info in flow_actor.get_projects_info()]
        for kabaret_project_name in kabaret_project_names:
            try:
                kabaret_project = flow_actor.get_project_root(kabaret_project_name).project()
            except Exception as e:
                if "Could not create project" in str(e):
                    continue
                elif "No module named" in str(e):
                    continue
                else:
                    raise Exception(e)
            try:
                kitsu_project_name = kabaret_project.admin.production_tracker.kitsu.project_name.get()
            except AttributeError:
                continue
            if name == kitsu_project_name:
                return kabaret_project_name

    def start(self):

        # Update Kabaret from Kitsu
        self.update_smks_from_kitsu()
        event_client = gazu.events.init()

        # Connect events
        gazu.events.add_listener(event_client, "task:status-changed", self.on_status_changed)
        gazu.events.add_listener(event_client, "task:new", self.on_new_task)
        gazu.events.add_listener(event_client, "asset:new", self.on_new_asset)
        gazu.events.add_listener(event_client, "shot:new", self.on_new_shot)

        gazu.events.run_client(event_client)


if __name__ == "__main__":

    KitsuService(debug=True).start()
