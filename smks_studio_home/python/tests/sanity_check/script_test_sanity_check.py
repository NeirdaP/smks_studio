"""
Launch all unit test in Maya
"""

from tests.sanity_check.sanity_check_test_model import TestSanityCheckModel
from tests.sanity_check.category.sanity_check_test_nomenclature import TestSanityCheckNomenclature
from tests.sanity_check.category.sanity_check_test_output import TestSetOutput

LOG_TEST = r"sanity_check_test_log.txt"


def start_log():
    f = open(LOG_TEST, "w")
    f.write("Start Test\n")
    f.close()


def write_log(log):
    log = str(log) + "\n"
    f = open(LOG_TEST, "a")
    f.write(log)
    f.close()


if __name__ == '__main__':
    start_log()
    model = TestSanityCheckModel()
    write_log(model.run_all_test("Initialization of sanity check model"))
    output = TestSetOutput()
    write_log(output.run_all_test("Category : Output"))
    nomenclature = TestSanityCheckNomenclature()
    write_log(nomenclature.run_all_test("Category : Nomenclature"))
    write_log("======       End     ======")

