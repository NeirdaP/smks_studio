import logging
logger = logging.getLogger(__name__)

logging.addLevelName(33, "SUCCESS")
def success(self, message, *args, **kws):
    if self.isEnabledFor(33):
        self._log(33, message, args, kws)
logging.Logger.success = success


class ValidationError(Exception):
    pass


class SanityChecker(object):
    """An example on how checks can be started without GUI"""
    def __init__(self, checklist):
        super(SanityChecker, self).__init__()
        self.results = {}
        self.checklist = checklist

    def start_allchecks(self, category):
        self.results = {}
        for check in self.checklist:
            if category in check.categories or not category:
                self.start_check(check)
        return self.results

    def start_check(self, check):
        self.results[check] = check.start_check()
        return self.results[check]


class BaseCheck(object):
    """The basic class to inherit the Checks from"""
    def __init__(self, categories, name, description, defaultstate=True):
        self.logs = ''
        self.check = False
        self.fix = False
        self.select = False
        self.nodes = []
        self.categories = categories
        self.name = name
        self.description = description
        self.defaultstate = defaultstate

    def __hash__(self):
        return hash(tuple(sorted(self.categories + [self.name])))

    def __eq__(self, other):
        return (self.categories, self.name) == (other.categories, other.name)

    def __ne__(self, other):
        return not(self == other)

    def logger(self, level, message):
        """Automatically format the logs for better consistancy"""
        log = getattr(logger, level)
        message = '[{}] {}'.format(self.name, message)
        log(message)

    def start_check(self):
        """The main function for starting the check.
        Every check can raise a ValidationError exception to tell that it does not pass
        If another exception is raised it catches it but it shouldn't happen.
        """
        try:
            self.nodes = []
            self.run()
            return (True, self.logs, self.nodes)
        except ValidationError as e:
            return (False, e, self.nodes)
        except Exception as e:
            message = '{} exception not managed in "{}": {!r}'.format(type(e).__name__, self.name, e.args)
            self.logger('critical', message)
            return (False, e, self.nodes)

    def select_nodes(self):
        """Use in case you want to show the faulty nodes by selecting some nodes interactively"""
        pass

    def fixer(self):
        """Use if a script can fix the issue automatically"""
        pass

    def run(self):
        """The main function where the check is done. It is named run() so it could be threaded. Use start_check() to launch it"""
        pass
