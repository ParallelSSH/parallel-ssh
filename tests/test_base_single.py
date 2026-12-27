#  This file is part of parallel-ssh.
#  Copyright (C) 2014-2025 Panos Kittenis.
#  Copyright (C) 2014-2025 parallel-ssh Contributors.
#
#  This library is free software; you can redistribute it and/or
#  modify it under the terms of the GNU Lesser General Public
#  License as published by the Free Software Foundation, version 2.1.


"""Regression tests for the shared base single-client helpers."""

import shlex
import unittest

from pssh.clients.base.single import BaseSSHClient, PollMixIn
from pssh.exceptions import SFTPIOError, SSHError


class FakeClient(BaseSSHClient):
    """BaseSSHClient with the connection/session parts stubbed out."""

    def __init__(self):
        self.host = 'example.com'
        self.alias = None
        self.timeout = None
        self.executed = []

    def _execute(self, command, use_pty=False):
        self.executed.append(command)
        return object()

    def _make_host_output(self, channel, encoding, read_timeout,
                          fully_qualified_command=None):
        return fully_qualified_command


class RunCommandQuotingTest(unittest.TestCase):

    def test_sudo_command_with_single_quote_is_quoted(self):
        client = FakeClient()
        command = "echo it's done"
        qualified = client.run_command(command, sudo=True)
        # The wrapped command must parse as one shell argument to -c,
        # carrying the original command unchanged.
        parts = shlex.split(qualified.decode())
        self.assertEqual(parts[-1], command)
        self.assertEqual(client.executed, [qualified])

    def test_shell_command_with_single_quote_is_quoted(self):
        client = FakeClient()
        command = "printf '%s\\n' hi"
        qualified = client.run_command(command, shell='bash -c')
        parts = shlex.split(qualified.decode())
        self.assertEqual(parts, ['bash', '-c', command])

    def test_sudo_user_is_quoted(self):
        client = FakeClient()
        qualified = client.run_command('id', user='a b')
        parts = shlex.split(qualified.decode())
        self.assertEqual(parts[:4], ['sudo', '-u', 'a b', '-S'])


class EagainWriteTest(unittest.TestCase):

    def make_mixin(self):
        class Mixin(PollMixIn):
            def __init__(self):
                self.polls = 0

            def poll(self, timeout=None):
                self.polls += 1

        return Mixin()

    def test_write_error_raises_instead_of_spinning(self):
        mixin = self.make_mixin()
        calls = []

        def write(data):
            calls.append(data)
            if len(calls) > 3:
                raise AssertionError('write retried after a hard error')
            return -1, 0

        with self.assertRaises(SSHError):
            mixin._eagain_write_errcode(write, b'hello', -37)
        self.assertEqual(len(calls), 1)

    def test_eagain_then_success_still_writes_all(self):
        mixin = self.make_mixin()
        results = [(-37, 0), (2, 2), (3, 3)]
        written = []

        def write(data):
            rc, count = results.pop(0)
            written.append(data[:count])
            return rc, count

        mixin._eagain_write_errcode(write, b'hello', -37)
        self.assertEqual(b''.join(written), b'hello')
        self.assertEqual(mixin.polls, 1)

    def test_zero_byte_write_polls_and_retries(self):
        mixin = self.make_mixin()
        results = [(0, 0), (5, 5)]
        seen = []

        def write(data):
            seen.append(data)
            return results.pop(0)

        mixin._eagain_write_errcode(write, b'hello', -37)
        self.assertEqual(seen, [b'hello', b'hello'])
        self.assertEqual(mixin.polls, 1)

    def test_eagain_retries_with_same_buffer(self):
        mixin = self.make_mixin()
        results = [(-37, 2), (5, 5)]
        seen = []

        def write(data):
            seen.append(data)
            return results.pop(0)

        mixin._eagain_write_errcode(write, b'hello', -37)
        self.assertEqual(seen, [b'hello', b'hello'])

    def test_overlong_write_count_raises(self):
        mixin = self.make_mixin()
        with self.assertRaises(SSHError):
            mixin._eagain_write_errcode(lambda data: (6, 6), b'hello', -37)

    def test_negative_write_count_raises(self):
        mixin = self.make_mixin()
        with self.assertRaises(SSHError):
            mixin._eagain_write_errcode(lambda data: (0, -1), b'hello', -37)

    def test_success_rc_is_bytes_written_not_error(self):
        # Channel.write returns (8, 8) for an 8-byte write; the
        # positive first value must not be treated as an error code.
        mixin = self.make_mixin()
        seen = []

        def write(data):
            seen.append(data)
            return len(data), len(data)

        mixin._eagain_write_errcode(write, b'12345678', -37)
        self.assertEqual(seen, [b'12345678'])

    def test_hard_error_uses_caller_error_type(self):
        mixin = self.make_mixin()
        with self.assertRaises(SFTPIOError):
            mixin._eagain_write_errcode(
                lambda data: (-1, 0), b'hello', -37, error=SFTPIOError)


if __name__ == '__main__':
    unittest.main()
