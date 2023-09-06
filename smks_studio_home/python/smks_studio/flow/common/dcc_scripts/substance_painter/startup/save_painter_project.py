"""
https://substance3d.adobe.com/documentation/ptpy/api/plugins

This file will be copied into the Painter's plugin folder and initialized at startup.

It save the current Painter project using the tasks file path of the edited asset.
The file path is retrieved from the environment variable 'SMKS_TEXTURING_PATH'.
"""

import os


SAVE_PROJECT_PLUGIN = None


def start_plugin():
    import substance_painter.project as spp
    global SAVE_PROJECT_PLUGIN

    class SaveProject:

        def __init__(self):
            connections = {
                spp.event.ProjectEditionEntered: self.on_project_created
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

    SAVE_PROJECT_PLUGIN = SaveProject()


def close_plugin():
    global SAVE_PROJECT_PLUGIN
    del SAVE_PROJECT_PLUGIN


if __name__ == "__main__":
    start_plugin()
