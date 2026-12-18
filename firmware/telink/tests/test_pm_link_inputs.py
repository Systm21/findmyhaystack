"""Small regression fixtures for the pinned PM linker recipe."""
from pathlib import Path
import copy
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_pm_link_inputs import validate_link_target


TARGET = {
    "linker_script": "",
    "linker_options": ["--gc-sections", "-T${CMAKE_CURRENT_SOURCE_DIR}/project/tlsr_tc32/B85/boot.link"],
    "linker_directories": ["${CMAKE_CURRENT_SOURCE_DIR}/chip/B85/drivers/lib"],
    "linker_libraries": ["driver"],
    "sub_directories": [],
    "cpp_compile_options": [],
}


class PMRecipeTests(unittest.TestCase):
    def test_pinned_recipe(self):
        validate_link_target(TARGET)

    def test_drift_rejected(self):
        for key, changed in (
            ("linker_script", "different.link"),
            ("linker_options", ["--gc-sections"]),
            ("linker_directories", ["/opt/alternative/lib"]),
            ("linker_libraries", ["driver", "extra"]),
            ("sub_directories", ["other"]),
            ("cpp_compile_options", ["-O3"]),
        ):
            with self.subTest(key=key):
                target = copy.deepcopy(TARGET)
                target[key] = changed
                with self.assertRaises(ValueError):
                    validate_link_target(target)


if __name__ == "__main__":
    unittest.main()
