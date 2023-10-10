:: This bat install a virtual env "smks_env" which contains all packages needed for the development
:: it uses a package directory to install dependencies rather using pypi
:: TODO: the path I:\python_packages\dists should referenced in a variable

echo --- PYTHON SETUP ----

if '%SMKS_STUDIO_ROOT%'=='' (set SMKS_STUDIO_ROOT=%~dp0..)

cd /D %PYTHONDIR%

%PYTHONDIR%\python -m pip install --upgrade pip

%PYTHONDIR%\python -m pip install virtualenv
%PYTHONDIR%\python -m virtualenv smks_env

echo Update Smks Env

pushd %PYTHONDIR%\smks_env
cd /D %PYTHONDIR%\smks_env
call Scripts\activate.bat

python -m pip install --no-index --find-links="I:\python_packages\dists" --upgrade -r %SMKS_STUDIO_ROOT%\requirements.txt
python -m pip install --find-links="I:\python_packages\dists" --upgrade -r %SMKS_STUDIO_ROOT%\requirements_dev.txt

call Scripts\deactivate.bat


echo --- PYTHON SETUP ----

cd /D %PYTHONDIR%

%PYTHONDIR%\python -m pip install virtualenv
%PYTHONDIR%\python -m virtualenv core_env
%PYTHONDIR%\python -m virtualenv images_env


echo -- Install CORE Env --

pushd %PYTHONDIR%\core_env
cd /D %PYTHONDIR%\core_env
call Scripts\activate.bat
python -m pip install --no-index --find-links="I:\python_packages\dists" --upgrade -r %SMKS_STUDIO_ROOT%\requirements_core.txt
if %ErrorLevel% equ 1 (
    echo ERROR: INSTALL FAILED
    exit 1
)

call Scripts\deactivate.bat
popd


echo -- Install IMAGES Env --

pushd %PYTHONDIR%\images_env
cd /D %PYTHONDIR%\images_env
call Scripts\activate.bat
python -m pip install --no-index --find-links="I:\python_packages\dists" --upgrade -r %SMKS_STUDIO_ROOT%\requirements_images.txt
if %ErrorLevel% equ 1 (
    echo ERROR: INSTALL FAILED
    exit 1
)

call Scripts\deactivate.bat
popd
