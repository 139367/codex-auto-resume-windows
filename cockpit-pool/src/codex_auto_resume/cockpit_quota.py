# -*- coding: utf-8 -*-
"""Cockpit Tools 账号池额度数据源 (新增模块, 纯标准库, Python 3.8+)。

通过 Cockpit 本机 automation WebSocket 查询 API Service 账号池额度:
  - 读 ~/.cockpit_tools/server.json 的 ws_port / auth_token (只连 127.0.0.1,
    令牌只进内存, 不落盘、不打印)
  - operation=api_members 列池成员
  - operation=quota platform=codex refresh=true 逐成员查额度
    返回 data.quota.data.{hourly,weekly}.{remainingPercent,resetAt,windowMinutes}

池级判定: 任一未暂停成员, 其存在的窗口剩余都 >0, 即池可用。
全池堵死时, 最早可用时刻 = 各成员"阻塞窗口重置时刻最大值"的最小值。

对外接口与 daemon.LiveQuota 对齐: read(now) -> QuotaSnapshot | None,
snapshot.source == "cockpit"。可用时快照取可用成员的窗口 (used<100);
不可用时取最早恢复成员的窗口, 使 quota_available/hint_reset_at 语义成立。
"""
from __future__ import annotations

import base64
import json
import os
import socket
import struct
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:  # 集成进原项目后走相对导入; 独立测试时用本地替身
    from .quota import QuotaSnapshot, QuotaWindow
except Exception:  # pragma: no cover
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class QuotaWindow:  # type: ignore[no-redef]
        used_percent: Optional[float] = None
        resets_at: Optional[int] = None
        window_minutes: Optional[int] = None

    @dataclass(frozen=True)
    class QuotaSnapshot:  # type: ignore[no-redef]
        primary: Optional[QuotaWindow] = None
        secondary: Optional[QuotaWindow] = None
        ordinary_usage_allowed: Optional[bool] = None
        rate_limit_reached_type: Optional[str] = None
        spend_control_reached: Optional[bool] = None
        plan_type: Optional[str] = None
        reset_credit_count: Optional[int] = None
        reset_credit_id: Optional[str] = None
        source: str = ""
        fetched_at: float = 0.0


def default_cockpit_dir() -> Path:
    raw = os.environ.get("COCKPIT_TOOLS_DIR", "").strip()
    return Path(raw).expanduser() if raw else Path.home() / ".cockpit_tools"


# ---------------------------------------------------------------- WS 客户端
class _WS(object):
    """最小 WebSocket 客户端 (已在用户机器实测的同款实现)。"""

    def __init__(self, port: int, timeout: float = 30.0):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = ("GET / HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\n"
               "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
               "Sec-WebSocket-Version: 13\r\n\r\n" % (port, key))
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("cockpit ws handshake closed")
            buf += chunk
        if b"101" not in buf.split(b"\r\n")[0]:
            raise RuntimeError("cockpit ws handshake failed")
        self.buf = buf.split(b"\r\n\r\n", 1)[1]

    def send(self, text: str) -> None:
        data = text.encode("utf-8")
        mask = os.urandom(4)
        n = len(data)
        if n < 126:
            head = bytes([0x81, 0x80 | n])
        elif n < 65536:
            head = bytes([0x81, 0x80 | 126]) + struct.pack(">H", n)
        else:
            head = bytes([0x81, 0x80 | 127]) + struct.pack(">Q", n)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(head + mask + masked)

    def _read(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("cockpit ws closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def recv(self) -> str:
        payload = b""
        while True:
            b0, b1 = self._read(2)
            fin, op = b0 & 0x80, b0 & 0x0F
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            if b1 & 0x80:
                self._read(4)
            data = self._read(n) if n else b""
            if op == 9:  # ping, 忽略 (服务端不强制 pong 时限内回复)
                continue
            payload += data
            if fin:
                return payload.decode("utf-8", errors="replace")

    def close(self) -> None:
        try:
            self.sock.close()
        except Exception:
            pass


class CockpitAutomation(object):
    """每次调用重读 server.json 并新建连接 (Cockpit 重启后端口/令牌会变)。"""

    def __init__(self, cockpit_dir: Optional[Path] = None):
        self.dir = Path(cockpit_dir) if cockpit_dir else default_cockpit_dir()

    def _server(self) -> Dict[str, Any]:
        path = self.dir / "server.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        if not data.get("ws_port") or not data.get("auth_token"):
            raise RuntimeError("server.json 缺 ws_port/auth_token: %s" % path)
        return data

    def call(self, command: Dict[str, Any]) -> Any:
        server = self._server()
        ws = _WS(int(server["ws_port"]))
        try:
            rid = str(uuid.uuid4())
            ws.send(json.dumps({"type": "request.automation", "payload": {
                "version": 1, "requestId": rid,
                "authToken": server["auth_token"], "command": command}}))
            for _ in range(50):
                msg = json.loads(ws.recv())
                payload = msg.get("payload") if isinstance(msg, dict) else None
                if not isinstance(payload, dict):
                    payload = msg
                if isinstance(payload, dict) and payload.get("requestId") == rid:
                    if payload.get("status") == "error":
                        raise RuntimeError("cockpit automation error: %s %s" % (
                            payload.get("code"), payload.get("message")))
                    return payload.get("data")
            raise RuntimeError("cockpit automation: no matching reply")
        finally:
            ws.close()

    def health(self) -> Any:
        return self.call({"operation": "health"})

    def members(self) -> List[Dict[str, Any]]:
        data = self.call({"operation": "api_members"})
        items = data if isinstance(data, list) else (data or {}).get("members") or []
        out = []
        for it in items:
            if isinstance(it, dict) and (it.get("accountId") or it.get("id")):
                out.append({"account_id": str(it.get("accountId") or it.get("id")),
                            "paused": bool(it.get("paused"))})
            elif isinstance(it, str):
                out.append({"account_id": it, "paused": False})
        return out

    def quota(self, account_id: str, refresh: bool = True) -> Dict[str, Any]:
        data = self.call({"operation": "quota", "platform": "codex",
                          "accountId": account_id, "refresh": refresh})
        return parse_member_quota(data)


def _window(raw: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    remaining = raw.get("remainingPercent")
    if remaining is None:
        return None
    return {"remaining_percent": float(remaining),
            "reset_at": int(raw["resetAt"]) if raw.get("resetAt") else None,
            "window_minutes": int(raw["windowMinutes"]) if raw.get("windowMinutes") else None}


def parse_member_quota(data: Any) -> Dict[str, Any]:
    """归一化单个成员额度: {hourly: {...}|None, weekly: {...}|None}"""
    quota = {}
    if isinstance(data, dict):
        q = data.get("quota") if isinstance(data.get("quota"), dict) else {}
        quota = q.get("data") if isinstance(q.get("data"), dict) else {}
    return {"hourly": _window(quota.get("hourly")),
            "weekly": _window(quota.get("weekly"))}


def member_usable(member_quota: Dict[str, Any]) -> bool:
    windows = [w for w in (member_quota.get("hourly"), member_quota.get("weekly")) if w]
    return bool(windows) and all(w["remaining_percent"] > 0 for w in windows)


def member_ready_at(member_quota: Dict[str, Any]) -> Optional[int]:
    """该成员恢复可用的时刻: 阻塞窗口 reset 的最大值; 已可用返回 0; 无数据 None。"""
    windows = [w for w in (member_quota.get("hourly"), member_quota.get("weekly")) if w]
    if not windows:
        return None
    blocked = [w for w in windows if w["remaining_percent"] <= 0]
    if not blocked:
        return 0
    stamps = [w["reset_at"] for w in blocked if w["reset_at"]]
    return max(stamps) if len(stamps) == len(blocked) else None


def pool_status(members: List[Dict[str, Any]]) -> Dict[str, Any]:
    """members: [{account_id, paused, quota:{hourly,weekly}, error?}]
    返回 {available, earliest_reset_at, usable_member, members:[...]}"""
    usable = None
    earliest = None
    earliest_member = None
    for m in members:
        if m.get("paused") or m.get("error"):
            continue
        q = m.get("quota") or {}
        if member_usable(q):
            usable = m
            break
        ready = member_ready_at(q)
        if ready and (earliest is None or ready < earliest):
            earliest, earliest_member = ready, m
    return {"available": usable is not None,
            "earliest_reset_at": earliest,
            "usable_member": usable,
            "earliest_member": earliest_member,
            "members": members}


def _snapshot_from_member(member: Dict[str, Any], fetched_at: float) -> QuotaSnapshot:
    q = member.get("quota") or {}

    def conv(w: Optional[Dict[str, Any]]) -> Optional[QuotaWindow]:
        if not w:
            return None
        return QuotaWindow(used_percent=100.0 - w["remaining_percent"],
                           resets_at=w["reset_at"],
                           window_minutes=w["window_minutes"])

    return QuotaSnapshot(primary=conv(q.get("hourly")),
                         secondary=conv(q.get("weekly")),
                         source="cockpit", fetched_at=fetched_at)


class CockpitQuota(object):
    """与 daemon.LiveQuota 对齐的额度读取器 (cockpit 模式)。

    try_redeem 恒为 no-op: 池模式下禁止自动刷重置卡。
    """

    def __init__(self, cfg: Any = None, cockpit_dir: Optional[Path] = None):
        raw = getattr(cfg, "cockpit_dir", "") if cfg is not None else ""
        self.client = CockpitAutomation(
            Path(raw).expanduser() if raw else cockpit_dir)
        self.last_pool: Optional[Dict[str, Any]] = None
        self.last_error: str = ""

    def read(self, now: float) -> Optional[QuotaSnapshot]:
        try:
            members = []
            for m in self.client.members():
                entry = dict(m)
                if not m["paused"]:
                    try:
                        entry["quota"] = self.client.quota(m["account_id"], refresh=True)
                    except Exception as exc:  # 单成员失败不拖垮整池判定
                        entry["error"] = str(exc)
                members.append(entry)
            self.last_pool = pool_status(members)
            self.last_error = ""
            chosen = self.last_pool["usable_member"] or self.last_pool["earliest_member"]
            if chosen is None:
                return None
            return _snapshot_from_member(chosen, now)
        except Exception as exc:
            self.last_error = str(exc)
            self.last_pool = None
            return None

    def try_redeem(self, snapshot: Any, state: Any, now: float) -> Tuple[Any, str]:
        return snapshot, ""

    def close(self) -> None:
        pass
