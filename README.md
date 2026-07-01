---

#### Disclaimer

This repository was developped by the dev team at Supamonks.

The studio is shutting down during the summer of 2026 and, as a last move to give back to the open source community, Supamonks publish its codebase in the hope that it may be useful to anybody who needs it.

It a provided as-is and no support or maintenance will be operated.

---

# SMKS Studio

SMKS Studio is the tool used to manage the dataflow and the workflow of Supamonks productions.

It is based on [Kabaret](https://kabaret.readthedocs.io/en/latest/).

## Development environment

### Virtualenv and dependencies

Install and activate a virtual environment to install the dependencies: 

```bash
$ cd smks_studio
$ python -m virtualenv smks_env
$ ./env/Scripts/activate
```

Then install dependencies from the `requirements.txt` files:

```bash
$ pip install -r ./requirements.txt --find-links I:/python_packages/dists
$ pip install -r ./requirements_dev.txt # Use development dependencies
```

(The `--find-links` option allow Pip to search packages into a folder)

> You can also run the `install/install_dev_env.bat` file to do that automatically

### Run tests

We use [Pytest](https://docs.pytest.org) as the unit testing library.

To run tests:

```bash
$ cd smks_studio
$ pytest # Inside venv
```

### Format code

We use [Black](https://black.readthedocs.io/en/stable/index.html) as the code formatter.

1) Manual formatting

    To format a file or an entire folder, do:

    ```bash
    $ black ./blast.py
    reformatted blast.py

    All done! ✨ 🍰 ✨
    1 file reformatted.

    # -------------------------------

    $ black houdini
    reformatted houdini/blast.py
    reformatted houdini/__init__.py

    All done! ✨ 🍰 ✨
    2 files reformatted.
    ```

2) Pycharm Black integration

    To integrate Black in Pycharm and have **format on save**, follow the instructions [here](https://black.readthedocs.io/en/stable/integrations/editors.html#pycharm-intellij-idea).

    > Make sure to install `black[d]` in the virtualenv created above.

## Usage

To run the Kabaret GUI, launch the following command:

```bash
$ cd ./smks_studio_home/python
$ python -m smks_studio.gui.configurable_gui --host 192.168.1.215 --port 6379 --db 0 --cluster SMKS
```

It will connect to the Redis database and launch the interface.

## Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md)
