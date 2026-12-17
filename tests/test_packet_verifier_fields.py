"""Field-level rejection labels for verify_packet.

Each case starts from a packet the app just issued, changes exactly one field,
and checks that verify_packet rejects it with the label for that field. A
regression that drops one consistency check, or reports the wrong reason,
fails the matching case.
"""
import copy
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from repair_proof import packet_verifier
from repair_proof.app import app
from repair_proof.packet_verifier import PacketVerificationError, verify_packet
from repair_proof.recorded import RecordedError


class VerifyPacketFieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {'RP_ENABLE_SANDBOX': '0'}, clear=False):
            client = TestClient(app)
            cls.packets = {}
            for mode in ('replay', 'recorded'):
                response = client.post(
                    '/api/preview',
                    json={'fixture_id': 'inclusive-total', 'mode': mode},
                )
                assert response.status_code == 200, response.text
                cls.packets[mode] = response.json()

    def packet(self, mode):
        return copy.deepcopy(self.packets[mode])

    def assertRejected(self, packet, label):
        with self.assertRaises(PacketVerificationError) as caught:
            verify_packet(packet)
        self.assertEqual(str(caught.exception), label)

    def test_issued_packets_verify(self):
        for mode in ('replay', 'recorded'):
            with self.subTest(mode=mode):
                verify_packet(self.packet(mode))

    def test_non_object_packet(self):
        self.assertRejected([], 'Packet must be a JSON object')

    def test_extra_or_missing_fields(self):
        extra = self.packet('replay')
        extra['note'] = 'x'
        self.assertRejected(extra, 'Packet fields are invalid')
        # recorded_proof is only allowed on recorded packets.
        replay_with_proof = self.packet('replay')
        replay_with_proof['recorded_proof'] = self.packets['recorded']['recorded_proof']
        self.assertRejected(replay_with_proof, 'Packet fields are invalid')
        missing = self.packet('recorded')
        del missing['recorded_proof']
        self.assertRejected(missing, 'Packet fields are invalid')

    def test_packet_id_must_be_32_lowercase_hex(self):
        good = self.packets['replay']['id']
        for bad in (good.upper(), '0x' + good[2:], good[:-1], good + '0', ' ' + good[1:], 7):
            with self.subTest(id=bad):
                packet = self.packet('replay')
                packet['id'] = bad
                self.assertRejected(packet, 'Packet ID is invalid')

    def test_fixture_block(self):
        packet = self.packet('replay')
        packet['fixture'] = 'inclusive-total'
        self.assertRejected(packet, 'Packet fixture is invalid')
        packet = self.packet('replay')
        packet['fixture']['id'] = 3
        self.assertRejected(packet, 'Packet fixture is not registered')
        packet = self.packet('replay')
        packet['fixture']['holdout'] = not packet['fixture']['holdout']
        self.assertRejected(packet, 'Packet fixture metadata is invalid')

    def test_evidence_must_match_the_fixture_log(self):
        packet = self.packet('replay')
        packet['evidence'] = packet['evidence'][:-1]
        self.assertRejected(packet, 'Packet evidence is invalid')

    def test_proposal_shape(self):
        packet = self.packet('replay')
        packet['proposal'] = {'diagnosis': 'x'}
        self.assertRejected(packet, 'Packet proposal is invalid')

    def test_integrity_hashes(self):
        packet = self.packet('replay')
        packet['integrity']['test_sha256'] = '0' * 64
        self.assertRejected(packet, 'Packet integrity hashes are invalid')

    def test_verification_must_stay_not_run(self):
        packet = self.packet('replay')
        packet['verification'] = {'status': 'passed', 'reason': 'trust me'}
        self.assertRejected(packet, 'Current verification is invalid')

    def test_metrics_shape(self):
        for metrics in (None, [], {'latency_ms': 1}):
            with self.subTest(metrics=metrics):
                packet = self.packet('replay')
                packet['metrics'] = metrics
                self.assertRejected(packet, 'Packet metrics are invalid')

    def test_replay_latency_bounds(self):
        for latency in (True, -1, 60001, 1.5, '10', None):
            with self.subTest(latency=latency):
                packet = self.packet('replay')
                packet['metrics']['latency_ms'] = latency
                self.assertRejected(packet, 'Replay latency is invalid')
        for latency in (0, 60000):
            with self.subTest(latency=latency):
                packet = self.packet('replay')
                packet['metrics']['latency_ms'] = latency
                verify_packet(packet)

    def test_replay_must_not_claim_token_usage(self):
        packet = self.packet('replay')
        packet['metrics']['cost_usd'] = 0.01
        self.assertRejected(packet, 'Replay packet metrics are invalid')

    def test_recorded_metrics_are_all_null(self):
        packet = self.packet('recorded')
        packet['metrics']['latency_ms'] = 5
        self.assertRejected(packet, 'Recorded packet metrics are invalid')

    def test_provenance_cannot_be_swapped_between_modes(self):
        replay = self.packet('replay')
        replay['provenance'] = packet_verifier.RECORDED_PROVENANCE
        self.assertRejected(replay, 'Replay provenance is invalid')
        recorded = self.packet('recorded')
        recorded['provenance'] = packet_verifier.REPLAY_PROVENANCE
        self.assertRejected(recorded, 'Recorded provenance is invalid')

    def test_recorded_proof_must_match_the_pinned_record(self):
        packet = self.packet('recorded')
        packet['recorded_proof'] = {}
        self.assertRejected(packet, 'Recorded proof is invalid')

    def test_unreadable_pinned_records_fail_closed(self):
        with patch.object(packet_verifier, 'load_records', side_effect=RecordedError('gone')):
            self.assertRejected(self.packet('recorded'), 'Pinned recorded proof is unavailable')

    def test_fixture_without_a_recording_is_rejected(self):
        with patch.object(packet_verifier, 'load_records', return_value={}):
            self.assertRejected(
                self.packet('recorded'),
                'Recorded proof is unavailable for this fixture',
            )


if __name__ == '__main__':
    unittest.main()
