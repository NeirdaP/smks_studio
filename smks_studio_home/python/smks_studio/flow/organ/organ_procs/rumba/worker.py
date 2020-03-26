import sys
import os
import importlib

for path in os.getenv("PYTHONPATH", "").split(';'):
    sys.path.append(path)

try:
    args = sys.argv[sys.argv.index('--') + 1:]
except ValueError:
    args = []

try:
    stdout = open(r'E:\system\profiles\firegreen\Desktop\tmp\rumba_log.txt', 'w')
except:
    pass
else:
    _stdout = sys.stdout
    sys.stdout = stdout
    if args:
        print(" ".join(args))
        try:
            job = importlib.import_module(args[0])
            job.run(args[1:])
        except Exception as e:
            import traceback
            print(traceback.format_exc())
            raise
    else:
        print("No arguments !")
        sys.stdout = _stdout
        stdout.close()
        raise RuntimeError("No arguments !")

    sys.stdout = _stdout
    stdout.close()
