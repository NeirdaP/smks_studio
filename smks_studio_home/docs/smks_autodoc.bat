set SMKS_STUDIO_HOME=%~dp0\..\

set PYTHONPATH=%SMKS_STUDIO_HOME%\python

call %PYTHONDIR%\smks_env\Scripts\activate
python --version
python -m pip install sphinx
python -m pip install sphinx_rtd_theme
python -m smks_autodoc %SMKS_STUDIO_HOME%\python\smks_studio
python -m smks_autodoc %SMKS_STUDIO_HOME%\python\smks_kabaret
python -m smks_autodoc %SMKS_STUDIO_HOME%\python\slop
python -m smks_autodoc %SMKS_STUDIO_HOME%\python\sfr
python -m smks_autodoc %SMKS_STUDIO_HOME%\python\kawa
python -m smks_autodoc %SMKS_STUDIO_HOME%\python\smks_web_service
python -m smks_autodoc %~dp0smks_autodoc.py
make html
make
call %PYTHONDIR%\smks_env\Scripts\deactivate
