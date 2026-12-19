"""Measure local neck candidates on snapshot and exported copper at identical stations."""
from collections import defaultdict

import numpy as np
import shapely as sh


def widths(poly, cuts, centers, indices):
    pieces, parent = sh.get_parts(sh.intersection(poly, cuts[indices]), return_index=True)
    values = np.zeros(len(indices))
    keep = sh.distance(pieces, centers[indices[parent]]) < 1e-7
    np.maximum.at(values, parent[keep], sh.length(pieces[keep]))
    return values


def neck_review(segments, base, gen, drop=0.04, min_length=0.10, step=0.02):
    profiles = defaultdict(list)
    for i, seg in enumerate(segments):
        if not seg.get("centerline"):
            continue
        line = sh.LineString(seg["centerline"])
        if line.length < step:
            continue
        count = int(np.ceil(line.length / step))
        ds = line.length / count
        s = (np.arange(count) + 0.5) * ds
        def xy(t):
            return sh.get_coordinates(sh.line_interpolate_point(line, np.clip(t, 0, line.length)))
        mid = xy(s)
        tangent = xy(s + 0.04) - xy(s - 0.04)
        normal = tangent[:, ::-1] * [-1, 1]
        normal *= 2 * seg["width_mm"] / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
        cuts = sh.linestrings(np.stack([mid-normal, mid+normal], axis=1))
        centers = sh.points(mid)
        w = widths(base[seg["net"]], cuts, centers, np.arange(count))
        profiles[seg["net"]].append((i, ds, mid, cuts, centers, w))

    candidates = []
    gaps = []
    for net, parts in profiles.items():
        samples = np.concatenate([part[-1] for part in parts])
        if not np.any(samples > 0):
            continue
        nominal = np.percentile(samples[samples > 0], 75)
        for i, ds, mid, cuts, centers, w in parts:
            absent = w == 0
            for a, b in np.flatnonzero(np.diff(np.r_[False, absent, False])).reshape(-1, 2):
                if (b-a)*ds >= min_length:
                    gaps.append(dict(net=net, segment=i, start_mm=mid[a].tolist(),
                                     end_mm=mid[b-1].tolist(), length_mm=float((b-a)*ds)))
            narrow = (w > 0) & (w <= nominal * (1-drop))
            edges = np.flatnonzero(np.diff(np.r_[False, narrow, False]))
            for a, b in edges.reshape(-1, 2):
                length = (b-a)*ds
                if length + 1e-9 < min_length:
                    continue
                actual = widths(gen.get(net, sh.Polygon()), cuts, centers, np.arange(a, b))
                ref = float(np.median(w[a:b]))
                model = float(np.median(actual))
                status = "missing" if not model else "overwide" if model > 1.05*ref else (
                    "too_narrow" if model < 0.95*ref else "matched")
                candidates.append(dict(net=net, segment=int(i), start_mm=mid[a].tolist(),
                                       end_mm=mid[b-1].tolist(), length_mm=float(length),
                                       nominal_mm=float(nominal), snapshot_mm=ref, model_mm=model,
                                       status=status))
    return dict(drop_fraction=drop, min_length_mm=min_length, step_mm=step, candidates=candidates,
                missing_snapshot_sections=gaps)
