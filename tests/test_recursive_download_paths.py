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

from pssh.clients.base.single import (
    BaseSSHClient, _is_safe_remote_file_name,
)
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
                     b'sub/evil.txt', b'bad\x00name', b''):
            client = _RecordingClient()
            with self.assertRaises(SFTPIOError):
                client._copy_remote_dir(
                    [name], '/remote/dir', '/tmp/dest', sftp=None)
            self.assertEqual(client.calls, [])

    def test_scp_recv_dir_rejects_traversal_names(self):
        for name in (b'../../evil.txt', b'../evil.txt', b'/etc/cron.d/evil',
                     b'sub/evil.txt', b'bad\x00name', b''):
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

    def test_posix_allows_literal_backslashes(self):
        for name in (r'a\b.txt', r'..\evil.txt', 'a:b.txt',
                     'name.', 'name '):
            self.assertTrue(
                _is_safe_remote_file_name(name, sep='/', altsep=None),
                name)

    def test_windows_rejects_unsafe_names(self):
        for name in (r'a\b.txt', r'..\evil.txt', r'\evil.txt',
                     'sub/evil.txt', 'C:evil.txt', 'D:evil.txt',
                     'file.txt:stream', 'name.', 'name ', '.. '):
            self.assertFalse(
                _is_safe_remote_file_name(name, sep='\\', altsep='/'),
                name)

    def test_unsafe_names_on_all_platforms(self):
        for sep, altsep in (('/', None), ('\\', '/')):
            for name in ('', '.', '..', '../evil.txt', '/evil.txt',
                         'sub/evil.txt', 'bad\x00name'):
                self.assertFalse(
                    _is_safe_remote_file_name(
                        name, sep=sep, altsep=altsep),
                    name)

    def test_plain_names_on_all_platforms(self):
        for sep, altsep in (('/', None), ('\\', '/')):
            for name in ('ok.txt', 'archive.tar.gz', '.hidden',
                         'my file.txt'):
                self.assertTrue(
                    _is_safe_remote_file_name(
                        name, sep=sep, altsep=altsep),
                    name)

    @unittest.skipUnless(os.sep == '/', 'POSIX filenames only')
    def test_literal_backslash_does_not_abort_download(self):
        names = [b'a\\b.txt', b'plain.txt', b'sub']
        expected = [
            (os.path.join('/remote/dir', name),
             os.path.join('/tmp/dest', name))
            for name in (r'a\b.txt', 'plain.txt', 'sub')
        ]
        for method in ('_copy_remote_dir', '_scp_recv_dir'):
            client = _RecordingClient()
            getattr(client, method)(
                names, '/remote/dir', '/tmp/dest', sftp=None)
            self.assertEqual(client.calls, expected)

    @unittest.skipUnless(os.sep == '\\', 'Windows filenames only')
    def test_windows_rejects_backslash_before_copy(self):
        for method, error in (
                ('_copy_remote_dir', SFTPIOError),
                ('_scp_recv_dir', SCPError)):
            for name in (b'..\\evil.txt', b'a\\b.txt', b'D:evil.txt'):
                client = _RecordingClient()
                with self.assertRaises(error):
                    getattr(client, method)(
                        [name], '/remote/dir', '/tmp/dest', sftp=None)
                self.assertEqual(client.calls, [])


if __name__ == '__main__':
    unittest.main()
