import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

USERNAME = "wahmed3900"
TOKEN = os.environ["GITHUB_TOKEN"]
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json", "User-Agent": "profile-stats-generator"}


def get_json(url, *, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode())


now = datetime.now(timezone.utc)
period_start = (now - timedelta(days=365)).isoformat()
query = """
query($username: String!, $from: DateTime!, $after: String) {
  user(login: $username) {
    repositories(first: 100, after: $after, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name }
          }
        }
      }
      pageInfo {
        endCursor
        hasNextPage
      }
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
      totalRepositoriesWithContributedCommits
    }
  }
}
"""
repositories = []
user = None
cursor = None
while True:
    body = {
        "query": query,
        "variables": {"username": USERNAME, "from": period_start, "after": cursor},
    }
    result = get_json("https://api.github.com/graphql", body=body)
    if "errors" in result:
        raise RuntimeError(result["errors"])
    page_user = result["data"]["user"]
    if page_user is None:
        raise RuntimeError(f"GitHub user not found: {USERNAME}")
    if user is None:
        user = page_user
    connection = page_user["repositories"]
    repositories.extend(connection["nodes"])
    if not connection["pageInfo"]["hasNextPage"]:
        break
    cursor = connection["pageInfo"]["endCursor"]

collection = user["contributionsCollection"]
calendar = collection["contributionCalendar"]
days = [day for week in calendar["weeks"] for day in week["contributionDays"]]

star_count = sum(repository["stargazerCount"] for repository in repositories)
language_totals = {}
for repository in repositories:
    for edge in repository["languages"]["edges"]:
        language = edge["node"]["name"]
        language_totals[language] = language_totals.get(language, 0) + edge["size"]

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

language_colors = {
    "CSS": "#563D7C",
    "HTML": "#E34C26",
    "JavaScript": "#F1E05A",
    "Python": "#3572A5",
    "Shell": "#89E051",
    "TypeScript": "#3178C6",
}
palette = ["#6F42C1", "#D73A49", "#2B7489", "#B07219", "#701516", "#F34B7D"]
top_languages = sorted(language_totals.items(), key=lambda item: (-item[1], item[0]))[:8]
total_language_bytes = sum(language_totals.values())
bar_width = 252
bar_x = 24
bar_y = 54
bar_segments = []
language_rows = []
offset = 0
for index, (language, size) in enumerate(top_languages):
    color = language_colors.get(language, palette[index % len(palette)])
    percentage = size / total_language_bytes * 100 if total_language_bytes else 0
    segment_width = bar_width * size / total_language_bytes if total_language_bytes else 0
    if segment_width:
        bar_segments.append(
            f'<rect x="{bar_x + offset:.2f}" y="{bar_y}" width="{segment_width:.2f}" height="8" fill="{color}"/>'
        )
    offset += segment_width
    column = index // 4
    row = index % 4
    x = 24 + column * 132
    y = 87 + row * 20
    name = language if len(language) <= 14 else language[:13] + "..."
    language_rows.append(
        f'<circle cx="{x + 4}" cy="{y - 4}" r="4" fill="{color}"/>'
        f'<text x="{x + 13}" y="{y}" fill="#93C5FD" font-size="9.5">{text(name)}</text>'
        f'<text x="{x + 130}" y="{y}" text-anchor="end" fill="#CBD5E1" font-size="9.5">{percentage:.2f}%</text>'
    )

if not top_languages:
    language_rows.append(
        '<text x="24" y="91" fill="#CBD5E1" font-size="11">No public language data available</text>'
    )

languages_svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="300" height="190" viewBox="0 0 300 190" role="img" aria-label="Most used languages for {USERNAME}">
  <rect width="300" height="190" rx="8" fill="#191B27"/>
  <text x="24" y="34" fill="#70A5FD" font-family="Segoe UI, sans-serif" font-size="17" font-weight="700">Most Used Languages</text>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_width}" height="8" rx="4" fill="#303849"/>
  {''.join(bar_segments)}
  <g font-family="Segoe UI, sans-serif">{''.join(language_rows)}</g>
</svg>
'''

stats_rows = [
    ("Total Stars Earned", star_count),
    ("Total Commits", collection["totalCommitContributions"]),
    ("Total PRs", collection["totalPullRequestContributions"]),
    ("Total Issues", collection["totalIssueContributions"]),
    ("Contributed to (last year)", collection["totalRepositoriesWithContributedCommits"]),
]
stats_text = []
for index, (label, value) in enumerate(stats_rows):
    y = 68 + index * 24
    stats_text.append(
        f'<circle cx="27" cy="{y - 4}" r="4" fill="#58A6FF"/>'
        f'<text x="40" y="{y}" fill="#CBD5E1" font-size="12" font-weight="600">{text(label)}</text>'
        f'<text x="264" y="{y}" text-anchor="end" fill="#CBD5E1" font-size="12" font-weight="700">{text(value)}</text>'
    )

ring_radius = 35
ring_circumference = 2 * 3.14159 * ring_radius
ring_progress = min(calendar["totalContributions"] / 500, 1) * ring_circumference
stats_svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="470" height="190" viewBox="0 0 470 190" role="img" aria-label="GitHub statistics for {USERNAME}">
  <rect width="470" height="190" rx="8" fill="#0B1220"/>
  <text x="24" y="34" fill="#38BDF8" font-family="Segoe UI, sans-serif" font-size="17" font-weight="700">My GitHub Statistics</text>
  <g font-family="Segoe UI, sans-serif">{''.join(stats_text)}</g>
  <circle cx="394" cy="105" r="{ring_radius}" fill="none" stroke="#1E3A6B" stroke-width="6"/>
  <circle cx="394" cy="105" r="{ring_radius}" fill="none" stroke="#3B82F6" stroke-width="6" stroke-linecap="round" stroke-dasharray="{ring_progress:.2f} {ring_circumference:.2f}" transform="rotate(-90 394 105)"/>
  <text x="394" y="111" text-anchor="middle" fill="#CBD5E1" font-family="Segoe UI, sans-serif" font-size="17" font-weight="700">{text(grade)}</text>
</svg>
'''

with open("profile/top-langs.svg", "w", encoding="utf-8") as file:
    file.write(languages_svg)
with open("profile/stats.svg", "w", encoding="utf-8") as file:
    file.write(stats_svg)
