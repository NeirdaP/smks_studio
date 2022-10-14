import csv
import getpass
import os
import random
import tempfile
import time

from kabaret import flow
from smks_kabaret.flow import SmksObject, SmksAction
from smks_studio.flow.common.action.resolve import ResolveEdit
from smks_studio.flow.common.task.status import PublishTrackedTask


MARKER_COLORS = [  # Available color in Resolve
    "Blue", "Cyan", "Green", "Yellow", "Pink",
    "Purple", "Fuchsia", "Rose", "Lavender", "Sky",
    "Mint", "Lemon", "Sand", "Cocoa", "Cream"
]


class InitProject(SmksAction):

    def run(self, button):
        from opentimelineio import schema, opentime, adapters
        from smks_studio.utils.file import (
            get_ffmpeg_sequence_pattern, get_resolve_sequence_path
        )
        from smks_studio.flow.common.dcc_scripts.resolve import utils
        from smks_studio.flow.burrow.project.shot import AnimTask, LightingTask, CompTask

        resolve = utils.get_resolve_object()

        project = resolve.GetProjectManager().GetCurrentProject()
        media_pool = project.GetMediaPool()
        root_folder = media_pool.GetRootFolder()
        folders = dict()
        folders['/'] = root_folder

        for film in self.root().project().films.mapped_items():
            frame_rate = film.settings.image.frame_rate.get()
            if utils.is_dir(project, "{}".format(film.name())):
                continue
            film_folder = media_pool.AddSubFolder(root_folder, film.name())
            folders["/{}".format(film.name())] = film_folder
            media_pool.SetCurrentFolder(film_folder)

            for folder in ("SOUND", "ANIMATIC", "CONFO", "CONFO_ELEMENTS"):
                new_folder = media_pool.AddSubFolder(film_folder, folder)
                folders['/{}/{}'.format(film.name(), folder)] = new_folder

            blasts_folder = media_pool.AddSubFolder(film_folder, "BLAST")
            for folder in ("LAYOUT", "ANIM", "FX"):
                new_folder = media_pool.AddSubFolder(blasts_folder, folder)
                folders['/{}/BLAST/{}'.format(film.name(), folder)] = new_folder

            renders_folder = media_pool.AddSubFolder(film_folder, "RENDER")
            for folder in ("LIGHTING", "COMPO", "POLISH"):
                new_folder = media_pool.AddSubFolder(renders_folder, folder)
                folders['/{}/RENDER/{}'.format(film.name(), folder)] = new_folder

            film_name = film.name()

            tasks_types_by_folder = dict({
                "/{}/BLAST/ANIM".format(film_name): AnimTask,
                # "/{}/RENDER/LIGHTING".format(film_name): LightingTask,
                "/{}/RENDER/COMPO".format(film_name): CompTask,
                # "/{}/RENDER/POLISH".format(film_name): PolishTask,  # Not Yet Implemented
            })

            clips_per_tracks = dict()
            for task_type in tasks_types_by_folder.values():
                clips_per_tracks[task_type.TYPENAME] = []

            for sequence in film.sequences.mapped_items():
                for shot in sequence.shots.mapped_items():  # type: Shot
                    if not shot.name().startswith('P') and not shot.name().startswith('S'):
                        continue
                    for folder, task_type in tasks_types_by_folder.items():
                        media_pool.SetCurrentFolder(folders[folder])
                        task = shot.tasks.get_task_of_type(task_type)  # type: ProductTask
                        if not task:
                            continue
                        images = task.default_images_product()
                        if not images:
                            continue
                        image_products = images.folder.products(update=False, ensure_valid=True)
                        if not image_products:
                            image_products = images.folder.products(update=True, ensure_valid=True)

                        medias = []
                        for product_name, product in image_products.items():
                            if not product:
                                continue
                            path = get_resolve_sequence_path(product[1], product[2], product[3])
                            pattern = get_ffmpeg_sequence_pattern(product[1])
                            media = {
                                "FilePath": pattern.replace('\\', '/'),
                                "ResolveFilePath": path.replace('\\', '/'),
                                "StartIndex": product[2], "EndIndex": product[3],
                                "Duration": product[3] - product[2]
                            }
                            medias.append(media)
                        if medias:
                            clips = media_pool.ImportMedia(medias)
                            for media in medias:
                                clips_per_tracks[task_type.TYPENAME].append(dict(
                                    name=os.path.basename(media["ResolveFilePath"]),
                                    path=media["ResolveFilePath"],
                                    first=shot.montage.first.get(),
                                    last=shot.montage.last.get(),
                                    duration=shot.montage.nb_frames.get(),
                                    source_duration=media["Duration"]
                                ))

            timeline = schema.Timeline(
                name=film_name, global_start_time=opentime.from_frames(0, frame_rate)
            )
            for track, clips in clips_per_tracks.items():
                track = schema.Track(name=track)
                timeline.tracks.append(track)
                last_end = 0
                for clip in clips:
                    if clip["first"] > last_end + 1:
                        track.append(schema.Gap(
                            duration=opentime.from_frames(clip["first"] - last_end, frame_rate)
                        ))
                    elif clip["first"] < last_end:
                        continue  # make a new track
                    ref = schema.ExternalReference(
                        target_url=clip["path"],
                        # available range is the content available for editing
                        available_range=opentime.TimeRange(
                            start_time=opentime.from_frames(0, frame_rate),
                            duration=opentime.from_frames(clip["source_duration"], frame_rate)
                        )
                    )
                    track.append(schema.Clip(
                        name=clip["name"],
                        media_reference=ref
                    ))
                    last_end = clip["last"]

            timeline_file = tempfile.NamedTemporaryFile(prefix=film_name).name

            adapters.write_to_file(timeline, timeline_file + ".fcpxml")

            media_pool.SetCurrentFolder(film_folder)

            confo_timeline = media_pool.CreateEmptyTimeline("{} Confo".format(film.name()))
            film_folders = [folder for (name, folder) in folders.items() if film_name in name]
            timeline = project.GetMediaPool().ImportTimelineFromFile(
                timeline_file + ".fcpxml",
                {
                    "timelineName": "{} Edit".format(film.name()),
                    "importSourceClips": False,
                    "sourceClipsFolders": film_folders
                }
            )

    def allow_context(self, context):
        return True


class FilmChoice(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    def choices(self):
        names = self.root().project().films.mapped_names()
        if not self.get():
            self.set_default_value(names[0])
            self.revert_to_default()
        return names


class TrackChoice(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    def get_current_track(self, timeline):
        current_video_item = timeline.GetCurrentVideoItem()

        for track_id in range(1, timeline.GetTrackCount("video")+1):
            if current_video_item in timeline.GetItemListInTrack("video", track_id):
                return timeline.GetTrackName("video", track_id)

    def choices(self):
        from smks_studio.flow.common.dcc_scripts.resolve import utils

        resolve = utils.get_resolve_object()

        project = resolve.GetProjectManager().GetCurrentProject()
        current_timeline = project.GetCurrentTimeline()
        names = []
        for track_id in range(1, current_timeline.GetTrackCount("video")+1):
            names.append(current_timeline.GetTrackName("video", track_id))

        if not self.get():
            self.set_default_value(self.get_current_track(current_timeline))
            self.revert_to_default()
        return names


class AnimaticPublishTrackedTask(PublishTrackedTask):

    def is_connected(self):
        return True


class SendAnimaticToKitsu(SmksAction):

    film = flow.Param("", FilmChoice)
    animatic_track = flow.Param("", TrackChoice)
    cuts_track = flow.Param("", TrackChoice)
    status = flow.Param("", AnimaticPublishTrackedTask)  # type: AnimaticPublishTrackedTask

    DEFAULT_MESSAGE = "Send animatic to Kitsu\nChoose the project"

    def __init__(self, parent, name):
        super(SendAnimaticToKitsu, self).__init__(parent, name)

    def run(self, button):
        from smks_studio.utils.file import get_ffmpeg_sequence_pattern
        from smks_studio.flow.common.dcc_scripts.resolve import utils
        from smks_studio.flow.burrow.project.shot import AnimTask

        resolve = utils.get_resolve_object()
        fusion = utils.get_fusion_object()

        resolve_project = resolve.GetProjectManager().GetCurrentProject()
        kabaret_project = self.root().project()
        animatic_task_name = kabaret_project.admin.production_tracker.animatic_task_name.get()

        media_pool = resolve_project.GetMediaPool()

        main_timeline = resolve_project.GetCurrentTimeline()
        width = int(main_timeline.GetSetting("timelineOutputResolutionWidth"))
        height = int(main_timeline.GetSetting("timelineOutputResolutionHeight"))

        film_name = self.film.get()
        film = self.root().project().films.get_mapped(film_name)
        frame_rate = film.settings.image.frame_rate.get()

        existing_shots = []
        prod_tracker = self.root().project().production_tracker_client()

        for sequence in film.sequences.mapped_items():
            for shot in sequence.shots.mapped_items():
                existing_shots.append((sequence, shot))

        first_sequence = film.sequences.mapped_items()[0]

        cuts_items = utils.get_items_of_timeline_track(main_timeline, self.cuts_track.get())
        animatic_items = utils.get_items_of_timeline_track(main_timeline, self.animatic_track.get())
        shot_iter = iter(existing_shots)
        i = 1
        animatic_timeline_item = animatic_items[0]
        animatic_offset = animatic_timeline_item.GetStart()-animatic_timeline_item.GetLeftOffset()
        animatic_clip = animatic_timeline_item.GetMediaPoolItem()

        animatic_timeline = None
        new_animatic_items = []

        current_first = 1
        ranges = []
        destination = r"M:\KABARET_PROJECTS\{}\EDITS\{}\ResolveExport".format(
            kabaret_project.name(), film_name
        )
        os.makedirs(destination, exist_ok=True)
        base_export_name = "{}_Delivery-Cut-Animatic-{}[{}x{}].".format(
            film_name,
            getpass.getuser(),
            width,
            height
        )

        version = len([
            item for item in os.listdir(destination) if item.startswith(base_export_name)
        ]) + 1

        for item in cuts_items:
            # print(utils.get_help(item))
            sequence, shot = next(shot_iter)

            export_name = "{}_Delivery-Cut-Animatic-{}_{}_{}[{}x{}].{:03d}.mov".format(
                film_name,
                getpass.getuser(),
                sequence.name(),
                shot.name(),
                width,
                height,
                version
            )

            export_timeline = media_pool.CreateEmptyTimeline("KITSU_EXPORT_{}".format(i))
            resolve_project.SetCurrentTimeline(export_timeline)
            new_item = {
                "mediaPoolItem": animatic_clip,
                "Name": export_name,
                "startFrame": item.GetStart()-animatic_offset,
                "endFrame": item.GetEnd()-animatic_offset-1,
            }
            new_animatic_items.append(new_item)
            media_pool.AppendToTimeline([new_item])
            print(new_item)

            marker_color = MARKER_COLORS[random.randint(0, len(MARKER_COLORS)) - 1]
            main_timeline.AddMarker(
                item.GetStart()-main_timeline.GetStartFrame(), marker_color,
                "{}_{}".format(sequence.name(), shot.name()),
                "", item.GetDuration(), ""
            )

            resolve_project.LoadRenderPreset("H.264 Master")
            resolve_project.SetRenderSettings({
                "SelectAllFrames": True,
                "TargetDir": destination,
                "CustomName": export_name,
                "ExportVideo": True,
                "ExportAudio": True,
                "FormatWidth": width,
                "FormatHeight": height,
                "FrameRate": frame_rate,
            })

            render_job_id = resolve_project.AddRenderJob()
            resolve_project.StartRendering(render_job_id, isInteractiveMode=True)
            while resolve_project.IsRenderingInProgress():
                time.sleep(1)

            prod_task = prod_tracker.get_task_shot_by_name(shot.get_prod_tracker_id(), animatic_task_name)
            prod_tracker.add_preview(
                prod_task, os.path.join(destination, export_name), task_status=self.status.get_status()
            )
            media_pool.DeleteTimelines([export_timeline])
            ranges.append((current_first, current_first + item.GetDuration()))
            i += 1
            current_first += item.GetDuration() + 1

        i = 0
        for sequence, shot in existing_shots:
            if i >= len(ranges):
                break
            shot.montage.first.set(ranges[i][0])
            shot.montage.last.set(ranges[i][1])
            i += 1

        montage_file = os.path.join(destination, "montage.csv")
        with open(montage_file, 'w') as montage_fd:
            csv_writer = csv.writer(montage_fd, delimiter='\t',
                                    quotechar='|', quoting=csv.QUOTE_MINIMAL)
            csv_writer.writerow([
                "SQ", "SHOTS", "EDIT START", "EDIT END",
                "LAYOUT START", "LAYOUT END", "SHOT START",
                "SHOT END", "NB FRAMES", "SECONDES"
            ])

            for sequence, shot in existing_shots:
                scene_range = shot.montage.get_scene_range()
                layout_range = shot.montage.get_range_in_layout()
                if shot.get_prod_tracker_id():
                    prod_tracker.update_shot_range(
                        shot.get_prod_tracker_id(), scene_range[0], scene_range[1]
                    )
                csv_writer.writerow([
                    sequence.name(), shot.name(),
                    shot.montage.first.get(), shot.montage.last.get(),
                    layout_range[0], layout_range[1],
                    scene_range[0], scene_range[1],
                    shot.montage.nb_frames.get(),
                    shot.montage.get_duration_in_seconds()
                ])

        if len(animatic_items) == 1:
            animatic_timeline = media_pool.CreateEmptyTimeline("Cut_Animatic")
            resolve_project.SetCurrentTimeline(animatic_timeline)
            media_pool.AppendToTimeline(new_animatic_items)

        resolve_project.SetCurrentTimeline(main_timeline)
        resolve_project.LoadRenderPreset("H.264 Master")

        export_name = "{}{:03d}.mov".format(base_export_name, version)
        resolve_project.SetRenderSettings({
            "SelectAllFrames": True,
            "TargetDir": destination,
            "CustomName": export_name,
            "ExportVideo": True,
            "ExportAudio": True,
            "FormatWidth": width,
            "FormatHeight": height,
            "FrameRate": frame_rate,
        })
        render_job_id = resolve_project.AddRenderJob()
        resolve_project.StartRendering(render_job_id, isInteractiveMode=True)
        while resolve_project.IsRenderingInProgress():
            time.sleep(1)
        prod_tracker = self.root().project().production_tracker_client()
        prod_task = prod_tracker.get_task_shot_by_name(first_sequence.get_prod_tracker_id(),
                                                       animatic_task_name)
        prod_tracker.add_preview(
            prod_task, os.path.join(destination, export_name), task_status=self.status.get_status()
        )


class UpdateMontage(SmksAction):

    film = flow.Param("", FilmChoice)
    cuts_track = flow.Param("", TrackChoice)

    DEFAULT_MESSAGE = "Update Montage in Kitsu and Kabaret\n" \
                      "Also it exports a CSV file (sheet) containing shot ranges"

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.resolve import utils

        resolve = utils.get_resolve_object()

        resolve_project = resolve.GetProjectManager().GetCurrentProject()
        kabaret_project = self.root().project()

        main_timeline = resolve_project.GetCurrentTimeline()

        film_name = self.film.get()
        film = self.root().project().films.get_mapped(film_name)
        prod_tracker = self.root().project().production_tracker_client()

        existing_shots = []
        for sequence in film.sequences.mapped_items():
            for shot in sequence.shots.mapped_items():
                existing_shots.append((sequence, shot))

        cuts_items = utils.get_items_of_timeline_track(main_timeline, self.cuts_track.get())
        shot_iter = iter(existing_shots)
        i = 1

        current_first = 1
        ranges = []
        destination = r"M:\KABARET_PROJECTS\{}\EDITS\{}\ResolveExport".format(
            kabaret_project.name(), film_name
        )
        os.makedirs(destination, exist_ok=True)

        for item in cuts_items:
            sequence, shot = next(shot_iter)

            marker_color = MARKER_COLORS[random.randint(0, len(MARKER_COLORS)) - 1]
            main_timeline.AddMarker(
                item.GetStart()-main_timeline.GetStartFrame(), marker_color,
                "{}_{}".format(sequence.name(), shot.name()),
                "", item.GetDuration(), ""
            )
            ranges.append((current_first, current_first + item.GetDuration()))
            i += 1
            current_first += item.GetDuration() + 1

        i = 0
        for sequence, shot in existing_shots:
            if i >= len(ranges):
                break
            shot.montage.first.set(ranges[i][0])
            shot.montage.last.set(ranges[i][1])
            i += 1

        montage_file = os.path.join(destination, "montage.csv")
        with open(montage_file, 'w') as montage_fd:
            csv_writer = csv.writer(montage_fd, delimiter='\t',
                                    quotechar='|', quoting=csv.QUOTE_MINIMAL)
            csv_writer.writerow([
                "SQ", "SHOTS", "EDIT START", "EDIT END",
                "LAYOUT START", "LAYOUT END", "SHOT START",
                "SHOT END", "NB FRAMES", "SECONDES"
            ])

            for sequence, shot in existing_shots:
                scene_range = shot.montage.get_scene_range()
                layout_range = shot.montage.get_range_in_layout()
                if shot.get_prod_tracker_id():
                    prod_tracker.update_shot_range(
                        shot.get_prod_tracker_id(), scene_range[0], scene_range[1]
                    )
                csv_writer.writerow([
                    sequence.name(), shot.name(),
                    shot.montage.first.get(), shot.montage.last.get(),
                    layout_range[0], layout_range[1],
                    scene_range[0], scene_range[1],
                    shot.montage.nb_frames.get(),
                    shot.montage.get_duration_in_seconds()
                ])


class ResolveContext(SmksObject):
    init_project = flow.Child(InitProject)
    update_montage = flow.Child(UpdateMontage)
    send_to_kitsu = flow.Child(SendAnimaticToKitsu)

    def on_resolve_load(self):
        from smks_studio.flow.common.dcc_scripts.resolve import utils
        project_name = self.root().project().name()
        print("LOADING {} project".format(project_name))
        resolve = utils.get_resolve_object()
        project_manager = resolve.GetProjectManager()
        project_manager.CreateProject(self.root().project().name())
        project_manager.LoadProject(self.root().project().name())


class Montage(SmksObject):
    open_montage = flow.Child(ResolveEdit).ui(hidden=False)
    _resolve_context = flow.Child(ResolveContext)

    def get_resolve_context(self):
        return self._resolve_context
