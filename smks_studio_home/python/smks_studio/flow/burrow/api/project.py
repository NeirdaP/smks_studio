from . import session
from . import exception


def get_project(project_name):
    try:
        return session.get_session().get_actor("Flow").get_object(f"/{project_name}")
    except (KeyError, ModuleNotFoundError):
        raise exception.ProjectNotFoundException(f"Project '{project_name}' not found")


def get_all_projects():
    projects = []
    for project_name in get_all_projects_names():
        project = get_project(project_name)
        projects.append(project)


def get_all_projects_names():
    projects_info = session.get_session().get_actor("Flow").get_projects_info()
    projects_names = []
    for project_name, info in projects_info:
        projects_names.append(project_name)

    return projects_names

