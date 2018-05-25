'''



'''

import slop.edk.cmd
from slop.edk.cmd_collection import CmdCollection 

from ..scene import Scene

class VrakCmd(slop.edk.cmd.Cmd):
    
    @classmethod
    def scene(cls):
        return Scene.get()
                
#    def build_all_entities(self):
#        '''
#        Ensure all entities are built.
#        '''
#        import time
#        start_t = time.time()
#
#        print 'Building All SLOP Entities'
#        self.app.session().stage().scene().build_all_entities()
#        print 'SLOP Entities built in %s seconds'%(time.time()-start_t,)
    