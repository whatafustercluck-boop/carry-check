#!/usr/bin/env python3
"""Hidden-hand render checks for SEVEN, run in a real headless browser.

The bug this exists for (found by Pax, 11/23): the hand row was built from
G.hand[G.turn] and labelled "Your hand" in bot mode. After the human's move the
turn flips to the bot and render() runs 380ms before the bot's own move, so the
row showed the bot's counters and dimmed the ones it had spent. A hidden-hand
game naming the enemy's hand.

Each check reads the live DOM after real clicks, not the source text.
"""
import json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "index.html")

INJECT = """
<script>
const out=[];
function log(k,v){out.push([k,v]);}
const handrow=()=>document.getElementById('handrow');
const cellsX=()=>[...document.querySelectorAll('.cell')];
function pick(v){ const b=[...handrow().querySelectorAll('button')].find(bb=>bb.textContent===v); if(b) b.click(); return !!b; }
function done(){ document.title='RESULTX'+JSON.stringify(out); }
try{
  document.getElementById('mBot').click();
  pick('4'); cellsX()[0].click();
  // 600ms later the bot has replied with one counter. The human places a second.
  setTimeout(()=>{ try{
    const free = cellsX().findIndex(c=>c.className.includes('empty'));
    pick('3');
    cellsX()[free].click();
    const hr=handrow();
    log('duringBotTurn_text', hr.textContent);
    log('duringBotTurn_buttons', hr.querySelectorAll('button').length);
    log('gone_buttons', [...hr.querySelectorAll('button')].filter(b=>b.className.includes('gone')).map(b=>b.textContent).join(''));
    log('turn_text', document.getElementById('turn').textContent);
    // forced public state: two values already shown by a strike
    const S=window.SEVEN;
    const g=S.newGame(); g.mode='bot';
    g.board={'1,1':{p:0,v:2,live:true},'1,2':{p:1,v:5,live:true}};
    g.revealed={0:[2],1:[5]};
    g.hand={0:[1,3,4,5,6],1:[1,3,4,6]};
    g.turn=0;
    S.setG(g); S.render();
    log('seen_turn_text', document.getElementById('turn').textContent);
    log('own_hand_buttons', document.getElementById('handrow').querySelectorAll('button').length);
    done();
  }catch(e){ log('ERR2', String(e)); done(); } }, 600);
}catch(e){ log('ERR1', String(e)); done(); }
</script>
"""

def run() -> dict:
    html = open(SRC, encoding="utf-8").read()
    with tempfile.TemporaryDirectory() as td:
        page = os.path.join(td, "leak_check.html")
        open(page, "w", encoding="utf-8").write(html.replace("</body>", INJECT + "</body>"))
        dom = subprocess.run(
            ["chromium", "--headless", "--disable-gpu", "--no-sandbox",
             "--virtual-time-budget=4000", "--dump-dom", "file://" + page],
            capture_output=True, text=True, timeout=90).stdout
    m = re.search(r"<title>RESULTX(\[.*?\])</title>", dom, re.S)
    if not m:
        raise SystemExit("no result from the browser (page or script failed)")
    return dict(json.loads(m.group(1)))

def main() -> int:
    r = run()
    checks = [
        ("bot's turn names no counter in the hand row",
         r.get("duringBotTurn_buttons") == 0 and r.get("gone_buttons") == "",
         r.get("duringBotTurn_buttons"), r.get("gone_buttons")),
        ("bot's turn says only how many counters are left",
         re.fullmatch(r"Bot to move · \d+ counters left", r.get("duringBotTurn_text", "")) is not None,
         r.get("duringBotTurn_text")),
        ("shown values stay visible for the rest of the game",
         "seen: 2, 5" in r.get("seen_turn_text", "") and r.get("own_hand_buttons") == 6,
         r.get("seen_turn_text"), r.get("own_hand_buttons")),
    ]
    bad = 0
    for name, ok, *detail in checks:
        print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + repr(detail)))
        bad += 0 if ok else 1
    print(f"{len(checks)-bad} pass, {bad} fail")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())