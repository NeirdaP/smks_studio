# lib imports
import subprocess

import kabaret.flow2 as flow


class BaseSmedgeSubmitter(object):

    SMEDGE_SUBMITER_PATH = r'I:\bin\Smedge3\Submit.exe' #/!\ USE ANTISLASHES OR DONT WORK!!!!
    SMEDGE_POOLLIST_PATH = r'I:\bin\Smedge3\PoolManager.exe' #/!\ USE ANTISLASHES OR DONT WORK!!!!

    _DEFAULT_POOL = 'SUPA_ALL'
    _POOL_NAMES = None

    @classmethod
    def get_default_pool(cls):
        return cls._DEFAULT_POOL

    @classmethod
    def get_pools(cls, refresh=False):
        if cls._POOL_NAMES and not refresh:
            return cls._POOL_NAMES

        print('\n\nFETCHING Smedge POOLS...\n\n')
        CREATE_NO_WINDOW = 0x08000000 # comes from: win32con.CREATE_NO_WINDOW = 0x08000000

        cmd = [cls.SMEDGE_POOLLIST_PATH, 'list']
        if 'check_output' in dir(subprocess):
            output = subprocess.check_output( #@UndefinedVariable under eclipse
                cmd,
                creationflags=CREATE_NO_WINDOW # avoid shell window popup
            )
        else:
            # subprocess.check_output is from python 2.7 :/
            try:
                process = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, 
                    creationflags=CREATE_NO_WINDOW # avoid shell window popup
                    )
            except:
                output = 'zzz\tCould not run '+cls.SMEDGE_POOLLIST_PATH
            else:
                output, errout = process.communicate()
                retcode = process.poll()
                if retcode:
                    error = subprocess.CalledProcessError(retcode, cmd)
                    error.output = output
                    raise error
        names = [ l.rsplit('\t')[-1] for l in  output.split('\n') ]
        names.append('wholesystem')
        cls._POOL_NAMES = [ n.strip() for n in names if n.strip() ]
        
        if True: # Smedge GUI sorts them so I do it two...
            cls._POOL_NAMES.sort()

        # Ensure that the default value is at first index:
        default = cls._DEFAULT_POOL
        if default in cls._POOL_NAMES:
            cls._POOL_NAMES.remove(default)
        cls._POOL_NAMES.insert(0, default)

        if 0:
            print('----------> POLL NAMES??')
            for p in cls._POOL_NAMES:
                print('  ', p)
        return cls._POOL_NAMES

    def __init__(self,):
        super(BaseSmedgeSubmitter, self).__init__()

        self.project_name = None
        self.project_python_path = None

    def get_submit_cmds(self):
        '''
        Must return a list of dos commands to execute.
        (each command must be a list of strings)
        '''
        raise NotImplementedError()
    
    def get_output_sequences(self):
        '''
        Must return a 2D list of (output_name, sequence_display_name)
        '''
        raise NotImplementedError()





class UpdatePoolsAction(flow.Action):
    
    _pool_value = flow.Parent()
    
    def needs_dialog(self):
        return False
    
    def run(self, button):
        self._pool_value.update_pool_list()
        return self.get_result(close=False, refresh=True)
    
class PoolValue(flow.values.ChoiceValue):

    POOL_LIST = None
    
    update = flow.Child(UpdatePoolsAction)
    
    @classmethod
    def get_default(cls):
        return BaseSmedgeSubmitter.get_default_pool()

    def update_pool_list(self):
        self.__class__.POOL_LIST = BaseSmedgeSubmitter.get_pools(True)
        self.set(self.get())
        
    def choices(self):
        if self.__class__.POOL_LIST is None:
            self.__class__.POOL_LIST = BaseSmedgeSubmitter.get_pools()
        return self.__class__.POOL_LIST
