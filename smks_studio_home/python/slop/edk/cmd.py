'''


'''


class Cmd(object):
    
    def __init__(self, *args, **kwargs):
        super(Cmd, self).__init__()
        self._args = args
        self._kwargs = kwargs
        
        # Those will be set by the CmdCaller (attribute of the CmdCollection class holding this cmd) before the doit() call
        self.app = None 
        self.cmd_collection = None
         
        self._result = None
        
    def get_inputs(self, inputs):
        #print "GET INPUTS", inputs
        if not self.app.has_gui():
            raise RuntimeError('No GUI for input')
        return self.app.plugins().get_gui().get_inputs(inputs)
        
    def doit(self):
        try:
            self.run(*self._args, **self._kwargs)
        except Exception as err:
            import traceback
            print('--------------------->> CMD ERROR TRACE >>')
            traceback.print_exc()
            print('---------------------<< CMD ERROR TRACE <<')
            args = [ repr(i) for i in self._args ]
            args += [ '%s=%r'%(k,v) for k, v in self._kwargs.items() ]
            args = ', '.join(args)
            raise Exception(
                "Error in %s.%s.run(%s): %s"%(
                    self.__class__.__module__, 
                    self.__class__.__name__, 
                    args,
                    err
                )
            )
        
    def run(self): 
        '''
        Subclasses must override this method and sign it as required.
        '''
        print('Calling Abstract Cmd %r in app %r'%(self, self.app))
    
    def result(self):
        return self._result
    
    def __str__(self):
        args = [ repr(i) for i in self._args ]
        args.extend([ '%s=%r'%(k,v) for k, v in self._kwargs.items() ])
        return '%s.%s(%s)'%(__name__, self.__class__.__name__, ', '.join(args))
    