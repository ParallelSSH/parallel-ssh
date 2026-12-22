#  This file is part of parallel-ssh.
#  Copyright (C) 2014-2025 Panos Kittenis.
#  Copyright (C) 2014-2025 parallel-ssh Contributors.
#
#  This library is free software; you can redistribute it and/or
#  modify it under the terms of the GNU Lesser General Public
#  License as published by the Free Software Foundation, version 2.1.
#
#  This library is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
#  Lesser General Public License for more details.
#
#  You should have received a copy of the GNU Lesser General Public
#  License along with this library; if not, write to the Free Software
#  Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301  USA

import os
import unittest

from pssh.clients.base.single import BaseSSHClient
from pssh.exceptions import SCPError, SFTPIOError


class _RecordingClient(BaseSSHClient):
    """BaseSSHClient with the per-file copy operations recorded."""

    def __init__(self):
        self.host = 'host'
        self.calls = []

    def copy_remote_file(self, remote_file, local_file, sftp=None,
                         recurse=False, encoding='utf-8'):
        self.calls.append((remote_file, local_file))

    def scp_recv(self, remote_file, local_file, sftp=None,
                 recurse=False, encoding='utf-8'):
        self.calls.append((remote_file, local_file))


class TestRecursiveDownloadPaths(unittest.TestCase):
    """A remote directory listing is server-controlled: a name such as
    ``../../evil`` or ``/etc/cron.d/evil`` must not be joined onto the
    local destination directory, where it would write outside it."""

    def test_copy_remote_dir_rejects_traversal_names(self):
        for name in (b'../../evil.txt', b'../evil.txt', b'/etc/cron.d/evil',
                     b'sub/evil.txt', b'..\\evil.txt', b''):
            client = _RecordingClient()
            with self.assertRaises(SFTPIOError):
                client._copy_remote_dir(
                    [name], '/remote/dir', '/tmp/dest', sftp=None)
            self.assertEqual(client.calls, [])

    def test_scp_recv_dir_rejects_traversal_names(self):
        for name in (b'../../evil.txt', b'/etc/cron.d/evil', b'..\\evil.txt'):
            client = _RecordingClient()
            with self.assertRaises(SCPError):
                client._scp_recv_dir(
                    [name], '/remote/dir', '/tmp/dest', sftp=None)
            self.assertEqual(client.calls, [])

    def test_plain_names_still_copy(self):
        client = _RecordingClient()
        client._copy_remote_dir(
            [b'.', b'..', b'ok.txt', b'archive.tar.gz'],
            '/remote/dir', '/tmp/dest', sftp=None)
        self.assertEqual(client.calls, [
            (os.path.join('/remote/dir', 'ok.txt'),
             os.path.join('/tmp/dest', 'ok.txt')),
            (os.path.join('/remote/dir', 'archive.tar.gz'),
             os.path.join('/tmp/dest', 'archive.tar.gz')),
        ])


if __name__ == '__main__':
    unittest.main()
