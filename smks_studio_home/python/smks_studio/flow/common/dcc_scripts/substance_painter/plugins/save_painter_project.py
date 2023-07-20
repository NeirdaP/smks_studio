import os
import sys


SAVEPROJECT_PLUGIN = None


def start_plugin():
    import substance_painter.project as spp
    global SAVEPROJECT_PLUGIN

    class SaveProject:

        def __init__(self):
            connections = {
                spp.event.ProjectCreated: self.on_project_created,
            }

            for event, callback in connections.items():
                spp.event.DISPATCHER.connect(event, callback)

        @classmethod
        def on_project_created(cls, e):
            path_env = os.environ.get("SMKS_TEXTURING_PATH")
            print("New project created.", path_env)

            try:
                spp.save_as(path_env, spp.ProjectSaveMode.Full)
            except Exception:
                import traceback
                traceback.print_exc()

    SAVEPROJECT_PLUGIN = SaveProject()


def close_plugin():
    global SAVEPROJECT_PLUGIN
    del SAVEPROJECT_PLUGIN


if __name__ == "__main__":
    start_plugin()
