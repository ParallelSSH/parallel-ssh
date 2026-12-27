#  This file is part of parallel-ssh.
#  Copyright (C) 2014-2025 Panos Kittenis.
#  Copyright (C) 2014-2025 parallel-ssh Contributors.
#
#  This library is free software; you can redistribute it and/or
#  modify it under the terms of the GNU Lesser General Public
#  License as published by the Free Software Foundation, version 2.1.


"""Regression tests for the native/libssh2 single-client lifecycle."""


import gc
import os
import tempfile
import unittest

from gevent import socket
from ssh2.error_codes import LIBSSH2_ERROR_EAGAIN

from pssh.clients.native.single import SSHClient
from pssh.exceptions import SFTPIOError, SSHError
from pssh.output import HostOutput


class Channel:

    def __init__(self):
        self.calls = []
        self.closed = False

    def wait_eof(self):
        self.calls.append('wait_eof')

    def close(self):
        self.calls.append('close')

    def wait_closed(self):
        self.calls.append('wait_closed')
        self.closed = True

    def eof(self):
        return self.closed

    def get_exit_status(self):
        return 0


class NativeSingleClientTest(unittest.TestCase):

    def assert_disconnect_closes_descriptor(self, sock):
        client = object.__new__(SSHClient)
        client.sock = sock
        client.session = None
        client._proxy_client = None
        descriptor = sock.fileno()
        try:
            client._disconnect()
            self.assertIsNone(client.sock)
            self.assertTrue(sock.closed)
            self.assertRaises(OSError, os.fstat, descriptor)
            client._disconnect()
        finally:
            client.sock = None
            if not sock.closed:
                sock.close()
            else:
                # Reclaim an fd detached by a failing implementation.
                try:
                    os.fstat(descriptor)
                except OSError:
                    pass
                else:
                    os.close(descriptor)

    def test_disconnect_closes_socket_descriptor(self):
        sock, peer = socket.socketpair()
        try:
            self.assert_disconnect_closes_descriptor(sock)
        finally:
            peer.close()

    def test_disconnect_closes_socket_when_shutdown_fails(self):
        self.assert_disconnect_closes_descriptor(socket.socket())

    def test_disconnect_completes_cleanup_when_close_reports_an_error(self):
        class SocketWithCloseError(socket.socket):
            def close(self):
                super().close()
                raise OSError('close reported an error after releasing the descriptor')

        self.assert_disconnect_closes_descriptor(SocketWithCloseError())

    def test_disconnect_preserves_session_socket_until_session_is_released(self):
        class Session:
            def __init__(self, sock):
                self.sock = sock

            def disconnect(self):
                pass

        sock, peer = socket.socketpair()
        session = Session(sock)
        client = object.__new__(SSHClient)
        client.sock = sock
        client.session = session
        client._proxy_client = None
        client.eagain = lambda func: func()
        descriptor = sock.fileno()
        try:
            client._disconnect()
            self.assertIsNone(client.sock)
            self.assertIsNone(client.session)
            self.assertFalse(sock.closed)
            self.assertEqual(peer.recv(1), b'')
            del sock
            gc.collect()
            os.fstat(descriptor)
            del session
            gc.collect()
            self.assertRaises(OSError, os.fstat, descriptor)
        finally:
            peer.close()

    def test_wait_finished_waits_for_close_before_exit_status(self):
        client = object.__new__(SSHClient)
        client.eagain = lambda func: func()
        client.close_channel = lambda channel: client.eagain(channel.close)
        channel = Channel()
        output = HostOutput('host', channel, None, client=client)

        client.wait_finished(output)

        self.assertEqual(channel.calls, ['wait_eof', 'close', 'wait_closed'])
        self.assertEqual(output.exit_code, 0)

    def test_eagain_write_forwards_default_error(self):
        client = object.__new__(SSHClient)
        forwarded = []
        client._eagain_write_errcode = (
            lambda write_func, data, eagain, error=None:
            forwarded.append((write_func, data, eagain, error)))

        def write(data):
            return len(data), len(data)

        client.eagain_write(write, b'hello')

        self.assertEqual(
            forwarded, [(write, b'hello', LIBSSH2_ERROR_EAGAIN, SSHError)])

    def test_eagain_write_forwards_custom_error(self):
        client = object.__new__(SSHClient)
        forwarded = []
        client._eagain_write_errcode = (
            lambda write_func, data, eagain, error=None:
            forwarded.append((write_func, data, eagain, error)))

        def write(data):
            return len(data), len(data)

        client.eagain_write(write, b'hello', error=SFTPIOError)

        self.assertEqual(
            forwarded,
            [(write, b'hello', LIBSSH2_ERROR_EAGAIN, SFTPIOError)])

    def test_sftp_put_helper_passes_sftp_io_error(self):
        client = object.__new__(SSHClient)
        forwarded = []
        client.eagain_write = (
            lambda write_func, data, error=None:
            forwarded.append((write_func, data, error)))

        class RemoteFile:
            def write(self, data):
                return len(data), len(data)

        remote_fh = RemoteFile()
        with tempfile.NamedTemporaryFile(delete=False) as local_fh:
            local_fh.write(b'hello')
            local_file = local_fh.name
        try:
            client._sftp_put(remote_fh, local_file)
        finally:
            os.unlink(local_file)

        self.assertEqual(
            forwarded, [(remote_fh.write, b'hello', SFTPIOError)])
