from __future__ import print_function

import os


if __name__ == '__main__':

    try:
        import maya.standalone; maya.standalone.initialize()
    except:
        print('--------- ERROR Initializing MAYA ---------')
        import traceback
        traceback.print_exc()
        print('---------             OS          ---------')
        print("\n".join ("%s:\t%r" % (key, value) for key, value in os.environ.items()))
        print('-------------------------------------------')
        raise Exception('Error Initializing Maya. Did you use mayapy.exe?!?')


    class WriteTee(object):

        def __init__(self, fh, orig, prefix=''):
            super(WriteTee, self).__init__()
            self._fh = fh
            self._orig = orig
            self._prefix = prefix

        def write(self, text):
            text = text.replace('\n', '\n'+self._prefix)
            self._fh.write(text)
            self._fh.flush()
            self._orig.write(text)


    import sys

    return_code = 0
    try:
        args = sys.argv[1:]
        client_action_oid = args[0]
        from smks_studio.flow.organ.utils.python.install_env import install_maya_python_environment

        print("-" * 6 + " SMKS INITIALISATION " + "-" * 6)

        install_maya_python_environment()


        from kabaret.app.session import KabaretSession

        class WorkerSession(KabaretSession):

            def __init__(self, job_oid):
                super(WorkerSession, self).__init__('OrganWorker')

                self.cmds.Cluster.connect_from_env()

                self._orig_stdout = None
                self._stdout = None

                self._orig_stderr = None
                self._stderr = None

                self._log_filename = None
                self._log_fh = None

                self.job_oid = job_oid

                self.execute_job()

            def execute_job(self):
                print('#########')
                print('#########')
                print('######### EXECUTING CLIENT ACTION OBJECT', self.job_oid)
                self.job = self.get_actor('Flow').get_object(self.job_oid)
                self.action = self.job  # needed by legacy job implementation (we renamed it to self.job)

                # execute the script
                try:
                    script = self.job.get_script()
                    print('++++++++ SCRIPT:')
                    print(script)
                    print('++++++++++++++++')

                    self.job.start()

                    namespace = dict(worker=self)
                    exec(script, namespace, namespace)
                except Exception as err:
                    import traceback
                    import time

                    print('----------- CLIENT ACTION ERROR TRACE --------------')
                    traceback.print_exc()
                    print('-------------------------------------------------')
                    print('logging error in client action:', str(err))
                    self.job.on_error(str(err) + '\n' + '*'*10 + '\n\nInternal:\n' + traceback.format_exc())
                    for i in range(10):
                        sys.stderr.write('.')
                        time.sleep(1)
                else:
                    self.job.finish()

                # mark the job done so that client can stop ticking.
                self.close_log()
                print('######### JOB END')
                print('#########')
                print('#########')

            def set_log_filename(self, filename):
                if self._log_fh is not None:
                    self.close_log()

                dir = os.path.dirname(filename)
                if not os.path.exists(dir):
                    os.makedirs(dir)

                self._log_filename = filename
                self._log_fh = open(self._log_filename, 'w')

                self._orig_stdout = sys.stdout
                self._stdout = WriteTee(self._log_fh, self._orig_stdout)
                sys.stdout = self._stdout

                self._orig_stderr = sys.stderr
                self._stderr = WriteTee(self._log_fh, self._orig_stderr, 'ERROR: ')
                sys.stderr = self._stderr

            def close_log(self):
                sys.stdout = self._orig_stdout
                self._stdout = None

                sys.stderr = self._orig_stderr
                self._stderr = None

                self._log_fh.close()
                self._log_fh = None

            def message(self, message):
                print('MESSAGE:', message)
                self.job.show_message(message)

            def set_progress(self, step, nb_step, message):
                print('PROGRESS: %s/%s %s' % (step, nb_step, message))
                self.job.set_progress(step, nb_step, message)

            def log_error(self, message):
                print('ERROR:', message)
                self.job.on_error(message)

        WorkerSession(client_action_oid)
    except Exception, err:
        import traceback
        print('----------- Error occurred while executing %s --------------' % __file__)
        traceback.print_exc()
        print('------------------------------------------------------------' + '-' * len(__file__))
        return_code = -1
    finally:
        try:
            maya.standalone.uninitialize()  # Does not exit in Maya2015
        except AttributeError:
            pass
        exit(return_code)
