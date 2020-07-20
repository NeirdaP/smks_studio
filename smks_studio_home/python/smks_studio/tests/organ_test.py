import logging


def run_test(session, *args):
    flow = session.get_actor("Flow")
    project_name = "OrganTest"
    try:
        flow.create_project(project_name, 'smks_studio.flow.organ.project.OrganProject')
    except ValueError:
        pass

    project = flow.get_project_root(project_name).project()
    print(project)
    project.unit_test()
