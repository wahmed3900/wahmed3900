import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone

USERNAME = "wahmed3900"
TOKEN = os.environ["GITHUB_TOKEN"]
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json", "User-Agent": "profile-stats-generator"}


def get_json(url, *, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode())


now = datetime.now(timezone.utc)
year_start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
query = """
query($username: String!, $from: DateTime!) {
  user(login: $username) {
    repositories(first: 100, ownerAffiliations: OWNER) {
      totalCount
    }
    followers { totalCount }
    contributionsCollection(from: $from) {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
    }
  }
}
"""
body = {"query": query, "variables": {"username": USERNAME, "from": year_start}}
result = get_json("https://api.github.com/graphql", body=body)
if "errors" in result:
    raise RuntimeError(result["errors"])

user = result["data"]["user"]
collection = user["contributionsCollection"]
calendar = collection["contributionCalendar"]
days = [day for week in calendar["weeks"] for day in week["contributionDays"]]

star_count = 0
page = 1
while page <= 10:
    repos = get_json(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&page={page}&sort=updated")
    if not repos:
        break
    star_count += sum(repo["stargazers_count"] for repo in repos)
    if len(repos) < 100:
        break
    page += 1

current_week = sum(day["contributionCount"] for day in days[-7:])
previous_days = days[-14:-7]
previous_week = sum(day["contributionCount"] for day in previous_days)
trend = current_week - previous_week
if trend > 0:
    trend_text = f"+{trend}"
elif trend < 0:
    trend_text = str(trend)
else:
    trend_text = "0"

active_days = [day for day in days if day["contributionCount"] > 0]
average = calendar["totalContributions"] / max(len(days), 1)
active_day = max(days, key=lambda day: day["contributionCount"])["date"]
try:
    active_day = datetime.strptime(active_day, "%Y-%m-%d").strftime("%A")
except ValueError:
    active_day = "—"

streak = 0
for day in reversed(days):
    if day["contributionCount"] > 0:
        streak += 1
    else:
        break

contributions = calendar["totalContributions"]
if contributions >= 1000:
    grade = "A+"
elif contributions >= 500:
    grade = "A"
elif contributions >= 250:
    grade = "B+"
elif contributions >= 100:
    grade = "B"
else:
    grade = "C"


def text(value):
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

rows = [
    ("Total Stars", star_count),
    ("Commits", collection["totalCommitContributions"]),
    ("Pull Requests", collection["totalPullRequestContributions"]),
    ("Issues", collection["totalIssueContributions"]),
    ("Public Repositories", user["repositories"]["totalCount"]),
    ("Followers", user["followers"]["totalCount"]),
]

week_values = [day["contributionCount"] for day in days[-14:]]
max_week = max(week_values or [1])
bar_width = 7
bar_gap = 4
bars = []
for index, count in enumerate(week_values):
    height = max(3, round(count / max(max_week, 1) * 38))
    x = 35 + index * (bar_width + bar_gap)
    y = 248 - height
    bars.append(f'<rect x="{x}" y="{y}" width="{bar_width}" height="{height}" rx="2" fill="#60A5FA"/>')

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="520" height="300" viewBox="0 0 520 300" role="img" aria-label="Detailed GitHub statistics for {USERNAME}">
  <rect width="520" height="300" rx="8" fill="#0B1220" stroke="#1E293B"/>
  <text x="24" y="38" fill="#38BDF8" font-family="Segoe UI, sans-serif" font-size="18" font-weight="700">{USERNAME} · GitHub Activity</text>
  <g fill="#CBD5E1" font-family="Segoe UI, sans-serif" font-size="13">
'''
for index, (label, value) in enumerate(rows):
    column = index // 3
    row = index % 3
    x = 24 + column * 240
    y = 78 + row * 38
    svg += f'    <text x="{x}" y="{y}" fill="#94A3B8">{text(label)}</text><text x="{x + 175}" y="{y}" text-anchor="end" font-weight="700" fill="#F8FAFC">{text(value)}</text>\n'

svg += f'''  </g>
  <line x1="24" y1="205" x2="496" y2="205" stroke="#1E293B"/>
  <text x="24" y="224" fill="#94A3B8" font-family="Segoe UI, sans-serif" font-size="12">Last 14 days</text>
  {''.join(bars)}
  <g font-family="Segoe UI, sans-serif">
    <text x="220" y="224" fill="#94A3B8" font-size="12">This week</text><text x="220" y="244" fill="#F8FAFC" font-size="16" font-weight="700">{current_week}</text>
    <text x="300" y="224" fill="#94A3B8" font-size="12">Weekly trend</text><text x="300" y="244" fill="#22C55E" font-size="16" font-weight="700">{trend_text}</text>
    <text x="390" y="224" fill="#94A3B8" font-size="12">Avg / day</text><text x="390" y="244" fill="#F8FAFC" font-size="16" font-weight="700">{average:.1f}</text>
  </g>
  <g font-family="Segoe UI, sans-serif">
    <text x="24" y="276" fill="#94A3B8" font-size="12">Active day</text><text x="24" y="293" fill="#F8FAFC" font-size="14" font-weight="700">{text(active_day)}</text>
    <text x="220" y="276" fill="#94A3B8" font-size="12">Current streak</text><text x="220" y="293" fill="#F8FAFC" font-size="14" font-weight="700">{streak} days</text>
    <text x="390" y="276" fill="#94A3B8" font-size="12">Activity grade</text><text x="390" y="293" fill="#38BDF8" font-size="18" font-weight="800">{grade}</text>
  </g>
</svg>
'''

os.makedirs("profile", exist_ok=True)
with open("profile/stats-detailed.svg", "w", encoding="utf-8") as file:
    file.write(svg)
