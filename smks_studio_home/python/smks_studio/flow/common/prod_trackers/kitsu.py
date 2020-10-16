# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import getpass

from kabaret import flow

import gazu

from . import ProdTrackerClient


class KitsuClient(ProdTrackerClient):
    PREVIEWS_FOLDER = 'KITSU_PREVIEWS'

    ICON = 'kitsu'

    kitsu_url = flow.Param("https://supamonks.cg-wire.com")
    login = flow.Param("steeve@supamonks.com")
    _password = flow.Param("supamonk09,").ui(editor="password")
    project_name = flow.Param("")

    def __init__(self, parent, name):
        super(KitsuClient, self).__init__(parent, name)
        if not self.project_name.get():
            self.project_name.set(self.root().project().name())
        self.project = dict()

    def connect(self):
        gazu.client.set_host("%s/api" % self.kitsu_url.get())
        gazu.log_in(self.login.get(), self._password.get())
        self.project = gazu.project.get_project_by_name(self.project_name.get())

    def is_connected(self):
        return bool(self.project)

    def get_assets(self):
        assets = []
        types = dict()
        for asset in gazu.asset.all_assets_for_project(self.project):
            type = asset["entity_type_id"]
            if type not in types:
                types[type] = gazu.asset.get_asset_type(type)["name"]
            asset["type"] = types[type]
            assets.append(asset)
        return assets

    def get_shots(self):
        shots = []
        sequences = dict()
        for shot in gazu.shot.all_shots_for_project(self.project):
            sequence = shot['parent_id']
            if sequence not in sequences:
                sequences[sequence] = gazu.shot.get_sequence_from_shot(shot)
            shot["sequence"] = sequences[sequence]
            shots.append(shot)
        return shots

    def get_asset_tasks(self, asset):
        tasks = []
        types = dict()
        for task in gazu.task.all_tasks_for_asset(asset):
            type = task["task_type_name"]
            if type not in types:
                types[type] = gazu.task.get_task_type_by_name(type)
            task["type"] = types[type]
            tasks.append(task)
        return sorted(tasks, key=lambda x: int(x['type']['priority']))

    def get_shot_tasks(self, shot):
        tasks = []
        types = dict()
        for task in gazu.task.all_tasks_for_shot(shot):
            type = task["task_type_name"]
            if type not in types:
                types[type] = gazu.task.get_task_type_by_name(type)
            task["type"] = types[type]
            tasks.append(task)
        return sorted(tasks, key=lambda x: int(x['type']['priority']))

    def get_previews(self, task):
        result = []
        for comment in gazu.task.all_comments_for_task(task):
            previews = comment['previews']
            if not previews:
                continue
            for preview in previews:
                result.append(preview)
        return result

    def download_preview(self, preview):
        import tempfile

        previews_folder = os.path.join(tempfile.gettempdir(), self.PREVIEWS_FOLDER)
        path = os.path.join(previews_folder, '%s.%s' % (preview['id'], preview['extension']))
        if not os.path.isdir(previews_folder):
            os.makedirs(previews_folder)
        if not os.path.isfile(path):
            gazu.files.download_preview_file(preview['id'], path)
        return path

    def update_shot_range(self, shot_id, frame_in, frame_out):
        gazu.shot.update_shot_data(shot_id, dict(frame_in=frame_in, frame_out=frame_out))

    def set_task_status(self, task_id, status):
        status = gazu.task.get_task_status_by_short_name(status.lower())
        gazu.task.add_comment(task_id, status, "%s change the status" % getpass.getuser())
