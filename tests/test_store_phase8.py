"""Persistence isolation and executable, offline notebook regression coverage."""
import builtins
from concurrent.futures import ThreadPoolExecutor
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import algorithms
import sim
import store


class StorePhase8(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        for name, value in [('ROOT', self.directory.name),
                            ('SHARES', os.path.join(self.directory.name, 'shares.json'))]:
            p = patch.object(store, name, value)
            p.start()
            self.addCleanup(p.stop)

    def save(self, payload=None, kind='circuit'):
        return store.save(kind, 'Phase 8', payload or {})

    def execute(self, payload, kind='circuit'):
        nb = store.notebook(self.save(payload, kind))
        namespace = {}
        with contextlib.redirect_stdout(io.StringIO()):
            for cell in nb['cells']:
                if cell['cell_type'] == 'code':
                    exec(compile(''.join(cell['source']), '<exported notebook>', 'exec'), namespace)
        return nb, namespace

    def test_concurrent_saves_at_identical_timestamp(self):
        with patch.object(store.time, 'time', return_value=1234567890), ThreadPoolExecutor(16) as pool:
            ids = list(pool.map(lambda i: self.save({'index': i}), range(100)))
        self.assertEqual(len(set(ids)), 100)
        self.assertEqual({store.get(r)['payload']['index'] for r in ids}, set(range(100)))
        self.assertEqual(len(store.listing(200)), 100)
        self.assertEqual(len(list(Path(store.ROOT).iterdir())), 100)

    def test_failed_serialization_and_replace_preserve_destination(self):
        path = os.path.join(store.ROOT, 'atomic.json')
        store._atomic_json(path, {'old': True})
        with self.assertRaises(TypeError):
            store._atomic_json(path, {'bad': object()})
        with patch.object(store.os, 'replace', side_effect=OSError('replace failed')):
            with self.assertRaises(OSError):
                store._atomic_json(path, {'new': True})
        self.assertEqual(store._read_json(path), {'old': True})
        self.assertEqual([p.name for p in Path(store.ROOT).iterdir()], ['atomic.json'])

    def test_readers_see_old_complete_json_until_publish(self):
        path = os.path.join(store.ROOT, 'atomic.json')
        store._atomic_json(path, {'old': True})
        ready, release = threading.Event(), threading.Event()
        replace = os.replace
        def held_replace(src, dst):
            ready.set()
            if not release.wait(5): raise TimeoutError('reader did not release writer')
            replace(src, dst)
        with patch.object(store.os, 'replace', side_effect=held_replace), ThreadPoolExecutor(1) as pool:
            future = pool.submit(store._atomic_json, path, {'new': list(range(1000))})
            try:
                self.assertTrue(ready.wait(5))
                self.assertEqual(store._read_json(path), {'old': True})
            finally:
                release.set()
            future.result()
        self.assertEqual(store._read_json(path), {'new': list(range(1000))})

    def test_json_read_handles_are_closed(self):
        rid = self.save()
        handles, real_open = [], builtins.open
        def tracked(*args, **kwargs):
            f = real_open(*args, **kwargs)
            handles.append(f)
            return f
        with patch('builtins.open', side_effect=tracked):
            store.get(rid)
            store.listing()
            token = store.share(rid)
            store.shared(token)
            store.unshare(rid)
        self.assertTrue(handles)
        self.assertTrue(all(f.closed for f in handles))

    def test_share_concurrency_reuse_removal_and_token_collision(self):
        ids = [self.save({'i': i}) for i in range(40)]
        with ThreadPoolExecutor(16) as pool:
            tokens = list(pool.map(store.share, ids))
            same = list(pool.map(store.share, [ids[0]] * 40))
            list(pool.map(lambda i: store.unshare(ids[i]) if i % 2 else store.share(ids[i]), range(40)))
        self.assertEqual(len(set(same)), 1)
        for i, token in enumerate(tokens):
            self.assertEqual(store.shared(token) is None, bool(i % 2))
        new = self.save()
        with patch('secrets.token_urlsafe', side_effect=[tokens[0], 'fresh-token']):
            self.assertEqual(store.share(new), 'fresh-token')
        self.assertEqual(store.shared(tokens[0])['id'], ids[0])

    def test_listing_ignores_shares_before_applying_limit(self):
        with patch.object(store.time, 'time', return_value=1): old = self.save()
        with patch.object(store.time, 'time', return_value=2): new = self.save()
        store.share(old)
        self.assertEqual([r['id'] for r in store.listing(1)], [new])

    def test_every_supported_gate_executes_with_matching_statevector(self):
        for name in sorted(sim.ONE | sim.TWO | sim.THREE | sim.MULTI):
            with self.subTest(gate=name):
                qs = [2] if name in sim.ONE else [3, 1] if name in sim.TWO else [2, 0, 3] if name in sim.THREE else [3, 1, 0, 2]
                gates = [{'g': 'ry', 'q': [q], 'theta': .31 + q * .4} for q in range(4)]
                gates += [{'g': 'rz', 'q': [q], 'theta': -.7 + q * .2} for q in range(4)]
                gates += [{'g': name.upper(), 'q': qs, 'theta': .713, 'routing': True}]
                gates += [{'g': 'h', 'q': [q]} for q in range(4)]
                circuit = {'n': 4, 'gates': gates, 'metadata': None}
                _, ns = self.execute({'circuit': circuit})
                expected = sim.statevector(circuit)
                np.testing.assert_allclose(ns['psi'], expected, atol=1e-14)
                np.testing.assert_allclose(ns['probabilities'], abs(expected)**2, atol=1e-14)

    def test_rotation_probabilities_and_grover(self):
        _, ns = self.execute({'circuit': {'n': 1, 'gates': [{'g': 'ry', 'q': [0], 'theta': np.pi/3}]}})
        np.testing.assert_allclose(ns['probabilities'], [.75, .25], atol=1e-14)
        for n in (2, 3, 4, 5):
            angle = np.arcsin(1 / np.sqrt(2**n))
            iterations = round(np.pi / (4 * angle) - .5)
            circuit = algorithms.grover(n, '1' * n, iterations)
            _, ns = self.execute({'circuit': circuit})
            np.testing.assert_allclose(ns['probabilities'], abs(sim.statevector(circuit))**2, atol=1e-14)
            self.assertGreater(ns['probabilities'][-1], .9)
            self.assertAlmostEqual(ns['probabilities'][-1], np.sin((2 * iterations + 1) * angle)**2)

    def test_unknown_gate_fails_loudly(self):
        with self.assertRaisesRegex(ValueError, 'Unsupported gate'):
            self.execute({'circuit': {'n': 1, 'gates': [{'g': 'unknown', 'q': [0]}]}})

    def test_seed_and_provenance_are_honest(self):
        for payload, seed, source in [({}, None, None), ({'seed': 0}, 0, 'payload.seed'),
                                      ({'params': {'seed': 9}}, 9, 'payload.params.seed'),
                                      ({'seed': None, 'params': {'seed': 9}}, None, 'payload.seed')]:
            nb, ns = self.execute(payload)
            self.assertEqual(ns['SEED'], seed)
            self.assertEqual(nb['metadata']['qra']['seed_source'], source)
        rid = self.save()
        persisted = store.get(rid)['provenance']
        with patch.object(store, '_environment', return_value={'python': 'future', 'numpy': 'future'}):
            env = store.notebook(rid)['metadata']['qra']
        self.assertEqual(env['saved_provenance'], persisted)
        self.assertEqual(env['numpy'], 'future')
        legacy = store.get(rid)
        del legacy['provenance']
        store._atomic_json(os.path.join(store.ROOT, rid + '.json'), legacy)
        self.assertIsNone(store.notebook(rid)['metadata']['qra']['saved_provenance'])

    def test_experiment_replays_all_saved_data_and_labels_limits(self):
        series = [{'x': [1, None], 'y': [True, .2], 'label': 'quote\"\nraise RuntimeError()'} for _ in range(6)]
        nb, ns = self.execute({'series': series, 'seed': 5}, 'experiment')
        self.assertEqual(ns['saved_series'], series)
        prose = '\n'.join(''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'markdown')
        self.assertIn('replay saved data only', prose)
        self.assertNotIn('Everything below re-runs', prose)

    def test_saved_builtin_experiment_is_recomputed_and_digest_compared(self):
        import experiments
        result = experiments.run('grover_curve', {'n': 3, 'marked': '101'})
        rid = self.save(result, 'experiment')
        replay = store.replay_experiment(rid)
        self.assertTrue(replay['exact_match'])
        self.assertEqual(replay['seed'], result['seed'])
        self.assertEqual(replay['replayed_result'], result)
        self.assertEqual(len(replay['saved_result_sha256']), 64)
        self.assertEqual(replay['environment_changes'], {})
        self.assertIn('not hardware execution', replay['scope'])

    def test_replay_rejects_other_users_and_non_experiment_runs(self):
        rid = store.save('experiment', 'owned', {'kind': 'grover_curve', 'params': {'n': 3, 'marked': '101'}}, owner='alice')
        self.assertIsNone(store.replay_experiment(rid, 'bob'))
        circuit = self.save({'circuit': {'n': 1, 'gates': []}}, 'circuit')
        self.assertIsNone(store.replay_experiment(circuit))


if __name__ == '__main__':
    unittest.main()
