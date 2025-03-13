from . import session
from . import exception


def get_project(project_name):
    try:
        return session.get_session().get_actor("Flow").get_object(f"/{project_name}")
    except KeyError:
        raise exception.ProjectNotFoundException(f"Project '{project_name}' not found")

