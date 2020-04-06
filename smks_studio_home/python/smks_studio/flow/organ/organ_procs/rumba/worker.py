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
try:
    stdout = open(r'L:\__TEMP__\fire\Rumba\rumba_log_%r.txt' % int(time.time()), 'w')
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
            sys.stdout = _stdout
            stdout.close()
            raise
    else:
        print("No arguments !")
        sys.stdout = _stdout
        stdout.close()
        raise RuntimeError("No arguments !")

    sys.stdout = _stdout
    stdout.close()
