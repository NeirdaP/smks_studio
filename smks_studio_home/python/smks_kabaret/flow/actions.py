from kabaret import flow

# TODO: move SmksAction here


class GhostAction(flow.Action):
    """
    Action which cannot be displayed in the UI.
    Can be used to disable an action coming from parent class
    """

    def allow_context(self, context):
        return False

    def needs_dialog(self):
        return False

    def _fill_ui(self, ui):
        ui["hidden"] = ""
