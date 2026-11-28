#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
哈尔滨工业大学 (HIT) 校园网断网自动重连与深澜 (Srun4K) 认证守护脚本
纯本地运行，仅依赖 Python 标准库，自动绕过系统代理。
"""

import argparse
import base64
import getpass
import hashlib
import hmac
import json
import logging
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from logging.handlers import RotatingFileHandler
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
LOG_PATH = BASE_DIR / "hit_net_guard.log"

SRUN_ENC_VER = "srun_bx1"
SRUN_N = 200
SRUN_TYPE = 1
STANDARD_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
SRUN_B64 = "LVoJPiCN2R8G90yg+hmFHuacZ1OWMnrsSTXkYpUq/3dlbfKwv6xztjI7DeBE45QA"
B64_TRANS = str.maketrans(STANDARD_B64, SRUN_B64)

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def setup_logger(verbose: bool = False) -> logging.Logger:
    logger = logging.getLogger("hit_net_guard")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    fh = RotatingFileHandler(
        LOG_PATH, maxBytes=512 * 1024, backupCount=2, encoding="utf-8"
    )
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    if sys.stdout and hasattr(sys.stdout, "write"):
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(sh)
    return logger


def load_config() -> dict:
    default_cfg = {
        "portal_url": "https://wp.hit.edu.cn",
        "ac_id": "27",
        "wifi_ssid": "HIT-WLAN",
        "wifi_interface": "WLAN",
        "username": "",
        "password": "",
        "check_timeout": 8,
        "retry_count": 3,
    }
    if not CONFIG_PATH.exists():
        save_config(default_cfg)
        return default_cfg
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)
    default_cfg.update(data)
    return default_cfg


def save_config(cfg: dict) -> None:
    with CONFIG_PATH.open("w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def build_direct_opener() -> urllib.request.OpenerDirector:
    """构造完全绕过系统代理的 HTTP Opener，避免 Clash/代理开启时无法访问校内认证页。"""
    ctx = ssl.create_default_context()
    # 校园网内网证书在部分机器上可能存在校内根证书链差异，必要时允许回退
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=ctx),
    )


def http_get(url: str, params: dict | None = None, timeout: int = 8) -> str:
    if params:
        query = urllib.parse.urlencode(params)
        sep = "&" if "?" in url else "?"
        full_url = f"{url}{sep}{query}"
    else:
        full_url = url

    req = urllib.request.Request(
        full_url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/128.0.0.0 Safari/537.36"
            )
        },
    )
    opener = build_direct_opener()
    with opener.open(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_jsonp(text: str) -> dict:
    text = text.strip()
    m = re.match(r"^[^(]+\((.*)\)\s*;?\s*$", text, re.S)
    payload = m.group(1) if m else text
    return json.loads(payload)


# ======================== Srun4K 加密算法 (与 wp.hit.edu.cn 一致) ========================

def _s(a: str, b: bool) -> list[int]:
    c = len(a)
    v: list[int] = []
    for i in range(0, c, 4):
        val = ord(a[i])
        if i + 1 < c:
            val |= ord(a[i + 1]) << 8
        if i + 2 < c:
            val |= ord(a[i + 2]) << 16
        if i + 3 < c:
            val |= ord(a[i + 3]) << 24
        v.append(val)
    if b:
        v.append(c)
    return v


def _l(a: list[int]) -> bytes:
    out = bytearray()
    for x in a:
        out.append(x & 0xFF)
        out.append((x >> 8) & 0xFF)
        out.append((x >> 16) & 0xFF)
        out.append((x >> 24) & 0xFF)
    return bytes(out)


def xencode(msg: str, key: str) -> bytes:
    if not msg:
        return b""
    v = _s(msg, True)
    k = _s(key, False)
    while len(k) < 4:
        k.append(0)

    n = len(v) - 1
    z = v[n]
    y = v[0]
    c = 0x86014019 | 0x183639A0  # 0x9E3779B9
    q = 6 + 52 // (n + 1)
    d = 0

    while q > 0:
        q -= 1
        d = (d + c) & 0xFFFFFFFF
        e = (d >> 2) & 3
        for p in range(n):
            y = v[p + 1]
            m = (z >> 5) ^ ((y << 2) & 0xFFFFFFFF)
            m = (m + (((y >> 3) ^ ((z << 4) & 0xFFFFFFFF)) ^ (d ^ y))) & 0xFFFFFFFF
            m = (m + (k[(p & 3) ^ e] ^ z)) & 0xFFFFFFFF
            v[p] = (v[p] + m) & 0xFFFFFFFF
            z = v[p]

        y = v[0]
        p = n
        m = (z >> 5) ^ ((y << 2) & 0xFFFFFFFF)
        m = (m + (((y >> 3) ^ ((z << 4) & 0xFFFFFFFF)) ^ (d ^ y))) & 0xFFFFFFFF
        m = (m + (k[(p & 3) ^ e] ^ z)) & 0xFFFFFFFF
        v[n] = (v[n] + m) & 0xFFFFFFFF
        z = v[n]

    return _l(v)


def srun_base64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii").translate(B64_TRANS)


def make_srun_info(username: str, password: str, ip: str, ac_id: str, token: str) -> str:
    payload = {
        "username": username,
        "password": password,
        "ip": ip,
        "acid": str(ac_id),
        "enc_ver": SRUN_ENC_VER,
    }
    json_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    return "{SRBX1}" + srun_base64(xencode(json_str, token))


def make_hmd5(password: str, token: str) -> str:
    return hmac.new(token.encode("utf-8"), password.encode("utf-8"), hashlib.md5).hexdigest()


def make_chksum(
    token: str,
    username: str,
    hmd5: str,
    ac_id: str,
    ip: str,
    info_str: str,
) -> str:
    chkstr = (
        f"{token}{username}"
        f"{token}{hmd5}"
        f"{token}{ac_id}"
        f"{token}{ip}"
        f"{token}{SRUN_N}"
        f"{token}{SRUN_TYPE}"
        f"{token}{info_str}"
    )
    return hashlib.sha1(chkstr.encode("utf-8")).hexdigest()


# ======================== Windows Wi-Fi 检测与重连 ========================

def run_netsh(args: list[str], timeout: int = 10) -> tuple[int, str]:
    proc = subprocess.run(
        ["netsh", *args],
        capture_output=True,
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )
    for enc in ("gbk", "utf-8", "mbcs"):
        try:
            out = (proc.stdout + proc.stderr).decode(enc)
            return proc.returncode, out
        except UnicodeDecodeError:
            continue
    return proc.returncode, (proc.stdout + proc.stderr).decode("utf-8", errors="ignore")


def get_wifi_status() -> tuple[bool, str]:
    """返回 (是否已连接, 当前SSID)"""
    if os.name != "nt":
        return True, ""
    code, out = run_netsh(["wlan", "show", "interfaces"])
    if code != 0:
        return False, ""
    connected = bool(re.search(r"(State|状态)\s*:\s*(connected|已连接)", out, re.I))
    ssid_match = re.search(r"^\s*SSID\s*:\s*(.+?)\s*$", out, re.M)
    ssid = ssid_match.group(1).strip() if ssid_match else ""
    return connected, ssid


def ensure_wifi_connected(cfg: dict, logger: logging.Logger) -> bool:
    if os.name != "nt":
        return True
    target_ssid = cfg.get("wifi_ssid", "HIT-WLAN")
    iface = cfg.get("wifi_interface", "WLAN")

    connected, cur_ssid = get_wifi_status()
    if connected and (not target_ssid or cur_ssid == target_ssid):
        return True

    logger.info("检测到 Wi-Fi 未连接到 %s (当前状态: connected=%s, ssid=%r)，尝试重连...", target_ssid, connected, cur_ssid)
    cmd = ["wlan", "connect", f"name={target_ssid}"]
    if iface:
        cmd.append(f"interface={iface}")

    for attempt in range(15):
        if attempt % 5 == 0:
            code, out = run_netsh(cmd)
            if code != 0:
                logger.warning("netsh 连接命令返回非零(%d): %s", code, out.strip())
        time.sleep(2)
        connected, cur_ssid = get_wifi_status()
        if connected and (not target_ssid or cur_ssid == target_ssid):
            logger.info("Wi-Fi 已成功连接到 %s", cur_ssid)
            time.sleep(3)  # 等待 DHCP 获取 IP
            return True
    logger.error("等待 Wi-Fi 连接到 %s 超时", target_ssid)
    return False


# ======================== 校园网状态查询与登录 ========================

def get_online_info(portal_url: str, timeout: int = 8) -> dict | None:
    cb = f"jQuery1124{int(time.time() * 1000)}"
    try:
        raw = http_get(
            f"{portal_url.rstrip('/')}/cgi-bin/rad_user_info",
            {"callback": cb, "_": int(time.time() * 1000)},
            timeout=timeout,
        )
        return parse_jsonp(raw)
    except Exception:
        return None


def detect_portal_params(portal_url: str, default_ac_id: str, timeout: int = 8) -> tuple[str, str]:
    """尝试从认证页提取当前 ac_id 和 user_ip，失败则回退到默认值。"""
    ac_id = str(default_ac_id or "27")
    ip = ""
    try:
        html = http_get(
            f"{portal_url.rstrip('/')}/srun_portal_pc",
            {"ac_id": ac_id, "theme": "hit"},
            timeout=timeout,
        )
        m_ac = re.search(r'id="ac_id"\s+value="([^"]*)"', html)
        if m_ac and m_ac.group(1).strip():
            ac_id = m_ac.group(1).strip()
        m_ip = re.search(r'id="user_ip"\s+value="([^"]*)"', html)
        if m_ip and m_ip.group(1).strip():
            ip = m_ip.group(1).strip()
    except Exception:
        pass
    return ac_id, ip


def srun_login(cfg: dict, logger: logging.Logger) -> bool:
    portal_url = cfg["portal_url"].rstrip("/")
    username = cfg.get("username", "").strip()
    password = cfg.get("password", "")
    timeout = int(cfg.get("check_timeout", 8))

    if not username or not password:
        logger.error("未配置校园网账号或密码！请先运行 1_配置账号密码.bat 进行配置。")
        return False

    ac_id, detected_ip = detect_portal_params(portal_url, cfg.get("ac_id", "27"), timeout)

    # 第 1 步：获取动态 challenge token
    ts = int(time.time() * 1000)
    cb = f"jQuery1124{ts}"
    ch_raw = http_get(
        f"{portal_url}/cgi-bin/get_challenge",
        {
            "callback": cb,
            "username": username,
            "ip": detected_ip,
            "_": ts,
        },
        timeout=timeout,
    )
    ch_data = parse_jsonp(ch_raw)
    if ch_data.get("error") != "ok":
        logger.error("获取 challenge 失败: %s", ch_data)
        return False

    token = ch_data["challenge"]
    client_ip = detected_ip or ch_data.get("client_ip", "")
    if not client_ip:
        logger.error("未能获取到本机校园网 IP: %s", ch_data)
        return False

    # 第 2 步：按深澜协议构造加密参数
    info_str = make_srun_info(username, password, client_ip, ac_id, token)
    hmd5 = make_hmd5(password, token)
    chksum = make_chksum(token, username, hmd5, ac_id, client_ip, info_str)

    # 第 3 步：发起认证请求
    ts2 = int(time.time() * 1000)
    cb2 = f"jQuery1124{ts2}"
    params = {
        "callback": cb2,
        "action": "login",
        "username": username,
        "password": f"{{MD5}}{hmd5}",
        "ac_id": ac_id,
        "ip": client_ip,
        "chksum": chksum,
        "info": info_str,
        "n": SRUN_N,
        "type": SRUN_TYPE,
        "os": "Windows 10",
        "name": "Windows",
        "double_stack": 0,
        "_": ts2,
    }
    resp_raw = http_get(f"{portal_url}/cgi-bin/srun_portal", params, timeout=timeout)
    resp = parse_jsonp(resp_raw)

    if resp.get("error") == "ok":
        suc_msg = resp.get("suc_msg", "")
        if suc_msg == "ip_already_online_error":
            logger.info("该 IP (%s) 已处于在线状态。", client_ip)
            return True
        logger.info("校园网认证成功！账号=%s, IP=%s, ac_id=%s", username, client_ip, ac_id)
        return True

    err_msg = resp.get("error_msg") or resp.get("ploy_msg") or resp.get("error")
    logger.error("校园网认证失败: ecode=%s, msg=%s", resp.get("ecode"), err_msg)
    return False


def format_bytes(num: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if num < 1024:
            return f"{num:.2f} {unit}"
        num /= 1024
    return f"{num:.2f} PB"


def cmd_setup() -> int:
    cfg = load_config()
    print("=== 哈工大校园网自动重连守护 - 本地账号配置 ===")
    print(f"配置文件位置: {CONFIG_PATH}")
    print("提示：账号密码仅保存在本机配置文件中，不会上传到任何第三方服务器。\n")

    cur_user = cfg.get("username", "")
    user_in = input(f"请输入校园网学号/账号 [当前: {cur_user or '未设置'}，直接回车保持不变]: ").strip()
    if user_in:
        cfg["username"] = user_in

    pwd_in = getpass.getpass("请输入校园网密码（输入时不会显示字符，直接回车保持不变）: ")
    if pwd_in:
        cfg["password"] = pwd_in

    cur_ssid = cfg.get("wifi_ssid", "HIT-WLAN")
    ssid_in = input(f"Wi-Fi 名称 [默认 {cur_ssid}，直接回车保持不变]: ").strip()
    if ssid_in:
        cfg["wifi_ssid"] = ssid_in

    save_config(cfg)
    print("\n配置已保存！")
    if not cfg.get("username") or not cfg.get("password"):
        print("警告：账号或密码仍为空，自动认证无法生效。")
        return 1
    return 0


def cmd_status(cfg: dict) -> int:
    connected, ssid = get_wifi_status()
    print(f"Wi-Fi 状态: {'已连接' if connected else '未连接'} (SSID: {ssid or '无'})")
    info = get_online_info(cfg["portal_url"], int(cfg.get("check_timeout", 8)))
    if not info:
        print("校园网接口: 无法访问 wp.hit.edu.cn（可能 Wi-Fi 断开或未连入校园网）")
        return 1
    if info.get("error") == "ok" and info.get("user_name"):
        print("校园网状态: 已在线")
        print(f"  登录账号: {info.get('user_name')}")
        print(f"  在线 IP : {info.get('online_ip')}")
        print(f"  套餐类型: {info.get('products_name')}")
        print(f"  已用流量: {format_bytes(int(info.get('sum_bytes', 0)))}")
        print(f"  账户余额: {info.get('user_balance')} 元")
        print(f"  在线终端: {info.get('online_device_total')} 台")
        return 0
    print(f"校园网状态: 未登录 ({info.get('error', 'unknown')})")
    return 1


def cmd_check_and_reconnect(cfg: dict, logger: logging.Logger, force_login: bool = False) -> int:
    if not ensure_wifi_connected(cfg, logger):
        return 1

    timeout = int(cfg.get("check_timeout", 8))
    if not force_login:
        info = get_online_info(cfg["portal_url"], timeout)
        if info and info.get("error") == "ok" and info.get("user_name"):
            # 正常在线时不刷屏，仅调试模式输出
            logger.debug("当前在线: user=%s, ip=%s", info.get("user_name"), info.get("online_ip"))
            return 0
        logger.info("检测到校园网离线 (%s)，准备自动认证...", info.get("error") if info else "接口无响应")

    retries = max(1, int(cfg.get("retry_count", 3)))
    for attempt in range(1, retries + 1):
        try:
            if srun_login(cfg, logger):
                return 0
        except Exception as exc:
            logger.warning("第 %d/%d 次认证异常: %s", attempt, retries, exc)
        if attempt < retries:
            time.sleep(3)

    logger.error("连续 %d 次尝试认证均失败。", retries)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="HIT 校园网断网自动重连与认证守护")
    parser.add_argument("--setup", action="store_true", help="交互式配置账号和密码")
    parser.add_argument("--status", action="store_true", help="查看当前 Wi-Fi 和校园网在线状态")
    parser.add_argument("--force-login", action="store_true", help="强制执行一次认证登录")
    parser.add_argument("--verbose", action="store_true", help="输出详细日志")
    args = parser.parse_args()

    if args.setup:
        return cmd_setup()

    cfg = load_config()
    if args.status:
        return cmd_status(cfg)

    logger = setup_logger(verbose=args.verbose)
    return cmd_check_and_reconnect(cfg, logger, force_login=args.force_login)


if __name__ == "__main__":
    sys.exit(main())
