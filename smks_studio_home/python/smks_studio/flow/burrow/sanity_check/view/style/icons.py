from kabaret.app import resources
from smks_studio.resources import gui  # Used to initialize icons -> DO NOT DELETE!


"""Hold icons used in various part of the GUI."""


class IconGUI:
    _check_valid = None
    _check_warning = None
    _check_blocking = None
    _check_error = None
    _all_checked = None
    _all_unchecked = None
    _partially_checked = None
    _expand_all = None
    _collapse_all = None
    _reset_all = None
    _reset_initial_state = None
    _select_all = None
    _run_check = None
    _auto_fix = None

    @classmethod
    def check_valid(cls):
        if not cls._check_valid:
            cls._check_valid = resources.get_pixmap("icons.gui",
                                                    "check_valid")

        return cls._check_valid

    @classmethod
    def check_warning(cls):
        if not cls._check_warning:
            cls._check_warning = resources.get_pixmap("icons.gui",
                                                      "check_warning")

        return cls._check_warning

    @classmethod
    def check_blocking(cls):
        if not cls._check_blocking:
            cls._check_blocking = resources.get_pixmap("icons.gui",
                                                       "check_blocking")

        return cls._check_blocking

    @classmethod
    def check_error(cls):
        if not cls._check_error:
            cls._check_error = resources.get_pixmap("icons.gui",
                                                    "check_error")

        return cls._check_error

    @classmethod
    def all_checked(cls):
        if not cls._all_checked:
            cls._all_checked = resources.get_pixmap("icons.gui",
                                                    "all_checked")

        return cls._all_checked

    @classmethod
    def all_unchecked(cls):
        if not cls._all_unchecked:
            cls._all_unchecked = resources.get_pixmap("icons.gui",
                                                      "all_unchecked")

        return cls._all_unchecked

    @classmethod
    def partially_checked(cls):
        if not cls._partially_checked:
            cls._partially_checked = resources.get_pixmap("icons.gui",
                                                          "partially_checked")

        return cls._partially_checked

    @classmethod
    def expand_all(cls):
        if not cls._expand_all:
            cls._expand_all = resources.get_pixmap("icons.gui",
                                                   "expand_all")

        return cls._expand_all

    @classmethod
    def collapse_all(cls):
        if not cls._collapse_all:
            cls._collapse_all = resources.get_pixmap("icons.gui",
                                                     "collapse_all")

        return cls._collapse_all

    @classmethod
    def reset_all(cls):
        if not cls._reset_all:
            cls._reset_all = resources.get_pixmap("icons.gui",
                                                  "reset_all")

        return cls._reset_all

    @classmethod
    def reset_initial_state(cls):
        if not cls._reset_initial_state:
            cls._reset_initial_state = resources.get_pixmap("icons.gui",
                                                            "reset_initial_state")

        return cls._reset_initial_state

    @classmethod
    def run_check(cls):
        if not cls._run_check:
            cls._run_check = resources.get_pixmap("icons.gui",
                                                  "run_check")

        return cls._run_check

    @classmethod
    def select_all(cls):
        if not cls._select_all:
            cls._select_all = resources.get_pixmap("icons.gui",
                                                   "select_all")

        return cls._select_all

    @classmethod
    def auto_fix(cls):
        if not cls._auto_fix:
            cls._auto_fix = resources.get_pixmap("icons.gui",
                                                 "auto_fix")

        return cls._auto_fix
