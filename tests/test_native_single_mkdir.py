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

"""Unit tests for SSHClient.mkdir() SFTP channel handling.

#394: mkdir() must work without a caller-supplied SFTP channel, while still
accepting the historical ``mkdir(sftp, directory)`` call form.

These run without an SSH server: the client is built with ``object.__new__``
and the SFTP channel is faked, so only the channel-selection logic is covered.
"""


import pytest
from ssh2.exceptions import SFTPHandleError

from pssh.clients.native.single import SSHClient


class FakeSFTP(object):

    def __init__(self):
        self.mkdir_calls = []

    def stat(self, _path):
        raise SFTPHandleError("no such file")

    def mkdir(self, path, mode):
        self.mkdir_calls.append((path, mode))


def _make_client(created):
    """Client that records created paths instead of talking to a host."""
    client = object.__new__(SSHClient)
    client.host = 'test-host'
    client.channels_made = 0

    def _make_sftp():
        client.channels_made += 1
        return FakeSFTP()

    client._make_sftp = _make_sftp
    client.eagain = lambda func, *args, **kwargs: func(*args, **kwargs)
    client._mkdir = lambda _sftp, directory: created.append(directory)
    return client


def test_mkdir_without_sftp_creates_channel():
    created = []
    client = _make_client(created)
    client.mkdir('/tmp/remote-dir')
    assert created == ['/tmp', '/tmp/remote-dir']
    assert client.channels_made == 1


def test_mkdir_creates_parent_paths_relative():
    created = []
    client = _make_client(created)
    client.mkdir('rel/dir')
    assert created == ['./rel', './rel/dir']


def test_mkdir_honours_supplied_sftp():
    created = []
    client = _make_client(created)
    sftp = FakeSFTP()
    client.mkdir(sftp, '/data')
    assert created == ['/data']
    assert client.channels_made == 0


def test_mkdir_requires_a_directory():
    created = []
    client = _make_client(created)
    with pytest.raises(TypeError):
        client.mkdir()
    assert created == []
