if __name__ == '__main__':
    import os
    import sys
    import logging

    MAYAPY_PATH = [r'D:\Autodesk\Maya2015\bin', r'C:\Autodesk\Maya2015\bin']
    mayapy = ""

    # for key, value in os.environ.items():
    #     if 'Maya2015' in value:
    #         os.environ[key] = value.replace('2015', '2018')

    if "MAYAPY" in os.environ:
        logging.debug("MAYAPY variable found: %s" % os.environ['MAYAPY'])
        mayapy = os.environ['MAYAPY']
    else:
        for path in MAYAPY_PATH:
            if os.path.isfile(os.path.join(path, 'mayapy.exe')):
                logging.debug("MAYAPY found in: %s" % path)
                mayapy = os.path.join(path, 'mayapy.exe')
                break
    if mayapy:
        import subprocess
        import smks_studio.flow.common.jobs.worker.maya_worker as maya_worker
        try:
            args = [mayapy, '-m', maya_worker.__name__] + sys.argv[1:]
            process = subprocess.Popen(args, stdout=sys.stdout, stderr=sys.stdout)
            logging.debug("Execute %r PID:%r" % (' '.join(args), process.pid))
            process.wait()
        except RuntimeError as e:
            import traceback
            logging.error('----------- Error occurred while executing %s --------------' % __file__)
            traceback.print_exc()
            logging.error('------------------------------------------------------------' + '-' * len(__file__))
            exit(-1)

        exit(0)
    else:
        logging.error('--------- ERROR CALLING MAYAPY ---------')
        logging.error('CAN\'T FIND "MAYAPY" in environmental variables !')
        exit(-1)
