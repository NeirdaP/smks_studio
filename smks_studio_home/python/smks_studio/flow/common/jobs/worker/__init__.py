PR = None


def profiling_start():
    global PR

    import cProfile
    PR = cProfile.Profile()
    PR.enable()


def profiling_end(prefix=""):
    global PR
    import os
    import io
    import pstats
    import getpass
    import time

    if not PR:
        return

    PR.disable()
    try:
        os.makedirs("./.profiling")
    except OSError:
        pass
    s = io.StringIO()
    try:
        from pstats import SortKey
    except ImportError:
        pass
    else:
        sortby = SortKey.CUMULATIVE
        ps = pstats.Stats(PR, stream=s).sort_stats(sortby)
        ps.print_stats()
        profile_file = os.path.join("./.profiling", "%s_%s_%s_.log" % (prefix,
                                                                       getpass.getuser(),
                                                                       int(time.time())))
        with open(profile_file, 'w') as fd:
            fd.write(s.getvalue())
