if __name__ == '__main__':
    import sys
    import os
    import cProfile
    import io
    import pstats
    import getpass
    import time

    pr = cProfile.Profile()
    pr.enable()

    for path in os.getenv("PYTHONPATH", "").split(";"):
        sys.path.append(path)
    from smks_studio.utils.python.install_env import install_blender_environment

    install_blender_environment()

    import os
    import logging

    script_path = os.path.join(os.path.dirname(__file__), "worker.py")
    import importlib.util

    spec = importlib.util.spec_from_file_location("blender_scripts", script_path)
    startup = importlib.util.module_from_spec(spec)
    logging.getLogger("kabaret.blender").info("Loading Kabaret")
    print("Loading Kabaret")
    spec.loader.exec_module(startup)
    startup.main()

    pr.disable()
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
        ps = pstats.Stats(pr, stream=s).sort_stats(sortby)
        ps.print_stats()
        profile_file = os.path.join("./.profiling", "blender_%s_%s_.log" % (getpass.getuser().lower(), int(time.time())))
        with open(profile_file, 'w') as fd:
            fd.write(s.getvalue())
    logging.getLogger("kabaret.blender").info("Kabaret Loaded")
