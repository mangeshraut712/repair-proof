import unittest

from fastapi.testclient import TestClient

from repair_proof.app import app
from repair_proof.packet_verifier import PacketVerificationError, verify_packet
from repair_proof.sanitize import evidence


class RegressionTests(unittest.TestCase):
    def test_authorization_token_scheme_value_is_redacted(self):
        text = ' '.join(line['text'] for line in evidence('Authorization: Token abc123def456\n'))
        self.assertNotIn('abc123def456', text)

    def test_url_credentials_redacted_for_any_scheme_and_case(self):
        for url in ('postgres://user:hunter2@db/app', 'HTTPS://user:hunter2@host/x'):
            with self.subTest(url=url):
                text = ' '.join(line['text'] for line in evidence('connect ' + url + '\n'))
                self.assertNotIn('hunter2', text)
                self.assertIn('[REDACTED]@', text)

    def test_empty_username_url_credentials_are_redacted(self):
        cases = (
            ('redis://:secretpw@cache:6379', 'secretpw', 'redis://[REDACTED]@cache:6379'),
            ('REDIS://:secretpw@cache:6379', 'secretpw', 'REDIS://[REDACTED]@cache:6379'),
            ('rediss://:otherpw@host/0', 'otherpw', 'rediss://[REDACTED]@host/0'),
        )
        for url, secret, redacted in cases:
            with self.subTest(url=url):
                text = ' '.join(line['text'] for line in evidence('connect ' + url + '\n'))
                self.assertNotIn(secret, text)
                self.assertIn(redacted, text)

    def test_non_credential_urls_are_left_unchanged(self):
        for url in (
            'https://example.com:8080/path',
            'mailto:user@example.com',
            'https://example.com/a:b@c',
        ):
            with self.subTest(url=url):
                self.assertEqual(evidence('connect ' + url + '\n')[0]['text'], 'connect ' + url)

    def test_redaction_preserves_adjacent_prefixes(self):
        for prefix in ('source_', '2', 'node:'):
            raw = prefix + 'https://sample:placeholder@example.test/path'
            self.assertEqual(evidence(raw)[0]['text'], prefix + 'https://[REDACTED]@example.test/path')

    def test_packet_id_must_be_lowercase_hex(self):
        packet = TestClient(app).post(
            '/api/preview', json={'fixture_id': 'inclusive-total', 'mode': 'replay'}).json()
        verify_packet(packet)
        for bad in ('0x' + 'a' * 30, '+' + 'a' * 31, 'A' * 32, ' ' + 'a' * 31, '1_' + 'a' * 30):
            with self.subTest(bad=bad):
                with self.assertRaises(PacketVerificationError):
                    verify_packet({**packet, 'id': bad})


if __name__ == '__main__':
    unittest.main()
