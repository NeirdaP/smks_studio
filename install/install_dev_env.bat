echo ---------------------
echo --- PYTHON SETUP ----
echo ---------------------

if '%SMKS_STUDIO_ROOT%'=='' (set SMKS_STUDIO_ROOT=%~dp0..)

cd /D %PYTHONDIR%

%PYTHONDIR%\python -m pip install virtualenv
%PYTHONDIR%\python -m virtualenv smks_env

echo Update Smks Env

pushd %PYTHONDIR%\smks_env
cd /D %PYTHONDIR%\smks_env
call Scripts\activate.bat
python -m pip install --no-index --find-links="I:\python_packages\dists" kabaret
python -m pip install --no-index --find-links="I:\python_packages\dists" -U -r %SMKS_STUDIO_ROOT%\requirements.txt
python -m pip install --no-index --find-links="I:\python_packages\dists" -U -r %SMKS_STUDIO_ROOT%\requirements_dev.txt
if %ErrorLevel% equ 1 (
    echo ERROR: INSTALL FAILED
    exit 1
)

echo %PYTHONDIR%|find "3" >nul
if %ErrorLevel% equ 1 (
    echo "Python 2 ?"
) else (
    python -m pip install --find-links="I:\python_packages\dists" PySide2==5.15.0
)

call Scripts\deactivate.bat
popd