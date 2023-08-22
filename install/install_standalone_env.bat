echo ---------------------
echo --- PYTHON SETUP ----
echo ---------------------

if '%SMKS_STUDIO_ROOT%'=='' (set SMKS_STUDIO_ROOT=%~dp0..)

cd /D %PYTHONDIR%

%PYTHONDIR%\python -m pip install virtualenv
%PYTHONDIR%\python -m virtualenv core_env
%PYTHONDIR%\python -m virtualenv images_env


echo Update CORE Env

pushd %PYTHONDIR%\core_env
cd /D %PYTHONDIR%\core_env
call Scripts\activate.bat
python -m pip install --no-index --find-links="I:\python_packages\dists" kabaret
python -m pip install --find-links="I:\python_packages\dists" -U -r %SMKS_STUDIO_ROOT%\requirements_core.txt
if %ErrorLevel% equ 1 (
    echo ERROR: INSTALL FAILED
    exit 1
)

call Scripts\deactivate.bat
popd


echo Update IMAGES Env

pushd %PYTHONDIR%\images_env
cd /D %PYTHONDIR%\images_env
call Scripts\activate.bat
python -m pip install --no-index --find-links="I:\python_packages\dists" kabaret
python -m pip install --find-links="I:\python_packages\dists" -U -r %SMKS_STUDIO_ROOT%\requirements_images.txt
if %ErrorLevel% equ 1 (
    echo ERROR: INSTALL FAILED
    exit 1
)

call Scripts\deactivate.bat
popd