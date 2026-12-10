import os, sys, random, tempfile
sys.path.insert(0,'.'); sys.path.insert(0,'../car')
import fake_pygame; fake_pygame.install()
os.environ["HEL_MYCAR_DATA"]=tempfile.mkdtemp()
import config as C
from assets import Assets
from session import GameSession
A=Assets('../car'); A.load_sounds()
UP={"fuel":1,"nitro":1,"efficiency":1,"armor":1}

def human(seed, reaction=0.28, look=170, mistake=0.012, greed=True):
    rng=random.Random(seed*7+1)
    s=GameSession(A,UP,0,random.Random(seed)); t=0; target=None; delay=0; lane_seen=None
    stats=[]
    while not s.finished and t<3600*8:
        p=s.player.rect; cur=min(range(4),key=lambda i:abs(C.LANE_CENTERS[i]-p.centerx))
        danger={o.lane for o in s.obstacles if o.rect.bottom>p.top-look and o.rect.top<p.bottom+10}
        # pickups wanted: fuel when low, coins sometimes
        want=None
        if greed:
            for pk in s.pickups:
                if pk.rect.bottom<p.top and pk.rect.bottom>p.top-250 and pk.lane not in danger and (pk.kind in('fuel','heart') or rng.random()<0.5):
                    want=pk.lane;break
        if delay>0: delay-=1
        elif cur in danger or want is not None or target is None:
            opts=[l for l in range(4) if l not in danger]
            if want is not None and want in opts: choice=want
            else: choice=min(opts,key=lambda l:abs(l-cur)) if opts else cur
            if rng.random()<mistake*10: choice=rng.randrange(4)
            if choice!=target: target=choice; delay=int(reaction*60*rng.uniform(.6,1.4))
        steer=0
        if target is not None and delay<=0:
            tx=C.LANE_CENTERS[target]; steer=0 if abs(tx-p.centerx)<6 else (1 if tx>p.centerx else -1)
        nitro= s.heat>65 and s.nitro>20
        s.update(1.0,steer,nitro); s.pop_events(); t+=1
    return s,t/60

for name,kw in [("good",dict(reaction=.2)),("avg",dict(reaction=.3)),("weak",dict(reaction=.45,look=130))]:
    rs=[human(i,**kw) for i in range(20)]
    secs=sorted(round(t) for _,t in rs)
    reasons={}
    for s,_ in rs: reasons[s.reason]=reasons.get(s.reason,0)+1
    print(name,"median s",secs[len(secs)//2],"min",secs[0],"max",secs[-1],reasons,
          "avg lvl",sum(s.level for s,_ in rs)/20,"avg score",int(sum(s.score for s,_ in rs)/20),
          "near",sum(s.near_misses for s,_ in rs)/20)
print('--- no random mistakes')
for name,kw in [("react .2 look 260",dict(reaction=.2,look=260,mistake=0)),("react .3 look 260",dict(reaction=.3,look=260,mistake=0)),("react .4 look 220",dict(reaction=.4,look=220,mistake=0)),("react .3 look 170",dict(reaction=.3,look=170,mistake=0))]:
    rs=[human(i,**kw) for i in range(20)]
    secs=sorted(round(t) for _,t in rs); reasons={}
    for s,_ in rs: reasons[s.reason]=reasons.get(s.reason,0)+1
    print(name,"median",secs[10],"min",secs[0],"max",secs[-1],reasons,"lvl",sum(s.level for s,_ in rs)/20)
print('--- greed off')
for name,kw in [("react .3 look 220",dict(reaction=.3,look=220,mistake=0,greed=False)),("react .4 look 200",dict(reaction=.4,look=200,mistake=0,greed=False)),("react .5 look 180",dict(reaction=.5,look=180,mistake=0,greed=False))]:
    rs=[human(i,**kw) for i in range(20)]
    secs=sorted(round(t) for _,t in rs); reasons={}
    for s,_ in rs: reasons[s.reason]=reasons.get(s.reason,0)+1
    print(name,"median",secs[10],"min",secs[0],"max",secs[-1],reasons,"lvl",sum(s.level for s,_ in rs)/20)
