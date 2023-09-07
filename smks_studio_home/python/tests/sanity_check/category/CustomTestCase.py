"""
Redefine TestCase
"""
from unittest import TestCase

import unittest
from unittest.mock import Mock


class CustomTestCase(TestCase):

    SET_LIST = Mock()
    SET_LIST.mandatory_sets = ["test_output"]
    SET_LIST.optional_sets = ["test_optional_group"]
    SET_LIST.controller_names = ['*_anim']
    SET_LIST.posing_sets =[]
    SET_LIST.inputs = []
    SET_LIST.is_compound_asset = False
    SET_LIST.gpu_controller = "test_gpu_controller"
    SET_OUTPUT_NAME = "set output"

    def run_all_test(self, title):
        """
       Launch all test and return log
       """
        log = title + "\n"
        test_result = unittest.TestResult()
        suite = unittest.TestSuite()
        loader = unittest.TestLoader()
        for test_name in loader.getTestCaseNames(self.__class__):
            suite.addTest(self.__class__(test_name))
        suite.run(test_result)
        log = log + "Number of tests run : " + str(test_result.testsRun) + "/" \
              + str(suite.countTestCases()) + "\n"
        log = log + "Success : " + str(test_result.wasSuccessful()) + "\n"
        if not test_result.wasSuccessful():
            if test_result.failures:
                log = log + "Failures : \n"
                for failure in test_result.failures:
                    for line in failure:
                        log = log + str(line) + "\n"
                        log = log + "=====================================================" + "\n"
            if test_result.errors:
                log = log + "Errors : \n"
                for error in test_result.errors:
                    for line in error:
                        log = log + str(line) + "\n"
                        log = log + "=====================================================" + "\n"
        return log
