"""
Launch all unit test in Maya
"""

from tests.sanity_check.category.sanity_check_test_model import TestSanityCheckModel
from tests.sanity_check.category.sanity_check_test_model2 import TestSanityCheckModel2
from tests.sanity_check.category.test_sanity_check_nomenclature import TestSanityCheckNomenclature
from tests.sanity_check.category.test_sanity_check_output import TestSanityCheckOutput
from tests.sanity_check.category.test_sanity_check_rig import TestSanityCheckRig
from tests.sanity_check.category.test_sanity_check_topology import TestSanityCheckTopology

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
    output = TestSanityCheckOutput()
    write_log(output.run_all_test("Category : Output"))
    nomenclature = TestSanityCheckNomenclature()
    write_log(nomenclature.run_all_test("Category : Nomenclature"))
    topology = TestSanityCheckTopology()
    write_log(topology.run_all_test("Category : Topology"))
    rig = TestSanityCheckRig()
    write_log(rig.run_all_test("Category : Rig"))
    write_log("-----------------------------------------------")
    model2 = TestSanityCheckModel2()
    write_log(model2.run_all_test("Test JSON"))
    write_log("======       End     ======")

