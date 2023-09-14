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

    @classmethod
    def check_valid(cls):
        cls._check_valid = resources.get_pixmap("icons.gui",
                                                "check_valid")

        return cls._check_valid

    @classmethod
    def check_warning(cls):
        cls._check_warning = resources.get_pixmap("icons.gui",
                                                  "check_warning")

        return cls._check_warning

    @classmethod
    def check_blocking(cls):
        cls._check_blocking = resources.get_pixmap("icons.gui",
                                                   "check_blocking")

        return cls._check_blocking

    @classmethod
    def check_all(cls):
        cls._check_all = resources.get_pixmap("icons.gui",
                                              "check_all")

        return cls._check_all

    @classmethod
    def uncheck_all(cls):
        cls._uncheck_all = resources.get_pixmap("icons.gui",
                                                "uncheck_all")

        return cls._uncheck_all

    @classmethod
    def expand_all(cls):
        cls._expand_all = resources.get_pixmap("icons.gui",
                                               "expand_all")

        return cls._expand_all

    @classmethod
    def collapse_all(cls):
        cls._collapse_all = resources.get_pixmap("icons.gui",
                                                 "collapse_all")

        return cls._collapse_all

    @classmethod
    def reset_all(cls):
        cls._reset_all = resources.get_pixmap("icons.gui",
                                              "reset_all")

        return cls._reset_all

    @classmethod
    def run_check(cls):
        cls._run_check = resources.get_pixmap("icons.gui",
                                              "run_check")

        return cls._run_check

    @classmethod
    def select_all(cls):
        cls._select_all = resources.get_pixmap("icons.gui",
                                               "select_all")

        return cls._select_all
