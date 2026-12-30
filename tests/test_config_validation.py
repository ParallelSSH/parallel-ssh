import os
import tempfile
import unittest

from pssh.clients.common import _validate_pkey, _validate_pkey_path
from pssh.config import HostConfig
from pssh.exceptions import PKeyFileError


class TestHostConfigRanges(unittest.TestCase):
    def test_out_of_range_values_rejected(self):
        for kwargs in (
            {"port": 0}, {"port": 65536}, {"port": True},
            {"proxy_port": 0}, {"proxy_port": 99999},
            {"num_retries": -1}, {"num_retries": True},
            {"timeout": 0}, {"timeout": -5},
            {"timeout": float("nan")}, {"timeout": float("inf")},
            {"retry_delay": -1}, {"retry_delay": float("nan")},
            {"keepalive_seconds": -1}, {"keepalive_seconds": True},
        ):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                HostConfig(**kwargs)

    def test_boundary_values_accepted(self):
        cfg = HostConfig(port=1, proxy_port=65535, num_retries=0,
                         timeout=0.5, retry_delay=0, keepalive_seconds=0)
        self.assertEqual(cfg.port, 1)
        self.assertEqual(cfg.keepalive_seconds, 0)


class TestValidatePkey(unittest.TestCase):
    def test_non_path_non_data_rejected(self):
        for value in (123, ["key"], b"", "", "/tmp"):
            with self.assertRaises(PKeyFileError, msg=repr(value)):
                _validate_pkey(value)

    def test_key_data_and_real_file_accepted(self):
        self.assertEqual(_validate_pkey(b"key-data"), b"key-data")
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(b"key")
            path = fh.name
        try:
            self.assertEqual(_validate_pkey(path), path)
            self.assertEqual(_validate_pkey_path(path), path)
        finally:
            os.unlink(path)

    def test_directory_is_not_a_key_file(self):
        with self.assertRaises(PKeyFileError):
            _validate_pkey_path(tempfile.gettempdir())
