"""Cold-boot Ollama probe regressions.

On a host where the local Ollama port is filtered, every boot call site used
to wait out its own socket timeout. One failed probe is now shared briefly so
startup pays one timeout instead of one per call site; an explicit picker
refresh with its short timeout still asks the runtime again.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import unittest
from unittest import mock
from urllib.error import URLError

from novacontrol.integrations import llm


class ColdBootOllamaProbeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._old_cache = llm._ollama_cache
        self._old_disable = os.environ.pop("NOVACONTROL_DISABLE_OLLAMA", None)
        llm._ollama_cache = None

    def tearDown(self) -> None:
        llm._ollama_cache = self._old_cache
        if self._old_disable is not None:
            os.environ["NOVACONTROL_DISABLE_OLLAMA"] = self._old_disable

    def test_dead_ollama_costs_one_probe_across_boot_calls(self) -> None:
        calls = 0

        def fail(request: object, timeout: float) -> object:
            nonlocal calls
            calls += 1
            raise URLError("connection refused")

        with mock.patch("novacontrol.integrations.llm.urlopen", side_effect=fail):
            for _ in range(8):
                self.assertIsNone(llm.detect_ollama())
            self.assertEqual(llm.ollama_models(), [])
        self.assertEqual(calls, 1)

    def test_short_picker_refresh_asks_the_runtime_after_a_boot_miss(self) -> None:
        calls = 0

        def probe(request: object, timeout: float) -> object:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise URLError("connection refused")
            body = json.dumps({"models": [{"name": "llama3.2:3b"}]}).encode("utf-8")
            return contextlib.closing(io.BytesIO(body))

        with mock.patch("novacontrol.integrations.llm.urlopen", side_effect=probe):
            self.assertIsNone(llm.detect_ollama())
            self.assertEqual(llm.ollama_models(refresh=True, timeout=0.5), ["llama3.2:3b"])
        self.assertEqual(calls, 2)


if __name__ == "__main__":
    unittest.main()
