"""
Shot Module
"""
import os
import logging

from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksAction
from smks_studio.flow.burrow.project.casting import Casting
from smks_studio.flow.organ.project.settings import Settings
from smks_studio.flow.common.action.edit_action import ExploreEditAction

from smks_studio.flow.common.task.tasks import TasksGroupTask
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.common.task.tasks import Tasks


class Montage(SmksObject):
    _shot = flow.Parent()

    ICON = 'edit'

    index = flow.Param(0).ui(hidden=True)
    first = flow.Param(1)
    fade_in = flow.Param(0).ui(hidden=True)
    last = flow.Param(100)
    fade_out = flow.Param(0).ui(hidden=True)
    nb_frames = flow.Computed()
    with flow.group("simulation"):
        simulation_preroll = flow.Param(None)

    def child_value_changed(self, child_value):
        if child_value in (self.first, self.last):
            self.nb_frames.touch()
            return
        super(Montage, self).child_value_changed(child_value)

    def compute_child_value(self, child_value):
        if child_value is self.nb_frames:
            self.nb_frames.set(self.get_nb_frames())

    def get_nb_frames(self):
        return int(self.last.get() or 0) - int(self.first.get() or 0) + 1

    def get_range(self):
        return self.first.get(), self.last.get()

    def get_scene_range(self):
        first = self._shot.get_settings().global_settings.shots_start_frame.get()
        if first is None:
            first = self.first.get()
            last = self.last.get()
        else:
            last = first + self.nb_frames.get() - 1
        return first, last

    def get_range_with_preroll(self):
        first, last = self.get_scene_range()
        preroll = self.simulation_preroll.get()
        if not preroll:
            preroll = self._shot.get_settings().global_settings.simulation_preroll.get()
        return first - preroll, last

    def set_scene_range(self, first, last):
        start_frame = self._shot.get_settings().global_settings.shots_start_frame.get()
        if start_frame:
            first = first - start_frame
            last = last - start_frame
        self.first.set(first)
        self.last.set(last)


class ShotTasks(Tasks):

    def columns(self):
        return ["Title"]

    def path(self):
        return self.path_dirname()

    def _fill_row_cells(self, row, task):
        row.update(dict(
            Title=task.name()
        ))

    def rows(self, filter=''):
        from smks_studio.flow.common.task import STATUS_DONE
        page_num = self.current_page_num()
        page_size = self.page_size()
        filter = filter.lower()
        result = []
        for name in self.mapped_names(page_num, page_size):
            if name.lower() in ('shot_status', 'shot_statut'):
                continue
            if not filter or filter in name.lower():
                item = self.get_mapped(name)
                if self._show_done or item.status.get() != STATUS_DONE:
                    result.append(self.row(item))
        return result


class Shot(TasksGroupTask):

    SHOT_TYPE = 'Shot'
    SHOT_SHORT_TYPE = ''
    FOLDER = 'shots'
    TYPENAME = 'Shot'

    _shots = flow.Parent()

    sequence = flow.Param("").ui(hidden=True)
    shot = flow.Param("").ui(hidden=True)

    explore = flow.Child(ExploreEditAction)
    montage = flow.Child(Montage)
    casting = flow.Child(Casting)
    tasks = flow.Child(ShotTasks).ui(inline_view=True, default_height=130, expanded=True)

    def __init__(self, parent, name):
        super(Shot, self).__init__(parent, name)

    def path_dirname(self):
        return os.path.join(super(Shot, self).path_dirname(), self.FOLDER)

    def title(self):
        return "%s - %s" % (self.sequence.get(), self.shot.get())

    def available_task_types(self):
        return {
            ProductTask.TYPENAME: ProductTask,
        }

    def files_prefix(self):
        return '%s_%s' % (self.SHOT_SHORT_TYPE, self.name())

    def get_settings(self):
        return self._shots.settings

    def get_montage(self):
        return self.montage

    def set_montage(self, montage):
        self.montage.first.set(montage.first.get())
        self.montage.last.set(montage.last.get())

    def get_scene_range(self):
        return self.montage.get_scene_range()

    def get_range_with_preroll(self):
        return self.montage.get_range_with_preroll()


class GoToSettings(flow.Action):

    _shots = flow.Parent()

    def run(self, button):
        return self.get_result(goto=self._shots.settings)


class SyncWithProdTracker(SmksAction):

    _shots = flow.Parent()

    running = flow.BoolParam().ui(hidden=True)
    update_montage = flow.BoolParam(False)

    DEFAULT_MESSAGE = "Synchronise with production tracker:"
    OK = "Synchronise"

    def __init__(self, parent, name):
        super(SyncWithProdTracker, self).__init__(parent, name)
        self._sync_process = None

    def get_buttons(self):
        if self.running.get():
            self.message.set("Synchronizing is currently running")
            return [self.CANCEL]
        return super(SyncWithProdTracker, self).get_buttons()

    def synchronize(self, prod_tracker_shots):
        import time
        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger('kabaret.smks_studio.shot')

        max = float(len(prod_tracker_shots))
        try:
            for i, shot in enumerate(prod_tracker_shots):
                if not shot['name']:
                    continue
                seq_name = shot['sequence']['name']
                if seq_name.startswith("00"):
                    seq_name = seq_name[3:]
                name = "%s_%s" % (seq_name, shot['name'])
                logger.info("Synchronize %r\nprogress:%s" % (name, 100*(i+1)/max))
                if not self._shots.has_mapped_name(name):
                    try:
                        shot_object = self._shots.add(name, Shot)
                    except Exception as e:
                        logger.error("Cannot add %s as shot: %s" % (name, e))
                        continue
                else:
                    shot_object = self._shots.get_mapped(name)

                shot_object._prod_tracker_id.set(shot['id'])

                shot_object.sequence.set(shot['sequence']['name'])
                shot_object.shot.set(shot['name'])

                tasks = prod_tracker.get_shot_tasks(shot)

                if self.update_montage.get():
                    data = shot["data"]
                    if "frame_in" in data:
                        shot_object.montage.first.set(data["frame_in"])
                    if "frame_out" in data:
                        shot_object.montage.last.set(shot["data"]["frame_out"])

                for task in tasks:
                    task_name = task['type']['name']
                    if not shot_object.tasks.has_mapped_name(task_name):
                        task_object = shot_object.tasks.add(task_name, ProductTask)
                    else:
                        task_object = shot_object.tasks.get_mapped(task_name)
                    task_object._prod_tracker_id.set(task['id'])
                    shot_object.tasks.set_mapped_score(task_name, task['type']['priority'])
                if i % 20 == 0:
                    self._shots.touch()
                    time.sleep(1)
                time.sleep(0.05)
        except Exception:
            self.running.set(False)
            raise
        else:
            logger.info("Synchronizing Ended !")

        self.running.set(False)
        self._shots.touch()

    def run(self, button):
        import threading

        if button is self.CANCEL:
            return

        prod_tracker = self.root().project().production_tracker_client()
        prod_tracker_shots = prod_tracker.get_shots()
        burrow_shots = self._shots.mapped_items()

        self.running.set(True)

        self._sync_process = threading.Thread(target=self.synchronize, args=[prod_tracker_shots])
        self._sync_process.start()

    def _fill_ui(self, ui):
        super(SyncWithProdTracker, self)._fill_ui(ui)
        prod_tracker = self.root().project().production_tracker_client(False)
        prod_tracker._fill_ui(ui)
        ui['icon'] = prod_tracker.ICON


class GlobalSettings(SmksObject):
    """
    * Shots Start Frame: First frame of all shots, if None (not set), shots starts at the frame defined in montage
    * Bake Start Frame: Start frame of bake, if None (not set), the bake use the shot actual range
    * Simulation Preroll: Frames count for the preroll, if set, the bake will take count the this number of frame before
    the actual start frame.
    * Bake Samples: inter frame value (e.g. 0,5 = bake one more frame between two frame (1 - 1,5 - 2 - 2,5...))
    * Auto validate bake: If set to True/On, the Animation alembic cache will be validate after the bake.
    """
    ICON = "settings"

    shots_start_frame = flow.Param(None)
    bake_start_frame = flow.Param(None)
    bake_samples = flow.Param(1)
    simulation_preroll = flow.Param(101)

    def reset(self):
        self.shots_start_frame.set(None)
        self.bake_start_frame.set(None)
        self.simulation_preroll.set(101)

    def as_dict(self):
        ret = dict(
            shots_start_frame=self.shots_start_frame.get(),
            bake_start_frame=self.bake_start_frame.get(),
            simulation_preroll=self.simulation_preroll.get(),
        )
        return ret

    def set_settings(self, settings):
        self.shots_start_frame.set(settings.shots_start_frame.get())
        self.bake_start_frame.set(settings.bake_start_frame.get())
        self.simulation_preroll.set(settings.simulation_preroll.get())


class ShotsSettings(Settings):
    global_settings = flow.Child(GlobalSettings).ui(label="Global")

    def set_settings(self, settings):
        super(ShotsSettings, self).set_settings(settings)
        self.global_settings.set_settings(settings.global_settings)
        # self.lighting_render.set_settings(settings.lighting_render)
        # self.compo_render.set_settings(settings.compo_render)

    def as_dict(self):
        result_dict = super(ShotsSettings, self).as_dict()
        result_dict.update(self.global_settings.as_dict())
        # result_dict.update(self.lighting_render.as_dict())
        # result_dict.update(self.compo_render.as_dict())
        return result_dict


class ImportTimelineFile(SmksAction):

    _shots = flow.Parent()

    timeline_file = flow.Param("").ui(editor='path', mode='r', filters="*.otio; *.edl; *.xml")
    update_prod_tracker = flow.BoolParam(True)

    DEFAULT_MESSAGE = "Reset settings with new timeline file (*.otio, *.edl, *.xml)"
    OK = "Import"

    def run(self, button):
        import opentimelineio as otio
        tl = otio.adapters.read_from_file(self.timeline_file.get())

        prod_tracker = None
        if self.update_prod_tracker.get():
            prod_tracker = self.root().project().production_tracker_client()

        for track in tl.video_tracks():
            for item in track:
                if isinstance(item, otio.schema.Clip):
                    name = item.name.rsplit('.', 1)[0]
                    seq, shot = name.rsplit('_', 1)
                    try:
                        shot = self._shots.get_mapped(name)
                    except flow.MappedNameError:
                        shot = self._shots.get_mapped(name)
                    else:
                        range = tl.range_of_child(item)
                        shot.montage.first.set(range.start_time.value)
                        shot.montage.last.set(range.end_time_inclusive().value)
                    if prod_tracker:
                        prod_tracker.update_shot_range(shot._prod_tracker_id.get(), *shot.montage.get_range())
                        shot.touch()
            self._shots.touch()


class Shots(Tasks):
    ICON = 'sequence'
    TYPENAME = "Bank Production"

    settings = flow.Child(ShotsSettings)
    edit_settings = flow.Child(GoToSettings)
    sync_with_prod_tracker = flow.Child(SyncWithProdTracker).ui(label="Synchronise With Prod Tracker")
    import_timeline = flow.Child(ImportTimelineFile)

    @classmethod
    def mapped_type(cls):
        return Shot

    def available_task_types(self):
        return {
            Shot.TYPENAME: Shot,
        }

    def get_settings(self):
        return self.settings

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserDepartments, UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST):
            ui['expanded'] = True
            return

        shot_departments = (UserDepartments.MOD, UserDepartments.SHADING, UserDepartments.SETUP)
        ui['expanded'] = any(dpt in current_user['departments'] for dpt in shot_departments)

    def columns(self):
        return ['Title', 'Montage', 'Status', 'Date']

    def _fill_row_cells(self, row, shot):
        super(Shots, self)._fill_row_cells(row, shot)
        row["Montage"] = "%s -> %s" % (shot.montage.first.get(), shot.montage.last.get())
