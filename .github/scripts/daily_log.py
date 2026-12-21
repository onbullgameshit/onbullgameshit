"""Daily log bot: refreshes the log section in README.md and appends one line per day to log/<year>.md."""
import datetime
import json
import os
import pathlib
import re
import urllib.request

OWNER = os.environ["OWNER"]
TOKEN = os.environ.get("GH_TOKEN", "")
WIB = datetime.timezone(datetime.timedelta(hours=7))
START, END = "<!-- DAILY-LOG:START -->", "<!-- DAILY-LOG:END -->"


def get(url):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "daily-log-bot"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers)) as r:
        return json.load(r)


def describe(e):
    repo, kind, p = e["repo"]["name"], e["type"], e.get("payload", {})
    if kind == "PushEvent":
        return f"Pushed to `{repo}`"
    if kind == "CreateEvent":
        return f"Created {p.get('ref_type', 'something')} in `{repo}`"
    if kind == "DeleteEvent":
        return f"Deleted {p.get('ref_type', 'something')} in `{repo}`"
    if kind == "WatchEvent":
        return f"Starred `{repo}`"
    if kind == "ForkEvent":
        return f"Forked `{repo}`"
    if kind == "IssuesEvent":
        return f"{p.get('action', 'updated').capitalize()} an issue in `{repo}`"
    if kind == "PullRequestEvent":
        return f"{p.get('action', 'updated').capitalize()} a pull request in `{repo}`"
    if kind == "ReleaseEvent":
        return f"Published a release in `{repo}`"
    return f"{kind.replace('Event', '')} in `{repo}`"


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


now = datetime.datetime.now(WIB)
today = now.strftime("%Y-%m-%d")
user = get(f"https://api.github.com/users/{OWNER}")
events = get(f"https://api.github.com/users/{OWNER}/events/public?per_page=50")

day_ago = now - datetime.timedelta(days=1)
recent_count = 0
lines, seen = [], set()
for e in events:
    when = datetime.datetime.fromisoformat(e["created_at"].replace("Z", "+00:00")).astimezone(WIB)
    if when >= day_ago:
        recent_count += 1
    text = f"`{when:%Y-%m-%d}` {describe(e)}"
    if text not in seen:
        seen.add(text)
        lines.append(f"- {text}")
    if len(lines) == 5:
        break

summary = (
    f"**{today}** &nbsp;·&nbsp; {plural(user['public_repos'], 'public repo')}"
    f" &nbsp;·&nbsp; {plural(recent_count, 'public event')} in the last 24h"
)
block = "\n".join([
    START,
    summary,
    "",
    *(lines or ["- No public activity yet."]),
    "",
    f"<sub>Updated {now:%Y-%m-%d %H:%M} WIB by github-actions[bot]. Full history in [log/](log/).</sub>",
    END,
])

readme = pathlib.Path("README.md")
text = readme.read_text()
if START in text and END in text:
    text = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S)
    readme.write_text(text)

log = pathlib.Path("log") / f"{now:%Y}.md"
log.parent.mkdir(exist_ok=True)
if not log.exists():
    log.write_text(f"# Daily log {now:%Y}\n\n")
entry = f"- {today} · {plural(user['public_repos'], 'public repo')} · {plural(recent_count, 'public event')} in the last 24h\n"
if f"- {today} " not in log.read_text():
    with log.open("a") as f:
        f.write(entry)
print(summary)
