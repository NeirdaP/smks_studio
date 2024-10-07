from smks_studio.flow.common.file.file import File, Folder

class VDBSequence(Folder):
    #Folder for vdb sequence
    ICON = 'vdb'
    
    def get_context_node(self):
        pass
    
    def path_extension(self):
        return ''
    

class VDBFile(File):
    ICON = 'vdb'

    def get_context_node(self):
        pass
    
    def path_extension(self):
        return 'vdb'