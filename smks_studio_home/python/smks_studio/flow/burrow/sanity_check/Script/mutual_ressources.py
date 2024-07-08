import enum

try:
    import maya.cmds as cmds
except ImportError:
    cmds = None


"""Hold common core intended elements used multiple times in various parts of the program."""


class State(enum.Enum):
    """Define all the possible check states.
    """
    INIT = ""
    VALID = "Valid"
    BLOCKING = "Blocking"
    WARNING = "Warning"
    ERROR = "Error"
    FIX = "Fix"
    EXCEPTION = "Exception"


def make_log(result_dict):
    """Generate a formatted log message.

    :param dict result_dict: List of elements retrieve by the function
    :return SanityCheckResult: The state, the message and the list
    """
    from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult

    result_list = result_dict["list of result"]

    len_set = len(result_list)
    if len_set == 0:
        return SanityCheckResult(State.VALID, result_dict["valid log"], result_list)

    else:
        message = "There {is_are} {len} problematic element{s} :".format(
            is_are="are" if len_set > 1 else "is",
            len=len_set,
            s="s" if len_set > 1 else ""
        )

        return SanityCheckResult(result_dict["type of error"], message, result_list)


def display_dict(dictionary):
    """Transform dict into str.

    :param dict dictionary: Input dict to transform
    """
    result = ""

    for key in dictionary:
        paragraph = ">> " + str(key) + " :\n"
        paragraph = paragraph + display_list(dictionary[key])
        result = result + paragraph + "\n"

    return result


def display_list(list_of_items):
    """Transform list into str.

    :param list list_of_items: Input list to transform
    """
    list_of_items = [str(item) for item in list_of_items]

    return " - " + "\n - ".join(list_of_items)


def list_camera():
    """List all cameras.
    """
    result = []
    cameras = cmds.ls(type="camera")

    for cam in cameras:
        result.append(cam[:-5])

    return result


def list_root():
    """List all root groups (groups without parents) except cameras.
    """
    result = []
    cameras = list_camera()

    for items in cmds.ls(type='transform'):
        if cmds.listRelatives(items, parent=True) is None and items not in cameras:
            result.append(items)

    return result


def is_a_mesh(name):
    """Check if the given name is of type 'mesh'.
    """
    return len(cmds.ls(name, type="mesh")) > 0


def list_all_no_end_with_suffix(name_list, suffix):
    """Check if each element of the given list ends with the given suffix.

    :param list name_list: List of all elements to check
    :param str suffix: The given suffix that will be used a condition
    :return list: A list that contains all the elements that doesn't conform
    """
    result = []

    for name in name_list:
        if is_a_mesh(name) and name.endswith(suffix):
            result.append(name)

    return result


def diff(list1, list2):
    """Get all elements that are neither in list1 nor in list2.

    :param list list1: First list to compare against
    :param list list2: Second list to compare against
    """
    return [i for i in list1 + list2 if i not in list1 or i not in list2]


def that_is_only_in_list1(list1, list2):
    """Get all elements that are contained in list 1 but not in list2.

    :param list List1: First list to compare against
    :param list List2: Second list to compare against
    """
    return [i for i in list1 if i not in list2]


def intersection(list1, list2):
    """Get all elements that are contained in list1 and in list2.

    :param list List1: First list to compare against
    :param list List2: Second list to compare against
    """
    return [i for i in list1 if i in list2]
