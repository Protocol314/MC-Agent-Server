"""Bounded, in-memory Anvil measurements. Never open a save, JVM or server home."""
import argparse
import hashlib
import os
import platform
import sys
import time
import tracemalloc
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from pathlib import Path

import psutil

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcagent import capacity, catalog
from mcagent.job import digest, encode, require
from mcagent.world import generator, space, writer


def compare_borders():
    """Keep the same protected 1,024 site for both reviews and count only geometry."""
    reports = []
    for side in (10000, 400000):
        spec = dict(catalog.template("harbor"),
                    build_areas=[dict(id="site", origin=[-512,-512], width=1024, depth=1024)],
                    play_border=dict(center=[0,0], side_blocks=side))
        space._scope.cache_clear()
        tracemalloc.start()
        try:
            scope = space.scope(spec)
            counts = scope.summary()
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        reports.append({"border":capacity.geometry(spec), "geometry_peak_bytes":peak,
                        "chunk_boxes":len(scope.chunks), "region_boxes":len(scope.regions),
                        "edit":counts})
    return reports


def _region(task):
    spec, (rx,rz), coords = task
    start = time.perf_counter()
    records = {}
    maximum = 0
    for cx,cz in coords:
        index,payload = generator.build((spec,cx,cz))
        records[index] = (0, b"\x02"+payload)
        maximum = max(maximum,(len(payload)+5+4095)//4096)
    require(len(records)==len(coords), "overlapping chunk slots")
    serialized = writer.serialize(records)
    require(writer.parse(serialized)==records, "in-memory region mismatch")
    elapsed = time.perf_counter()-start
    return {"region":[rx,rz], "chunks":len(records), "sectors":maximum, "bytes":len(serialized),
            "sha256":hashlib.sha256(serialized).hexdigest(), "seconds":round(elapsed,4),
            "rss":psutil.Process().memory_info().rss}


def measure(mode="sample", workers=1, release="26.4.1", progress=None):
    require(mode in ("sample","selected","full") and 1 <= workers <= 4, "invalid lab settings")
    cases = []
    spec = dict(catalog.template("three_centers"),minecraft_version=release,protected_chunks=[])
    if mode=="sample":
        # Unedited grass, dense housing, a water crossing and a stair.
        for name, (cx,cz) in (("three_centers",(16,16)), ("three_centers",(-40,0)),
                              ("harbor",(0,3)), ("hillside",(0,-3))):
            case = dict(catalog.template(name),minecraft_version=release)
            coords = [(cx+i,cz+j) for j in range(3) for i in range(3)]
            cases.append((case,(cx//32,cz//32),coords))
    else:
        if mode=="selected":
            spec = dict(catalog.template("harbor"), minecraft_version=release,
                        build_areas=[dict(id="site",origin=[-512,-512],width=1024,depth=1024)])
            work = space.scope(spec)
        else:
            # The lab pads the central three-district template with pristine flat columns.
            # Keep the live validator and generation limits untouched.
            work = space.scope({"build_areas":[dict(origin=[-4096,-4096],width=8192,depth=8192)],
                                "protected_chunks":[]})
        cases = ((spec, region, batch) for region,batch in work.items())
    start = time.perf_counter()
    details = []
    with (ProcessPoolExecutor(workers) if workers>1 else nullcontext()) as pool:
        if pool:
            # A small FIFO keeps the parent from building a full-world task list.
            from collections import deque
            pending = deque()
            for item in cases:
                pending.append(pool.submit(_region,item))
                if len(pending) >= workers*2:
                    details.append(pending.popleft().result())
                    if progress and len(details)%32==0:
                        progress(len(details))
            details.extend(f.result() for f in pending)
        else:
            for item in cases:
                details.append(_region(item))
                if progress and len(details)%32==0:
                    progress(len(details))
    elapsed = time.perf_counter()-start
    total = sum(d["chunks"] for d in details)
    return {"mode":mode,"version":release,"seed":42,"workers":workers,
            "machine":[platform.system(),platform.machine(),os.cpu_count()],
            "chunks":total,"batches":len(details),"bytes_in_memory_total":sum(d["bytes"] for d in details),
            "largest_batch_bytes":max(d["bytes"] for d in details),
            "max_sectors_per_chunk":max(d["sectors"] for d in details),
            "max_worker_rss_sample":max(d["rss"] for d in details),
            "slowest_batch_seconds":max(d["seconds"] for d in details),
            "seconds":round(elapsed,3),"chunks_per_second":round(total/elapsed,1),
            "result_sha256":digest([[d["region"],d["sha256"]] for d in details]),
            "runtime_observed":False,"disk_writes":False}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=("sample","selected","full"),default="sample")
    parser.add_argument("--workers",type=int,choices=range(1,5),default=1)
    parser.add_argument("--version",choices=catalog.RELEASES,default="26.4.1")
    args=parser.parse_args()
    print(encode({"geometry":compare_borders()}),flush=True)
    print(encode(measure(args.mode,args.workers,args.version,
                         lambda n:print(f"{n} regions checked",file=sys.stderr,flush=True))))
