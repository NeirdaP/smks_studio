import re
from kabaret import flow
from smks_kabaret.flow import SmksAction


class ImportTimelineFileAction(SmksAction):
    _parent = flow.Parent()

    ICON = "timeline"
    nomenclature_template = flow.Param("${project_name}_${film_name}-${sequence_name}-${shot_name}")
    timeline_file = flow.Param("").ui(editor='path', mode='r', filters="*.otio; *.edl; *.xml")

    update_prod_tracker = flow.BoolParam(True)

    DEFAULT_MESSAGE = "Reset settings with new timeline file (*.otio, *.edl, *.xml)"
    OK = "Import"

    def run(self, button):
        if button is self.CANCEL:
            return

        self._parent.import_timeline_file(
            self.timeline_file.get(),
            self.nomenclature_template.get(),
            self.update_prod_tracker.get()
        )


def parse_clip_nomenclature(pattern, input_string):
    expected_place_holders = ["project_name", "film_name", "sequence_name", "shot_name"]

    place_holders = re.findall(r"(?<=\${).+?(?=\})", pattern)
    separators = re.findall(r"(?<=\}).*?(?=\${)", pattern)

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
