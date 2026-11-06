#!/usr/bin/env python3
"""Exercise the native ifupdown-ng resolver contribution boundary."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

EXECUTOR = (Path(__file__).resolve().parents[1] /
            "executors/dns")


class ResolverExecutorTests(unittest.TestCase):
    def run_executor(self, phase, values=None, resolver_status=0):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            call = root / "call.json"
            resolver = root / "resolvconf"
            resolver.write_text(
                "#!/usr/bin/python3\n"
                "import json, os, pathlib, sys\n"
                "pathlib.Path(os.environ['QA_CALL']).write_text(json.dumps(\n"
                "    {'args': sys.argv[1:], 'input': sys.stdin.read()}))\n"
                "sys.exit(int(os.environ['QA_STATUS']))\n"
            )
            resolver.chmod(0o755)
            env = {"PATH": str(root) + ":/usr/bin:/bin", "IFACE": "eth0",
                   "PHASE": phase, "QA_CALL": str(call),
                   "QA_STATUS": str(resolver_status)}
            env.update(values or {})
            result = subprocess.run([str(EXECUTOR)], env=env, input="",
                                    text=True, capture_output=True)
            return result, json.loads(call.read_text()) if call.exists() else None

    def test_static_dns_works_without_legacy_address_family(self):
        result, call = self.run_executor("up", {
            "IF_DNS_NAMESERVERS": "192.0.2.53 2001:db8::53",
            "IF_DNS_SEARCH": "shop.test internal.test",
            "IF_DNS_OPTIONS": "timeout:1 attempts:2",
        })
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(call, {
            "args": ["-a", "eth0.ifupdown-ng"],
            "input": "nameserver 192.0.2.53\nnameserver 2001:db8::53\n"
                     "search shop.test internal.test\n"
                     "options timeout:1 attempts:2\n",
        })

    def test_down_removes_only_this_interfaces_static_contribution(self):
        result, call = self.run_executor("down", {"IFACE": "enp1s0"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(call, {"args": ["-d", "enp1s0.ifupdown-ng"], "input": ""})

    def test_empty_up_replaces_a_previous_contribution_with_empty_data(self):
        result, call = self.run_executor("up")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(call, {"args": ["-a", "eth0.ifupdown-ng"], "input": ""})

    def test_unrelated_phases_do_no_resolver_work(self):
        for phase in ("depend", "create", "pre-up", "post-up", "pre-down", "post-down", ""):
            with self.subTest(phase=phase):
                result, call = self.run_executor(phase)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIsNone(call)

    def test_resolver_failure_propagates(self):
        for phase in ("up", "down"):
            with self.subTest(phase=phase):
                result, _ = self.run_executor(phase, resolver_status=7)
                self.assertEqual(result.returncode, 7, result.stderr)

    def test_remaining_resolver_options_and_literal_values(self):
        result, call = self.run_executor("up", {
            "IF_DNS_NAMESERVER": "192.0.2.54",
            "IF_DNS_DOMAIN": "example.test",
            "IF_DNS_SORTLIST": "192.0.2.0/24",
            "IF_DNS_SEARCH": "$(touch ignored) *.test",
        })
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(call["input"], "nameserver 192.0.2.54\ndomain example.test\n"
                         "search $(touch ignored) *.test\nsortlist 192.0.2.0/24\n")


if __name__ == "__main__":
    unittest.main()
