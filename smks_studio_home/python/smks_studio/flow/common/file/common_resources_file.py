import kabaret.flow as flow


class InitializeCommonResourceAction(flow.Action):

    ICON = 'build'

    _common_resource_scene = flow.Parent()
    _common_resource = flow.Parent(2)

    DEFAULT_MESSAGE = 'Initialize:'
    CANCEL, OK = 'Cancel', 'Initialize'

    def get_buttons(self):
        scene = self._common_resource_scene
        path = scene.path()
        self.message.set("Initialize %r" % path)
        return [self.CANCEL, self.OK]

    def run(self, button):
        import shutil
        import os

        if button is self.CANCEL:
            return

        scene = self._common_resource_scene
        path = scene.path()
        file_name = os.path.basename(path)

        try:
            shutil.copy2(
                r"L:\BASE_RESOURCES\{0}".format(file_name),
                r"{0}\{1}".format(os.path.dirname(path), file_name)
            )
        except FileNotFoundError:
            os.makedirs(os.path.dirname(path))
            shutil.copy2(
                r"L:\BASE_RESOURCES\{0}".format(file_name),
                r"{0}\{1}".format(os.path.dirname(path), file_name)
            )

        self._common_resource_scene.add_to_versioning()
        self._common_resource_scene.do_publish('init version')
        self._common_resource_scene.do_validate_last_version()
