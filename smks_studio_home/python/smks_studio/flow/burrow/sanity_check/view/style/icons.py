from kabaret.app import resources
from smks_studio.resources import gui


class IconGUI:
    CHECK_VALID = resources.get_pixmap("icons.gui", "check_valid")
    CHECK_WARNING = resources.get_pixmap("icons.gui", "check_warning")
    CHECK_BLOCKING = resources.get_pixmap("icons.gui", "check_blocking")
    CHECK_ALL = resources.get_pixmap("icons.gui", "check_all")
    UNCHECK_ALL = resources.get_pixmap("icons.gui", "uncheck_all")
    EXPAND_ALL = resources.get_pixmap("icons.gui", "expand_all")
    COLLAPSE_ALL = resources.get_pixmap("icons.gui", "collapse_all")
    RESET_ALL = resources.get_pixmap("icons.gui", "reset_all")
    RUN_CHECK = resources.get_pixmap("icons.gui", "run_check")
    SELECT_ALL = resources.get_pixmap("icons.gui", "select_all")
