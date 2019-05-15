def install_python_environment():
    import os

    system_python_dir = os.getenv("PYTHONDIR", r"I:\bin\PythonKBR")
    virtual_env_path = os.path.join(system_python_dir, "smks_env", "Scripts")
    if os.path.isdir(virtual_env_path):
        activate_this = os.path.join(virtual_env_path, "activate_this.py")
        exec (open(activate_this).read(), {'__file__': activate_this})
    else:
        print "=" * 20 + "\n\n\tWARNING: Cannot find any python environment\n\n" + "=" * 20