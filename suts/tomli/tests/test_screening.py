import importlib.util
import json
import signal
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch


if importlib.util.find_spec("mutmut") is not None:
    from mutmut.mutation.file_mutation import mutate_file_contents
    from mutmut.mutation.trampoline import get_mutant_under_test, set_mutant_under_test
    from suts.screening import existing_ids, find_witness, load_cache, screening_context, write_candidates
    from suts.tomli import screen_mutants as tomli_screen
    from suts.tomlkit import screen_mutants as tomlkit_screen


@unittest.skipUnless(importlib.util.find_spec("mutmut") is not None, "mutmut is not installed")
class ScreeningTests(unittest.TestCase):
    def test_existing_ids_normalize_legacy_and_current_prefixes(self):
        catalog = [{"mutmut_id": "sut.tomli._parser.x_f__mutmut_1", "mutation_type": "number"}]
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            for prefix in ("", "toml_sut.", "suts.tomli."):
                with self.subTest(prefix=prefix):
                    manifest.write_text(json.dumps([{
                        "mutmut_id": prefix + catalog[0]["mutmut_id"], "mutation_type": "number",
                    }]), encoding="utf-8")
                    self.assertEqual(
                        existing_ids(manifest, catalog, ("suts.tomli.", "toml_sut.")),
                        {catalog[0]["mutmut_id"]},
                    )
            manifest.write_text(json.dumps([{
                "mutmut_id": catalog[0]["mutmut_id"], "mutation_type": "keyword",
            }]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                existing_ids(manifest, catalog)

    def test_cache_validation_rejects_stale_instrumentation_and_support_modules(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(sys.modules):
            root = Path(directory)
            source, cache = root / "source", root / "cache"
            source.mkdir()
            cache.mkdir()
            (source / "__init__.py").write_text("", encoding="utf-8")
            (cache / "__init__.py").write_text("", encoding="utf-8")
            code = "def f(value):\n    return value + 1\n"
            (source / "parser.py").write_text(code, encoding="utf-8")
            instrumented = mutate_file_contents(str(source / "parser.py"), code).code
            (cache / "parser.py").write_text(instrumented, encoding="utf-8")
            load_cache(source, cache, ("parser",), "_test_screening_cache")

            (cache / "parser.py").write_text(code, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                load_cache(source, cache, ("parser",), "_test_screening_cache")
            (cache / "parser.py").write_text(instrumented, encoding="utf-8")
            (cache / "__init__.py").write_text("# stale\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                load_cache(source, cache, ("parser",), "_test_screening_cache")

    @unittest.skipUnless(hasattr(signal, "setitimer"), "POSIX alarms are required")
    def test_timeout_handling_preserves_the_two_screening_policies(self):
        def mutant(inp):
            if inp == "slow":
                time.sleep(0.1)
            return 1

        inputs = ["different", "slow"]
        baseline = [("return", 0), ("return", 0)]
        previous = get_mutant_under_test()
        try:
            set_mutant_under_test("previous-mutant")
            with screening_context():
                self.assertEqual(get_mutant_under_test(), "")
                self.assertEqual(find_witness(mutant, (), inputs, baseline, 0.01, False), 0)
                self.assertIsNone(find_witness(mutant, (), inputs, baseline, 0.01, True))
            self.assertEqual(get_mutant_under_test(), "previous-mutant")
        finally:
            set_mutant_under_test(previous)

    def test_output_does_not_overwrite_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "candidates.json"
            write_candidates(output, [{"mutmut_id": "example"}])
            with self.assertRaises(FileExistsError):
                write_candidates(output, [])
            self.assertEqual(json.loads(output.read_text()), [{"mutmut_id": "example"}])

    def test_both_commands_refuse_existing_output_before_screening(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "existing.json"
            output.write_text("keep", encoding="utf-8")
            for command in (tomli_screen.main, tomlkit_screen.main):
                with self.subTest(command=command.__module__), \
                     patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                    command(["--output", str(output)])
                self.assertEqual(error.exception.code, 2)
            self.assertEqual(output.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
