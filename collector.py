import psutil
import time
from datetime import datetime
from utils import ts_now_iso

def collect_scan(duration_seconds: int, interval_seconds: int):
    """
    Collect system metrics for duration_seconds at interval_seconds sampling.
    Returns: list of dict samples with timestamp and collected fields.
    """
    samples = []
    end_time = time.time() + duration_seconds
    prev_disk_io = psutil.disk_io_counters()
    prev_net_io = psutil.net_io_counters()
    prev_time = time.time()

    while time.time() <= end_time:
        now = time.time()
        # cpu
        cpu_total = psutil.cpu_percent(interval=None)
        cpu_percents = psutil.cpu_percent(interval=None, percpu=True)  # instantaneous (may need slight smoothing)
        cpu_times = psutil.cpu_times_percent(interval=None, percpu=False)

        # memory
        vm = psutil.virtual_memory()
        swap = psutil.swap_memory()

        # disks
        disk_usage = []
        for part in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(part.mountpoint)
                disk_usage.append({
                    "device": part.device,
                    "mountpoint": part.mountpoint,
                    "fstype": part.fstype,
                    "total": usage.total,
                    "used": usage.used,
                    "free": usage.free,
                    "percent": usage.percent
                })
            except Exception:
                continue

        disk_io = psutil.disk_io_counters()
        net_io = psutil.net_io_counters()

        # calculate per-second rates (since last sample)
        delta_t = max(now - prev_time, 1e-6)
        disk_read_per_s = (disk_io.read_bytes - prev_disk_io.read_bytes) / delta_t if prev_disk_io else 0.0
        disk_write_per_s = (disk_io.write_bytes - prev_disk_io.write_bytes) / delta_t if prev_disk_io else 0.0
        net_bytes_sent_per_s = (net_io.bytes_sent - prev_net_io.bytes_sent) / delta_t if prev_net_io else 0.0
        net_bytes_recv_per_s = (net_io.bytes_recv - prev_net_io.bytes_recv) / delta_t if prev_net_io else 0.0

        # top processes snapshot (top 5 by cpu and memory)
        procs = []
        for p in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent', 'create_time']):
            try:
                info = p.info
                procs.append(info)
            except Exception:
                continue
        top_cpu = sorted(procs, key=lambda x: x.get('cpu_percent', 0.0), reverse=True)[:10]
        top_mem = sorted(procs, key=lambda x: x.get('memory_percent', 0.0), reverse=True)[:10]

        sample = {
            "timestamp": ts_now_iso(),
            "cpu": {
                "total_percent": cpu_total,
                "per_core_percent": cpu_percents,
                "times": cpu_times._asdict() if hasattr(cpu_times, '_asdict') else {}
            },
            "memory": {
                "total": vm.total,
                "available": vm.available,
                "used": vm.used,
                "percent": vm.percent
            },
            "swap": {
                "total": swap.total,
                "used": swap.used,
                "percent": swap.percent
            },
            "disks": disk_usage,
            "disk_io": {
                "read_bytes_total": disk_io.read_bytes,
                "write_bytes_total": disk_io.write_bytes,
                "read_per_s": disk_read_per_s,
                "write_per_s": disk_write_per_s
            },
            "network": {
                "bytes_sent_total": net_io.bytes_sent,
                "bytes_recv_total": net_io.bytes_recv,
                "bytes_sent_per_s": net_bytes_sent_per_s,
                "bytes_recv_per_s": net_bytes_recv_per_s,
                "packets_sent": net_io.packets_sent,
                "packets_recv": net_io.packets_recv
            },
            "processes": {
                "top_cpu": top_cpu,
                "top_memory": top_mem
            }
        }

        samples.append(sample)

        # update prevs
        prev_disk_io = disk_io
        prev_net_io = net_io
        prev_time = now

        # sleep until next interval (makes sampling roughly interval_seconds apart)
        time_remaining = interval_seconds - (time.time() - now)
        if time_remaining > 0:
            time.sleep(time_remaining)

    return samples
