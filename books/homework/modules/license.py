"""一机一码授权：本机灵符（机器码）+ 许可咒文（Ed25519 签名，程序里只放公钥）。

- 许可咒文由作者用私钥签发（modules/license_sign.py，主程序不导入）；
  程序只做验签，源码公开也伪造不出许可咒文。
- 试炼（试用期）记录的签名密钥是**每台机器现生成**的 32 字节 seed，经 DPAPI 保护后
  存在 %APPDATA%\\SpellCardHomework\\trial_seed。旧版本把密钥异或着写死在源码里，
  等于把印泥摆在大门口——现在源码里只剩一段"一次性迁移"用的旧密钥，认过一次就
  换新锁；换完之后旧密钥不再参与签发。
- 试炼记录读不出来（截断 / 损坏 / 权限）一律按"账本被撕"处理，只有各副本都确实
  不存在、也找不到开过试炼的痕迹，才算全新机器。
- 离线试炼终究挡不住以当前用户身份运行的逆向（本机 seed 同一个用户总能解开），
  这里只是把门槛从"翻源码抄常量"抬到"读 seed 并解开 DPAPI"。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import sys
import time
import unicodedata
import uuid

from modules import ed25519, settings

APP_NAME = "符卡作业簿"
EMAILS = [
    ("Shinichi", "1651452812@qq.com"),
    ("Fastrof", "3530209532@qq.com"),
]

# 验签公钥（私钥只在作者手里，见 license_private.key）
PUBLIC_KEY_HEX = "e34745657d86a72a2adceb97ef9a710a937a71cb960a4d446f73c4aebbfef4fd"

# 已吊销的许可咒文：只存"规范化后的 SHA-256"，不存原文。
# 需要吊销某张码时：
#     python tools/license_keygen.py --revoke <码>
# 会打印一行指纹，粘到下面这个集合里即可。下一版客户端在任意机器上都不再认它。
# 这是唯一能在离线授权里"止损"的手段 —— 不必轮换密钥、不影响其它用户。
REVOKED_CODES: frozenset[str] = frozenset()


def _code_digest(raw: str) -> str:
    return hashlib.sha256(str(raw or "").encode("utf-8")).hexdigest()


def code_digest(code: str) -> str:
    """规范化后算指纹（吊销名单用），不修改传入的字符串。"""
    return _code_digest(_parse_code(code)[3])


# ------------------------------------------------------------------ 机器指纹
# 2026-12-06 修复：旧算法把 uuid.getnode() 的唯一一块网卡 MAC 算进指纹。
# 重启后网卡枚举顺序/虚拟网卡/随机 MAC 变化，会让同一台机器算出不同指纹，
# 旧激活码因此被判成“不是本机”。现在：
#   * 新授权只绑定稳定项 MachineGuid + C 盘卷序列号；
#   * 旧授权验签时额外尝试所有网卡 MAC 候选；
#   * 旧授权首次验签成功后，把命中的旧指纹写进 DPAPI 加密的 license.json，
#     之后即使旧网卡消失/改名，也能从本机加密记录里恢复。
_MACHINE_CACHE: list[tuple[str, str]] | None = None


def _machine_guid() -> str:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Cryptography") as k:
            return str(winreg.QueryValueEx(k, "MachineGuid")[0])
    except Exception:
        return ""


def _volume_serial() -> str:
    try:
        import ctypes

        vol = ctypes.c_ulong(0)
        ctypes.windll.kernel32.GetVolumeInformationW(
            "C:\\", None, 0, ctypes.byref(vol), None, None, None, 0)
        return str(vol.value)
    except Exception:
        return ""


def _machine_raw() -> str:
    """新指纹：MachineGuid + C 盘卷序列号；不包含会变化的 MAC。"""
    parts = [p for p in (_machine_guid(), _volume_serial()) if p]
    if not parts:
        parts.append(os.environ.get("COMPUTERNAME", "UNKNOWN"))
    return "|".join(parts)


def _raw_machine_code(raw: str) -> str:
    h = hashlib.sha256(str(raw or "").encode("utf-8")).hexdigest().upper()[:16]
    return "-".join(h[i:i + 4] for i in range(0, 16, 4))


def machine_code() -> str:
    """界面/发码使用的新稳定机器码。"""
    return _raw_machine_code(_machine_raw())


def _machine16(machine: str | None = None) -> str:
    m = re.sub(r"[^0-9A-Fa-f]", "", machine or machine_code()).upper()[:16]
    return (m + "0" * 16)[:16]


def _adapter_macs() -> list[str]:
    """枚举本机所有网卡 MAC（包括虚拟/断开的网卡），供旧指纹匹配。"""
    found: set[str] = set()
    # getmac 能看到 VMware / Hyper-V / 断开的适配器；耗时很短，且结果缓存。
    try:
        import subprocess

        flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
        out = subprocess.run(
            ["getmac", "/fo", "csv", "/nh"],
            capture_output=True, text=True, timeout=2.0,
            encoding="utf-8", errors="ignore", creationflags=flags,
        ).stdout
        for m in re.findall(r"(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}", out or ""):
            digits = re.sub(r"[^0-9A-Fa-f]", "", m).upper()
            if len(digits) == 12:
                found.add(digits)
    except Exception:
        pass
    # 注册表里的 NetworkAddress / PermanentAddress（有些虚拟网卡只在这里）。
    try:
        import winreg

        base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    name = winreg.EnumKey(root, i)
                    with winreg.OpenKey(root, name) as k:
                        for valname in ("NetworkAddress", "PermanentAddress"):
                            try:
                                value = str(winreg.QueryValueEx(k, valname)[0])
                            except OSError:
                                continue
                            digits = re.sub(r"[^0-9A-Fa-f]", "", value).upper()
                            if len(digits) == 12:
                                found.add(digits)
                except OSError:
                    pass
    except Exception:
        pass
    # 当前 uuid 指向的网卡也加入；这是旧算法的直接输入。
    try:
        node = uuid.getnode()
        if node:
            found.add(f"{node:012X}")
    except Exception:
        pass
    return sorted(found)


def _machine_candidates() -> list[tuple[str, str]]:
    """返回 (machine16, 虚线机器码) 候选；第一项是新稳定指纹。"""
    global _MACHINE_CACHE
    if _MACHINE_CACHE is not None:
        return _MACHINE_CACHE
    stable = _machine_raw()
    raws = [stable]
    for mac in _adapter_macs():
        try:
            raws.append(f"{stable}|{int(mac, 16)}")
        except Exception:
            pass
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for raw in raws:
        code = _raw_machine_code(raw)
        m16 = _machine16(code)
        if m16 not in seen:
            seen.add(m16)
            out.append((m16, code))
    _MACHINE_CACHE = out
    return out


def _reset_machine_cache() -> None:
    """测试/硬件热插拔后重算候选。"""
    global _MACHINE_CACHE
    _MACHINE_CACHE = None


def _payload(machine16: str, expiry: int) -> bytes:
    return f"{machine16}|{expiry:08X}".encode()


# 从聊天软件复制激活码时，常混进全角字符、零宽空格或换行。
# 先做 NFKC 归一（全角→半角）、去掉零宽字符与所有空白，再按 6 段解析。
_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)


def _parse_code(code: str):
    raw = unicodedata.normalize("NFKC", code or "").translate(_ZERO_WIDTH)
    raw = re.sub(r"\s+", "", raw).upper()
    raw = re.sub(r"[\u2010\u2011\u2012\u2013\u2014\u2015\u2212\uff0d]", "-", raw)
    parts = raw.split("-")
    if len(parts) != 6:
        return None, "许可咒文的格式不对（要 6 段，用 - 隔开）", 0, ""
    m = "".join(parts[:4])
    try:
        expiry = int(parts[4], 16)
    except ValueError:
        return None, "许可咒文里的有效期写坏了", 0, raw
    sig_b32 = "".join(parts[5:])
    try:
        sig = base64.b32decode(sig_b32 + "=" * ((8 - len(sig_b32) % 8) % 8))
    except Exception:
        return None, "许可咒文校验失败（八成是抄漏了字）", 0, raw
    return {"m": m, "expiry": expiry, "sig": sig}, "", 0, raw


def _verify_detail(code: str, machine: str | None = None):
    """返回 (是否有效, 说明, 到期时间, 命中的虚线机器码)。"""
    parsed, err, expiry, _raw = _parse_code(code)
    if parsed is None:
        return False, err, expiry, ""
    if _raw and _code_digest(_raw) in REVOKED_CODES:
        return False, "这张许可咒文已经被神社吊销了", expiry, ""
    if machine:
        candidates = [(_machine16(machine), str(machine))]
    else:
        candidates = _machine_candidates()
    hit = next((dashed for m16, dashed in candidates if m16 == parsed["m"]), "")
    if not hit:
        return False, "这张许可咒文不是本机的（本机灵符对不上）", 0, ""
    if not ed25519.checkvalid(parsed["sig"], _payload(parsed["m"], parsed["expiry"]),
                              bytes.fromhex(PUBLIC_KEY_HEX)):
        return False, "许可咒文校验失败（八成是抄漏了字）", 0, ""
    expiry = parsed["expiry"]
    if expiry and expiry < int(time.time()):
        return False, "许可咒文已经过期", 0, ""
    if expiry == 0:
        return True, "已激活（永久）", 0, hit
    days = int((expiry - time.time()) // 86400)
    return True, f"已激活（剩余 {days} 天）", expiry, hit


def verify_code(code: str, machine: str | None = None) -> tuple[bool, str, int]:
    """校验许可咒文，返回 (是否有效, 说明, 到期时间戳)。"""
    ok, msg, expiry, _hit = _verify_detail(code, machine=machine)
    return ok, msg, expiry


def license_path() -> str:
    return os.path.join(settings.config_dir(), "license.json")


def _read_license_record() -> dict:
    """读取本机授权记录。

    旧版是明文 {"code":..., "machine":...}；新版是 DPAPI 加密的
    {"v":2, "payload":"dpapi:..."}。DPAPI 绑定当前 Windows 用户，
    复制到别的机器/用户会解不开，从而不会把旧授权文件复制共享。
    """
    try:
        with open(license_path(), encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return {}
    if not isinstance(raw, dict):
        return {}
    if raw.get("v") == 2 and raw.get("payload"):
        payload = str(raw.get("payload") or "")
        # 2026-12-13：v2 记录只能是 DPAPI 密文。
        # 以前这里接受任意明文 payload，而 settings._unprotect() 对不带 dpapi:
        # 前缀的字符串是原样返回的 —— 于是谁都能手写一份 license.json 冒充本机
        # 记录（配合 legacy 字段即可用一枚真码在任意机器上激活）。现在明文一律
        # 不认；旧版明文记录仍然是 v1 格式，照样能迁移。
        if not payload.startswith("dpapi:"):
            return {}
        text = settings._unprotect(payload)
        if not text:
            return {}
        try:
            rec = json.loads(text)
        except Exception:
            return {}
        if not isinstance(rec, dict):
            return {}
        rec["_encrypted"] = True
        return rec
    code = str(raw.get("code") or "").strip()
    if code:
        return {"code": code, "_plain": True}
    return {}


def _write_license_record(rec: dict) -> bool:
    clean = {k: v for k, v in rec.items() if not str(k).startswith("_")}
    text = json.dumps(clean, ensure_ascii=False)
    payload = settings._protect(text)
    if payload:
        data = {"v": 2, "payload": payload}
    else:
        # 极端情况下 DPAPI 不可用：退回旧明文格式，至少不阻断激活。
        data = {"v": 1, "code": str(clean.get("code") or ""),
                "machine": str(clean.get("stable") or machine_code())}
    path = license_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def save_license(code: str) -> None:
    """记下许可咒文。

    2026-12-13：不再写 legacy 指纹。它原本用于"旧网卡消失后仍能恢复授权"，
    但它是本地 JSON 里的一个普通字段、无法验真，等于把"本机机器码"交给用户
    自己填写 —— 任何拿到一枚真码的人都能据此在别的机器上激活。
    现在记录里只留 code 与 stable，验签只按本机硬件候选进行。
    """
    code = (code or "").strip()
    _write_license_record({"code": code, "stable": machine_code()})


def load_license() -> str:
    return str(_read_license_record().get("code") or "")


def status() -> tuple[bool, str]:
    rec = _read_license_record()
    code = str(rec.get("code") or "").strip()
    if not code:
        return False, "未激活"
    # 只按本机硬件候选验签：新稳定指纹优先，旧网卡 MAC 候选兜底
    # （_machine_candidates 里仍然包含旧算法能算出的那个机器码，所以
    #   旧码只要本机还有对应网卡就照样能过）。
    #
    # 2026-12-13 安全修复：删掉了「用记录里的 legacy 指纹验签」这条路径。
    # 那个字段来自本地文件、无法验真，一枚真码就能被改造成任意机器的通行证。
    ok, msg, expiry, _hit = _verify_detail(code)
    if not ok:
        return False, msg
    now = int(time.time())
    seen = _safe_int(rec.get("seen"))
    # 限时许可：记录里存着"见过的最大时间"，只增不减。
    # 系统时间被往回调时这里能发现，避免把 30 天的码变成永久码。
    if expiry and seen and now < seen - LICENSE_CLOCK_TOLERANCE:
        gap = seen - now
        if gap > LICENSE_CLOCK_MAX_SKEW:
            return False, ("本机时间和授权记录差了 %d 天（系统时间可能被改过）。"
                           "时间校准后，把许可咒文再贴一次即可恢复" % (gap // 86400))
        return False, ("系统时间比上次开结界时早了约 %d 小时（校时、改时都会造成）。"
                       "时间校准后，把许可咒文再贴一次即可恢复"
                       % max(1, gap // 3600))
    stable = machine_code()
    new_seen = 0
    if expiry:
        # 不到一小时的推进不必反复写盘。
        if seen and 0 <= now - seen < 3600:
            new_seen = seen
        else:
            new_seen = max(seen, now)
    new_rec: dict = {"code": code, "stable": stable}
    if new_seen:
        new_rec["seen"] = new_seen
    changed = (rec.get("_plain") or not rec.get("_encrypted")
               or rec.get("stable") != stable
               or _safe_int(rec.get("seen")) != new_seen
               or "legacy" in rec)
    if changed:
        _write_license_record(new_rec)
    return True, msg


# ------------------------------------------------------------------ 试炼（试用期）
TRIAL_DAYS = 3
# 允许 6 小时的时钟误差。以前是 1 小时：Windows 校时/手动改时常常跳好几个小时，
# 1 小时容差会把正常用户直接判成"改过时间"，试炼作废。
CLOCK_TOLERANCE = 6 * 3600

# 限时许可：记录里"见过的最大时间"允许的回退量；超过多少天就认为记录不可信。
LICENSE_CLOCK_TOLERANCE = 6 * 3600
LICENSE_CLOCK_MAX_SKEW = 30 * 86400

# 2026-12-08T00:00:00Z —— 此后不再接受"旧公开密钥"签的试炼账本。
# 旧密钥硬编码在发行源码里，等于公开；如果永远认"没有 seed 时的旧账本"，
# 谁都能拿它造一条"刚开试炼"的记录。给一个截止时间：老版本升级上来的用户
# 还能把账本迁移过来，新伪造的过不了这一关。
_LEGACY_TRIAL_DEADLINE = 1796688000

_TRIAL_SEED_FILENAME = "trial_seed"
_TRIAL_USED_FILENAME = "trial_used"
_TRIAL_USED_REG = r"Software\Shinichi\SpellCardHomeworkTrial"

# 旧版 HMAC 密钥：**仅为一次性迁移保留**——不要用它签任何新记录。
# 它写在发行源码里，等于公开，只用来认出"上一版留下的合法账本"；
# 认出之后立刻用新 seed 重签，seed 一旦落盘，这段旧密钥就不再参与验签。
_LEGACY_MASK = bytes([215, 160, 159, 242, 208, 45, 125, 89, 152, 104, 209, 203,
                      166, 153, 130, 114, 104, 8, 152, 9, 37, 131, 82, 9, 248,
                      225, 63, 95, 170, 13, 54, 187])
_LEGACY_SECRET_BLOB = "ECbpk8PRws5pFyeUmxZrdPmgPv3kfPQPDX0CX41qesw="

# 试炼 seed 本身也说明"这台机器开过试炼"：清了 trial.json 却把 seed 留下的，
# 不再发放新试炼。想恢复"删记录就当新机器"的旧行为，把这个开关改成 False。
TREAT_SEED_AS_PRIOR_USE = True


def _legacy_secret() -> bytes:
    """还原旧版密钥（只为迁移，别拿它签新账本）。"""
    raw = base64.b64decode(_LEGACY_SECRET_BLOB)
    return bytes(a ^ b for a, b in zip(raw, _LEGACY_MASK))


def _test_config_enabled() -> bool:
    """源码运行 + 显式 --test-config 才承认 SHINICHI_CONFIG_DIR。

    发行版（PyInstaller frozen）一律忽略这个环境变量：否则谁都能建一个空临时目录，
    把试炼账本当成"全新机器"重开。测试脚本请这样跑：
        python tools\\test_expired.py --test-config
    """
    if getattr(sys, "frozen", False):
        return False
    try:
        argv = list(sys.argv or [])
    except Exception:
        return False
    for arg in argv:
        try:
            if str(arg) == "--test-config":
                return True
        except Exception:
            continue
    return False


def _trial_state_dir() -> str:
    """试炼记录所在目录：测试模式用 SHINICHI_CONFIG_DIR，平时用 %APPDATA%。"""
    if _test_config_enabled():
        return settings.config_dir()
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, settings.APP_DIRNAME)


def _trial_seed_path() -> str:
    return os.path.join(_trial_state_dir(), _TRIAL_SEED_FILENAME)


_DPAPI_OK: bool | None = None


def _dpapi_available() -> bool:
    """DPAPI 在这台机器上到底能不能用（只探一次）。"""
    global _DPAPI_OK
    if _DPAPI_OK is None:
        try:
            _DPAPI_OK = bool(settings._protect("spellcard-probe"))
        except Exception:
            _DPAPI_OK = False
    return _DPAPI_OK


def _load_seed() -> tuple[bytes | None, bool]:
    """返回 (seed, 文件是否存在)。存在但用不了 → (None, True)，按记录损坏处理。"""
    path = _trial_seed_path()
    try:
        if not os.path.exists(path):
            return None, False
    except OSError:
        return None, False
    try:
        with open(path, encoding="ascii") as f:
            raw = f.read().strip()
    except Exception:
        return None, True
    try:
        if raw.startswith("dpapi:"):
            hexed = settings._unprotect(raw)
        elif _dpapi_available():
            # 2026-12-13：DPAPI 可用时，明文 seed 一律不认。
            # 否则只要把 trial_seed 写成 raw:<自己挑的一串 hex>，就能用自己
            # 挑的密钥签一条"刚开试炼"的记录，把三天试用无限重开。
            # DPAPI 真的坏掉的机器仍然放行明文，免得整台机器完全没有试炼。
            return None, True
        elif raw.startswith("raw:"):
            hexed = raw[4:]
        else:
            hexed = raw
        seed = bytes.fromhex(hexed)
    except Exception:
        return None, True
    if len(seed) != 32:
        return None, True
    return seed, True


def _new_seed() -> bytes:
    return os.urandom(32)


def _store_seed(seed: bytes) -> bool:
    """DPAPI 保护后落盘；DPAPI 不可用时退成 raw:十六进制（仍然每机随机）。"""
    path = _trial_seed_path()
    hexed = seed.hex()
    protected = settings._protect(hexed)
    payload = protected if protected.startswith("dpapi:") else "raw:" + hexed
    try:
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="ascii") as f:
            f.write(payload)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def _ensure_seed() -> bytes | None:
    seed, present = _load_seed()
    if present:
        return seed  # 文件坏掉时是 None，调用方按"验不了"处理，不重新生成
    seed = _new_seed()
    return seed if _store_seed(seed) else None


def _trial_sig_with(seed: bytes, first: int, last: int, runs: int) -> str:
    msg = f"trial|{int(first)}|{int(last)}|{int(runs)}".encode()
    return base64.b32encode(hmac.new(seed, msg, hashlib.sha256).digest()).decode("ascii")[:16]


def _trial_record(first: int, last: int, runs: int, seed: bytes) -> dict:
    return {"first": int(first), "last": int(last), "runs": int(runs),
            "sig": _trial_sig_with(seed, first, last, runs)}


def _trial_sig(first: int, last: int, runs: int) -> str:
    """旧接口：用**已经存在**的每机 seed 签一条记录（tools/ 里的自检脚本还在用）。

    没有 seed 就返回空串，绝不顺手生成：以前的版本会在这里写文件，工具脚本
    在别处调用它时会把 seed 造到真实 %APPDATA% 里，反而把迁移窗口关掉。
    """
    seed, present = _load_seed()
    if not present or seed is None:
        return ""
    return _trial_sig_with(seed, first, last, runs)


def _safe_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _record_valid(data: object, seed: bytes | None) -> bool:
    if not isinstance(data, dict) or not seed:
        return False
    try:
        expect = _trial_sig_with(seed, int(data["first"]), int(data["last"]), int(data["runs"]))
    except Exception:
        return False
    return data.get("sig") == expect


def _legacy_record_valid(data: object) -> bool:
    """旧密钥签名（公开）——只在"这台机器还没生成 seed"的迁移窗口里认。"""
    if not isinstance(data, dict):
        return False
    try:
        expect = _trial_sig_with(_legacy_secret(), int(data["first"]),
                                 int(data["last"]), int(data["runs"]))
    except Exception:
        return False
    return data.get("sig") == expect


def _trial_locations() -> list[tuple[str, str]]:
    # 测试环境（源码 + --test-config）只用一个位置，避免污染真实系统
    if _test_config_enabled():
        return [("file", os.path.join(settings.config_dir(), "trial.json"))]
    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    local = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return [
        ("file", os.path.join(appdata, settings.APP_DIRNAME, "trial.json")),
        ("local", os.path.join(local, settings.APP_DIRNAME, ".spellcard_trial")),
    ]


def _read_json_slot(path: str) -> tuple[dict | None, bool]:
    """返回 (记录, 是否存在)。存在但读不出来时记录为 None —— 上层按 tampered 处理。"""
    try:
        exists = os.path.exists(path)
    except OSError:
        exists = False
    if not exists:
        return None, False
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None, True
    return (data if isinstance(data, dict) else None), True


def _read_registry_slot() -> tuple[dict | None, bool]:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Shinichi\SpellCardHomework") as k:
            raw = winreg.QueryValueEx(k, "trial")[0]
    except FileNotFoundError:
        return None, False
    except PermissionError:
        # 注册表被锁住：宁可当作"有但读不出"，也不让试炼白重开
        return None, True
    except Exception:
        return None, False
    try:
        data = json.loads(base64.b64decode(raw).decode("utf-8"))
    except Exception:
        return None, True
    return (data if isinstance(data, dict) else None), True


def _write_json(path: str, data: dict) -> bool:
    try:
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def _write_registry(data: dict) -> bool:
    try:
        import winreg

        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                               r"Software\Shinichi\SpellCardHomework")
        raw = base64.b64encode(json.dumps(data).encode("utf-8")).decode("ascii")
        winreg.SetValueEx(key, "trial", 0, winreg.REG_SZ, raw)
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


def _write_trial_all(record: dict) -> bool:
    """写全部副本，返回是否**每一处**都写成功。"""
    ok = True
    for _kind, path in _trial_locations():
        ok = _write_json(path, record) and ok
    if not _test_config_enabled():
        ok = _write_registry(record) and ok
    return ok


def _write_trial(first: int, last: int, runs: int) -> bool:
    seed = _ensure_seed()
    if seed is None:
        return False
    return _write_trial_all(_trial_record(first, last, runs, seed))


def _migrate_legacy(first: int, last: int, runs: int) -> bool:
    """把旧密钥签的试炼账本一次性改成每机 seed 的签名（S-3 迁移）。

    要么"全部写成新签名 + seed 落盘"，要么退回旧签名保持"无 seed"状态下次再试；
    不留半新半旧的账本，免得把还在试用期的老用户直接打成 tampered。
    """
    seed = _new_seed()
    if not _write_trial_all(_trial_record(first, last, runs, seed)):
        _write_trial_all(_trial_record(first, last, runs, _legacy_secret()))
        return False
    if not _store_seed(seed):
        _write_trial_all(_trial_record(first, last, runs, _legacy_secret()))
        return False
    return True


def _prior_use_config_paths() -> list[str]:
    """记着"用过本软件"的 config.json：测试目录 +（非测试时）真实 APPDATA。

    SHINICHI_CONFIG_DIR 已经不影响试炼判定了，这里两边都看，免得一个空目录
    就把神社的香火账藏起来。
    """
    paths = [os.path.join(settings.config_dir(), "config.json")]
    if not _test_config_enabled():
        alt = os.path.join(_trial_state_dir(), "config.json")
        if alt not in paths:
            paths.append(alt)
    return paths


def _trial_used_paths() -> list[str]:
    """卸载程序不会清理的“已用过试用”标记位置。"""
    if _test_config_enabled():
        return [os.path.join(settings.config_dir(), _TRIAL_USED_FILENAME)]
    programdata = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
    local = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return [
        os.path.join(programdata, settings.APP_DIRNAME, _TRIAL_USED_FILENAME),
        # 独立目录：当前卸载器只删 %LOCALAPPDATA%\SpellCardHomework，
        # 不会碰到这个 .keep 目录。
        os.path.join(local, settings.APP_DIRNAME + ".keep", _TRIAL_USED_FILENAME),
    ]


def _trial_used_registry_present() -> bool:
    if _test_config_enabled():
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _TRIAL_USED_REG) as k:
            winreg.QueryValueEx(k, "used")
        return True
    except FileNotFoundError:
        return False
    except Exception:
        # 读不出来时按“以前用过”处理，宁可少发一次试用，也不白送。
        return True


def _trial_used_present() -> bool:
    for path in _trial_used_paths():
        try:
            if os.path.isfile(path) and os.path.getsize(path) > 0:
                return True
        except OSError:
            pass
    return _trial_used_registry_present()


def _mark_trial_used() -> bool:
    """写“已用过试用”标记；卸载时保留，重装后据此拒绝新试用。"""
    wrote = False
    payload = {
        "used": 1,
        "at": int(time.time()),
        "machine": machine_code(),
    }
    for path in _trial_used_paths():
        if _write_json(path, payload):
            wrote = True
    if not _test_config_enabled():
        try:
            import winreg

            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, _TRIAL_USED_REG)
            winreg.SetValueEx(key, "used", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "at", 0, winreg.REG_DWORD, int(time.time()))
            winreg.CloseKey(key)
            wrote = True
        except Exception:
            pass
    return wrote


def _used_before() -> bool:
    """之前用过这个程序吗（标记 / 通行密钥 / 试炼 seed）。"""
    if _trial_used_present():
        return True
    for path in _prior_use_config_paths():
        try:
            with open(path, encoding="utf-8") as f:
                raw = json.load(f)
        except Exception:
            continue
        if isinstance(raw, dict) and (raw.get("api_key_enc") or raw.get("vision_api_key_enc")):
            return True
    if TREAT_SEED_AS_PRIOR_USE:
        try:
            if os.path.exists(_trial_seed_path()):
                return True
        except OSError:
            pass
    return False


def trial_status(update: bool = True) -> tuple[str, int, str]:
    """返回 (状态, 剩余天数, 文案)；状态: trial / expired / tampered / fresh。"""
    seed, seed_present = _load_seed()

    slots: list[tuple[dict | None, bool]] = []
    for _kind, path in _trial_locations():
        slots.append(_read_json_slot(path))
    if not _test_config_enabled():
        slots.append(_read_registry_slot())

    valid: list[dict] = []
    legacy: list[dict] = []
    present = False
    invalid = False
    for data, exists in slots:
        if exists:
            present = True
        if data is None:
            if exists:
                invalid = True  # 账本在，却读不出字 —— 撕了就是撕了
            continue
        if _record_valid(data, seed):
            valid.append(data)
        elif (not seed_present and _legacy_record_valid(data)
              and _safe_int(data.get("first")) < _LEGACY_TRIAL_DEADLINE):
            # 迁移窗口：还没生成 seed 的机器，认一次上一版留下的合法账本。
            # 只认截止日之前开始的试炼 —— 旧密钥是公开的，不能让它长期可签。
            legacy.append(data)
        else:
            invalid = True

    torn = "试炼的账本被撕破了一角，字迹读不出来，境界不认这个"
    copies = valid + legacy

    # 有试炼痕迹（无论过期、损坏）就留下卸载不掉的“已用过”标记。
    if (present or copies) and not _trial_used_present():
        _mark_trial_used()

    if seed_present and seed is None:
        # seed 在、却用不了：DPAPI 换了用户/密钥损坏，或者写着明文 seed 被拒。
        # 不喊“账本被撕破”（那只会吓到人），按“需要重新登记”处理，
        # 并且绝不因此重发一次试用。
        return "expired", 0, "试炼记录校验不过（可能被改过或换了用户），需要许可咒文"

    if invalid:
        return "tampered", 0, torn

    now = int(time.time())

    if not copies:
        if present:
            return "tampered", 0, torn
        # 试炼记录被清空，但神社的香火账上还有痕迹：说明之前用过，不能再领试炼
        if _used_before():
            _mark_trial_used()
            return "expired", 0, "试炼的记录被抹干净了，可神社的香火账上还留着你的名字"
        # 没有试炼记录、也没有用过的痕迹（新机器）→ 当作全新用户
        return "fresh", 0, "尚未开启试炼"

    first = min(int(c["first"]) for c in copies)
    last = max(int(c["last"]) for c in copies)
    runs = max(int(c.get("runs", 0)) for c in copies) + 1

    if now < last - CLOCK_TOLERANCE:
        gap = last - now
        if gap > LICENSE_CLOCK_MAX_SKEW:
            # 记录里的时间比现在晚了一个月以上：多半是系统时间曾经跑飞。
            # 不授予任何时间，也不说“账本被撕”；按需要重新登记处理。
            return "expired", 0, "试炼记录的时间和现在差得太远，无法认定还在试炼期，需要许可咒文"
        return "tampered", 0, (
            "系统时间比上次运行早了约 %d 小时（校时、改时都会造成），"
            "先把系统时间调准再重启；若时间本来是对的，则试炼作废、需要许可咒文"
            % max(1, gap // 3600))

    elapsed = now - first
    if elapsed > TRIAL_DAYS * 86400:
        return "expired", 0, "三天的试炼已经结束，需要许可咒文"

    if legacy:
        # 旧签名验过了：立刻换新 seed 重签写回，之后不再用旧密钥签发
        _migrate_legacy(first, now, runs)
    elif update:
        _write_trial(first, now, runs)
    days_left = max(0, TRIAL_DAYS - int(elapsed // 86400))
    if days_left <= 0 and elapsed < TRIAL_DAYS * 86400:
        hours = max(1, int((TRIAL_DAYS * 86400 - elapsed) // 3600))
        return "trial", 0, f"试炼最后 {hours} 小时"
    return "trial", days_left, f"试炼还剩 {days_left} 天"


def check_access(update: bool = True) -> tuple[str, str, int]:
    """供界面调用：返回 (状态, 文案, 剩余天数)。状态: licensed / trial / expired / tampered。"""
    ok, msg = status()
    if ok:
        return "licensed", msg, 0
    state, days, msg = trial_status(update=update)
    return state, msg, days


def start_trial() -> tuple[str, int, str]:
    """用户点了「先试用三天」后再真正开始计时。"""
    now = int(time.time())
    _mark_trial_used()
    _write_trial(now, now, 1)
    return "trial", TRIAL_DAYS, f"试炼开始了，结界还能撑 {TRIAL_DAYS} 天"
