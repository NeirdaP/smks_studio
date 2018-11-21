if __name__ == '__main__':
    import os
    import sys

    MAYAPY_PATH = [r'D:\Autodesk\Maya2015\bin', r'C:\Autodesk\Maya2015\bin']
    mayapy = ""

    # for key, value in os.environ.iteritems():
    #     if 'Maya2015' in value:
    #         os.environ[key] = value.replace('2015', '2018')

    if "MAYAPY" in os.environ:
        print "MAYAPY variable found: %s" % os.environ['MAYAPY']
        mayapy = os.environ['MAYAPY']
    else:
        for path in MAYAPY_PATH:
            if os.path.isfile(os.path.join(path, 'mayapy.exe')):
                print "MAYAPY found in: %s" % path
                mayapy = os.path.join(path, 'mayapy.exe')
                break
    if mayapy:
        import subprocess
        try:
            args = [mayapy, '-m', 'smks_studio.flow.organ.worker'] + sys.argv[1:]
            process = subprocess.Popen(args, stdout=sys.stdout, stderr=sys.stdout)
            print "Execute %r PID:%r" % (' '.join(args), process.pid)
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
