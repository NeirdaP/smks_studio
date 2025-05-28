
from . exception import ObjectNotFoundException
from . import session
from kabaret import flow


def get_object(object_oid):
    """

    Args:
        object_oid (str): Kabaret path to an object

    Returns:
        (Object): The object found
    """
    try:
        return session.get_session().get_actor("Flow").get_object(object_oid)
    except (flow.MissingChildError, flow.MissingRelationError, KeyError):
        raise ObjectNotFoundException(f"Object '{object_oid} not found'")
