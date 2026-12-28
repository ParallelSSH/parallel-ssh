#  This file is part of parallel-ssh.
#  Copyright (C) 2014-2025 Panos Kittenis.
#  Copyright (C) 2014-2025 parallel-ssh Contributors.
#
#  This library is free software; you can redistribute it and/or
#  modify it under the terms of the GNU Lesser General Public
#  License as published by the Free Software Foundation, version 2.1.

"""Per-host arguments must be validated before anything is spawned.

``host_args``/``copy_args`` are documented as having to match the number
of hosts, with ``HostArgumentError`` raised otherwise. Spawning inside
the same list comprehension that indexes the arguments meant a short
list ran the command/copy on the first hosts and only then raised, and
a long list was silently truncated.
"""

import pytest

from pssh.clients.base import parallel as base_parallel
from pssh.clients.base.parallel import BaseParallelSSHClient
from pssh.clients.native.parallel import ParallelSSHClient
from pssh.exceptions import HostArgumentError


class RecordingPool(object):
    def __init__(self):
        self.spawned = []

    def spawn(self, func, *args, **kwargs):
        self.spawned.append((func, args, kwargs))
        return object()


def make_client(cls=BaseParallelSSHClient):
    client = cls(['host1', 'host2'])
    client.pool = RecordingPool()
    return client


@pytest.mark.parametrize('host_args', [[('one',)], [('one',), ('two',), ('three',)], []])
def test_run_command_rejects_wrong_host_args_count_without_spawning(host_args):
    client = make_client()
    with pytest.raises(HostArgumentError):
        client.run_command('echo %s', host_args=host_args)
    assert client.pool.spawned == []


def test_run_command_format_error_spawns_nothing():
    client = make_client()
    with pytest.raises((TypeError, KeyError)):
        client.run_command('echo %(missing)s', host_args=[{'x': 1}, {'x': 2}])
    assert client.pool.spawned == []


def test_run_command_with_matching_host_args_spawns_all(monkeypatch):
    monkeypatch.setattr(base_parallel, 'joinall', lambda cmds, timeout=None: cmds)
    client = make_client()
    # _get_output_from_cmds would try to read the fake greenlets; stub it.
    client._get_output_from_cmds = lambda cmds, raise_error=False: cmds
    client.run_command('echo %s', host_args=[('one',), ('two',)])
    commands = [args[2] for _func, args, _kwargs in client.pool.spawned]
    assert commands == ['echo one', 'echo two']


@pytest.mark.parametrize('copy_args', [[('one',)], [('one',), ('two',), ('three',)]])
@pytest.mark.parametrize('method,args', [
    ('copy_file', ('local-%s', 'remote-%s')),
    ('copy_remote_file', ('remote-%s', 'local-%s')),
])
def test_copy_rejects_wrong_copy_args_count_without_spawning(method, args, copy_args):
    client = make_client()
    with pytest.raises(HostArgumentError):
        getattr(client, method)(*args, copy_args=copy_args)
    assert client.pool.spawned == []


@pytest.mark.parametrize('copy_args', [
    [{'local_file': 'a', 'remote_file': 'b'}],
    [{'local_file': 'a', 'remote_file': 'b'}] * 3,
])
@pytest.mark.parametrize('method,args', [
    ('scp_send', ('local', 'remote')),
    ('scp_recv', ('remote', 'local')),
])
def test_scp_rejects_wrong_copy_args_count_without_spawning(method, args, copy_args):
    client = make_client(ParallelSSHClient)
    with pytest.raises(HostArgumentError):
        getattr(client, method)(*args, copy_args=copy_args)
    assert client.pool.spawned == []
