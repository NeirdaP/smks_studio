from smks_studio.flow.common.file.file import File


class USDFile(File):
    ICON = "usd"

    def path_extension(self):
        return "usdc"
