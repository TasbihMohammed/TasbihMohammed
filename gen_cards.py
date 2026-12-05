import json, math, os, urllib.request
from datetime import date, timedelta

USER = os.environ.get("GH_USER", "TasbihMohammed")
TOKEN = os.environ.get("GH_TOKEN")
OUT = "cards"
BG, BORDER, TITLE, TEXT = "#FFF0F5", "#F8C8DC", "#C2547F", "#8E4162"
PALETTE = ["#C2547F", "#E88DB0", "#F4A6C3", "#F8C8DC", "#B07A92"]
FONT = "'Segoe UI',Helvetica,Arial,sans-serif"
W, H = 300, 180


def call(url, payload=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode() if payload else None,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "pink-cards"},
    )
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def get_repos():
    repos, page = [], 1
    while True:
        chunk = call(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}")
        repos += chunk
        if len(chunk) < 100:
            return [r for r in repos if not r["fork"]]
        page += 1


def get_contrib():
    q = """query($l:String!){user(login:$l){
      contributionsCollection{totalCommitContributions
        contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
    d = call("https://api.github.com/graphql", {"query": q, "variables": {"l": USER}})
    c = d["data"]["user"]["contributionsCollection"]
    days = [x for w in c["contributionCalendar"]["weeks"] for x in w["contributionDays"]]
    days = [x for x in days if x["date"] <= date.today().isoformat()]
    counts = [x["contributionCount"] for x in days]
    longest = run = 0
    for n in counts:
        run = run + 1 if n else 0
        longest = max(longest, run)
    cur, i = 0, len(counts) - 1
    if i >= 0 and counts[i] == 0:
        i -= 1
    while i >= 0 and counts[i]:
        cur += 1
        i -= 1
    return c["contributionCalendar"]["totalContributions"], c["totalCommitContributions"], cur, longest


def card(title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'<rect x="1.5" y="1.5" width="{W-3}" height="{H-3}" rx="20" fill="{BG}" stroke="{BORDER}" stroke-width="3"/>'
            f'<text x="22" y="34" font-family="{FONT}" font-size="16" font-weight="700" fill="{TITLE}">{title}</text>'
            f'{body}</svg>')


def goal(v):
    for g in (10, 25, 50, 100, 150, 200, 300, 500, 1000, 2000, 5000):
        if v < g:
            return g
    return v * 2


def rings(title, items):
    body, r = "", 28
    c = 2 * math.pi * r
    for i, (label, v) in enumerate(items):
        x, y = 55 + i * 95, 98
        pct = min(v / goal(v), 1) if v else 0
        body += (f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{BORDER}" stroke-width="8" opacity=".6"/>'
                 f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{PALETTE[1]}" stroke-width="8" stroke-linecap="round" '
                 f'stroke-dasharray="{c*pct:.1f} {c:.1f}" transform="rotate(-90 {x} {y})"/>'
                 f'<text x="{x}" y="{y+6}" text-anchor="middle" font-family="{FONT}" font-size="17" font-weight="700" fill="{TEXT}">{v}</text>'
                 f'<text x="{x}" y="{y+52}" text-anchor="middle" font-family="{FONT}" font-size="11.5" fill="{TITLE}">{label}</text>')
    return card(title, body)


def donut(langs):
    top = langs[:5]
    total = sum(n for _, n in top) or 1
    r, cx, cy = 42, 212, 105
    c = 2 * math.pi * r
    body = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{BORDER}" stroke-width="18" opacity=".5"/>'
    off = 0
    for i, (name, n) in enumerate(top):
        seg = c * n / total
        body += (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{PALETTE[i]}" stroke-width="18" '
                 f'stroke-dasharray="{seg:.1f} {c:.1f}" stroke-dashoffset="{-off:.1f}" transform="rotate(-90 {cx} {cy})"/>')
        off += seg
        y = 68 + i * 21
        body += (f'<circle cx="30" cy="{y-4}" r="5" fill="{PALETTE[i]}"/>'
                 f'<text x="42" y="{y}" font-family="{FONT}" font-size="12" fill="{TEXT}">{name} ({n})</text>')
    return card("Languages by repo", body)


def main():
    os.makedirs(OUT, exist_ok=True)
    repos = get_repos()
    counts = {}
    for r in repos:
        if r["language"]:
            name = "Jupyter" if r["language"] == "Jupyter Notebook" else r["language"]
            counts[name] = counts.get(name, 0) + 1
    langs = sorted(counts.items(), key=lambda x: -x[1])
    stars = sum(r["stargazers_count"] for r in repos)
    try:
        followers = call(f"https://api.github.com/users/{USER}")["followers"]
    except Exception as e:
        print("followers skipped:", e)
        followers = 0
    open(f"{OUT}/languages.svg", "w").write(donut(langs))
    open(f"{OUT}/overview.svg", "w").write(rings("Overview", [("Repos", len(repos)), ("Stars", stars), ("Followers", followers)]))
    try:
        total, commits, cur, longest = get_contrib()
        items = [("Contributions", total), ("Day streak", cur), ("Best streak", longest)]
    except Exception as e:
        print("GraphQL skipped:", e)
        items = [("Contributions", "-"), ("Day streak", "-"), ("Best streak", "-")]
    open(f"{OUT}/contributions.svg", "w").write(rings("Contributions", [(l, v if v != "-" else 0) for l, v in items]) if items[0][1] != "-" else rings("Contributions", [("Contributions", 0), ("Day streak", 0), ("Best streak", 0)]))
    print("done", langs, stars, followers)


main()
