# Contributing

## Unit tests

Unit testing is a way to individually test the features of a library / software so that at each point in time, we can verify that the tested functions still work.

We use [Pytest](https://docs.pytest.org/en/7.2.x/) as the unit testing framework.

### Running tests

#### Using the command line

In the virtual environment, you can run pytest from the command line:

```bash
$ pytest     # Will run all the tests
$ pytest -v  # Run and display individual collected tests
$ pytest -s  # Display stdout (calls to print() for example)
```

#### Using PyCharm

To [run tests](https://www.jetbrains.com/help/pycharm/pytest.html#run-pytest-test) from the PyCharm interface, follow [this link](https://www.jetbrains.com/help/pycharm/pytest.html).

### Test files location

The [`pytest.ini`](./pytest.ini) file is used to configure Pytest.

The `testpath` parameter allow to configure the test folders where Pytest searches for `test_*.py` files.

Currently it's configured to only run the tests in the [`smks_studio_home/python/tests`](./smks_studio_home/python/tests) folder.

### Fixtures

[Pytest fixtures](https://docs.pytest.org/en/6.2.x/fixture.html) are a way to reuse resources and initialized objects during tests.

An example is if we want to test something using a shot. We first create a fixture:

```python
@pytest.fixture
def shot(sequence) -> Shot:
    shot = sequence.shots.add(nomenclature.SHOT_NAME)
    shot.tasks.empty()
    return shot
```

This fixture creates a shot (from a sequence which is itself a fixture) and removes any existing tasks by default.

You can then use it in a test:

```python
# Implicitly calls the shot fixture when running Pytest
def test_shot_exists(shot): 
    assert shot is not None
```

To make fixtures accessible from anywhere in the test files, we use the [`conftest.py`](./conftest.py) file which is automatically imported by Pytest.

From there we can import all the fixtures defined in the [`fixtures`](./smks_studio_home/python/tests/fixtures) folder:

```python
# noinspection PyUnresolvedReferences
from tests.fixtures.entities import *
```

-> We use the [`tmp_path_factory`](https://docs.pytest.org/en/7.1.x/how-to/tmp_path.html) fixture to create a temporary folder during the whole test session so that we can create files with Kabaret that don't impact the real file structure. (we also set the `BurrowProject.store` value to change the folder root)

### Parametrization

Parametrization is the action to run a test for multiple test values.

For example you have a function that tests if all the letters in a string are lower case and you want to test that against multiple strings and expected outputs.

You can do the following:

```python
def all_letters_are_lowercase(string: str) -> bool:
    return all([c.isupper() for c in string])

def test_if_all_letters_are_lowercase():
    tests = [("Hello", False), ("AA", True), ("", True)]

    for string, expected in tests:
        assert all_letters_are_lowercase(string) is expected
```

Of course it works but you are getting a single test case in case of failure instead of multiple test cases for each of the strings.

You can then use [`@pytest.mark.parametrize`](https://docs.pytest.org/en/6.2.x/parametrize.html) to give multiple values to a single test:

```python
test_cases = [("Hello", False), ("AA", True), ("", True)]

@pytest.mark.parametrize("string, expected", test_cases)
def test_if_all_letters_are_lowercase(string: str, expected: bool):
    assert all_letters_are_lowercase(string) is expected
```

Which outputs the following:

```
::test_if_all_letters_are_lowercase[Hello-False] PASSED      [ 33%]
::test_if_all_letters_are_lowercase[AA-True] PASSED          [ 66%]
::test_if_all_letters_are_lowercase[-True] PASSED            [100%]
```

-> To see a more advanced example, see [`test_asset_nomenclature`](./smks_studio_home/python/tests/burrow/nomenclature/test_asset_nomenclature.py) that uses parametrization to test every product type against every task_type / asset_type.