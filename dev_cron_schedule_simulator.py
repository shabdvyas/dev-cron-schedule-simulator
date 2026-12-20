"""Dev Cron Schedule Simulator."""
import argparse
from datetime import datetime, timedelta
from dataclasses import dataclass

def print_header(title):
    """Print a clear section header."""
    line = "=" * max(40, len(title) + 4)
    print(line); print(f"  {title}"); print(line)

def format_table(headers, rows):
    """Return an aligned plain-text table."""
    widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    def fmt(row):
        return " | ".join(str(c).ljust(widths[i]) for i, c in enumerate(row))
    sep = "-+-".join("-" * w for w in widths)
    return "\n".join([fmt(headers), sep] + [fmt(r) for r in rows])

def bar(value, maximum, width=24):
    """Return a text progress bar."""
    if maximum <= 0:
        return "[" + "-" * width + "]"
    filled = int(round(width * min(value, maximum) / maximum))
    return "[" + "#" * filled + "-" * (width - filled) + "]"

def clamp(value, low, high):
    return max(low, min(high, value))

def mean(values):
    return sum(values)/len(values) if values else 0.0

def median(values):
    if not values: return 0.0
    s=sorted(values); n=len(s)
    return s[n//2] if n%2 else (s[n//2-1]+s[n//2])/2

def percentage(part, whole):
    return round(100*part/whole,1) if whole else 0.0

def chunked(items, size):
    """Yield successive chunks of a sequence."""
    for i in range(0, len(items), size):
        yield items[i:i+size]

def dedupe(items):
    """Remove duplicates while preserving order."""
    seen=set(); out=[]
    for item in items:
        if item not in seen:
            seen.add(item); out.append(item)
    return out

def word_wrap(text, width=72):
    """Wrap text to a maximum width without breaking words."""
    lines=[]; current=""
    for word in text.split():
        if len(current)+len(word)+1>width and current:
            lines.append(current); current=word
        else:
            current=(current+" "+word).strip()
    if current: lines.append(current)
    return lines

def pluralise(count, singular, plural=None):
    return singular if count==1 else (plural or singular+"s")

def safe_divide(a, b, default=0.0):
    return a/b if b else default

def summarise_numbers(values):
    """Return count/min/max/mean/median for a numeric list."""
    if not values: return {"count":0}
    return {"count":len(values),"min":min(values),"max":max(values),
            "mean":round(mean(values),2),"median":median(values)}

FIELDS=[("minute",0,59),("hour",0,23),("day of month",1,31),("month",1,12),("day of week",0,6)]
NAMES={1:"Jan",2:"Feb",3:"Mar",4:"Apr",5:"May",6:"Jun",7:"Jul",8:"Aug",9:"Sep",10:"Oct",11:"Nov",12:"Dec"}
DAYS=["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"]

def parse_field(text,low,high,label):
    values=set()
    for part in text.split(","):
        step=1
        if "/" in part:
            part,step_s=part.split("/",1); step=int(step_s)
            if step<=0: raise ValueError(f"{label}: step must be positive")
        if part=="*": start,end=low,high
        elif "-" in part:
            a,b=part.split("-",1); start,end=int(a),int(b)
        else: start=end=int(part)
        if not (low<=start<=high and low<=end<=high and start<=end):
            raise ValueError(f"{label}: {part} outside {low}-{high}")
        values.update(range(start,end+1,step))
    return values

@dataclass
class Cron:
    expr: str; minutes:set; hours:set; dom:set; months:set; dow:set
    @classmethod
    def parse(cls,expr):
        parts=expr.split()
        if len(parts)!=5: raise ValueError("Cron needs 5 fields: min hour dom month dow")
        vals=[parse_field(p,lo,hi,name) for p,(name,lo,hi) in zip(parts,FIELDS)]
        return cls(expr,*vals)
    def matches(self,dt):
        cron_dow=(dt.weekday()+1)%7  # Sunday=0
        return (dt.minute in self.minutes and dt.hour in self.hours and dt.day in self.dom
                and dt.month in self.months and cron_dow in self.dow)
    def next_runs(self,start,count=5):
        runs=[]; cur=start.replace(second=0,microsecond=0)+timedelta(minutes=1)
        limit=cur+timedelta(days=366*2)
        while len(runs)<count and cur<limit:
            if self.matches(cur): runs.append(cur)
            cur+=timedelta(minutes=1)
        return runs
    def explain(self):
        def show(s,lo,hi,label):
            return f"every {label}" if len(s)==hi-lo+1 else f"{label} {sorted(s)}"
        return "; ".join([show(self.minutes,0,59,"minute"),show(self.hours,0,23,"hour"),
            show(self.dom,1,31,"day"),show(self.months,1,12,"month"),
            "days "+", ".join(DAYS[d] for d in sorted(self.dow))])

JOBS=[("Daily Gmail summary","0 7 * * *"),("Weekday backup","30 23 * * 1-5"),
 ("Every 15 minutes","*/15 * * * *"),("Monday report","0 9 * * 1"),
 ("Month start billing","0 0 1 * *"),("School-day reminder","45 6 * * 1-6")]

# --- Reporting helpers ---------------------------------------------------
def to_markdown_table(headers, rows):
    """Render rows as a GitHub-flavoured Markdown table."""
    head = "| " + " | ".join(str(h) for h in headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join([head, sep] + body)

def bullet_list(items, marker="-"):
    """Return items as a simple bullet list."""
    return "\n".join(f"{marker} {item}" for item in items)

def numbered_list(items):
    """Return items as a numbered list."""
    return "\n".join(f"{i}. {item}" for i, item in enumerate(items, 1))

def truncate(text, width=60, suffix="..."):
    """Shorten text to width characters, adding a suffix if cut."""
    text = str(text)
    if len(text) <= width:
        return text
    return text[: max(0, width - len(suffix))].rstrip() + suffix

def rating_label(score, maximum=100):
    """Convert a numeric score into a short quality label."""
    pct = percentage(score, maximum)
    if pct >= 90:
        return "excellent"
    if pct >= 75:
        return "good"
    if pct >= 55:
        return "fair"
    return "needs work"

def demo():
    print_header("Dev Cron Schedule Simulator")
    start=datetime(2026,12,20,12,57)
    print("Simulating from",start.strftime("%a %d %b %Y %H:%M"))
    for name,expr in JOBS:
        c=Cron.parse(expr); print(f"\n{name}: {expr}\n  {c.explain()}")
        for r in c.next_runs(start,3): print("  ->",r.strftime("%a %d %b %Y %H:%M"))
    try: Cron.parse("99 * * * *")
    except ValueError as e: print("\nValidation demo:",e)
def main():
    p=argparse.ArgumentParser(); p.add_argument("--expr"); a=p.parse_args()
    if a.expr:
        c=Cron.parse(a.expr); print(c.explain()); [print(r) for r in c.next_runs(datetime.now(),5)]
    else: demo()
if __name__=="__main__": main()
