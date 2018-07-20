set KABARET_HOME=%~dp0\..\..\..\kabaret
set SMKS_STUDIO_HOME=%~dp0\..\
set KABARET_SCRIPT_VIEW_HOME=%~dp0\..\..\..\kabaret.script_view

set PYTHONPATH=%KABARET_HOME%\python;%SMKS_STUDIO_HOME%\python;%KABARET_SCRIPT_VIEW_HOME%\python

I:\bin\Python273_KBR\python.exe -m smks_studio._gui.gui --host 192.168.1.215 --port 6379 --db 3 --cluster SMKS_DEV --session Supamonks-Beta
