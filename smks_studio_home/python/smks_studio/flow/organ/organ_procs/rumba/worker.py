import sys
import os
import importlib
import time

for path in os.getenv("PYTHONPATH", "").split(';'):
    sys.path.append(path)

try:
    args = sys.argv[sys.argv.index('--') + 1:]
except ValueError:
    args = []
else:
    try:
        args = args[:args.index('--')]
    except ValueError:
        pass

print("Start SMKS Worker")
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
    raise RuntimeError("No arguments !")
