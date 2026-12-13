"""The core proxy's watcher-side seat (seat watchproxy, plans/v0627-rust/WATCHPROXY.md) against the tree: every function
its table rows forward has a case in car-harness, its families are registered with their fault switch, every mutation
kill names a forward and a test of a ledger file, every DIFFER of this seat is explained, and the forwarders' own rules
(what JSON or car-words cannot be handed is refused, never converted or answered in Python) hold.

Reads files and imports the reference's modules; starts nothing (no harness, no product program).
"""
from __future__ import annotations

import importlib
import importlib.util
import inspect
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
PROXY = ROOT / "tests" / "rustdiff" / "coreproxy"
HARNESS = ROOT / "rust" / "crates" / "car-harness" / "src"
SEAT = "watchproxy"


def _load(name: str, path: Path):
    found = sys.modules.get(name)
    if found is None:
        spec = importlib.util.spec_from_file_location(name, path)
        found = importlib.util.module_from_spec(spec)
        sys.modules[name] = found
        spec.loader.exec_module(found)
    return found


def _package():
    found = sys.modules.get("rustdiff_coreproxy")
    if found is None:
        spec = importlib.util.spec_from_file_location("rustdiff_coreproxy", PROXY / "__init__.py",
                                                      submodule_search_locations=[str(PROXY)])
        found = importlib.util.module_from_spec(spec)
        sys.modules["rustdiff_coreproxy"] = found
        spec.loader.exec_module(found)
    return found




def _words():
    _package()
    return importlib.import_module("rustdiff_coreproxy.words")


class WordsTests(unittest.TestCase):
    """Group 2: l10n's row forwards every function words.py names to a case the harness has, and its refusals hold."""

    def setUp(self):
        self.table = _load("rustdiff_coreproxy_table", PROXY / "table.py")
        self.words = _words()
        self.package = sys.modules["rustdiff_coreproxy"]
        sent = []
        self.sent = sent
        original = self.package.PIPE.request
        self.package.PIPE.request = lambda *args, **kwargs: sent.append((args, kwargs)) or {"ok": None}
        self.addCleanup(setattr, self.package.PIPE, "request", original)
        self.l10n = importlib.import_module("codex_auto_resume.l10n")

    def _installed(self, name):
        reference = getattr(self.l10n, name)
        reference = getattr(reference, "__wrapped__", reference)
        target = self.words.L10N[name].rpartition(".")[2]
        return getattr(self.words, target).__coreproxy_install__(reference)

    def test_the_row_forwards_what_words_py_names_and_each_case_exists(self):
        row = self.table.MODULES["codex_auto_resume.l10n"]
        self.assertEqual(row.seat, SEAT)
        self.assertEqual(row.forwards, self.words.L10N)
        rust = (HARNESS / "leaves" / "words.rs").read_text(encoding="utf-8")
        rust += (HARNESS / "coreproxy_words.rs").read_text(encoding="utf-8")
        for target in row.forwards.values():
            forward = getattr(self.words, target.rpartition(".")[2])
            self.assertIn('"%s"' % forward.case, rust, target)
        platform = (HARNESS / "coreproxy_platform.rs").read_text(encoding="utf-8")
        self.assertIn('"words" => crate::coreproxy_words::batch(&cases)', platform)
        self.assertIn("pub mod coreproxy_words;", (HARNESS / "lib.rs").read_text(encoding="utf-8"))

    def test_each_forward_keeps_the_reference_s_signature(self):
        for name in self.words.L10N:
            reference = getattr(self.l10n, name)
            reference = getattr(reference, "__wrapped__", reference)
            self.assertEqual(list(inspect.signature(self._installed(name)).parameters),
                             list(inspect.signature(reference).parameters), name)

    def test_a_test_s_own_catalogs_are_refused(self):
        text = self._installed("text")
        directory = self.l10n.DIRECTORY
        self.l10n.DIRECTORY = Path("C:/car-no-catalogs")
        try:
            with self.assertRaises(self.package.Refused):
                text("menu.quit", "en")
        finally:
            self.l10n.DIRECTORY = directory
        self.l10n._CACHE["en"] = {"menu.quit": "x"}
        try:
            with self.assertRaises(self.package.Refused):
                self._installed("catalog")("en")
        finally:
            self.l10n._CACHE.pop("en", None)
        self.assertEqual(self.sent, [])

    def test_what_json_cannot_carry_is_refused_never_converted(self):
        with self.assertRaises(self.package.Refused):
            self._installed("text")(3, "en")
        with self.assertRaises(self.package.Refused):
            self._installed("preferred_languages")({"LANG": 7})
        with self.assertRaises(self.package.Refused):
            self._installed("right_to_left")(["ar"])
        self.assertEqual(self.sent, [])

    def test_each_function_asks_the_module_s_own_functions_as_the_reference_does(self):
        """A test's patch of `preferred_languages`, `from_system` or `_windows_preferred` is what the forwards ask, and
        only where the reference's body would ask it."""
        asked = []
        for name in ("_windows_preferred", "preferred_languages", "from_system", "resolve"):
            self.addCleanup(setattr, self.l10n, name, getattr(self.l10n, name))
        self.l10n._windows_preferred = lambda: asked.append("windows") or ["ko-KR"]
        self._installed("preferred_languages")({"CODEX_AUTO_RESUME_LANG": "ja"})
        self.assertEqual(asked, [])
        self.assertEqual(self.sent[-1][1]["args"], [{"CODEX_AUTO_RESUME_LANG": "ja"}, []])
        self._installed("preferred_languages")({})
        self.assertEqual((asked, self.sent[-1][1]["args"]), (["windows"], [{}, ["ko-KR"]]))
        self.l10n.preferred_languages = lambda environ=None: asked.append("preferred") or ["sv-SE", "ko-KR"]
        self._installed("from_system")()
        self.assertEqual((asked[-1], self.sent[-1][1]["args"]), ("preferred", [{}, ["sv-SE", "ko-KR"]]))
        self.l10n.from_system = lambda environ=None: asked.append("system") or "de"
        self.assertEqual(self._installed("resolve")("system"), "de")
        self.assertEqual(asked[-1], "system")
        sent = len(self.sent)
        self._installed("resolve")("fr", {})
        self.assertEqual((len(self.sent), self.sent[-1][1]["args"], asked[-1]), (sent + 1, ["fr", {}, []], "system"))
        self.l10n.resolve = lambda preference, environ=None: asked.append(("resolve", preference)) or "it"
        self.assertEqual(self._installed("current")(), "it")
        self.assertEqual(asked[-1], ("resolve", self.l10n._preference))

def _forwarded():
    """Every name this seat's forwards answer and its fault switch names (CAR_COREPROXY_FAULT)."""
    return tuple(_words().FORWARDED)


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.ledger = _load("rustdiff_coreproxy_ledger", PROXY / "ledger.py")
        self.own = _load("rustdiff_coreproxy_watch_ledger", PROXY / "watch_ledger.py")
        self.rows = [row for row in self.ledger.read_ledger() if SEAT in row["seat"].split(",")]

    def test_the_seat_has_rows_and_every_difference_of_a_file_it_holds_is_explained(self):
        self.assertTrue(self.rows)
        for row in self.rows:
            explained = [key for key in self.own.DIFFERS if key.split(".")[0] == row["file"][:-3]]
            everyone = [key for key in self.ledger.DIFFERS if key.split(".")[0] == row["file"][:-3]]
            self.assertLessEqual(set(explained), set(everyone), row)
            self.assertEqual(row["differ"], len(everyone), row)

    def test_every_difference_is_a_limit_of_the_proxy_or_a_real_difference_with_its_reason(self):
        files = {row["file"] for row in self.ledger.read_ledger()}
        for key, (kind, reason) in self.own.DIFFERS.items():
            self.assertIn(kind, ("limit", "differ"), key)
            self.assertGreater(len(reason), 30, key)
            self.assertIn(key.split(".")[0] + ".py", files, key)

    def test_every_kill_names_a_forwarded_method_and_a_test_of_a_ledger_file(self):
        files = {row["file"][:-3] for row in self.ledger.read_ledger()}
        forwarded = set(_forwarded())
        self.assertGreaterEqual(len(self.own.KILLS), 5)
        for name, killed in self.own.KILLS.items():
            self.assertIn(name, forwarded, name)
            self.assertTrue(killed, name)
            for test in killed:
                self.assertIn(test.split(".")[0], files, (name, test))


if __name__ == "__main__":
    unittest.main()
