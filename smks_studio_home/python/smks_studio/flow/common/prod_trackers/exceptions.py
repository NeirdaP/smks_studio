class TaskNotFoundError(Exception):
    """
    Error occurring when the service did not find a corresponding task in Kabaret
    """


class ProjectTypeError(Exception):
    """
    Error occurring when the project type is not supported by Kitsu Service
    """


class ProjectNotFoundError(Exception):
    """
    Error occurring when the project is not found in Kabaret
    """


class AssetNotFoundError(Exception):
    """
    Error occurring when an asset is not found in Kabaret
    """


class ShotNotFoundError(Exception):
    """
    Error occuring when a shot is not found in Kabaret
    """


class SequenceNotFoundError(Exception):
    """
    Error occuring when a sequence is not found in Kabaret
    """
