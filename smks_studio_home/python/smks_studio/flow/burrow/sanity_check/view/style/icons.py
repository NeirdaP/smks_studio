from kabaret.app import resources
from smks_studio.resources import gui


class IconGUI:
    _check_valid = None
    _check_warning = None
    _check_blocking = None
    _check_all = None
    _uncheck_all = None
    _expand_all = None
    _collapse_all = None
    _reset_all = None
    _select_all = None
    _run_check = None
    _fix_selected = None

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
    def check_all(cls):
        if not cls._check_all:
            cls._check_all = resources.get_pixmap("icons.gui",
                                                  "check_all")

        return cls._check_all

    @classmethod
    def uncheck_all(cls):
        if not cls._uncheck_all:
            cls._uncheck_all = resources.get_pixmap("icons.gui",
                                                    "uncheck_all")

        return cls._uncheck_all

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
    def fix_selected(cls):
        if not cls._fix_selected:
            cls.fix_selected = resources.get_pixmap("icons.gui",
                                                    "fix_selected")

        return cls.fix_selected
