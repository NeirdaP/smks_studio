if __name__ == '__main__':
    import os
    import sys
    import time

    MAYAPY_PATH = [r'D:\Autodesk\Maya2018\bin', r'C:\Autodesk\Maya2018\bin']
    mayapy = ""

    for key, value in os.environ.iteritems():
        if 'Maya2015' in value:
            os.environ[key] = value.replace('2015', '2018')

    if "MAYAPY" in os.environ:
        mayapy = os.environ['MAYAPY']
    else:
        for path in MAYAPY_PATH:
            if os.path.isfile(os.path.join(path, 'mayapy.exe')):
                mayapy = os.path.join(path, 'mayapy.exe')
                break
    if mayapy:
        import subprocess
        try:
            args = [mayapy, '-m', 'smks_studio.flow.organ.worker'] + sys.argv[1:]
            process = subprocess.Popen(args, stdin=subprocess.PIPE)
            print "Execute %r PID:%r" % (' '.join(args), process.pid)
            process.stdin.write('_' + '\n' * 2)  # in case of input("Press Enter to continue...")
            process.wait()
        except RuntimeError, e:
            import traceback
            sys.stderr.write('----------- Error occurred while executing %s --------------' % __file__)
            traceback.print_exc()
            sys.stderr.write('------------------------------------------------------------' + '-' * len(__file__))
            exit(-1)
        exit(0)
    else:
        print('--------- ERROR CALLING MAYAPY ---------')
        print('CAN\'T FIND "MAYAPY" in environmental variables !')
        exit(-1)
