import re
from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_studio.utils import color as color_utils


class ImportTimelineFileAction(SmksAction):
    _parent = flow.Parent()

    START_SEPARATOR = "["
    END_SEPARATOR = "]"
    PROJECT_NAME = "project_name"
    FILM_NAME = "film_name"
    SEQUENCE_NAME = "sequence_name"
    SHOT_NAME = "shot_name"

    ICON = "timeline"

    nomenclature_template = flow.Param(f"{START_SEPARATOR}{PROJECT_NAME}{END_SEPARATOR}_"
                                       f"{START_SEPARATOR}{FILM_NAME}{END_SEPARATOR}_"
                                       f"{START_SEPARATOR}{SEQUENCE_NAME}{END_SEPARATOR}_"
                                       f"{START_SEPARATOR}{SHOT_NAME}{END_SEPARATOR}").watched()
    nomenclature_preview = flow.Computed()
    timeline_file = flow.Param("").ui(editor='path', mode='r', filters="*.otio; *.edl; *.xml")

    update_prod_tracker = flow.BoolParam(True)

    DEFAULT_MESSAGE = "Adds/Updates shots based on a timeline file (*.otio, *.edl, *.xml)"
    OK = "Import"

    def compute_child_value(self, child_value):
        if child_value == self.nomenclature_preview:
            self.nomenclature_preview.set(self.compute_nomenclature_preview())

    def child_value_changed(self, child_value):
        if child_value == self.nomenclature_template:
            self.nomenclature_preview.set(self.compute_nomenclature_preview())
            self.nomenclature_preview.touch()

    def compute_nomenclature_preview(self):
        nomenclature_preview = self.nomenclature_template.get().replace(
            self.PROJECT_NAME, "QUIC").replace(
            self.FILM_NAME, "Q666").replace(
            self.SEQUENCE_NAME, "SEQ001").replace(
            self.SHOT_NAME, "SH001"
        )

        return nomenclature_preview

    def run(self, button):
        from qt_utils.message_box import show_confirm_dialogue
        if button is self.CANCEL:
            return

        result = get_clips_results(
            self.timeline_file.get(),
            self.nomenclature_template.get(),
            self._parent.get_entity()
        )
        created_shots = format_valid_clip_result(result)
        invalid_shots = format_invalid_clip_result(result)
        if not show_confirm_dialogue(
            window_title="Import Timeline File",
            window_icon=self.ICON,
            text="Confirm shots creation",
            informative_text="Already existing shots will be updated with imported timeline info",
            scroll_text=f"{created_shots}<br>{invalid_shots}",
        ):
            return

        self._parent.import_timeline_file(
            self.timeline_file.get(),
            self.nomenclature_template.get(),
            self.update_prod_tracker.get()
        )


def parse_clip_nomenclature(pattern, input_string):
    expected_place_holders = [
        ImportTimelineFileAction.PROJECT_NAME,
        ImportTimelineFileAction.FILM_NAME,
        ImportTimelineFileAction.SEQUENCE_NAME,
        ImportTimelineFileAction.SHOT_NAME
    ]
    place_holders = re.findall(
        f"(?<=\{ImportTimelineFileAction.START_SEPARATOR}).+?(?=\{ImportTimelineFileAction.END_SEPARATOR})", pattern
    )
    separators = re.findall(
        f"(?<=\{ImportTimelineFileAction.END_SEPARATOR}).*?(?=\{ImportTimelineFileAction.START_SEPARATOR})", pattern
    )

    missing_place_holders = [i for i in expected_place_holders if i not in place_holders]
    unknown_place_holders = [i for i in place_holders if i not in expected_place_holders]

    if missing_place_holders:
        raise RuntimeError("Key words {} are missing".format(missing_place_holders))
    if unknown_place_holders:
        raise RuntimeError("Found unknown key words: {}.\n Expecting key words {}".format(
                unknown_place_holders,
                expected_place_holders
            )
        )
    place_holders_data = {}
    for i, place_holder in enumerate(place_holders):
        start_separator = ""
        if i != 0:
            start_separator = separators[i-1]

        end_separator = ""
        if i is not len(place_holders) - 1:
            end_separator = separators[i]
        if not start_separator:
            expression = r"^(.*?)" + end_separator
        elif not end_separator:
            expression = start_separator + r"(.*)"
        else:
            expression = start_separator + r"(.*?)" + end_separator
        match = re.search(expression, input_string)

        if not match:
            raise RuntimeError(
                "Name '{}' is not matching nomenclature\n "
                "Expected separators '{}' and '{}' around '{}'".format(
                    input_string,
                    start_separator,
                    end_separator,
                    place_holder
                )
            )
        else:
            place_holders_data[place_holder] = match.group(1)
            input_string = input_string[len(start_separator) + len(match.group(1)):]

    return place_holders_data


def get_clips_results(file, nomenclature_template, entity):
    from smks_studio.flow.burrow.project.shot.sequence import Sequence
    from smks_studio.flow.burrow.project.shot.film import Film
    from smks_studio.flow.burrow.project import BurrowProject
    import opentimelineio as otio

    timeline = otio.adapters.read_from_file(
        filepath=file,
    )

    clips_results = []

    for track in timeline.video_tracks():
        for i, clip in enumerate(track):
            if isinstance(clip, otio.schema.Clip):
                clip_name = clip.name.split(".")[0]

                clip_result = ClipResult(
                    clip_name=clip_name,
                    is_valid=True,
                    message=""
                )

                try:
                    nomenclature = parse_clip_nomenclature(nomenclature_template, clip_name)
                except RuntimeError as e:
                    clip_result.is_valid = False
                    clip_result.message = str(e)
                    clips_results.append(clip_result)
                    continue
                else:
                    if isinstance(entity, Sequence):
                        can_ingest, message = sequence_can_ingest_nomenclature(entity, nomenclature)
                    elif isinstance(entity, Film):
                        can_ingest, message = film_can_ingest_nomenclature(entity, nomenclature)
                    elif isinstance(entity, BurrowProject):
                        can_ingest, message = project_can_ingest_clip_nomenclature(entity, nomenclature)
                    else:
                        raise RuntimeError(f"Unsupported entity {entity} of type {type(entity)} for clip results")

                    clip_result.is_valid = can_ingest
                    clip_result.message = message
                    clips_results.append(clip_result)

    return clips_results


def project_can_ingest_clip_nomenclature(project, nomenclature):
    project_name = nomenclature["project_name"]
    film_name = nomenclature["film_name"]
    sequence_name = nomenclature["sequence_name"]
    shot_name = nomenclature["shot_name"]

    # Checking if clip is related to this project
    if not project_name == project.name():
        return (False,
                f"Project name " f"'{project_name}' is not matching '{project.name()}' "
                f"for clip '{shot_name}'")

    if not film_name:
        return False, f"Film name is empty for clip '{film_name}'"

    if not sequence_name:
        return False, f"Sequence name is empty for clip '{sequence_name}'"

    if not shot_name:
        return False, f"Shot name is empty for clip '{shot_name}'"

    return True, ""


def film_can_ingest_nomenclature(film, nomenclature):
    project_name = nomenclature["project_name"]
    film_name = nomenclature["film_name"]
    sequence_name = nomenclature["sequence_name"]
    shot_name = nomenclature["shot_name"]

    # Checking if clip is related to this film
    if not project_name == film.root().project().name():
        return (False,
                f"Project name " f"'{project_name}' is not matching '{film.root().project().name()}' "
                f"for clip '{shot_name}'")

    if not film_name == film.name():
        return (False,
                f"Film name '{film_name}' is not matching '{film.name()}' "
                f"for clip '{shot_name}', skipping.")

    if not sequence_name:
        return False, f"Sequence name is empty for clip '{shot_name}'"

    if not shot_name:
        return False, f"Shot name is empty for clip {shot_name}"
    return True, ""


def sequence_can_ingest_nomenclature(sequence, nomenclature):

    project_name = nomenclature["project_name"]
    film_name = nomenclature["film_name"]
    sequence_name = nomenclature["sequence_name"]
    shot_name = nomenclature["shot_name"]

    # Checking if clip is related to this sequence
    if not project_name == sequence.root().project().name():
        return False, f"Project name '{project_name}' is not matching '{sequence.root().project().name()}'"

    if not film_name == sequence.get_sequence().get_film().name():
        return False, f"Film name '{film_name}' is not matching '{sequence.get_film().name()}'"

    if not sequence_name == sequence.name():
        return False, f"Sequence name '{sequence_name}' is not matching '{sequence.name()}'"

    if not shot_name:
        return False, f"Shot name is empty for clip '{shot_name}'"

    return True, ""


def format_valid_clip_result(clip_results):
    valid_clips_results = [clip_result for clip_result in clip_results if clip_result.is_valid]
    if not valid_clips_results:
        return f"<font color={color_utils.ERROR_COLOR}> <b>No valid shot<b></font><br>"
    created_shots_str = (f"<font color={color_utils.VALID_COLOR}><b>Valid shots</b></font> (will be added/updated):"
                         f"<br><br>")
    for clip_result in valid_clips_results:
        created_shots_str += (f"<font color={color_utils.VALID_COLOR}><b>"
                              f"{clip_result.clip_name}<b></font><br>")

    return created_shots_str


def format_invalid_clip_result(clip_results):
    invalid_clips_results = [clip_result for clip_result in clip_results if not clip_result.is_valid]
    if not invalid_clips_results:
        return ""
    invalid_shots_str = (f"<font color={color_utils.ERROR_COLOR}><b>Invalid shots</b></font> (will not be created):"
                         f"<br><br>")

    for clip_result in invalid_clips_results:
        invalid_shots_str += (f"<font color={color_utils.ERROR_COLOR}><b>"
                              f"{clip_result.clip_name}</b></font><br>{'&nbsp;'*4}{clip_result.message}<br>")
    return invalid_shots_str


class ClipResult:

    def __init__(self, clip_name, is_valid, message):
        self.clip_name = clip_name
        self.is_valid = is_valid
        self.message = message
