"""Conservative private-candidate working space, independent of the play border."""
from .job import require
from .world import space

MIB = 1024**2
DISK_FLOOR = 4096 * MIB
# Planning allowance for this generator. Re-check the actual bytes before each swap.
SECTORS = 4


def estimate(spec, *, baseline_bytes=0, sectors=SECTORS):
    require(type(baseline_bytes) is int and baseline_bytes >= 0 and 1 <= sectors <= 255, "invalid capacity inputs")
    scope = space.scope(spec)
    stats = scope.summary()
    chunks, regions = stats["chunks"], stats["regions"]
    growth = 4096 * sectors * chunks + 8192 * regions
    # The largest temporary file may also have to carry untouched original records.
    temporary = baseline_bytes + (8192 + 4096*sectors*min(chunks,1024) if chunks else 0)
    candidate = baseline_bytes + growth
    copies = 3 * candidate
    required = DISK_FLOOR + copies + temporary
    return {"minimum_region_bytes":stats["minimum_bytes"], "budget_sectors_per_chunk":sectors,
            "baseline_bytes":baseline_bytes, "candidate_budget_bytes":candidate, "temporary_budget_bytes":temporary,
            "backup_budget_bytes":candidate, "recovery_budget_bytes":candidate, "reserve_bytes":DISK_FLOOR,
            "free_required_mb":(required+MIB-1)//MIB, "runtime_measured":False,
            "offline_writes":chunks, "exploration_included":False}


def require_available(spec, free_mb, *, baseline_bytes=0):
    estimate_mb = estimate(spec, baseline_bytes=baseline_bytes)["free_required_mb"]
    require(free_mb >= estimate_mb, f"need {estimate_mb} MiB free for candidate, temporary, backup and recovery")


def geometry(spec):
    """Double coordinates before rounding for odd border sides."""
    border = spec.get("play_border")
    if not border:
        return {}
    x,z = border["center"]
    w = border["side_blocks"]
    edges = (2*x-w,2*z-w,2*x+w,2*z+w)
    def count(span):
        a,b,c,d = space.project(edges,2*span)
        return (c-a)*(d-b)
    return {"side_blocks":w,"center":[x,z],"intersected_chunks":count(16),"intersected_regions":count(512),
            "pre_generated_by_border":0}
