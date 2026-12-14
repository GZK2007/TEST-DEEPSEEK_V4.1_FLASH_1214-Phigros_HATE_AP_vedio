"""Temporal-aware local refinement of the fixed finger assignments.

Starts from an existing choreography JSON and minimises estimated fingertip
travel speed between consecutive notes assigned to the same finger.  The
hand/geometry feasibility is checked afterwards by build_hand_animation.py.

Usage:
  python tools/refine_assignments.py --choreo analysis/choreography_v8.json \
      --out analysis/choreography_v11.json --iters 600000 --seed 1
"""
import argparse, bisect, json, math, random, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from hand_model import FINGER_SPECS, game_to_final

TARGETS = json.load(open(ROOT / 'analysis/note_targets.json', encoding='utf-8'))
NOTES = {n['id']: n for n in TARGETS}
LEFT = [0, 1, 2, 3, 4]
RIGHT = [5, 6, 7, 8, 9]
OVERRIDES = json.load(open(ROOT / 'analysis/choreo_overrides.json', encoding='utf-8-sig')) \
    if (ROOT / 'analysis/choreo_overrides.json').exists() else {}

# per-note geometry in final pixels
GEO = {}
for n in TARGETS:
    p = [[int(f), float(x), float(y)] for f, x, y in n['path']]
    # same target-override semantics as build_hand_animation.py
    if str(n['id']) in OVERRIDES:
        px, py = [float(v) for v in OVERRIDES[str(n['id'])]]
        if n['type'] == 3:
            p = [[f, px, py] for f, _, _ in p]
        else:
            base = next(q for q in p if q[0] == int(n['frame']))
            dx, dy = px - base[1], py - base[2]
            p = [[f, x + dx, y + dy] for f, x, y in p]
    f0 = n['contactStart']
    f1 = n['contactEnd']
    hit = next(q for q in p if q[0] == n['frame'])
    GEO[n['id']] = dict(
        start=game_to_final([p[0][1], p[0][2]]),
        end=game_to_final([p[-1][1], p[-1][2]]),
        hit=game_to_final([hit[1], hit[2]]),
        cs=f0, ce=f1, cf=n['frame'], typ=n['type'], x=hit[1], y=hit[2],
        fx={f: x for f, x, y in p},
    )


def edge_cost(fid, a, b):
    """Cost of going from note a to note b on the same finger."""
    A = GEO[a]
    B = GEO[b]
    gap = B['cs'] - A['ce']
    if gap < 1:
        return float('inf')
    d = math.dist(A['end'], B['start'])
    if gap <= 12:
        # The animator uses smoothstep; its peak speed is 1.5*d/gap.
        peak = 1.5 * d / gap
        c = 0.004 * max(0.0, peak - 50.0) ** 2
        c += 0.00005 * d
    else:
        # longer gaps release to rest and approach over at most nine frames
        c = 0.00002 * d + 0.000001 * (d / gap) ** 2
    # discourage a finger from being handed targets far across the centre
    # (the planner's palm solver still has the final say).
    ax = GEO[a]['hit'][0]
    bx = GEO[b]['hit'][0]
    side = 0 if fid in LEFT else 1
    for x in (ax, bx):
        over = (x - 800.0) if side == 0 else (620.0 - x)
        if over > 0:
            c += 0.00002 * over * over
    return c


def unary_cost(nid, fid):
    """Keep left-hand fingers on left-half notes and right on right-half."""
    x = GEO[nid]['x']  # game pixel x (0..1440)
    if fid in LEFT:
        over = max(0.0, x - 770.0)
    else:
        over = max(0.0, 670.0 - x)
    return 0.10 * over * over


def frame_span_cost(xs):
    if len(xs) <= 1:
        return 0.0
    span = max(xs) - min(xs)
    return 0.02 * max(0.0, span - 480.0) ** 2 + 0.5 * max(0.0, span - 650.0) ** 2


def total_for_finger(fid, ids, order):
    c = 0.0
    for k in range(len(order) - 1):
        c += edge_cost(fid, order[k], order[k + 1])
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--choreo', default=str(ROOT / 'analysis/choreography_v8.json'))
    ap.add_argument('--out', default=str(ROOT / 'analysis/choreography_v11.json'))
    ap.add_argument('--iters', type=int, default=600000)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--temp', type=float, default=1.0)
    ap.add_argument('--no-cross', action='store_true')
    args = ap.parse_args()
    rng = random.Random(args.seed)

    choreo = json.load(open(args.choreo, encoding='utf-8'))
    assign = {int(k): int(v) for k, v in choreo['assignments'].items()}
    if len(assign) != len(TARGETS):
        raise SystemExit(f'assignments {len(assign)} != targets {len(TARGETS)}')
    order = {fid: [] for fid in range(10)}  # sorted note ids
    for nid, fid in assign.items():
        order[fid].append(nid)
    for fid in order:
        order[fid].sort(key=lambda i: (GEO[i]['cs'], GEO[i]['ce'], i))

    def index_in(fid, nid):
        arr = order[fid]
        key = lambda i: (GEO[i]['cs'], GEO[i]['ce'], i)
        k = bisect.bisect_left([key(x) for x in arr], key(nid))
        return k

    # Build key arrays once per change to avoid O(n) key lists in the hot loop.
    keys = {fid: [(GEO[i]['cs'], GEO[i]['ce'], i) for i in arr] for fid, arr in order.items()}

    def total_cost():
        return sum(total_for_finger(f, order[f], order[f]) for f in range(10))

    def local_edges(fid, pos, arr):
        """Edge cost contribution around position pos in arr."""
        res = []
        if pos > 0:
            res.append((fid, arr[pos - 1], arr[pos]))
        if pos + 1 < len(arr):
            res.append((fid, arr[pos], arr[pos + 1]))
        return res

    def remove(fid, nid):
        arr = order[fid]
        k = bisect.bisect_left(keys[fid], (GEO[nid]['cs'], GEO[nid]['ce'], nid))
        if arr[k] != nid:
            raise RuntimeError(f'{nid} not at expected pos on finger {fid}')
        # old edges and new bridge
        old = []
        if k > 0:
            old.append((arr[k - 1], arr[k]))
        if k + 1 < len(arr):
            old.append((arr[k], arr[k + 1]))
        bridge = None
        if 0 < k < len(arr) - 1:
            bridge = (arr[k - 1], arr[k + 1])
        arr.pop(k)
        keys[fid].pop(k)
        return old, bridge

    def insert(fid, nid):
        arr = order[fid]
        key = (GEO[nid]['cs'], GEO[nid]['ce'], nid)
        k = bisect.bisect_left(keys[fid], key)
        # check overlap with neighbours (contact intervals cannot overlap)
        if k > 0 and GEO[arr[k - 1]]['ce'] >= GEO[nid]['cs']:
            return None, None
        if k < len(arr) and GEO[nid]['ce'] >= GEO[arr[k]]['cs']:
            return None, None
        old = []
        if k > 0:
            old.append((arr[k - 1], arr[k]))
        if k < len(arr):
            old.append((arr[k], arr[k + 1]))
        new = []
        if k > 0:
            new.append((arr[k - 1], nid))
        new.append((nid, arr[k])) if k < len(arr) else None
        if k < len(arr) - 1:
            new.append((arr[k], arr[k + 1])) if False else None
        # new edges: prev->nid, nid->next, with next->? none; old bridge is removed
        arr.insert(k, nid)
        keys[fid].insert(k, key)
        return old, new

    # Use a simpler stateful delta: each proposal removes a note and reinserts
    # it, computing the exact change in total transition cost from local edges.
    def note_key(nid):
        return (GEO[nid]['cs'], GEO[nid]['ce'], nid)

    def trans_cost(fid, a, b):
        return edge_cost(fid, a, b)

    def sequence_cost_for(fid, arr):
        return sum(trans_cost(fid, arr[i], arr[i + 1]) for i in range(len(arr) - 1))

    # x of every active target per hand and frame, used for hand-span penalties
    frame_xs = [{}, {}]
    for nid, fid in assign.items():
        s = 0 if fid in LEFT else 1
        for f, x in GEO[nid]['fx'].items():
            if not (GEO[nid]['cs'] <= f <= GEO[nid]['ce']):
                continue
            frame_xs[s].setdefault(f, {})[nid] = x

    def total_frame_cost():
        c = 0.0
        for s in (0, 1):
            for f, d in frame_xs[s].items():
                c += frame_span_cost(list(d.values()))
        return c

    total = (total_cost() + sum(unary_cost(nid, fid) for nid, fid in assign.items())
             + total_frame_cost())
    best = total
    changes = 0
    t0 = time.time()
    for it in range(args.iters):
        nid = rng.choice(TARGETS)['id']
        oldf = assign[nid]
        newf = rng.randrange(10)
        if newf == oldf or (args.no_cross and ((oldf in LEFT) != (newf in LEFT))):
            continue
        old_arr = order[oldf]
        k = bisect.bisect_left(keys[oldf], note_key(nid))
        if old_arr[k] != nid:
            continue
        # cost removed from old finger, including bridge
        old_seq = (old_arr[k - 1:k] + old_arr[k:k + 2])
        local_old_ids = set(old_seq)
        old_before = 0.0
        if k > 0:
            old_before += trans_cost(oldf, old_arr[k - 1], nid)
        if k + 1 < len(old_arr):
            old_before += trans_cost(oldf, nid, old_arr[k + 1])
        old_bridge = 0.0
        if 0 < k < len(old_arr) - 1:
            old_bridge = trans_cost(oldf, old_arr[k - 1], old_arr[k + 1])
        old_after = old_bridge
        # trial insert into new finger
        n_arr = order[newf]
        key = note_key(nid)
        nk = bisect.bisect_left(keys[newf], key)
        if nk > 0 and GEO[n_arr[nk - 1]]['ce'] >= GEO[nid]['cs']:
            continue
        if nk < len(n_arr) and GEO[nid]['ce'] >= GEO[n_arr[nk]]['cs']:
            continue
        new_before = 0.0
        new_after = 0.0
        if nk > 0:
            new_before += trans_cost(newf, n_arr[nk - 1], n_arr[nk]) if nk < len(n_arr) else 0.0
            new_after += trans_cost(newf, n_arr[nk - 1], nid)
        else:
            new_before += trans_cost(newf, n_arr[0], n_arr[1]) if len(n_arr) >= 2 else 0.0
        if nk < len(n_arr):
            new_before += trans_cost(newf, n_arr[nk], n_arr[nk + 1]) if nk + 1 < len(n_arr) else 0.0
            new_after += trans_cost(newf, nid, n_arr[nk])
        if nk > 0 and nk < len(n_arr):
            # old adjacency n[k-1] -> n[k] replaced by two edges
            pass
        # For interior nk: before had edge prev->next and edges to/from nxt.
        # Rebuild exact before/after without cleverness:
        lo = nk - 1
        window_before = n_arr[max(0, lo):nk + 2]
        new_seq = n_arr[:nk] + [nid] + n_arr[nk:]
        window_pos = nk
        win = new_seq[max(0, window_pos - 1):window_pos + 2 + 1]
        # cost of edges that change is confined to [nk-1 .. nk+1] old and
        # [nk-1 .. nk+2] new; compute by full local sequence difference.
        def local_seq_cost(seq):
            return sum(trans_cost(newf, seq[i], seq[i + 1]) for i in range(len(seq) - 1)) if len(seq) > 1 else 0.0
        old_window = n_arr[max(0, nk - 1):nk + 2]
        # only edges whose both ends are inside a slightly larger window matter
        lo2 = max(0, nk - 1)
        old_full = n_arr[lo2:nk + 2]
        new_full = n_arr[lo2:nk] + [nid] + n_arr[nk:min(len(n_arr), nk + 2)]
        exact_before = local_seq_cost(old_full)
        exact_after = local_seq_cost(new_full)
        # cost of the frame-span penalty over this note's active frames
        old_side = 0 if oldf in LEFT else 1
        new_side = 0 if newf in LEFT else 1
        span_delta = 0.0
        if old_side != new_side:
            for f, x in GEO[nid]['fx'].items():
                if not (GEO[nid]['cs'] <= f <= GEO[nid]['ce']):
                    continue
                d_old = frame_xs[old_side].get(f, {})
                before_old = frame_span_cost(list(d_old.values()))
                after_old = frame_span_cost([v for k, v in d_old.items() if k != nid])
                d_new = frame_xs[new_side].get(f, {})
                before_new = frame_span_cost(list(d_new.values()))
                after_new = frame_span_cost(list(d_new.values()) + [x])
                span_delta += (after_old - before_old) + (after_new - before_new)
        delta = ((old_after - old_before) + (exact_after - exact_before)
                 + unary_cost(nid, newf) - unary_cost(nid, oldf) + span_delta)
        T = max(1e-6, args.temp * (1.0 - it / args.iters) ** 2)
        if delta < 0 or rng.random() < math.exp(-delta / T):
            # commit
            order[oldf].pop(k)
            keys[oldf].pop(k)
            order[newf].insert(nk, nid)
            keys[newf].insert(nk, key)
            assign[nid] = newf
            if old_side != new_side:
                for f, x in GEO[nid]['fx'].items():
                    if not (GEO[nid]['cs'] <= f <= GEO[nid]['ce']):
                        continue
                    frame_xs[old_side].get(f, {}).pop(nid, None)
                    frame_xs[new_side].setdefault(f, {})[nid] = x
            total += delta
            changes += 1
            if total < best:
                best = total
        if (it + 1) % 200000 == 0:
            print(f'iter {it + 1} cost {total:.2f} changes {changes} elapsed {time.time() - t0:.1f}s', flush=True)

    # ---- report ----
    def stat(assign_map):
        bad = 0; badspeed = 0; worst = (0, None, None, None, None)
        for fid in range(10):
            arr = sorted([nid for nid, f in assign_map.items() if f == fid], key=lambda i: note_key(i))
            for a, b in zip(arr, arr[1:]):
                gap = GEO[b]['cs'] - GEO[a]['ce']
                if gap >= 1 and gap <= 12:
                    d = math.dist(GEO[a]['end'], GEO[b]['start'])
                    peak = 1.5 * d / gap
                    if peak > 100:
                        bad += 1
                    if peak > worst[0]:
                        worst = (peak, fid, a, b, gap)
        return bad, worst

    orig = {int(k): int(v) for k, v in choreo['assignments'].items()}
    print('initial cost', round(sum(total_for_finger(f, orig, sorted([i for i, x in orig.items() if x == f], key=note_key)) for f in range(10))
                               + sum(unary_cost(nid, fid) for nid, fid in orig.items())
                               + total_frame_cost(), 2))
    print('final cost', round(total, 2), 'changes', changes)
    print('orig quick bad peaks>100:', stat(orig))
    print('new  quick bad peaks>100:', stat(assign))
    # per-finger counts
    from collections import Counter
    print('counts', dict(sorted(Counter(assign.values()).items())))
    choreo['assignments'] = {str(k): int(v) for k, v in sorted(assign.items())}
    choreo['meta'] = dict(choreo.get('meta', {}))
    choreo['meta']['refined_from'] = Path(args.choreo).name
    choreo['meta']['refine_iters'] = args.iters
    choreo['meta']['refine_seed'] = args.seed
    json.dump(choreo, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote', args.out)


if __name__ == '__main__':
    main()
