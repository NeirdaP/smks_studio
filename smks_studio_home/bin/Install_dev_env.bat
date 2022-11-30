@REM python -m venv env
cd ../../

python -m venv env

call ./env/Scripts/activate.bat
pip install -r ./requirements.txt --find-links I:/python_packages/dists
pip install -r ./requirements_dev.txt

pytest

pause