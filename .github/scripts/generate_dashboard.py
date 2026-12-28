
import os
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone
from html import escape
from collections import Counter
from pathlib import Path

USERNAME = "madhanrajv"
TOKEN = os.environ["GITHUB_TOKEN"]

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28"
}


def api_get(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def graphql(query):
    data = json.dumps({"query": query}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=data,
        headers={**HEADERS, "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())
    if "errors" in result:
        raise RuntimeError(result["errors"])
    return result["data"]


# Actual GitHub profile information
profile = api_get(f"https://api.github.com/users/{USERNAME}")

# Actual public repositories
repos = api_get(
    f"https://api.github.com/users/{USERNAME}/repos"
    "?per_page=100&type=owner&sort=updated"
)

stars = sum(repo["stargazers_count"] for repo in repos)
forks = sum(repo["forks_count"] for repo in repos)

# Aggregate actual language bytes across repositories
language_bytes = Counter()

for repo in repos:
    if not repo.get("fork"):
        try:
            languages = api_get(repo["languages_url"])
            language_bytes.update(languages)
        except Exception as error:
            print("Language retrieval warning:", error)

total_bytes = sum(language_bytes.values())

language_rows = []
if total_bytes:
    for language, size in language_bytes.most_common(6):
        percentage = size / total_bytes * 100
        language_rows.append((language, percentage))

# Current-year contribution information
year = datetime.now(timezone.utc).year
start = f"{year}-01-01T00:00:00Z"
end = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

contributions = None

try:
    query = f"""
    {{
      user(login: "{USERNAME}") {{
        contributionsCollection(
          from: "{start}"
          to: "{end}"
        ) {{
          totalCommitContributions
          totalIssueContributions
          totalPullRequestContributions
        }}
      }}
    }}
    """

    data = graphql(query)
    contributions = data["user"]["contributionsCollection"]

    contribution_total = sum(contributions.values())

except Exception as error:
    print("Contribution data unavailable:", error)
    contribution_total = None


# Create a custom SVG dashboard
WIDTH = 1000
HEIGHT = 440

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" '
    f'width="{WIDTH}" height="{HEIGHT}" '
    f'viewBox="0 0 {WIDTH} {HEIGHT}">',
    '<rect width="100%" height="100%" rx="18" fill="#101827"/>',
    '<style>',
    'text{font-family:Arial,sans-serif}',
    '.muted{fill:#94a3b8}',
    '.white{fill:#f8fafc}',
    '.blue{fill:#70b8ff}',
    '</style>',

    '<text x="40" y="52" class="white" '
    'font-size="25" font-weight="bold">'
    'GITHUB ENGINEERING DASHBOARD</text>',

    f'<text x="40" y="80" class="muted" font-size="13">'
    f'LIVE PUBLIC PROFILE DATA · {escape(USERNAME)}'
    f'</text>'
]

# Statistic cards
cards = [
    ("PUBLIC REPOSITORIES", profile["public_repos"]),
    ("FOLLOWERS", profile["followers"]),
    ("TOTAL STARS", stars),
    ("TOTAL FORKS", forks),
]

for i, (label, value) in enumerate(cards):
    x = 40 + i * 235

    svg.extend([
        f'<rect x="{x}" y="110" width="215" height="105" '
        'rx="12" fill="#1b2a40"/>',

        f'<text x="{x + 18}" y="145" class="muted" '
        'font-size="12">{label}</text>',

        f'<text x="{x + 18}" y="185" class="blue" '
        'font-size="29" font-weight="bold">{value:,}</text>'
    ])

# Contribution section
svg.append(
    '<text x="40" y="265" class="white" '
    'font-size="19" font-weight="bold">'
    f'CONTRIBUTION SUMMARY · {year}</text>'
)

if contribution_total is not None:
    contribution_text = f"{contribution_total:,}"
    contribution_label = (
        "Commits + issues + pull requests (GitHub GraphQL)"
    )
else:
    contribution_text = "Unavailable"
    contribution_label = "Contribution data could not be retrieved"

svg.extend([
    '<rect x="40" y="285" width="420" height="115" '
    'rx="12" fill="#1b2a40"/>',

    f'<text x="65" y="335" class="blue" '
    f'font-size="32" font-weight="bold">'
    f'{contribution_text}</text>',

    f'<text x="65" y="365" class="muted" '
    f'font-size="12">{escape(contribution_label)}</text>',

    '<text x="510" y="265" class="white" '
    'font-size="19" font-weight="bold">'
    'LANGUAGE DISTRIBUTION</text>'
])

# Language bars
colors = [
    "#70b8ff", "#a78bfa", "#34d399",
    "#fbbf24", "#fb7185", "#38bdf8"
]

if language_rows:
    for i, (language, percentage) in enumerate(language_rows):
        y = 305 + i * 22
        color = colors[i % len(colors)]
        bar_width = percentage * 3.2

        svg.extend([
            f'<text x="510" y="{y}" class="white" '
            f'font-size="12">{escape(language)}</text>',

            f'<rect x="640" y="{y - 11}" width="260" '
            'height="9" rx="4" fill="#26364c"/>',

            f'<rect x="640" y="{y - 11}" '
            f'width="{min(bar_width, 260):.2f}" '
            f'height="9" rx="4" fill="{color}"/>',

            f'<text x="920" y="{y}" class="muted" '
            f'font-size="11">{percentage:.1f}%</text>'
        ])
else:
    svg.append(
        '<text x="510" y="305" class="muted" '
        'font-size="13">No language data available yet.</text>'
    )

svg.extend([
    '<line x1="40" y1="415" x2="960" y2="415" '
    'stroke="#344258"/>',

    '<text x="40" y="432" class="muted" '
    'font-size="10">SOURCE: GITHUB REST API + GRAPHQL API</text>',

    '<text x="960" y="432" text-anchor="end" '
    'class="muted" font-size="10">'
    f'UPDATED {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}'
    '</text>',

    '</svg>'
])

Path("assets").mkdir(exist_ok=True)
Path("assets/github-dashboard.svg").write_text(
    "\n".join(svg),
    encoding="utf-8"
)

print("Dashboard generated successfully.")
