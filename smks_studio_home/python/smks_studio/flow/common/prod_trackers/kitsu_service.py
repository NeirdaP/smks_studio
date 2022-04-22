"""
Module to launch a kitsu service that will update smks studio infos
"""
import gazu
import logging
import threading
from kabaret.app.session import KabaretSession
from kabaret.flow.exceptions import MappedNameError
from smks_kabaret.flow.actors import SmksFlow
import sys
from smks_studio.flow.common.prod_trackers.kitsu import KitsuClient


class KitsuService(KabaretSession):

    """
    Kabaret session which runs a Kitsu service
    """

    def _create_actors(self):
        SmksFlow(self)

    def on_status_changed(self, data):
        """
        Function called when any task status changes on Kitsu
        :param dict data: Gazu event's data
        """
        logger = logging.getLogger("kitsu_service")
        project_id = data["project_id"]
        project = gazu.project.get_project(project_id)
        project_name = project["name"]

        task_id = data["task_id"]
        task = gazu.task.get_task(task_id)
        task_type = task["task_type"]["for_entity"]

        if task_type == "Shot":

            shot_name = task["entity"]["name"]
            sequence_name = task["sequence"]["name"]
            film_name = task["episode"]["name"]
            task_name = task["task_type"]["name"]
            smks_task_status = self.get_smks_shot_task_status_object(project_name, film_name, sequence_name, shot_name, task_name)

            if not smks_task_status:
                logger.debug("Did not find task '{}' from shot '{}' from sequence '{}' "
                             "from film '{}' in '{}' project".format(task_name,
                                                                     shot_name,
                                                                     sequence_name,
                                                                     film_name,
                                                                     project_name))
                return

            new_task_status_id = data["new_task_status_id"]
            new_task_status_name = gazu.task.get_task_status(new_task_status_id)["short_name"]

            task_status = new_task_status_name.upper()

            try:
                smks_task_status.set(task_status)
            except ValueError as e:
                logger.debug("Failed to update task '{}' from shot '{}' from sequence '{}' "
                             "from film '{}' in '{}' project to status '{}'".format(task_name,
                                                                                    shot_name,
                                                                                    sequence_name,
                                                                                    film_name,
                                                                                    project_name,
                                                                                    task_status))
                logger.debug("Error : {}".format(e))

            else:
                logger.debug("Successfully updated task '{}' from shot '{}' from sequence '{}' "
                             "from film '{}' in '{}' project to status '{}'".format(task_name,
                                                                                    shot_name,
                                                                                    sequence_name,
                                                                                    film_name,
                                                                                    project_name,
                                                                                    task_status))

        elif task_type == "Asset":
            asset_name = task["entity"]["name"]
            task_name = task["task_type"]["name"]
            smks_task_status = self.get_smks_asset_task_object(project_name, asset_name, task_name)

            if not smks_task_status:
                logger.debug("Did not find task '{}' from asset '{}' in '{}' project".format(task_name,
                                                                                             asset_name,
                                                                                             project_name))
                return

            new_task_status_id = data["new_task_status_id"]
            new_task_status_name = gazu.task.get_task_status(new_task_status_id)["short_name"]
            task_status = new_task_status_name.upper()

            try:
                smks_task_status.status.set(task_status)

            except ValueError as e:
                logger.debug(e)

            else:
                logger.debug("Successfully updated status of task '{}' from asset '{}' in '{}' "
                             "project to status '{}'".format(task_name,
                                                             asset_name,
                                                             project_name,
                                                             task_status))

    def get_smks_asset_task_object(self, project_name, asset_name, task_name):
        """
        Gets the smks asset task object from project name, asset_name and task name
        :param str project_name: name of the project
        :param asset_name: name of the asset
        :param task_name: name of the task
        :return: None or Task
        :rtype: NoneType or Task
        """

        oid = "/{}/assets/{}/tasks/{}".format(project_name,
                                              asset_name,
                                              task_name)

        try:
            return self.get_actor("Flow").get_object(oid)
        except MappedNameError:
            return

    def get_smks_shot_task_status_object(self, project_name, film_name, sequence_name, shot_name, task_name):

        smks_project = self.get_actor("Flow").get_object("/{}".format(project_name))

        oid = "/{}/films/{}/sequences/{}/shots/{}/tasks/{}/status".format(project_name,
                                                                          film_name,
                                                                          sequence_name,
                                                                          shot_name,
                                                                          task_name)
        # Check if its a sequence
        if smks_project.admin.production_tracker.sequence_name.get() == shot_name:
            oid = "/{}/films/{}/sequences/{}/tasks/{}/status".format(project_name,
                                                              film_name,
                                                              sequence_name,
                                                              task_name)

        # Handle exceptions for anim statuses and render statuses
        smks_task_names = smks_project.admin.production_tracker

        blocking = smks_task_names.anim_blocking_task_name.get()
        spline = smks_task_names.anim_spline_task_name.get()
        polish = smks_task_names.anim_polish_task_name.get()
        clean = smks_task_names.anim_clean_task_name.get()

        lighting_render = smks_task_names.lighting_render_task_name.get()
        compo_render = smks_task_names.compositing_render_task_name.get()

        if task_name in (lighting_render,
                         compo_render):

            oid.replace("status", "render")

        elif task_name in (blocking,
                           spline,
                           polish,
                           clean):
            oid.replace(task_name, smks_task_names.anim_task_name.get())

            if task_name == blocking:
                oid.replace("status", "blocking")

            elif task_name == spline:
                oid.replace("status", "spline")

            elif task_name == polish:
                oid.replace("status", "polish")

            elif task_name == clean:
                oid.replace("status", "clean")

        try:
            return self.get_actor("Flow").get_object(oid)
        except MappedNameError:
            return

    def start(self):

        # create logger
        smks_logger = logging.getLogger('kitsu_service')
        smks_logger.setLevel(logging.DEBUG)
        smks_logger.addHandler(logging.StreamHandler(sys.stdout))
        self.cmds.Cluster.connect("192.168.1.215", "6379", "SMKS", "0", "")

        kitsu_url = "https://supamonks.cg-wire.com"
        gazu.set_host("{}/api".format(kitsu_url))
        gazu.set_event_host(kitsu_url)
        gazu.log_in("steeve@supamonks.com", "supamonk09,")

        event_client = gazu.events.init()

        gazu.events.add_listener(event_client, "task:status-changed", self.on_status_changed)
        threading.Thread(target=gazu.events.run_client, args=[event_client]).start()


if __name__ == "__main__":

    KitsuService().start()
