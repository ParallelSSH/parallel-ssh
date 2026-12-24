#  This file is part of parallel-ssh.
#  Copyright (C) 2014-2025 Panos Kittenis.
#  Copyright (C) 2014-2025 parallel-ssh Contributors.
#
#  This library is free software; you can redistribute it and/or
#  modify it under the terms of the GNU Lesser General Public
#  License as published by the Free Software Foundation, version 2.1.


"""Tunnel forwarding loops must end when either side reaches EOF.

A local client that disconnects makes ``recv`` return ``b''``; a remote
channel at EOF (or in error) makes ``channel.read`` return a size of
zero or less. Neither loop may spin on those values: the handler joins
both forwarding greenlets before closing the channel, so a loop that
never returns leaks the channel and the handler for every disconnect.
"""

import unittest

from pssh.clients.native.tunnel import TunnelServer
from ssh2.error_codes import LIBSSH2_ERROR_EAGAIN


class FakeSocket:
    closed = False

    def __init__(self, chunks):
        self._chunks = list(chunks)
        self.sent = []

    def recv(self, size):
        if not self._chunks:
            raise AssertionError('recv called again after EOF')
        return self._chunks.pop(0)

    def sendall(self, data):
        self.sent.append(data)


class FakeChannel:
    def __init__(self, reads):
        self._reads = list(reads)

    def eof(self):
        return False

    def write(self, data):
        return 0, len(data)

    def read(self):
        if not self._reads:
            raise AssertionError('read called again after EOF')
        return self._reads.pop(0)


class FakeClient:
    def __init__(self):
        self.written = []
        self.polls = 0

    def eagain_write(self, write_func, data):
        self.written.append(data)

    def poll(self):
        self.polls += 1


class TunnelEofTest(unittest.TestCase):

    def make_server(self):
        server = object.__new__(TunnelServer)
        server.client = FakeClient()
        server.host = 'example.com'
        server.port = 80
        return server

    def test_forward_sock_eof_ends_loop(self):
        server = self.make_server()
        sock = FakeSocket([b'hello', b''])
        server._read_forward_sock(sock, FakeChannel([]))
        self.assertEqual(server.client.written, [b'hello'])

    def test_channel_eof_ends_loop(self):
        server = self.make_server()
        sock = FakeSocket([])
        channel = FakeChannel([(5, b'hello'), (0, b'')])
        server._read_channel(sock, channel)
        self.assertEqual(sock.sent, [b'hello'])

    def test_channel_error_ends_loop(self):
        server = self.make_server()
        sock = FakeSocket([])
        channel = FakeChannel([(LIBSSH2_ERROR_EAGAIN - 1, b'')])
        server._read_channel(sock, channel)
        self.assertEqual(sock.sent, [])

    def test_channel_eagain_still_retries(self):
        server = self.make_server()
        sock = FakeSocket([])
        channel = FakeChannel([(LIBSSH2_ERROR_EAGAIN, b''),
                               (2, b'hi'), (0, b'')])
        server._read_channel(sock, channel)
        self.assertEqual(sock.sent, [b'hi'])
        self.assertEqual(server.client.polls, 1)
