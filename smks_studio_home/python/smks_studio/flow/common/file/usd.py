from smks_studio.flow.common.file.file import File

class USDFile(File):

    ICON = 'usd'
    
    def get_context_node(self):
        pass
    
    def path_extension(self):
        return 'usd'
