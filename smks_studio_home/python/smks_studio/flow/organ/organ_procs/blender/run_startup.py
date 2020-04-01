if __name__ == '__main__':
    from threading import Timer
    import sys, os
    for path in os.getenv("PYTHONPATH", "").split(";"):
        sys.path.append(path)
    from smks_studio.flow.organ.utils.python.install_env import install_blender_environment

    install_blender_environment()

    def run_startup():
        import os
        import logging
        from importlib import import_module

        script_path = os.path.join(os.path.dirname(__file__), "startup.py")
        import importlib.util
        spec = importlib.util .spec_from_file_location("startup", script_path)
        startup = importlib.util.module_from_spec(spec)
        logging.getLogger("kabaret.blender").info("Loading Kabaret")
        print("Loading Kabaret")
        spec.loader.exec_module(startup)
        startup.main()
        logging.getLogger("kabaret.blender").info("Kabaret Loaded")

    Timer(0.1, run_startup).start()

