import rumba
import sys

args = sys.argv[sys.argv.index('--')+1:]
stdout = open('log.txt', 'w')
_stdout = sys.stdout
sys.stdout = stdout
print(" ".join(args))
rumba.reference(rumba.active_document(), args[0], "")
sys.stdout = _stdout
stdout.close()
