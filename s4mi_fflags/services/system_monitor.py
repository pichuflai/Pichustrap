from __future__ import annotations
import os, re, shutil, platform, subprocess, threading, time
from pathlib import Path
from typing import Any

_LAST_CPU_TOTAL = None
_STATIC_CACHE_TTL_SECONDS = 120.0
_STATIC_CACHE_LOCK = threading.Lock()
_STATIC_CACHE = {"expires_at": 0.0, "data": None}


def _linux_distro(path: Path = Path("/etc/os-release")) -> str | None:
    """Return human-readable Linux distribution name from os-release if readable."""
    try:
        raw = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    fields: dict[str, str] = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        fields[key.strip()] = val.strip().strip('"').strip("'")
    pretty = fields.get("PRETTY_NAME")
    if pretty:
        return pretty[:120]
    name = fields.get("NAME")
    version = fields.get("VERSION_ID")
    if name:
        return f"{name} {version}".strip()[:120]
    return None


def _desktop_environment() -> str | None:
    value = os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or ""
    cleaned = " ".join(value.split())
    return cleaned[:80] if cleaned else None


def _display_server() -> str:
    session = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if session in {"wayland", "x11"}:
        return session
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "unknown"


def _parse_display_output(output: str) -> tuple[str | None, float | None]:
    for line in output.splitlines():
        if "*" in line:
            res_match = re.search(r"(\d{3,5}x\d{3,5})", line)
            rate_matches = re.findall(r"(?<![\w.])(\d{2,3}(?:\.\d+)?)\s*\*", line)
            if res_match and rate_matches:
                return res_match.group(1), float(rate_matches[0])
        if "current" in line.lower() and "px" in line.lower():
            res_match = re.search(r"(\d{3,5}x\d{3,5})\s*px", line)
            rate_match = re.search(r"(\d{2,3}(?:\.\d+)?)\s*Hz", line)
            if res_match:
                return res_match.group(1), float(rate_match.group(1)) if rate_match else None
    return None, None


def _display_mode(*, runner=subprocess.run) -> dict[str, Any]:
    """Best-effort cached detection of active screen resolution and refresh rate."""
    server = _display_server()
    if server == "unknown":
        return {"display_resolution": None, "display_refresh_hz": None}
    commands = [("wlr-randr", []), ("xrandr", ["--current"])] if server == "wayland" else [("xrandr", ["--current"])]
    for command, args in commands:
        exe = shutil.which(command)
        if not exe:
            continue
        try:
            proc = runner([exe, *args], capture_output=True, text=True, timeout=3, check=False)
            if proc.returncode == 0 and proc.stdout:
                resolution, refresh = _parse_display_output(proc.stdout)
                if resolution or refresh is not None:
                    return {"display_resolution": resolution, "display_refresh_hz": refresh}
        except (OSError, subprocess.TimeoutExpired):
            continue
    return {"display_resolution": None, "display_refresh_hz": None}


def _static_snapshot_fields(*, force_refresh=False):
    """Cache slow-changing hardware facts; never cache live utilization."""
    now = time.monotonic()
    with _STATIC_CACHE_LOCK:
        cached = _STATIC_CACHE.get("data")
        if not force_refresh and cached is not None and now < _STATIC_CACHE["expires_at"]:
            return dict(cached)
        data = {
            "platform": platform.platform(),
            "architecture": platform.machine(),
            "os_distro": _linux_distro(),
            "desktop_environment": _desktop_environment(),
            "display_server": _display_server(),
            "cpu_count": os.cpu_count(),
            "cpu_physical_cores": _cpu_topology(),
            "gpu": _gpu_names(),
            "gpu_details": _gpu_details(),
            "gamemode_available": bool(shutil.which("gamemoded")),
            "vulkaninfo_available": bool(shutil.which("vulkaninfo")),
        }
        data.update(_display_mode())
        data.update(_cpu_details())
        _STATIC_CACHE["data"] = dict(data)
        _STATIC_CACHE["expires_at"] = now + _STATIC_CACHE_TTL_SECONDS
        return data

def _cpu_usage_percent():
    global _LAST_CPU_TOTAL
    try:
        fields=Path("/proc/stat").read_text().splitlines()[0].split()[1:]
        values=[int(x) for x in fields]
        idle=values[3]+(values[4] if len(values)>4 else 0)
        total=sum(values)
        previous=_LAST_CPU_TOTAL
        _LAST_CPU_TOTAL=(total,idle)
        if previous is None: return None
        dt=total-previous[0]; di=idle-previous[1]
        return round(100*(dt-di)/dt,1) if dt>0 else None
    except (OSError,ValueError,IndexError): return None

def _classify_cpu(model: str | None, vendor: str | None = None) -> str:
    name = (model or "").lower()
    vendor_id = (vendor or "").lower()
    if "celeron" in name:
        return "intel_celeron"
    if "pentium" in name or "atom" in name:
        return "low_power"
    if "ryzen" in name:
        return "amd_ryzen"
    if "epyc" in name:
        return "amd_epyc"
    is_intel = "intel" in name or "genuineintel" in vendor_id
    if is_intel and ("core(tm) i3" in name or "core i3" in name):
        return "entry_core"
    if is_intel and "core" in name:
        return "intel_core"
    return "detected" if name else "unknown"


def _cpu_details() -> dict:
    info={"cpu_model":None,"cpu_vendor":None,"cpu_governor":None,"cpu_max_mhz":None,"cpu_class":"unknown"}
    try:
        for line in Path("/proc/cpuinfo").read_text(errors="ignore").splitlines():
            if line.lower().startswith("model name") and info["cpu_model"] is None: info["cpu_model"]=line.split(":",1)[1].strip()
            elif line.lower().startswith("vendor_id") and info["cpu_vendor"] is None: info["cpu_vendor"]=line.split(":",1)[1].strip()
    except OSError: pass
    info["cpu_class"] = _classify_cpu(info["cpu_model"], info["cpu_vendor"])
    cpufreq=Path("/sys/devices/system/cpu/cpu0/cpufreq")
    try: info["cpu_governor"]=(cpufreq/"scaling_governor").read_text().strip()
    except OSError: pass
    try: info["cpu_max_mhz"]=round(int((cpufreq/"cpuinfo_max_freq").read_text().strip())/1000)
    except (OSError,ValueError): pass
    return info

def _gpu_names():
    names=[]
    for card in Path("/sys/class/drm").glob("card[0-9]*"):
        if "-" in card.name: continue
        dev=card/"device"
        try:
            vendor=(dev/"vendor").read_text().strip()
            device=(dev/"device").read_text().strip()
            names.append(f"GPU PCI {vendor}:{device}")
        except OSError: pass
    if not names:
        exe=shutil.which("nvidia-smi")
        if exe:
            try:
                r=subprocess.run([exe,"--query-gpu=name","--format=csv,noheader"],capture_output=True,text=True,timeout=3,check=False)
                if r.returncode==0: names.extend(x.strip() for x in r.stdout.splitlines() if x.strip())
            except (OSError,subprocess.TimeoutExpired): pass
    return sorted(set(names))

def _read_int(path: Path):
    try:
        return int(path.read_text().strip(), 0)
    except (OSError, ValueError):
        return None

def _gpu_details(root: Path = Path("/sys/class/drm")):
    """Return only GPU facts exported by Linux sysfs or vendor tooling."""
    details = []
    for card in root.glob("card[0-9]*"):
        if "-" in card.name:
            continue
        dev = card / "device"
        vendor = _read_int(dev / "vendor")
        device = _read_int(dev / "device")
        if vendor is None and device is None:
            continue
        driver = None
        try:
            driver = (dev / "driver").resolve(strict=True).name
        except OSError:
            pass
        # The kernel exposes dedicated VRAM on several discrete GPUs. A missing
        # value is deliberately not interpreted as proof of an integrated GPU.
        vram_bytes = _read_int(dev / "mem_info_vram_total")
        if vram_bytes is None:
            vram_bytes = _read_int(dev / "mem_info_vis_vram_total")
        pci_class = _read_int(dev / "class")
        boot_vga = _read_int(dev / "boot_vga")
        details.append({
            "card": card.name,
            "vendor_id": f"0x{vendor:04x}" if vendor is not None else None,
            "device_id": f"0x{device:04x}" if device is not None else None,
            "driver": driver,
            "pci_class": f"0x{pci_class:06x}" if pci_class is not None else None,
            "dedicated_vram_mb": round(vram_bytes / (1024 * 1024)) if vram_bytes and vram_bytes > 0 else None,
            "device_type": "discrete" if vram_bytes and vram_bytes > 0 else "unknown",
            "boot_vga": bool(boot_vga) if boot_vga is not None else None,
            "device_type_note": "Solo se marca discreta cuando el kernel informa VRAM dedicada; sin ese dato el tipo queda desconocido.",
        })
    return details

def _temperatures():
    """Read available Linux hwmon temperature channels; unavailable sensors stay absent."""
    readings = []
    for hwmon in Path("/sys/class/hwmon").glob("hwmon*"):
        try:
            chip = (hwmon / "name").read_text().strip()
        except OSError:
            chip = hwmon.name
        for sensor in hwmon.glob("temp*_input"):
            try:
                raw = int(sensor.read_text().strip())
                # Linux hwmon temperature input is millidegrees Celsius.
                if raw < -100000 or raw > 250000:
                    continue
                label_path = sensor.with_name(sensor.name.replace("_input", "_label"))
                try:
                    label = label_path.read_text().strip()
                except OSError:
                    label = sensor.name.removesuffix("_input")
                readings.append({"chip": chip, "label": label, "celsius": round(raw / 1000, 1)})
            except (OSError, ValueError):
                continue
    return readings

def _processes():
    found=[]
    for proc in Path("/proc").iterdir() if Path("/proc").exists() else []:
        if not proc.name.isdigit(): continue
        try:
            cmd=(proc/"cmdline").read_bytes().replace(b"\0",b" ").decode(errors="ignore").strip()
            if "sober" not in cmd.lower() and "roblox" not in cmd.lower(): continue
            rss=None
            for line in (proc/"status").read_text(errors="ignore").splitlines():
                if line.startswith("VmRSS:"): rss=round(int(line.split()[1])/1024,1); break
            found.append({"pid":int(proc.name),"command":cmd[:160],"rss_mb":rss})
        except (OSError,ValueError,ProcessLookupError): pass
    return found


def _external_heavy_processes(proc_root: Path = Path("/proc"), *, min_rss_mb: float = 250.0, limit: int = 5) -> list[dict[str, Any]]:
    """Read-only list of non-Sober processes with high RSS using comm only (no args)."""
    if not proc_root.exists():
        return []
    own_pid = os.getpid()
    found: list[dict[str, Any]] = []
    for proc in proc_root.iterdir():
        if not proc.name.isdigit():
            continue
        pid = int(proc.name)
        if pid == own_pid:
            continue
        try:
            name = (proc / "comm").read_text(encoding="utf-8", errors="ignore").strip()[:32]
            if not name:
                continue
            lowered = name.lower()
            if "sober" in lowered or "roblox" in lowered:
                continue
            rss_mb = None
            for line in (proc / "status").read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("VmRSS:"):
                    rss_mb = round(int(line.split()[1]) / 1024, 1)
                    break
            if rss_mb is not None and rss_mb >= min_rss_mb:
                found.append({"pid": pid, "name": name, "rss_mb": rss_mb})
        except (OSError, ValueError, ProcessLookupError, IndexError):
            continue
    found.sort(key=lambda item: item["rss_mb"], reverse=True)
    return found[:limit]


def _cpu_topology():
    """Return physical-core count only when Linux exposes stable topology IDs."""
    pairs = set()
    try:
        blocks = Path("/proc/cpuinfo").read_text(errors="ignore").split("\n\n")
        for block in blocks:
            values = {}
            for line in block.splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    if key.strip() in {"physical id", "core id"}:
                        values[key.strip()] = value.strip()
            if "physical id" in values and "core id" in values:
                pairs.add((values["physical id"], values["core id"]))
    except OSError:
        pass
    return len(pairs) if pairs else None

def snapshot(*, include_diagnostics=True, force_hardware_refresh=False) -> dict:
    """Return live utilization plus cached hardware facts.

    Temperature enumeration is optional so routine refreshes while Sober is
    running avoid probing every hwmon sensor. Hardware identity is cached for
    two minutes; callers can explicitly force a refresh from a diagnostics view.
    """
    data = _static_snapshot_fields(force_refresh=force_hardware_refresh)
    data.setdefault("os_distro", _linux_distro())
    data.setdefault("desktop_environment", _desktop_environment())
    data.setdefault("display_server", _display_server())
    data.setdefault("display_resolution", None)
    data.setdefault("display_refresh_hz", None)
    data.update({
        "ram_total_mb": None, "ram_available_mb": None,
        "swap_total_mb": None, "swap_free_mb": None,
        "load_average": None,
        "disk_free_gb": round(shutil.disk_usage(Path.home()).free / 1024**3, 2),
        "temperatures": _temperatures() if include_diagnostics else [],
        "temperature_sensors_available": False,
        "sober_processes": _processes(),
        "external_heavy_processes": _external_heavy_processes() if include_diagnostics else [],
        "cpu_usage_percent": _cpu_usage_percent(),
        "diagnostics_included": bool(include_diagnostics),
    })
    data["temperature_sensors_available"] = bool(data["temperatures"])
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith(("MemTotal:", "MemAvailable:", "SwapTotal:", "SwapFree:")):
                k, v = line.split(":", 1)
                key = {"MemTotal": "ram_total_mb", "MemAvailable": "ram_available_mb",
                       "SwapTotal": "swap_total_mb", "SwapFree": "swap_free_mb"}[k]
                data[key] = round(int(v.split()[0]) / 1024)
    except (OSError, ValueError):
        pass
    try:
        data["load_average"] = [round(x, 2) for x in os.getloadavg()]
    except (AttributeError, OSError):
        pass
    return data
