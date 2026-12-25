#!/usr/bin/env python3
"""Generate an original profile dashboard using public GitHub data only."""
import collections
import datetime as dt
import html
import json
import os
import pathlib
import urllib.request

USER = "konapalask"
API = "https://api.github.com"
TOKEN = os.environ.get("GH_TOKEN", "")
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "konapalask-profile-dashboard"}
if TOKEN:
    HEADERS["Authorization"] = "Bearer " + TOKEN

def request(path, payload=None):
    req = urllib.request.Request(API + path, data=json.dumps(payload).encode() if payload else None,
                                 headers={**HEADERS, "Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)

def paginate(path):
    result = []
    for page in range(1, 11):
        batch = request(path + ("&" if "?" in path else "?") + f"per_page=100&page={page}")
        result.extend(batch)
        if len(batch) < 100:
            break
    return result

profile = request("/users/" + USER)
repos = [r for r in paginate("/users/" + USER + "/repos?type=owner") if not r.get("private")]
languages = collections.Counter(r["language"] for r in repos if r.get("language") and not r.get("fork") and r["name"] != USER)
stars = sum(r["stargazers_count"] for r in repos)
forks = sum(r["forks_count"] for r in repos)
calendar = None
try:
    q = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount weekday}}}}}}"""
    result = request("/graphql", {"query": q, "variables": {"login": USER}})
    calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
except Exception as error:
    print("Contribution calendar unavailable:", type(error).__name__)

hours = [0]*24
days = [0]*7
public_pushes = 0
try:
    events = request("/users/" + USER + "/events/public?per_page=100")
    for e in events:
        if e["type"] == "PushEvent" and e.get("public", True):
            when = dt.datetime.fromisoformat(e["created_at"].replace("Z", "+00:00")) + dt.timedelta(hours=5, minutes=30)
            hours[when.hour] += 1
            days[when.weekday()] += 1
            public_pushes += 1
except Exception as error:
    print("Public events unavailable:", type(error).__name__)

palette = ["#30234b", "#50247c", "#7939b9", "#a855f7", "#e9baff"]
lang_colors = ["#c084fc", "#818cf8", "#39ff88", "#e879f9", "#f0abfc", "#a3b4c8"]
s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 590" width="900" height="590" role="img" aria-label="Public developer metrics for konapalask">']
def rect(x,y,w,h,fill,rx=0,stroke="none"):
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}"/>')
def txt(x,y,t,size=14,color="#cbbce4",weight=400,anchor="start"):
    s.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(str(t))}</text>')
def panel(x,y,w,h):
    rect(x,y,w,h,"#20143b",12,"#523478")
rect(1,1,898,588,"#100b24",16,"#7543b5")
s.append('<g font-family="Lucida Sans Unicode,Lucida Grande,sans-serif">')
txt(25,37,"GITHUB / DEVELOPER ANALYTICS",14,"#d8b4fe",700)
txt(875,37,"Public profile · " + dt.date.today().isoformat(),12,"#c4b5d8",400,"end")
stats = [("PUBLIC REPOSITORIES",len(repos)),("STARS",stars),("FORKS",forks),("FOLLOWERS",profile.get("followers",0))]
for i,(label,value) in enumerate(stats):
    x=25+i*215
    panel(x,54,205,76)
    txt(x+14,78,label,11,"#d8c6f2",600)
    txt(x+14,112,value,29,"#ffffff",700)
panel(25,145,850,198)
txt(44,173,"Contribution calendar",18,"#ffffff",700)
if calendar:
    txt(855,173,f'{calendar["totalContributions"]:,} contributions · last 12 months',13,"#d8b4fe",600,"end")
    weeks = calendar["weeks"]
    cell=11; gap=3
    max_count=max((d["contributionCount"] for w in weeks for d in w["contributionDays"]),default=1)
    month=None
    for i,week in enumerate(weeks):
        x=46+i*(cell+gap)
        for d in week["contributionDays"]:
            date=dt.date.fromisoformat(d["date"])
            if d["weekday"]==0 and date.month!=month:
                txt(x,196,date.strftime("%b"),10)
                month=date.month
            count=d["contributionCount"]
            level=0 if count==0 else min(4,max(1,int((count/max(1,max_count))**0.5*4+0.5)))
            y=205+d["weekday"]*(cell+gap)
            rect(x,y,cell,cell,palette[level],2)
    txt(46,324,"Less",11)
    for i,c in enumerate(palette): rect(78+i*15,314,11,11,c,2)
    txt(159,324,"More",11)
    txt(855,324,"Daily contributions reported by GitHub",11,"#c4b5d8",400,"end")
else:
    txt(46,231,"Contribution calendar unavailable from the GitHub API.",15)
    txt(46,257,"See the native contribution calendar below this profile README.",13)
panel(25,358,410,202)
txt(44,386,"Repository languages",18,"#ffffff",700)
txt(44,405,"Primary language · non-fork public repositories",11)
top=languages.most_common(5)
max_lang=max((count for _,count in top),default=1)
if top:
    for i,(name,count) in enumerate(top):
        y=431+i*24
        txt(44,y,name,12,"#f1e9ff",500)
        rect(165,y-9,194,8,"#392653",4)
        rect(165,y-9,194*count/max_lang,8,lang_colors[i],4)
        txt(410,y,count,12,"#e9d5ff",500,"end")
else: txt(44,448,"No language data available",13)
panel(450,358,425,202)
txt(469,386,"Coding activity · recent pushes",18,"#ffffff",700)
txt(469,405,f"{public_pushes} public push events in latest 100 public events · IST",11)
base=512
maximum=max(1,max(hours))
for h,v in enumerate(hours):
    x=470+h*15.8
    rect(x,base-66,10,66,"#34234e",3)
    if v: rect(x,base-66*v/maximum,10,66*v/maximum,"#a855f7",3)
    if h%4==0: txt(x+5,529,f"{h:02}",10,"#cbbce4",400,"middle")
txt(469,546,"Times reflect public pushes, not total commits.",11)
s.append("</g></svg>")
pathlib.Path("assets").mkdir(exist_ok=True)
pathlib.Path("assets/developer-metrics.svg").write_text("".join(s),encoding="utf-8")
