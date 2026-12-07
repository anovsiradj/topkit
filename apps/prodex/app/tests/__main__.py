"""Test runner for all Prodex tests."""

import sys
import os
import unittest

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

if __name__ == '__main__':
    # Discover and run all tests
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Test modules
    test_modules = [
        'app.tests.test_config',
        'app.tests.test_color',
        'app.tests.test_theme',
        'app.tests.test_theme_switching',
        'app.tests.test_database',
        'app.tests.test_components',
        'app.tests.test_windows',
        'app.tests.test_sidebar',
        'app.tests.test_mainbar',
        'app.tests.test_view_layout',
        'app.tests.test_import_folder',
        'app.tests.test_bulk_import',
        'app.tests.test_i18n',
        'app.tests.test_integration',
        'app.tests.test_business_logic',
    ]
    
    for module in test_modules:
        try:
            tests = loader.loadTestsFromName(module)
            suite.addTests(tests)
            print(f"Loaded {module}: {tests.countTestCases()} tests")
        except Exception as e:
            print(f"Failed to load {module}: {e}")
    
    print(f"\nTotal tests: {suite.countTestCases()}")
    print("=" * 60)
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print("=" * 60)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")
    
    if result.wasSuccessful():
        print("\n✓ ALL TESTS PASSED")
        sys.exit(0)
    else:
        print("\n✗ SOME TESTS FAILED")
        sys.exit(1)