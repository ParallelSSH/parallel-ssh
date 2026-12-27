#  This file is part of parallel-ssh.
#  Copyright (C) 2014-2025 Panos Kittenis.
#  Copyright (C) 2014-2025 parallel-ssh Contributors.
#
#  This library is free software; you can redistribute it and/or
#  modify it under the terms of the GNU Lesser General Public
#  License as published by the Free Software Foundation, version 2.1.

"""Per-host HostConfig values must reach the single-host clients.

Explicit ``False``/``0`` values are configuration, not "unset": they must
win over the parallel client's global settings. Settings that were never
forwarded at all (native ``keyboard_interactive``, per-host GSSAPI and the
ssh client's global ``cert_file``) must be passed through. The default
config built by ``_get_host_config`` when no per-host config is given must
carry the global settings too.
"""

import unittest
from unittest import mock

from pssh.config import HostConfig
import pssh.clients.native.parallel as native_parallel
import pssh.clients.ssh.parallel as ssh_parallel


class TestNativeHostConfigForwarding(unittest.TestCase):
    def test_explicit_false_and_zero_win_over_globals(self):
        cfg = HostConfig(
            user='user', password='password', allow_agent=False,
            identity_auth=False, ipv6_only=False, num_retries=0,
            retry_delay=0, keepalive_seconds=0, timeout=0,
        )
        client = native_parallel.ParallelSSHClient(
            ['host'], user='global', password='global', allow_agent=True,
            identity_auth=True, ipv6_only=True, num_retries=3, retry_delay=5,
            keepalive_seconds=30, timeout=120, host_config=[cfg],
            keyboard_interactive=True,
        )
        with mock.patch.object(native_parallel, 'SSHClient') as ssh_client:
            client._make_ssh_client('host', cfg, None)
        kwargs = ssh_client.call_args.kwargs
        self.assertIs(kwargs['allow_agent'], False)
        self.assertIs(kwargs['identity_auth'], False)
        self.assertIs(kwargs['ipv6_only'], False)
        self.assertEqual(kwargs['num_retries'], 0)
        self.assertEqual(kwargs['retry_delay'], 0)
        self.assertEqual(kwargs['keepalive_seconds'], 0)
        self.assertEqual(kwargs['timeout'], 0)
        self.assertIs(kwargs['keyboard_interactive'], True)

    def test_unset_host_config_falls_back_to_globals(self):
        cfg = HostConfig()
        client = native_parallel.ParallelSSHClient(
            ['host'], user='global', allow_agent=False, num_retries=7,
            host_config=[cfg],
        )
        with mock.patch.object(native_parallel, 'SSHClient') as ssh_client:
            client._make_ssh_client('host', cfg, None)
        kwargs = ssh_client.call_args.kwargs
        self.assertEqual(kwargs['user'], 'global')
        self.assertIs(kwargs['allow_agent'], False)
        self.assertEqual(kwargs['num_retries'], 7)
        self.assertIs(kwargs['keyboard_interactive'], False)

    def test_per_host_keyboard_interactive_is_forwarded(self):
        cfg = HostConfig(user='user', password='secret',
                         keyboard_interactive=True)
        client = native_parallel.ParallelSSHClient(
            ['host'], user='global', host_config=[cfg],
            keyboard_interactive=False,
        )
        with mock.patch.object(native_parallel, 'SSHClient') as ssh_client:
            client._make_ssh_client('host', cfg, None)
        self.assertIs(ssh_client.call_args.kwargs['keyboard_interactive'], True)

    def test_get_host_config_without_host_config_carries_globals(self):
        client = native_parallel.ParallelSSHClient(
            ['host'], user='global', password='secret', compress=True,
            keyboard_interactive=True,
        )
        # Distinctive value: HostConfig defaults auth_thread_pool to True,
        # so False here proves _get_host_config copied the global setting.
        client._auth_thread_pool = False
        cfg = client._get_host_config(0)
        self.assertIs(cfg.keyboard_interactive, True)
        self.assertIs(cfg.compress, True)
        self.assertIs(cfg.auth_thread_pool, False)
        with mock.patch.object(native_parallel, 'SSHClient') as ssh_client:
            client._make_ssh_client('host', cfg, None)
        kwargs = ssh_client.call_args.kwargs
        self.assertIs(kwargs['keyboard_interactive'], True)
        self.assertIs(kwargs['compress'], True)
        self.assertIs(kwargs['_auth_thread_pool'], False)

    def test_get_host_config_returns_per_host_config(self):
        cfg = HostConfig(user='user')
        client = native_parallel.ParallelSSHClient(
            ['host'], host_config=[cfg],
        )
        self.assertIs(client._get_host_config(0), cfg)


class TestSshHostConfigForwarding(unittest.TestCase):
    def test_per_host_gssapi_and_explicit_false_win_over_globals(self):
        cfg = HostConfig(
            user='user', allow_agent=False, num_retries=0,
            gssapi_auth=True, gssapi_server_identity='host-service',
            gssapi_client_identity='host-client',
            gssapi_delegate_credentials=True,
        )
        client = ssh_parallel.ParallelSSHClient(
            ['host'], user='global', host_config=[cfg],
            gssapi_server_identity='global-service',
            gssapi_client_identity='global-client',
        )
        with mock.patch.object(ssh_parallel, 'SSHClient') as ssh_client:
            client._make_ssh_client('host', cfg, None)
        kwargs = ssh_client.call_args.kwargs
        self.assertIs(kwargs['allow_agent'], False)
        self.assertEqual(kwargs['num_retries'], 0)
        self.assertIs(kwargs['gssapi_auth'], True)
        self.assertEqual(kwargs['gssapi_server_identity'], 'host-service')
        self.assertEqual(kwargs['gssapi_client_identity'], 'host-client')
        self.assertIs(kwargs['gssapi_delegate_credentials'], True)

    def test_global_gssapi_settings_fall_back_when_unset_per_host(self):
        cfg = HostConfig(user='user')
        client = ssh_parallel.ParallelSSHClient(
            ['host'], user='global', host_config=[cfg],
            gssapi_auth=True, gssapi_server_identity='global-service',
            gssapi_client_identity='global-client',
            gssapi_delegate_credentials=True,
        )
        with mock.patch.object(ssh_parallel, 'SSHClient') as ssh_client:
            client._make_ssh_client('host', cfg, None)
        kwargs = ssh_client.call_args.kwargs
        self.assertIs(kwargs['gssapi_auth'], True)
        self.assertEqual(kwargs['gssapi_server_identity'], 'global-service')
        self.assertEqual(kwargs['gssapi_client_identity'], 'global-client')
        self.assertIs(kwargs['gssapi_delegate_credentials'], True)

    def test_get_host_config_without_host_config_carries_globals(self):
        client = ssh_parallel.ParallelSSHClient(
            ['host'], user='global', compress=True,
            gssapi_auth=True, gssapi_server_identity='global-service',
            gssapi_client_identity='global-client',
            gssapi_delegate_credentials=True,
        )
        client._auth_thread_pool = False
        client.cert_file = 'id_rsa-cert.pub'
        cfg = client._get_host_config(0)
        self.assertIs(cfg.gssapi_auth, True)
        self.assertEqual(cfg.gssapi_server_identity, 'global-service')
        self.assertEqual(cfg.gssapi_client_identity, 'global-client')
        self.assertIs(cfg.gssapi_delegate_credentials, True)
        self.assertIs(cfg.compress, True)
        self.assertIs(cfg.auth_thread_pool, False)
        self.assertEqual(cfg.cert_file, 'id_rsa-cert.pub')
        with mock.patch.object(ssh_parallel, 'SSHClient') as ssh_client:
            client._make_ssh_client('host', cfg, None)
        kwargs = ssh_client.call_args.kwargs
        self.assertIs(kwargs['gssapi_auth'], True)
        self.assertEqual(kwargs['gssapi_server_identity'], 'global-service')
        self.assertEqual(kwargs['gssapi_client_identity'], 'global-client')
        self.assertIs(kwargs['gssapi_delegate_credentials'], True)
        self.assertIs(kwargs['compress'], True)
        self.assertIs(kwargs['_auth_thread_pool'], False)
        self.assertEqual(kwargs['cert_file'], 'id_rsa-cert.pub')

    def test_global_cert_file_is_forwarded(self):
        cfg = HostConfig(user='user')
        client = ssh_parallel.ParallelSSHClient(['host'], host_config=[cfg])
        client.cert_file = 'id_rsa-cert.pub'
        with mock.patch.object(ssh_parallel, 'SSHClient') as ssh_client:
            client._make_ssh_client('host', cfg, None)
        self.assertEqual(ssh_client.call_args.kwargs['cert_file'], 'id_rsa-cert.pub')


if __name__ == '__main__':
    unittest.main()
