import re
from collections import Counter

IP_RE = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")
HTTP_STATUS_RE = re.compile(r'"\s+(\d{3})\s')

# "Invalid user" is deliberately not counted: sshd also logs a "Failed password"
# line for the same attempt, so counting both would double the total.
SSH_FAIL = ("failed password", "failed publickey", "authentication failure")
SSH_OK = ("accepted password", "accepted publickey", "accepted keyboard-interactive")
TRAVERSAL = ("../", "..\\", "%2e%2e", "%252e%252e")


def analyze_log_file(content: str) -> dict:
    lines = [line for line in content.splitlines() if line.strip()]

    failed_logins = 0
    successful_logins_after_failures = 0
    path_traversals = 0
    suspicious_ips = Counter()
    failures_by_ip = Counter()

    for line in lines:
        lower = line.lower()
        m = IP_RE.search(line)
        ip = m.group(1) if m else None
        status_m = HTTP_STATUS_RE.search(line)
        status = status_m.group(1) if status_m else None

        is_failure = (
            any(x in lower for x in SSH_FAIL)
            or status == "401"
            or "401 unauthorized" in lower
        )
        is_success = any(x in lower for x in SSH_OK) or (
            "login" in lower and (status in ("200", "302") or "200 ok" in lower)
        )

        if is_failure:
            failed_logins += 1
            if ip:
                failures_by_ip[ip] += 1
                suspicious_ips[ip] += 1

        if any(x in lower for x in TRAVERSAL):
            path_traversals += 1
            if ip:
                suspicious_ips[ip] += 1

        if is_success and ip:
            if failures_by_ip[ip] >= 3:
                successful_logins_after_failures += 1
                suspicious_ips[ip] += 5
            failures_by_ip[ip] = 0

    return {
        "total_lines": len(lines),
        "failed_logins": failed_logins,
        "path_traversals": path_traversals,
        "successful_logins_after_failures": successful_logins_after_failures,
        "top_attacking_ips": suspicious_ips.most_common(5),
    }
